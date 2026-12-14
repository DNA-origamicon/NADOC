"""Corner authoring transaction. Preview ownership is handled separately."""

import asyncio
from time import perf_counter
import uuid
from threading import BoundedSemaphore

from fastapi import APIRouter, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from pydantic import Field, StrictInt

from backend.api import state
from backend.api import part_phase_miter_commands as miter
from backend.api.corner_fit_review import ReviewCommand
from backend.api.part_corner_commands import CornerCommand, CornerRequest, build


router = APIRouter()
_corner_review_slot = BoundedSemaphore(1)
_phase_preview_slots = asyncio.Semaphore(2)


@router.get('/design/corner-status')
def corner_status(expected_design_id: str, known_version: str | None = None, retry: bool = False):
    from backend.api.corner_background import inspect
    source,revision=state.copy_for_persist()
    if source is None or source.id != expected_design_id:
        raise HTTPException(409,detail='The active design changed.')
    return {**inspect(source,known_version,retry=retry),'design_id':source.id,'source_revision':revision}


class CreateCornerRequest(CornerRequest):
    expected_design_id: str = Field(min_length=1, max_length=256)
    expected_revision: StrictInt = Field(ge=0)
    preview_token: str | None = Field(default=None, min_length=32, max_length=32)


@router.post('/design/corner/preview')
def preview_corner(body: CreateCornerRequest, feature_id: str | None = None):
    from backend.api.corner_preview_stream import corner_preview_response
    from backend.api.corner_prepared import capture
    source, owner = capture(body)
    if source.feature_log_cursor != -1 or source.feature_log_sub_cursor is not None:
        raise HTTPException(409, detail='Return to the latest history position before creating a Corner.')
    if feature_id is not None:
        from backend.api.corner_history import corner_feature_index
        corner_feature_index(source, feature_id)
    return corner_preview_response(source, body, feature_id=feature_id, owner=owner)


@router.patch('/design/corner/{feature_id}')
def edit_corner(feature_id: str, body: CreateCornerRequest):
    if body.preview_token is not None:
        from backend.api.corner_prepared import commit
        return commit(body, feature_id)
    from backend.api.corner_history import corner_feature_index
    from backend.api.part_recipe_edit import change_recipe
    source, revision = state.copy_for_persist()
    if source is None or source.id != body.expected_design_id or revision != body.expected_revision:
        raise HTTPException(409, detail='The Corner source changed. Reopen its editor.')
    index = corner_feature_index(source, feature_id)
    return change_recipe(index, params={key: getattr(body, key) for key in CornerRequest.model_fields},
        expected_design_id=body.expected_design_id, expected_revision=body.expected_revision,
        expected_feature_id=feature_id, complete_geometry=True)


@router.post('/design/corner', status_code=201)
def create_corner(body: CreateCornerRequest):
    if body.preview_token is not None:
        from backend.api.corner_prepared import commit
        return commit(body)
    from backend.api.crud import _design_response_with_geometry

    command = CornerCommand(partition_marks=True, **{key: getattr(body, key) for key in CornerRequest.model_fields},
                            operation_id=uuid.uuid4().hex)
    params = command.model_dump(mode='json', by_alias=True)

    def regenerate(source):
        if source.id != body.expected_design_id:
            raise HTTPException(409, detail='Active design changed.')
        if source.feature_log_cursor != -1 or source.feature_log_sub_cursor is not None:
            raise HTTPException(409, detail='Return to the latest history position before creating a Corner.')
        try:
            return build(source, params)
        except ValueError as error:
            raise HTTPException(422, detail=str(error)) from error

    updated, validation, entry = state.mutate_with_feature_log(
        op_kind='corner', label=f'Corner: {body.angle_deg:g}° at {body.position_bp} bp',
        params=params, fn=regenerate, expected_revision=body.expected_revision)
    response = _design_response_with_geometry(updated, validation,
        preserve_feature_log_id=entry.id, normalize_legacy=False)
    response['corner'] = {'feature_id': entry.id, 'junction_review_required': True}
    return response


class CornerPlacementReviewRequest(ReviewCommand):
    expected_design_id: str = Field(min_length=1, max_length=256)
    expected_revision: StrictInt = Field(ge=0)


@router.post('/design/corner/placement-review')
def review_corner_placement(body: CornerPlacementReviewRequest):
    """Read-only evaluation; never commit a candidate to the active part."""
    import subprocess
    from backend.api.corner_fit_review import ReviewCommand, record_review
    source, revision = state.copy_for_persist()
    if source is None or source.id != body.expected_design_id or revision != body.expected_revision:
        raise HTTPException(409, detail='The Corner source changed. Reopen its review.')
    if not _corner_review_slot.acquire(blocking=False):
        raise HTTPException(409, detail='A Corner placement review is already running. Try again when it finishes.')
    try:
        return record_review(source, ReviewCommand(profile=body.profile))
    except subprocess.TimeoutExpired as error:
        raise HTTPException(408, detail='Corner placement review exceeded its time budget.') from error
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error
    finally:
        _corner_review_slot.release()


@router.get('/corner-placement-reviews/{review_id}')
def read_corner_placement_review(review_id: str):
    from backend.api.corner_fit_review_files import prepared_review
    try:
        return prepared_review(review_id)
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error


class MiterSource(miter.Selection):
    expected_design_id: str = Field(min_length=1, max_length=256)
    expected_revision: StrictInt = Field(ge=0)


