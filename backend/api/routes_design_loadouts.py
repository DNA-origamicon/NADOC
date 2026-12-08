"""HTTP ownership for active-design loadout branch operations."""

from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import ORJSONResponse
from pydantic import BaseModel

from backend.api import state as design_state
from backend.api.document_operation_state import source as operation_source
from backend.api.crud import _design_response, _design_response_with_geometry
from backend.core.design_loadouts import (
    decode_snapshot,
    encode_snapshot,
    ensure_loadouts,
    next_default_name,
    save_active_snapshot,
)
from backend.core.models import DesignLoadout
from backend.core.document_operations import initialize, record, selection_inputs, deletion_inputs
from backend.core.validator import validate_design
from backend.core.part_source_audit import audit_current_sources, audit_loadout_sources, with_source_warnings

router = APIRouter()


class LoadoutCreateBody(BaseModel):
    name: Optional[str] = None


class LoadoutRenameBody(BaseModel):
    name: str


def _simulation_state(design):
    from backend.core.simulation_loadouts import catalog
    from backend.api import routes_oxdna
    return catalog(routes_oxdna._workspace(), design, compare=True)


@router.get("/design/loadouts/simulations")
def simulation_loadouts():
    from backend.core.simulation_loadouts import catalog
    from backend.api import routes_oxdna
    return catalog(routes_oxdna._workspace(), design_state.get_or_404())


def _switch_response(updated, loadout_id):
    response = _design_response_with_geometry(
        updated, validate_design(updated), full_feature_log=False, compact_deformed=True)
    # Invalidate recovery-body reuse across branches, then backfill off the
    # critical path. Full history remains in the backend and saved document.
    response['feature_log_reset'] = True
    response.update(_simulation_state(updated))
    return with_source_warnings(response, updated, loadout_id=loadout_id)


@router.get("/design/loadouts/source-audit")
def audit_loadout_inputs() -> dict:
    """Explicit bounded inspection; never invoked by ordinary edit responses."""
    design = design_state.get_or_404()
    return {"current": audit_current_sources(design, loadout_id=design.active_loadout_id),
            **audit_loadout_sources(design)}


@router.post("/design/loadouts", status_code=200)
def create_loadout(body: LoadoutCreateBody) -> dict:
    design_state.require_compatibility_write("loadout_create")
    original, revision = operation_source()
    current = original
    current = initialize(current, identity=str(uuid.uuid4()), name="Loadout 1")
    loadouts, active_id = ensure_loadouts(current)
    loadouts = save_active_snapshot(current, loadouts, active_id)
    name = (body.name or "").strip() or next_default_name(loadouts)
    new_id = str(uuid.uuid4())
    payload, size = encode_snapshot(current)
    loadouts.append(
        DesignLoadout(
            id=new_id,
            name=name,
            design_snapshot_gz_b64=payload,
            snapshot_size_bytes=size,
        )
    )
    updated = current.copy_with(loadouts=loadouts, active_loadout_id=new_id)
    updated = record(current, updated, "loadout-create", {"id": new_id, "name": name})
    design_state.set_design(updated, expected_revision=revision, expected_source=original)
    return _design_response_with_geometry(updated, validate_design(updated))


def select_loadout(loadout_id: str, save_current: bool = True) -> dict:
    """Save the current branch, unless requested otherwise, then restore one."""
    design_state.require_compatibility_write("loadout_select")
    if loadout_id.startswith('simulation:'):
        from backend.core.simulation_loadouts import records
        from backend.api import routes_oxdna
        from backend.api.crud import roll_active_to_job_state
        from backend.core.models import Design
        current = design_state.get_or_404()
        for engine, identity, data, snapshot in records(routes_oxdna._workspace(), current):
            if loadout_id == f'simulation:{engine}:{identity}':
                return roll_active_to_job_state(
                    Design.model_validate_json(snapshot.read_bytes()), data.get('design_name') or identity,
                    simulation_engine=engine, simulation_job_id=identity,
                    project_id=data.get('project_id'), design_revision_id=data.get('design_revision_id'))
        raise HTTPException(404, 'Simulation input loadout is unavailable for this design.')
    original, revision = operation_source()
    current = original
    current = initialize(current, identity=str(uuid.uuid4()), name="Loadout 1")
    loadouts, active_id = ensure_loadouts(current)
    selected = next((item for item in loadouts if item.id == loadout_id), None)
    if selected is None:
        raise HTTPException(404, detail=f"Loadout {loadout_id!r} not found.")

    def restore(payload):
        try:
            return decode_snapshot(payload)
        except Exception as exc:
            raise HTTPException(500, detail=f"Failed to restore loadout: {exc}") from exc

    if save_current and loadout_id != active_id:
        # Independent immutable branch values: gzip releases the GIL, so save
        # the outgoing branch while validating the incoming snapshot. Join before
        # publishing either value; the existing revision CAS still owns commit.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix='loadout-save') as pool:
            saved = pool.submit(save_active_snapshot, current, loadouts, active_id)
            restored = restore(selected.design_snapshot_gz_b64)
            loadouts = saved.result()
    else:
        if save_current:
            loadouts = save_active_snapshot(current, loadouts, active_id)
            selected = next(item for item in loadouts if item.id == loadout_id)
        restored = restore(selected.design_snapshot_gz_b64)
    last_editable_id = current.last_editable_loadout_id
    if not selected.protected:
        last_editable_id = selected.id
    updated = restored.copy_with(
        loadouts=loadouts,
        active_loadout_id=loadout_id,
        last_editable_loadout_id=last_editable_id,
    )
    updated = record(current, updated, "loadout-select", selection_inputs(loadout_id, restored, save_current=save_current))
    design_state.set_design_branch(updated, expected_revision=revision, expected_source=original)
    # Branch switch — the restored design's feature log has no relation to
    # whatever the client currently has cached.
    return _switch_response(updated, loadout_id)


