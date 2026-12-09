"""Revalidate versioned HC Autoscaffold atoms for background display/export.

The approved native provider owns these coordinates. Generic Corner library
replacement and repair must never supersede the recorded preservation method.
"""
from time import monotonic


def evaluate_preserved(design, key):
    from backend.core.atomistic import build_atomistic_model
    from backend.core.scaffold_corner_preservation import membership, _safe
    from backend.api.part_scaffold_join_geometry import check_routed_join
    from backend.api.corner_background_geometry import geometry
    from backend.library.corner_runtime_store import save

    start = monotonic()
    model = build_atomistic_model(design)
    # Publish the unchanged native display before the advisory chemistry audit.
    # An audit failure must not strand an opened document on its initial
    # base-level view, nor require rebuilding this same model in the UI request.
    packet = geometry(design, model)
    save(key, dict(status='checking', geometry=packet,
        detail='Native placement reconstructed; checking geometry.', elapsed_seconds=monotonic()-start))
    try:
        check_routed_join(design, design, model=model)
        owned = {i for _, _, movable in membership(design, model) for i in movable}
        if not _safe(design, model, owned):
            raise ValueError('HC Autoscaffold corner atoms need geometry review.')
    except ValueError as error:
        save(key, dict(status='issues', retryable=False, geometry=packet,
            detail=str(error), elapsed_seconds=monotonic()-start))
        return dict(status='verified', issues=[], corner_status='issues')
    elapsed = monotonic()-start
    save(key, dict(status='validated', geometry=packet, model=model,
        validation_scope='hc-autoscaffold-guarded-v1',
        provenance={'method': 'native-hc-autoscaffold-preserved-v1', 'elapsed_seconds': elapsed},
        detail='HC Join corners preserved and checked.', elapsed_seconds=elapsed))
    return dict(status='verified', issues=[], corner_status='validated')
