"""Native Save As identity preparation, shared with guarded part publication."""

from backend.core.design_identity import prepare_workspace_save
from backend.core.design_loadouts import decode_snapshot, encode_snapshot


def prepare_part_save_identity(design, destination):
    """Preserve construction while forking document and embedded branch identity.

    This is the existing File / Save As preparation. Revision-store publication
    and filesystem writes remain the caller's responsibility.
    """
    saved, disposition, previous = prepare_workspace_save(design, destination)
    if saved.id != design.id and saved.loadouts:
        migrated_loadouts = []
        for loadout in saved.loadouts:
            try:
                snapshot = decode_snapshot(loadout.design_snapshot_gz_b64)
                snapshot = snapshot.model_copy(
                    update={"id": saved.id, "metadata": snapshot.metadata.model_copy(update={
                        "identity_last_known_path": saved.metadata.identity_last_known_path,
                        "identity_confirmed_at": saved.metadata.identity_confirmed_at,
                    })}
                )
                payload, size = encode_snapshot(snapshot)
                loadout = loadout.model_copy(
                    update={
                        "design_snapshot_gz_b64": payload,
                        "snapshot_size_bytes": size,
                        "head_revision_id": None,
                        "base_revision_id": None,
                    }
                )
            except Exception:
                # Preserve the native handler's behavior. Its subsequent
                # revision/publication checks still reject invalid snapshots.
                pass
            migrated_loadouts.append(loadout)
        saved = saved.model_copy(update={"loadouts": migrated_loadouts})
    return saved, disposition, previous
