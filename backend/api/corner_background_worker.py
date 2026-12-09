"""One low-priority process: lookup, assembled screen, bounded refinement."""

import os
import struct
from multiprocessing.shared_memory import SharedMemory
from time import monotonic

import orjson
from backend.api.part_verification_worker import VerificationWorker
from backend.api.corner_worker_payload import pack, unpack


def evaluate(design, key):
    from backend.library.corner_runtime_store import save, load, key_for
    from backend.library.corner_validated_result import publish
    from backend.api.corner_library_preview import run
    from backend.api.corner_background_geometry import geometry
    from backend.core.atomistic import build_atomistic_model
    from scripts.study_corner_angle_library import audit
    from experiments.corner_lookup_repair import repair
    from backend.api.corner_completion import COMPLETE_STATUSES, NATIVE_SCOPE, native_angle_advisory

    if key != key_for(design):
        raise ValueError('Corner worker provider changed')
    existing = load(key)
    if existing and existing['status'] in COMPLETE_STATUSES:
        return {'status': 'verified', 'issues': [], 'corner_status': existing['status'], 'reused_cache': True}
    from backend.core.corner_seam_placement import corner_insert_links
    if not corner_insert_links(design):
        # Extension beads already use their native arc. Complete only their
        # measured atomic ring display; this is not a chemistry-validation pass.
        from backend.core.gc_pause import paused_gc
        start = monotonic()
        with paused_gc():
            packet = geometry(design)
        save(key, dict(status='complete', geometry=packet, retryable=False,
            validation_scope='extension-display-only',
            detail='Native extension display reconstructed; chemistry not audited.',
            elapsed_seconds=monotonic()-start))
        return {'status': 'verified', 'issues': [], 'corner_status': 'complete'}
    from backend.core.scaffold_corner_preservation import source_key
    if source_key(design) is not None:
        from backend.api.scaffold_corner_display import evaluate_preserved
        return evaluate_preserved(design, key)
    start = monotonic()
    def validated(model, verdict, provenance):
        publish(design, model, verdict, provenance, key=key)
    try:
        result = run(design, None, lambda event: None, on_validated=validated, preview=False)
        if result['status'] == 'verified':
            return {**result, 'corner_status': 'validated'}
        reason = result['score']['geometry']
    except Exception as error:
        # Other junction types may need native construction; corrupt/missing
        # tables are explicit misses, never justification to weaken the audit.
        reason = str(error)[:500]
    save(key, dict(status='refining', geometry=(load(key) or {}).get('geometry'),
        detail='Compact lookup needs native fallback. ' + reason,
        elapsed_seconds=monotonic()-start))
    model = build_atomistic_model(design)
    verdict = audit(design, model)
    if native_angle_advisory(verdict):
        from backend.api.corner_validation_diagnostics import bridge_angles
        # This is the unchanged native reconstruction, not a failed library or
        # repair candidate. Keep the strict verdict and don't publish a model.
        save(key, dict(status='complete', validation_scope=NATIVE_SCOPE,
            geometry=geometry(design, model), screen=verdict['strict'],
            diagnostics={'bridge_angles': bridge_angles(design, model)}, retryable=False,
            provenance=dict(method='native-fallback', reason=reason, repair_events=[]),
            detail='Native structural checks complete. Bond-angle deviations retained as diagnostics.',
            elapsed_seconds=monotonic()-start))
        return {'status': 'verified', 'issues': [], 'corner_status': 'complete'}
    events = []
    if not verdict['passed']:
        model, events = repair(design, model)
        verdict = audit(design, model)
    provenance = dict(method='native-fallback', reason=reason, repair_events=events,
                      timings={'total_ms': 1000*(monotonic()-start)})
    if verdict['passed']:
        validated(model, verdict, provenance)
    else:
        from backend.api.corner_validation_diagnostics import bridge_angles, failure_detail
        angles = bridge_angles(design, model) if verdict['strict'].get('bridge_angles_pass') is False else None
        save(key, dict(status='issues', retryable=False, geometry=geometry(design, model),
            screen=verdict['strict'], provenance=provenance,
            diagnostics={'bridge_angles': angles}, detail=failure_detail(verdict, angles),
            elapsed_seconds=monotonic()-start))
    return {'status': 'verified', 'issues': [],
            'corner_status': 'validated' if verdict['passed'] else 'issues',
            'timings': provenance['timings']}


def _run(input_name, input_size, output_name):
    for name in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    ):
        os.environ[name] = "1"
    os.environ["NADOC_CORNER_WORKER"] = "1"
    if hasattr(os, "nice"):
        os.nice(5)
    source, output = SharedMemory(name=input_name), SharedMemory(name=output_name)
    try:
        design, key = unpack(source.buf[:input_size])
        try:
            result = evaluate(design, key)
        except Exception as error:
            from backend.library.corner_runtime_store import save, load

            try:
                save(
                    key,
                    {
                        **(load(key) or {}),
                        "status": "issues",
                        "retryable": True,
                        "detail": str(error)[:2048],
                    },
                )
            except Exception:
                pass  # Parent receives the bounded error even if persistence failed.
            result = {"status": "failed", "issues": [{"detail": str(error)[:2048]}]}
        encoded = orjson.dumps(result)
        output.buf[4 : 4 + len(encoded)] = encoded
        struct.pack_into("!I", output.buf, 0, len(encoded))
    finally:
        source.close()
        output.close()


class CornerBackgroundWorker(VerificationWorker):
    def __init__(self, design, key):
        self._initialize_input(
            (pack((design, key)),),
            _target=_run,
            _result_limit=16384,
            _name="nadoc-corner-background",
        )
