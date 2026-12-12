"""Test-only native candidate preparation; never publishes before selection."""
from functools import wraps
from math import dist
from time import monotonic, sleep
import os


def install(app):
    from backend.api import state, doc_context, part_evaluation_jobs as jobs
    from backend.api.routes_nanoparticle_attachment import AttachRequest
    route = next(r for r in app.routes if getattr(r, 'path', None) ==
                 '/api/design/nanoparticles/{nanoparticle_id}/attach-overhang')
    original = route.dependant.call
    retained = {}

    @app.post('/api/__test__/attachment-prepare-targets')
    def prepare_targets(nanoparticle_id: str):
        source, revision = state.get_design_with_revision()
        doc = doc_context.get_current_doc()
        particle = next(p for p in source.nanoparticles if p.id == nanoparticle_id)
        owner = next(c for c in source.nanoparticle_conjugations if c.nanoparticle_id == nanoparticle_id)
        occupied = {r.bound_overhang_id for c in source.nanoparticle_conjugations for r in c.surface_strands}
        sequence = owner.sequence.translate(str.maketrans('ATCG', 'TAGC'))[::-1]
        center = [particle.pose.values[i] for i in (3, 7, 11)]
        prepare_count = int(os.environ.get('NADOC_ATTACHMENT_PREPARE_COUNT', '2'))
        if prepare_count not in (1, 2):
            raise ValueError('This isolated comparison supports one or two predicted targets')
        targets = sorted((o for o in source.overhangs if not o.auxiliary_endpoint
                          and o.id not in occupied and o.sequence == sequence),
                         key=lambda o: dist(center, o.pivot))[:prepare_count]
        retained.clear()
        report = []
        started = monotonic()
        for target in targets:
            target_started = monotonic()
            print(f'Attachment preparation start: target {len(report)+1}/{len(targets)}', flush=True)
            body = AttachRequest(overhang_id=target.id, expected_revision=revision, expected_design_id=source.id)
            receipt = original(nanoparticle_id, body)
            deadline = monotonic() + 100
            while True:
                status = jobs.inspect(receipt['job_id'])
                if status['status'] == 'complete':
                    break
                if monotonic() > deadline:
                    jobs.inspect(receipt['job_id'], cancel=True)
                    print(f'Attachment preparation timeout: target {len(report)+1}; status={status.get("status")}', flush=True)
                    raise RuntimeError('Speculative native evaluation timed out')
                sleep(.025)
            ready = (status.get('result') or {}).get('status') == 'ready' and not status['stale'] and not status['source_busy']
            if ready:
                retained[(doc, nanoparticle_id, body.model_dump_json())] = receipt
            display_ready = False
            prepare_display = getattr(app.state, 'attachment_prepare_display', None)
            if ready and prepare_display is not None:
                from backend.api.part_evaluation_candidate import decode_candidate
                with jobs._lock:
                    data = jobs._lookup(receipt['job_id']).result['candidate']
                candidate, _, _ = decode_candidate(data)
                display_ready = prepare_display(source, candidate)
            report.append({'overhang_id': target.id, 'ready': ready, 'job_id': receipt['job_id'], 'display_ready': display_ready})
            print(f'Attachment preparation finish: target {len(report)}; ready={ready}; ms={(monotonic()-target_started)*1000:.1f}', flush=True)
        return {'preparationMs': (monotonic()-started)*1000, 'preparedTargetCount': len(targets), 'targets': report}
    app.router.routes.insert(0, app.router.routes.pop())

    @wraps(original)
    def selected(nanoparticle_id, body):
        receipt = retained.pop((doc_context.get_current_doc(), nanoparticle_id, body.model_dump_json()), None)
        if receipt is not None:
            status = jobs.inspect(receipt['job_id'])
            if (status.get('result') or {}).get('status') == 'ready' and not status['stale'] and not status['source_busy']:
                return {**receipt, 'experimental_prepared_candidate': True}
        return original(nanoparticle_id, body)
    route.dependant.call = selected