class CheckMiter(MiterSource):
    position_bp: StrictInt = Field(ge=1, default=256)


class PreviewMiter(MiterSource, miter.Parameters):
    pass


class ApplyMiter(PreviewMiter):
    preview_token: str | None = Field(default=None, min_length=32, max_length=32)
    assignment: miter.Assignment


def _check_miter_source(source, body):
    if source is None or source.id != body.expected_design_id:
        raise HTTPException(409, detail="The active part changed.")
    if source.feature_log_cursor != -1 or source.feature_log_sub_cursor is not None:
        raise HTTPException(409, detail="Return to the latest history position before applying a miter.")


@router.post("/design/phase-miter/check")
def check_phase_miter(body: CheckMiter):
    source, revision = state.copy_for_persist()
    _check_miter_source(source, body)
    if revision != body.expected_revision:
        raise HTTPException(409, detail="The part changed. Reopen Corner.")
    try:
        assignment = miter.inspect_source(source, body.cluster_id, body.position_bp)
        return {"assignment": assignment, "unassigned": not any(s.sequence for s in source.strands)}
    except ValueError as error:
        return {"unavailable": str(error)}


@router.post("/design/phase-miter/preview")
async def request_phase_preview(request: Request, body: PreviewMiter, feature_id: str | None = None):
    # Slow slider gestures can outpace native projection. Discard disconnected
    # requests before copying a large design or running an adaptive fit.
    async with _phase_preview_slots:
        if await request.is_disconnected():
            return Response(status_code=204)
        return await run_in_threadpool(preview_phase_miter, body, feature_id)


def preview_phase_miter(body: PreviewMiter, feature_id: str | None = None):
    from backend.api.corner_prepared import capture
    from backend.api.phase_miter_preview import evaluate
    from backend.api.json_response import ORJSONResponse

    source, owner = capture(body)
    _check_miter_source(source, body)
    try:
        return ORJSONResponse(evaluate(source, owner, body, feature_id))
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error


@router.patch("/design/phase-miter/{feature_id}")
def edit_phase_miter(feature_id: str, body: ApplyMiter):
    return _commit_miter_preview(body, feature_id)


def _commit_miter_preview(body, feature_id=None):
    from backend.api.corner_prepared import consume

    start = perf_counter()
    updated, packet, _, _ = consume(body, feature_id, assignment=body.assignment)
    return _miter_response(updated, packet["_validation"], packet["feature_id"], packet.get("contacts"),
                           start, start, editing=feature_id is not None, advisory=packet.get("contact_advisory"))


@router.post("/design/phase-miter", status_code=201)
def apply_phase_miter(body: ApplyMiter):
    from backend.api.phase_miter_preview import command_inputs, label, bind_placement

    if body.preview_token:
        return _commit_miter_preview(body)
    start = perf_counter()
    source, revision = state.copy_for_persist()
    _check_miter_source(source, body)
    if revision != body.expected_revision:
        raise HTTPException(409, detail="The part changed. Reopen Corner.")
    params = dict(command_inputs(body, source), assignment=body.assignment)
    packet = {}
    try:
        if body.continuous and miter.inspect_source(source, body.cluster_id, body.position_bp) != body.assignment:
            raise ValueError("The sequence assignment has changed.")
        params = bind_placement(params, source, body, packet)
    except ValueError as error:
        raise HTTPException(422, detail=str(error)) from error

    def regenerate(source):
        _check_miter_source(source, body)
        try:
            return miter.build(source, params)
        except ValueError as error:
            raise HTTPException(422, detail=str(error)) from error

    fitted = perf_counter()
    updated, validation, entry = state.mutate_with_feature_log(
        op_kind="phase-miter", label=label(params),
        params=params, fn=regenerate, expected_revision=body.expected_revision)
    return _miter_response(updated, validation, entry.id, packet.get("contacts"), start, fitted, advisory=packet.get("contact_advisory"))


def _miter_response(updated, validation, entry_id, contacts, start, fitted, *, editing=False, advisory=False):
    from backend.api.crud import _design_response_with_geometry
    from backend.api.json_response import ORJSONResponse
    recorded = perf_counter()
    # Authoring changes geometry. Avoid delaying the first visible frame with a cache write.
    payload = _design_response_with_geometry(
        updated, validation, preserve_feature_log_id=entry_id, full_feature_log=editing,
        compact_deformed=True, normalize_legacy=False, cache_display=False)
    if advisory:
        payload.setdefault("placement_warnings", []).append(
            "The fitted miter has possible contacts. Check clashes and piercing in the viewport.")
    removed = getattr(validation, "auto_removed_features", [])
    if removed:
        payload["removed_features"] = removed
        payload.setdefault("placement_warnings", []).append(
            f"Removed {len(removed)} fine-routing features that no longer have a strand at their positions.")
    if contacts and any(contacts):
        payload.setdefault("placement_warnings", []).append(
            f"Miter applied with {contacts[0]} possible clashes and {contacts[1]} piercings near the seam. "
            "Check the whole part with the viewport toggle.")
    rendered = perf_counter()
    response = ORJSONResponse(payload, status_code=200 if editing else 201)
    response.headers["Server-Timing"] = (
        f"fit;dur={(fitted - start) * 1000:.2f}, "
        f"record;dur={(recorded - fitted) * 1000:.2f}, "
        f"geometry;dur={(rendered - recorded) * 1000:.2f}, "
        f"encode;dur={(perf_counter() - rendered) * 1000:.2f}")
    return response
