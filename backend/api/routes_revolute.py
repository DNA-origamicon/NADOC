"""Failure-atomic, replayable Revolute creation and read-only preview."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from backend.api import state
from backend.core.revolute import RevoluteRequest, prepare_revolute, revolute_preview

router = APIRouter()


def _guard(design, body):
    if body.routing != 'none':
        raise HTTPException(422, detail='Create Revolute geometry first, then use Autoscaffold, Autostaple, Route for Polymerization and Add Loops/Skips as separate operations.')
    if body.expected_design_id is not None and body.expected_design_id != design.id:
        raise HTTPException(409, detail='Active design changed')
    if design.feature_log_cursor != -1 or design.feature_log_sub_cursor is not None:
        raise HTTPException(409, detail='Return to the latest history position before creating a Revolute.')


@router.post('/design/revolute/preview')
def preview_revolute(body: RevoluteRequest):
    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail='No active design')
    _guard(design, body)
    if body.expected_revision is not None and body.expected_revision != revision:
        raise HTTPException(409, detail='Design revision changed')
    try:
        return {**revolute_preview(design, body), 'revision': revision}
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc


@router.post('/design/revolute', status_code=201)
def create_revolute(body: RevoluteRequest):
    from backend.api.crud import _design_response_with_geometry
    from backend.core.cluster_reconcile import MutationReport
    def build(design):
        _guard(design, body)
        try:
            result, _details = prepare_revolute(design, body)
            old = {h.id for h in design.helices}
            return result, MutationReport(new_helix_origins={h.id: None for h in result.helices if h.id not in old})
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
    updated, report, entry = state.mutate_with_feature_log(
        op_kind='revolute', label=f'Revolute: {body.radius_nm:g} nm · {body.degrees:g}°',
        params=body.model_dump(mode='json', exclude={'routing'}), fn=build, expected_revision=body.expected_revision)
    return _design_response_with_geometry(updated, report, preserve_feature_log_id=entry.id)


class RevoluteEditPreviewBody(BaseModel):
    params: dict
    expected_design_id: str
    expected_revision: int = Field(ge=0, strict=True)
    expected_feature_id: str
    include_prefix: bool = False


@router.post('/design/features/{index}/revolute-preview')
def preview_revolute_edit(index: int, body: RevoluteEditPreviewBody):
    from backend.api.crud import _seek_feature_log
    from backend.api.part_revolute_edit import validate_patch
    design, revision = state.copy_for_persist()
    if (design is None or design.id != body.expected_design_id or revision != body.expected_revision
            or not 0 <= index < len(design.feature_log)
            or design.feature_log[index].id != body.expected_feature_id):
        raise HTTPException(409, detail='The Revolute edit source changed. Reopen the tool.')
    entry = design.feature_log[index]
    if entry.feature_type != 'snapshot' or entry.op_kind != 'revolute' or entry.params.get('_proof_version') != 1:
        raise HTTPException(422, detail='Select a native Revolute feature.')
    patch = validate_patch(entry, body.params)
    prefix = _seek_feature_log(design, index - 1 if index else -2)
    try:
        result = revolute_preview(prefix, RevoluteRequest.model_validate({**entry.params, **patch}))
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    result['revision'] = revision
    if body.include_prefix:
        from backend.core.deformation import deformed_helix_axes
        result['prefix'] = prefix.model_dump(mode='json', include={
            'id', 'lattice_type', 'helices', 'strands', 'crossovers', 'deformations',
            'cluster_transforms', 'lattice_frames', 'forced_ligations'})
        result['prefix_helix_axes'] = deformed_helix_axes(prefix)
    return result