@router.post("/design/loadouts/{loadout_id}/select", status_code=200)
def select_loadout_response(loadout_id: str, save_current: bool = True):
    # Geometry is already JSON-compatible; skip FastAPI's recursive Python
    # conversion of every nucleotide coordinate on this latency-sensitive path.
    return ORJSONResponse(select_loadout(loadout_id, save_current))


@router.post("/design/loadouts/activate-editable", status_code=200)
def activate_last_editable_loadout() -> dict:
    design_state.require_compatibility_write("loadout_activate")
    original, revision = operation_source()
    current = original
    current = initialize(current, identity=str(uuid.uuid4()), name="Loadout 1")
    loadouts, _active_id = ensure_loadouts(current)
    target = next(
        (
            item
            for item in loadouts
            if item.id == current.last_editable_loadout_id and not item.protected
        ),
        None,
    )
    if target is None:
        target = next((item for item in loadouts if not item.protected), None)
    if target is None:
        raise HTTPException(409, detail="No editable loadout is available.")
    try:
        restored = decode_snapshot(target.design_snapshot_gz_b64)
    except Exception as exc:
        raise HTTPException(500, detail=f"Failed to restore editable loadout: {exc}") from exc
    updated = restored.copy_with(
        loadouts=loadouts,
        active_loadout_id=target.id,
        last_editable_loadout_id=target.id,
    )
    updated = record(current, updated, "loadout-select", selection_inputs(target.id, restored, save_current=False))
    design_state.set_design_branch(updated, expected_revision=revision, expected_source=original)
    # Branch switch — the restored design's feature log has no relation to
    # whatever the client currently has cached.
    return _switch_response(updated, target.id)


@router.patch("/design/loadouts/{loadout_id}", status_code=200)
def rename_loadout(loadout_id: str, body: LoadoutRenameBody) -> dict:
    design_state.require_compatibility_write("loadout_rename")
    original, revision = operation_source()
    design = original
    design = initialize(design, identity=str(uuid.uuid4()), name="Loadout 1")
    loadouts, active_id = ensure_loadouts(design)
    if loadout_id == "__implicit_loadout_1__":
        loadout_id = active_id
    name = body.name.strip()
    if not name:
        raise HTTPException(400, detail="Loadout name cannot be empty.")
    if not any(item.id == loadout_id for item in loadouts):
        raise HTTPException(404, detail=f"Loadout {loadout_id!r} not found.")
    if any(item.id == loadout_id and item.protected for item in loadouts):
        raise HTTPException(400, detail="Simulation loadouts cannot be renamed.")
    loadouts = [
        item.model_copy(update={"name": name}) if item.id == loadout_id else item
        for item in loadouts
    ]
    updated = design.copy_with(loadouts=loadouts, active_loadout_id=active_id)
    if any(item.id == loadout_id and item.name != name for item in design.loadouts):
        updated = record(design, updated, "loadout-rename", {"id": loadout_id, "name": name})
    design_state.set_design(updated, expected_revision=revision, expected_source=original)
    return _design_response(updated, validate_design(updated))


@router.delete("/design/loadouts/{loadout_id}", status_code=200)
def delete_loadout(loadout_id: str) -> dict:
    design_state.require_compatibility_write("loadout_delete")
    original, revision = operation_source()
    current = original
    current = initialize(current, identity=str(uuid.uuid4()), name="Loadout 1")
    loadouts, active_id = ensure_loadouts(current)
    if len(loadouts) <= 1:
        raise HTTPException(400, detail="Cannot delete the only loadout.")
    if not any(item.id == loadout_id for item in loadouts):
        raise HTTPException(404, detail=f"Loadout {loadout_id!r} not found.")
    if any(item.id == loadout_id and item.protected for item in loadouts):
        raise HTTPException(400, detail="Simulation loadouts cannot be deleted.")
    loadouts = save_active_snapshot(current, loadouts, active_id)
    remaining = [item for item in loadouts if item.id != loadout_id]
    next_id = active_id if active_id != loadout_id else remaining[0].id
    # Same-branch delete keeps `updated` in the current lineage (safe to strip
    # feature-log bodies, client's cache still applies). Deleting the ACTIVE
    # loadout switches to a restored snapshot with an unrelated feature log.
    branch_switch = next_id != active_id
    if not branch_switch:
        updated = current.copy_with(loadouts=remaining, active_loadout_id=next_id)
    else:
        try:
            restored = decode_snapshot(remaining[0].design_snapshot_gz_b64)
        except Exception as exc:
            raise HTTPException(500, detail=f"Failed to restore next loadout: {exc}") from exc
        updated = restored.copy_with(loadouts=remaining, active_loadout_id=next_id)
    updated = updated.model_copy(update={"last_editable_loadout_id":
        next_id if current.last_editable_loadout_id == loadout_id else current.last_editable_loadout_id})
    updated = record(current, updated, "loadout-delete", deletion_inputs(loadout_id, current, updated))
    design_state.set_design(updated, expected_revision=revision, expected_source=original)
    response = _design_response_with_geometry(
        updated, validate_design(updated), full_feature_log=branch_switch,
    )
    return with_source_warnings(response, updated, loadout_id=next_id) if branch_switch else response
