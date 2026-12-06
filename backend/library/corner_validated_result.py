"""Publish exact-design, fully audited derived results; never authored state."""
from time import perf_counter
from backend.library import corner_runtime_store as cache


def publish(design, model, verdict, provenance, *, key=None):
    if not verdict.get('passed'):
        raise ValueError('Unvalidated Corner geometry cannot enter the runtime cache')
    expected = cache.key_for(design)
    if key is not None and key != expected:
        raise ValueError('Corner result does not match the current geometry provider')
    from backend.api.corner_background_geometry import geometry
    started = perf_counter()
    cache.save(expected, dict(status='validated', geometry=geometry(design, model),
        model=model, screen=verdict['strict'], validation_scope='seams-and-whole-v1',
        provenance=provenance, detail='Corner geometry checked.',
        elapsed_seconds=provenance.get('timings', {}).get('total_ms', 0) / 1000))
    return dict(key=expected, publish_ms=1000 * (perf_counter() - started))


def geometry_for_apply(design):
    value = cache.load(cache.key_for(design))
    if (not value or value.get('status') != 'validated'
            or value.get('validation_scope') != 'seams-and-whole-v1'):
        return None
    geometry = value.get('geometry', {})
    if not all(name in geometry for name in ('nucleotides', 'helix_axes',
            'straight_positions_by_helix', 'straight_helix_axes')):
        return None
    return geometry
