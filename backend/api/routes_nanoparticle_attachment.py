"""One transaction for selecting, binding and fitting an existing NP handle."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.api import state
from backend.api.crud import _design_response
from backend.api.nanoparticle_attachment import attach_nanoparticle

router = APIRouter()


class AttachRequest(BaseModel):
    overhang_id: str
    strand_id: str | None = None
    fixed_center: bool = False
    expected_revision: int
    expected_design_id: str


@router.post("/design/nanoparticles/{nanoparticle_id}/attach-overhang")
def attach_overhang(nanoparticle_id: str, body: AttachRequest):
    from backend.api.part_asset_routes import enabled, start
    if enabled('nanoparticle-attach-overhang'):
        return start('nanoparticle-attach-overhang', {'nanoparticle_id': nanoparticle_id,
            **body.model_dump(exclude={'expected_revision', 'expected_design_id'})},
            expected_revision=body.expected_revision, expected_design_id=body.expected_design_id)
    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, "Open a design before attaching a nanoparticle.")
    if design.id != body.expected_design_id or revision != body.expected_revision:
        raise HTTPException(409, "Design changed before attachment.")
    try:
        result, diagnostics = attach_nanoparticle(
            design,
            nanoparticle_id,
            body.overhang_id,
            strand_id=body.strand_id,
            fixed_center=body.fixed_center,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    def commit(current):
        # Autosave advances persistence cursors during the numerical fit. Compare
        # actual content under the transaction lock, preserving those cursors.
        exclude = {
            "metadata": {"identity_confirmed_at", "identity_last_known_path"},
            "loadouts": {
                i: {
                    "head_revision_id",
                    "base_revision_id",
                    "design_snapshot_gz_b64",
                    "snapshot_size_bytes",
                }
                for i, item in enumerate(design.loadouts)
                if item.id == design.active_loadout_id
            },
        }
        if current.model_dump(exclude=exclude) != design.model_dump(exclude=exclude):
            raise HTTPException(
                409, "Design changed while attachment was being fitted."
            )
        return result.model_copy(
            update={
                "metadata": result.metadata.model_copy(
                    update={
                        "identity_confirmed_at": current.metadata.identity_confirmed_at,
                        "identity_last_known_path": current.metadata.identity_last_known_path,
                    }
                ),
                "loadouts": current.loadouts,
            }
        )

    updated, report, _ = state.mutate_with_feature_log(
        "nanoparticle-attach-overhang",
        "Attach nanoparticle to overhang",
        {
            "nanoparticle_id": nanoparticle_id,
            "overhang_id": body.overhang_id,
            **diagnostics,
        },
        commit,
    )
    response = _design_response(updated, report)
    response["attachment"] = diagnostics
    return response


class PrepareAttachmentRequest(BaseModel):
    expected_revision: int
    expected_design_id: str


@router.post('/design/nanoparticles/{nanoparticle_id}/attach-overhang/prepare')
def prepare_attachment(nanoparticle_id: str, body: PrepareAttachmentRequest):
    from backend.api.doc_context import get_current_doc
    from backend.api import nanoparticle_attachment_warmup as warmup
    with state._lock:
        session = state._session()
        source = session.design
        if source is None:
            raise HTTPException(404, 'Open a part before attaching a nanoparticle.')
        if source.id != body.expected_design_id or session.revision != body.expected_revision:
            raise HTTPException(409, 'The part changed before attachment preparation.')
        state._assert_active_loadout_editable(source)
        if source.feature_log_cursor != -1 or source.feature_log_sub_cursor is not None:
            raise HTTPException(409, 'Return to the latest history position before attaching.')
        if not any(p.id == nanoparticle_id for p in source.nanoparticles):
            raise HTTPException(404, 'Nanoparticle not found.')
        key = (get_current_doc(), session.identity, session.revision, nanoparticle_id)
        from backend.api.attachment_display_capture import for_preparation
        native_records = for_preparation(source, key)
        from backend.api.part_publication_policy import require_evaluation
        from backend.api.attachment_capture import capture_source
        from backend.core.part_command_errors import CommandContractError
        from backend.core.part_verification_capture import CaptureLimit
        policy = require_evaluation(get_current_doc(), 'append')
        try:
            captured = capture_source(source)
        except CommandContractError as error:
            raise HTTPException(422, detail=error.as_issue()) from error
        except CaptureLimit as error:
            raise HTTPException(413, detail=str(error)) from error
    return warmup.prepare(key, captured=captured, expected_source=source,
                          policy_generation=policy.generation, native_records=native_records)


@router.get('/design/nanoparticle-attachment-warmup/{token}')
def attachment_preparation_status(token: str):
    from backend.api.doc_context import get_current_doc
    from backend.api.nanoparticle_attachment_warmup import status
    return status(get_current_doc(), token)


@router.delete('/design/nanoparticle-attachment-warmup/{token}')
def cancel_attachment_preparation(token: str):
    from backend.api.doc_context import get_current_doc
    from backend.api.nanoparticle_attachment_warmup import cancel
    cancel(get_current_doc(), token)
    return {'status': 'cancelled'}
