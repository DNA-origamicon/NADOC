"""File / Save Selection as New Part — write a verified sliced part; leave the open part untouched.

The new part's history is the subset of the open part's recorded features that
produced the selected entities, regenerated from command inputs (all recovery
snapshots rebuilt, none copied) and independently proven before any file write.
"""
from __future__ import annotations

from time import monotonic
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from backend.api import assembly as _asm
from backend.api import state
from backend.api.assembly import _safe_workspace_path
from backend.core.part_selection_extract import (
    MAX_SELECTION_REFS,
    SelectionExtractError,
)

router = APIRouter()
SECONDS = 120.0


class SaveSelectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1, max_length=1024)
    overwrite: bool = False
    expected_revision: int | None = None
    selection: list[dict] = Field(min_length=1, max_length=MAX_SELECTION_REFS)


class SelectionPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int | None = None
    selection: list[dict] = Field(min_length=1, max_length=MAX_SELECTION_REFS)


def _checkpoint():
    deadline = monotonic() + SECONDS

    def check():
        if monotonic() > deadline:
            raise SelectionExtractError("Saving the selection exceeded its time allowance", code="selection_limit")
    return check


def _retained_sources(source, retained_ids, dependencies, command_rows):
    digests = set()
    for command_id, kind, params in command_rows(source, 4_000):
        if command_id in retained_ids:
            digests.update(r.identity for r in dependencies(kind, params).reads if r.kind == "input_source")
    return {key: value for key, value in (source.input_sources or {}).items() if key in digests}


def derive_part(source, refs, *, name, checkpoint=lambda: None):
    """Return (new design, receipt). Raises SelectionExtractError; never mutates ``source``."""
    from backend.api.part_proof_commands import dependencies, execute
    from backend.api.part_recipe_edit import regenerate, without_commands
    from backend.core.design_geometry import _geometry_for_design
    from backend.core.models import Design
    from backend.core.part_history_contract import assess_part_history
    from backend.core.part_history_proof import command_rows, root_design
    from backend.core.part_selection_extract import (
        compare_extraction,
        extraction_plan,
        nucleotide_positions,
    )

    scope, effects, retained, excluded = extraction_plan(
        source, refs, execute=execute, root_design=root_design, command_rows=command_rows,
        geometry=None, checkpoint=checkpoint)
    retained_ids = {e.command_id for e in retained}
    base = source.copy_with(
        id=str(uuid4()),
        recipe_root=source.recipe_root.model_copy(update={"initial_name": name}),
        input_sources=_retained_sources(source, retained_ids, dependencies, command_rows),
    )
    log = without_commands(source.feature_log, {e.command_id for e in excluded})
    try:
        result = regenerate(base, log, checkpoint, executor=execute, use_cache=False, preserve_document=False)
    except SelectionExtractError:
        raise
    except Exception as error:  # A retained feature needs an excluded one.
        raise SelectionExtractError(
            f"A retained feature cannot run without excluded history: {str(error)[:512]}",
            code="selection_hidden_dependency") from error
    result = result.copy_with(id=base.id)
    notes = list(scope.notes) + compare_extraction(
        source, result, scope, effects, geometry=nucleotide_positions(_geometry_for_design))
    detached = Design.model_validate_json(result.model_dump_json())
    proof = assess_part_history(detached, execute=execute, dependencies=dependencies, checkpoint=checkpoint)
    if proof["status"] != "verified" or not proof.get("native_editable"):
        raise SelectionExtractError("The new part's history did not pass independent replay",
                                    code="selection_proof_failed")
    receipt = {
        "source_design_id": source.id,
        "retained": [{"id": e.command_id, "label": e.label} for e in retained],
        "excluded": [{"id": e.command_id, "label": e.label} for e in excluded],
        "helix_count": len(scope.helix_ids),
        "strand_count": sum(1 for s in result.strands),
        "notes": notes,
        "proof": {"status": proof["status"], "checked_commands": proof["checked_commands"]},
    }
    return detached, receipt


def _detached_source(expected_revision):
    from backend.core.models import Design

    with state._lock:
        session = state._session()
        if session.design is None:
            raise HTTPException(404, detail="No part is open")
        if expected_revision is not None and session.revision != expected_revision:
            raise HTTPException(409, detail="The part changed. Save the selection again.")
        # Detached copy: derivation runs outside the lock and never touches the session.
        return Design.model_validate_json(session.design.model_dump_json())


@router.post("/design/save-selection-as-part/preview")
def preview_selection_as_part(body: SelectionPreviewRequest) -> dict:
    """Dry run: classify the selection (separable, needs a cut, or refused) and write nothing."""
    source = _detached_source(body.expected_revision)
    try:
        _design, receipt = derive_part(source, body.selection, name=source.metadata.name or "Part",
                                       checkpoint=_checkpoint())
    except SelectionExtractError as error:
        raise HTTPException(422, detail=error.as_issue()) from error
    return {"status": "separable", **receipt}


@router.post("/design/save-selection-as-part", status_code=201)
def save_selection_as_part(body: SaveSelectionRequest) -> dict:
    from backend.api.part_save_identity import prepare_part_save_identity
    from backend.core.design_identity import normalize_workspace_path
    from backend.core.project_revisions import refresh_active_revision

    if not body.path.lower().endswith(".nadoc"):
        raise HTTPException(400, detail="A new part must be saved as a .nadoc file")
    dest = _safe_workspace_path(body.path)
    source = _detached_source(body.expected_revision)
    if normalize_workspace_path(body.path) == normalize_workspace_path(source.metadata.identity_last_known_path):
        raise HTTPException(409, detail="Choose a different file; this would overwrite the open part")
    if dest.exists() and not body.overwrite:
        raise HTTPException(409, detail=f"File already exists: {body.path!r}")
    name = dest.stem
    try:
        design, receipt = derive_part(source, body.selection, name=name, checkpoint=_checkpoint())
    except SelectionExtractError as error:
        raise HTTPException(422, detail=error.as_issue()) from error
    saved, _disposition, _previous = prepare_part_save_identity(design, body.path)
    saved = refresh_active_revision(_asm._WORKSPACE_DIR, saved)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(saved.to_json(), encoding="utf-8")
    return {"path": body.path, "design_id": saved.id, "name": name, **receipt}
