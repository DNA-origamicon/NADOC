"""Isolated latency prototypes. Never imported by production.

Retains native feature recording and validation. Geometry reuse is a proposed
architecture, not an approved product change. The optional oracle recomputes
the full native geometry and compares every record inside the diagnostic run.
"""
from contextlib import ExitStack
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch


def fast_result_bytes(result, *, limit=None, limit_result=None):
    from backend.api.part_verification_worker import MAX_RESULT_BYTES, failure
    limit = MAX_RESULT_BYTES if limit is None else limit
    encoded = json.dumps(result, allow_nan=False, separators=(',', ':')).encode('utf-8')
    if len(encoded) <= limit:
        return encoded
    return (fast_result_bytes(limit_result, limit=limit) if limit_result is not None
            else json.dumps(failure('result_limit')).encode('utf-8'))


class ExactReadReuse:
    """One worker's read cache; identical object AND complete content required."""
    def __init__(self, original):
        self.original = original
        self.entries = []
        self.hits = self.misses = 0

    def __call__(self, design, *args):
        signature = design.model_dump_json()
        for source, previous, arguments, result in self.entries:
            if source is design and previous == signature and arguments == args:
                self.hits += 1
                return result
        result = self.original(design, *args)
        self.misses += 1
        self.entries = (self.entries + [(design, signature, args, result)])[-2:]
        return result


class GeometryReuse:
    def __init__(self):
        from backend.core.design_geometry import fitting_geometry
        self.original = fitting_geometry
        self.source = None
        self.geometry = None
        self.reused = 0
        self.verified = 0
        self.fallbacks = []
        self.last_changed = set()

    def warm(self, source):
        self.source, self.geometry = source, self.original(source)

    def __call__(self, source, **scope):
        if any(v is not None for v in scope.values()):
            return self.original(source, **scope)
        from backend.core.part_history_proof import AUTHORING_FIELDS
        from backend.core.design_geometry import _geometry_for_helices
        before = self.source
        local = {'helices', 'strands', 'overhangs', 'nanoparticles', 'cluster_transforms',
                 'nanoparticle_conjugations', 'nanoparticle_connection_versions', 'duplexes'}
        global_changes = [] if before is None else [name for name in AUTHORING_FIELDS - local
            if getattr(before, name) != getattr(source, name)]
        if 'metadata' in global_changes:
            ignored = {'identity_last_known_path', 'identity_confirmed_at', 'modified_at'}
            if before.metadata.model_dump(exclude=ignored) == source.metadata.model_dump(exclude=ignored):
                global_changes.remove('metadata')
        if (before is None or source.extensions or source.overhang_connections or source.cluster_join_constraints or source.cluster_joints
                or source.atomistic_reference or before.id != source.id
                or global_changes):
            self.fallbacks.append({'global_changes':global_changes,'extensions':bool(source.extensions),
                'bridges':bool(source.overhang_connections),'atomistic':bool(source.atomistic_reference),
                'identity':before is None or before.id != source.id})
            self.warm(source)
            return self.geometry
        changed = set()
        old_clusters = {c.id:c for c in before.cluster_transforms}
        new_clusters = {c.id:c for c in source.cluster_transforms}
        for identity in old_clusters.keys() | new_clusters.keys():
            if old_clusters.get(identity) != new_clusters.get(identity):
                for c in (old_clusters.get(identity),new_clusters.get(identity)):
                    if c is not None:
                        changed.update(c.helix_ids)
        for field in ('helices', 'strands', 'overhangs'):
            old = {v.id: v for v in getattr(before, field)}
            new = {v.id: v for v in getattr(source, field)}
            for identity in old.keys() | new.keys():
                if old.get(identity) == new.get(identity):
                    continue
                for value in (old.get(identity), new.get(identity)):
                    if value is None:
                        continue
                    if field == 'helices':
                        changed.add(value.id)
                    elif field == 'strands':
                        changed.update(d.helix_id for d in value.domains)
                    else:
                        changed.add(value.helix_id)
                        changed.update(d.helix_id for s in source.strands
                                       if s.id == value.strand_id for d in s.domains)
        # The native free-corona phase depends on the whole owner, so all of
        # its handles participate even when a carrier's lattice occupancy stays.
        old_np = {p.id: p for p in before.nanoparticles}
        old_conj = {c.id: c for c in before.nanoparticle_conjugations}
        owners = {p.id for p in source.nanoparticles if p != old_np.get(p.id)}
        owners.update(c.nanoparticle_id for c in source.nanoparticle_conjugations
                      if c != old_conj.get(c.id))
        for design in (before, source):
            strands = {r.strand_id for c in design.nanoparticle_conjugations
                       if c.nanoparticle_id in owners for r in c.surface_strands}
            changed.update(d.helix_id for s in design.strands if s.id in strands for d in s.domains)
        result = [n for n in self.geometry if n['helix_id'] not in changed]
        self.last_changed = changed
        if changed:
            result.extend(_geometry_for_helices(source, frozenset(changed)))
        if os.environ.get('NADOC_ATTACHMENT_VERIFY_REUSE') == '1':
            key = lambda n: (n['helix_id'], n['bp_index'], n['direction'], n.get('copy_k', 0))
            expected = {key(n): n for n in self.original(source)}
            actual = {key(n): n for n in result}
            if expected != actual:
                mismatch = next((k for k in expected.keys() | actual.keys()
                                 if expected.get(k) != actual.get(k)), None)
                raise ValueError(f'Experimental geometry reuse differs from full reconstruction: {mismatch}')
            self.verified += 1
        self.reused += 1
        self.source, self.geometry = source, result
        return result


def serve(connection, source=None, search_connections=()):
    from tests.attachment_ready_observation import observe_connection
    connection = observe_connection(connection)
    from backend.api.nanoparticle_attachment_warmup import _serve
    from backend.api import part_evaluation_worker as worker, part_attachment_preparation as preparation
    variants = set(os.environ.get('NADOC_ATTACHMENT_VARIANT', '').split(','))
    cache = GeometryReuse()
    admission = None
    prepare = preparation.prepare
    with ExitStack() as stack:
        from tests.attachment_worker_timing import install as install_worker_timing
        worker_phases = install_worker_timing(stack)
        from time import perf_counter
        from backend.core import nanoparticle_distal_placement as placement
        from backend.core import nanoparticle_feasible_solver as feasible
        from backend.core import nanoparticle_capsule_placement as analytic
        from backend.core.nanoparticle_primitive_placement import PrimitiveClearances
        placement_calls = []
        preparation_calls = []
        phases = {'rigid_solver': {'calls': 0, 'ms': 0.},
                  'analytic_proposals': {'calls': 0, 'ms': 0.},
                  'primitive_clearance': {'calls': 0, 'ms': 0.}}
        def measured_iterator(original, name):
            def iterate(*args, **kwargs):
                iterator = original(*args, **kwargs)
                while True:
                    started = perf_counter()
                    try:
                        value = next(iterator)
                    except StopIteration:
                        return
                    finally:
                        phases[name]['calls'] += 1
                        phases[name]['ms'] += (perf_counter() - started) * 1000
                    yield value
            return iterate
        stack.enter_context(patch.object(feasible, 'feasible_poses',
            measured_iterator(feasible.feasible_poses, 'rigid_solver')))
        stack.enter_context(patch.object(analytic, 'iter_proposals',
            measured_iterator(analytic.iter_proposals, 'analytic_proposals')))
        original_clearance = PrimitiveClearances.__call__
        def measured_clearance(*args, **kwargs):
            started = perf_counter()
            try:
                return original_clearance(*args, **kwargs)
            finally:
                phases['primitive_clearance']['calls'] += 1
                phases['primitive_clearance']['ms'] += (perf_counter() - started) * 1000
        stack.enter_context(patch.object(PrimitiveClearances, '__call__', measured_clearance))
        original_problem = placement._problem
        def measured_problem(*args, **kwargs):
            started = perf_counter()
            try:
                return original_problem(*args, **kwargs)
            finally:
                preparation_calls.append((perf_counter() - started) * 1000)
        stack.enter_context(patch.object(placement, '_problem', measured_problem))
        original_place = placement.place_distal
        def measured_place(*args, **kwargs):
            started = perf_counter()
            entry = {}
            try:
                candidate, report = original_place(*args, **kwargs)
                entry.update(report)
                return candidate, report
            except Exception as error:
                entry['error'] = str(error)
                raise
            finally:
                entry['elapsed_ms'] = (perf_counter() - started) * 1000
                placement_calls.append(entry)
        stack.enter_context(patch.object(placement, 'place_distal', measured_place))
        if os.environ.get('NADOC_ATTACHMENT_VARIANT_PROFILE') == '1':
            import cProfile
            evaluate = worker._evaluate_gold
            def profiled(*args, **kwargs):
                profile = cProfile.Profile()
                try:
                    return profile.runcall(evaluate, *args, **kwargs)
                finally:
                    profile.dump_stats(str(Path(os.environ['NADOC_ATTACHMENT_EXPERIMENT_REPORT']).with_suffix('.prof')))
            stack.enter_context(patch.object(worker, '_evaluate_gold', profiled))
        if 'fast-json' in variants:
            stack.enter_context(patch.object(worker, '_result_bytes', fast_result_bytes))
        if 'reuse-admission' in variants:
            from backend.api import part_np_fitting_commands as fitting
            admission = ExactReadReuse(fitting._source)
            stack.enter_context(patch.object(fitting, '_source', admission))
        if 'local-geometry' in variants:
            def prepared(design):
                prepare(design)
                if admission is not None:
                    admission.entries = []
                    admission.hits = admission.misses = 0
                cache.warm(design)
                # Install after proof/imports, before readiness and selection.
                for name, module in list(sys.modules.items()):
                    if name.startswith('backend.') and module is not None:
                        for attribute, value in list(vars(module).items()):
                            if value is cache.original:
                                stack.enter_context(patch.object(module, attribute, cache))
            stack.enter_context(patch.object(preparation, 'prepare', prepared))
        encode = worker._result_bytes
        def encoded(*args, **kwargs):
            evidence = {'variants': sorted(variants), 'reused':cache.reused,
                        'oracle_verified':cache.verified, 'fallbacks':cache.fallbacks,
                        'placement_calls': placement_calls,
                        'placement_preparation_ms': preparation_calls,
                        'placement_phases': phases,
                        'worker_phases': worker_phases,
                        'phase_note': 'Rigid solver includes its primitive clearance calls; timings are not all additive.'}
            if admission is not None:
                evidence['admission'] = {'hits': admission.hits, 'misses': admission.misses}
            output = Path(os.environ['NADOC_ATTACHMENT_EXPERIMENT_REPORT'])
            output.write_text(json.dumps(evidence, indent=2)+'\n')
            return encode(*args, **kwargs)
        stack.enter_context(patch.object(worker, '_result_bytes', encoded))
        try:
            return _serve(connection, source, search_connections)
        finally:
            if source is not None:
                print(f'Attachment experiment reused={cache.reused} oracle_verified={cache.verified} fallbacks={cache.fallbacks}', flush=True)


def install():
    from backend.api import nanoparticle_attachment_warmup
    nanoparticle_attachment_warmup._serve = serve


def install_routes(app):
    """Avoid FastAPI's second recursive conversion of an already JSON-ready read."""
    variants = set(os.environ.get('NADOC_ATTACHMENT_VARIANT', '').split(','))
    if 'trace-http' in variants and os.environ.get('NADOC_ATTACHMENT_EXPERIMENT_REPORT'):
        from tests.attachment_host_timing import install
        install()
    gc_events = []
    if 'collect-before-selection' in variants:
        @app.post('/api/__test__/attachment-collect')
        def collect_before_selection():
            import gc
            from time import perf_counter
            started = perf_counter()
            collected = gc.collect()
            return dict(ms=(perf_counter()-started)*1000, collected=collected, automatic_gc_enabled=gc.isenabled())
        app.router.routes.insert(0, app.router.routes.pop())
    if 'trace-gc' in variants:
        import gc
        from time import perf_counter
        gc_starts = {}
        def trace_collection(phase, info):
            generation = info['generation']
            if phase == 'start':
                gc_starts[generation] = perf_counter()
            elif generation in gc_starts:
                started = gc_starts.pop(generation)
                gc_events.append((started, perf_counter()-started, generation))
                del gc_events[:-256]
        gc.callbacks.append(trace_collection)
        @app.on_event('shutdown')
        def stop_gc_trace():
            gc.callbacks.remove(trace_collection)
    if 'no-gzip' in variants:
        from starlette.middleware.gzip import GZipMiddleware
        app.user_middleware = [entry for entry in app.user_middleware if entry.cls is not GZipMiddleware]
    if 'trace-http' in variants:
        from time import perf_counter
        @app.middleware('http')
        async def attachment_http_timing(request, call_next):
            started = perf_counter()
            response = await call_next(request)
            timing = [f'attachment;dur={(perf_counter()-started)*1000:.3f}']
            for generation in range(3):
                duration = sum(duration for at, duration, gen in gc_events if at >= started and gen == generation)
                if duration: timing.append(f'gc{generation};dur={duration*1000:.3f}')
            response.headers['Server-Timing'] = ','.join(timing)
            return response
    if 'profile-refresh' in variants:
        @app.get('/api/__test__/attachment-refresh-profile')
        def refresh_profile():
            return getattr(app.state, 'attachment_refresh_profile', {})
        app.router.routes.insert(0, app.router.routes.pop())
    if 'profile-commit' in variants:
        import cProfile
        import pstats
        from functools import wraps
        from backend.api import part_evaluation_jobs as jobs
        original_commit = jobs.commit
        @wraps(original_commit)
        def profiled_commit(*args, **kwargs):
            profiler = cProfile.Profile()
            try:
                return profiler.runcall(original_commit, *args, **kwargs)
            finally:
                stats = pstats.Stats(profiler)
                rows = sorted(stats.stats.items(), key=lambda row: row[1][3], reverse=True)[:40]
                app.state.attachment_commit_profile = [dict(file=k[0], line=k[1], function=k[2], calls=v[1], self_seconds=v[2], cumulative_seconds=v[3]) for k, v in rows]
        jobs.commit = profiled_commit
        @app.get('/api/__test__/attachment-commit-profile')
        def commit_profile():
            return getattr(app.state, 'attachment_commit_profile', [])
        app.router.routes.insert(0, app.router.routes.pop())
    if 'speculate-targets' in variants:
        from tests.attachment_latency_speculation import install
        install(app)
    if not variants & {'fast-response', 'delta-response'}:
        return
    from functools import wraps
    from backend.api.json_response import ORJSONResponse
    from backend.api import state, crud, doc_context
    cache = GeometryReuse()
    straight_cache = GeometryReuse()
    baseline = {}
    prepared_displays = {}
    prepared_scenes = {}
    prepared_responses = {}
    def complete_model_key(design):
        from hashlib import sha256
        import orjson
        return sha256(orjson.dumps(design.model_dump(mode='json'), option=orjson.OPT_SORT_KEYS)).hexdigest()
    if 'prepare-client-response' in variants:
        @app.get('/api/__test__/attachment-prepared-responses')
        def prepared_response_payloads():
            import orjson
            design, revision = state.get_design_with_revision()
            if (not baseline or design is not baseline['design'] or revision != baseline['revision']
                    or doc_context.get_current_doc() != baseline['doc']):
                return ORJSONResponse({'responses': []})
            return ORJSONResponse({'responses': [{'key': item[0], 'payload': orjson.loads(item[2])} for item in prepared_responses.values()]})
        app.router.routes.insert(0, app.router.routes.pop())
        @app.get('/api/__test__/attachment-prepared-response/{key}')
        def prepared_response_fallback(key: str):
            from fastapi import HTTPException
            from starlette.responses import Response
            from backend.api.display_result_cache import DisplayResult
            design, revision = state.get_design_with_revision()
            item = prepared_responses.get(design.feature_log[-1].id)
            if (not item or item[0] != key or doc_context.get_current_doc() != baseline['doc']
                    or revision != baseline['revision']+1 or complete_model_key(design) != key
                    or DisplayResult(design, route='attachment-test-prepared').key != item[1]):
                raise HTTPException(409, 'Prepared response expired')
            return Response(item[2], media_type='application/json')
        app.router.routes.insert(0, app.router.routes.pop())
    if 'prepare-display' in variants:
        def prepare_display(source, candidate):
            from backend.api.display_result_cache import DisplayResult
            from backend.core.part_recipe_publication import preserve_document_state
            from backend.core.design_geometry import deformed_helix_axes, _apply_ovhg_rotations_to_axes, _positions_for_design
            candidate = preserve_document_state(source, candidate)
            reuse = GeometryReuse()
            reuse.warm(source)
            geometry = reuse(candidate)
            if reuse.fallbacks or not reuse.last_changed:
                return False
            changed = reuse.last_changed
            axes = deformed_helix_axes(candidate)
            _apply_ovhg_rotations_to_axes(candidate, axes, geometry)
            fields = dict(partial_geometry=True, geometry_base_revision=baseline['revision'],
                changed_helix_ids=sorted(changed),
                nucleotides=[n for n in geometry if n['helix_id'] in changed],
                helix_axes=[a for a in axes if a['helix_id'] in changed])
            if crud._has_effective_display_pose(candidate):
                straight = candidate.model_copy(update={'deformations': [], 'cluster_transforms': []})
                positions, straight_axes = _positions_for_design(straight)
                fields.update(straight_positions_by_helix=positions, straight_helix_axes=straight_axes)
            key = DisplayResult(candidate, route='attachment-test-prepared').key
            if key is None:
                return False
            prepared_displays[candidate.feature_log[-1].id] = (key, fields)
            if 'prepare-response' in variants:
                from backend.core.validator import validate_design
                result = crud._design_response(candidate, validate_design(candidate), revision=baseline['revision']+1)
                body = ORJSONResponse({**result, **fields, 'design_id': candidate.id,
                    'experimental_prepared_display': True, 'experimental_prepared_response': True}).body
                prepared_responses[candidate.feature_log[-1].id] = (complete_model_key(candidate), key, body)
                while len(prepared_responses) > 2:
                    del prepared_responses[next(iter(prepared_responses))]
            if 'prepare-scene' in variants:
                from backend.core.validator import validate_design
                scene_response = crud._design_response(candidate, validate_design(candidate), full_feature_log=True)
                # This private renderer projection is not an authored document.
                # Native job/source retain the complete process; no history body
                # or straight-view projection is read by the staged factory.
                scene_design = dict(scene_response['design'])
                scene_design['feature_log'] = [{'id': f['id']} for f in scene_design['feature_log']]
                prepared_scenes[candidate.feature_log[-1].id] = {
                    **{name: fields[name] for name in ('changed_helix_ids', 'nucleotides', 'helix_axes')},
                    'design': scene_design,
                    'loop_strand_ids': scene_response['validation']['loop_strand_ids'],
                }
                while len(prepared_scenes) > 2:
                    del prepared_scenes[next(iter(prepared_scenes))]
            while len(prepared_displays) > 2:
                del prepared_displays[next(iter(prepared_displays))]
            return True
        app.state.attachment_prepare_display = prepare_display
    if 'prepare-scene' in variants:
        @app.get('/api/__test__/attachment-prepared-scenes')
        def prepared_scene_payloads():
            design, revision = state.get_design_with_revision()
            if (not baseline or design is not baseline['design']
                    or revision != baseline['revision'] or doc_context.get_current_doc() != baseline['doc']):
                return ORJSONResponse({'candidates': []})
            return ORJSONResponse({'candidates': list(prepared_scenes.values())[-2:]})
        app.router.routes.insert(0, app.router.routes.pop())
    if 'delta-response' in variants:
        @app.post('/api/__test__/attachment-display-warm')
        def warm_display():
            design, revision = state.get_design_with_revision()
            cache.warm(design)
            if 'reuse-straight' in variants:
                straight_cache.warm(design.model_copy(update={'deformations': [], 'cluster_transforms': []}))
            baseline.update(design=design, revision=revision, doc=doc_context.get_current_doc())
            return {'revision': revision}
        # The production app ends with a static mount; test routes precede it.
        app.router.routes.insert(0, app.router.routes.pop())
    for route in app.routes:
        if getattr(route, 'path', None) == '/api/design' and 'GET' in getattr(route, 'methods', ()):
            original = route.dependant.call
            @wraps(original)
            def response(*args, **kwargs):
                if kwargs.get('include_geometry') and baseline:
                    design, revision = state.get_design_with_revision()
                    before = baseline['design']
                    if (doc_context.get_current_doc() == baseline['doc']
                            and design.id == before.id and revision == baseline['revision'] + 1
                            and design.active_loadout_id == before.active_loadout_id
                            and len(design.feature_log) == len(before.feature_log) + 1):
                        from backend.core.validator import validate_design
                        prepared_response = prepared_responses.get(design.feature_log[-1].id)
                        if prepared_response is not None and complete_model_key(design) == prepared_response[0]:
                            from backend.api.display_result_cache import DisplayResult
                            from starlette.responses import Response
                            if DisplayResult(design, route='attachment-test-prepared').key == prepared_response[1]:
                                if 'prepare-client-response' in variants:
                                    return ORJSONResponse({'experimental_prepared_response_ref': prepared_response[0],
                                        'design_id': design.id, 'revision': revision})
                                return Response(prepared_response[2], media_type='application/json')
                        prepared = prepared_displays.get(design.feature_log[-1].id)
                        if prepared is not None:
                            from backend.api.display_result_cache import DisplayResult
                            if DisplayResult(design, route='attachment-test-prepared').key == prepared[0]:
                                result = crud._design_response(design, validate_design(design))
                                return ORJSONResponse({**result, **prepared[1], 'design_id': design.id,
                                                       'experimental_prepared_display': True})
                        from backend.core.design_geometry import deformed_helix_axes, _apply_ovhg_rotations_to_axes, _positions_for_design
                        geometry = cache(design)
                        if not cache.fallbacks and cache.last_changed:
                            changed = cache.last_changed
                            axes = deformed_helix_axes(design)
                            _apply_ovhg_rotations_to_axes(design, axes, geometry)
                            result = crud._design_response(design, validate_design(design))
                            result.update(design_id=design.id, partial_geometry=True,
                                geometry_base_revision=baseline['revision'],
                                changed_helix_ids=sorted(changed),
                                nucleotides=[n for n in geometry if n['helix_id'] in changed],
                                helix_axes=[a for a in axes if a['helix_id'] in changed])
                            if crud._has_effective_display_pose(design):
                                straight = design.model_copy(update={'deformations': [], 'cluster_transforms': []})
                                if 'reuse-straight' in variants:
                                    from backend.core.design_geometry import _positions_by_helix
                                    straight_geometry = straight_cache(straight)
                                    positions = _positions_by_helix(straight_geometry)
                                    straight_axes = deformed_helix_axes(straight)
                                    _apply_ovhg_rotations_to_axes(straight, straight_axes, straight_geometry)
                                else:
                                    positions, straight_axes = _positions_for_design(straight)
                                result.update(straight_positions_by_helix=positions, straight_helix_axes=straight_axes)
                            return ORJSONResponse(result)
                result = original(*args, **kwargs)
                return ORJSONResponse(result) if kwargs.get('include_geometry') else result
            route.dependant.call = response
            if 'profile-refresh' in variants:
                import cProfile
                import pstats
                from time import perf_counter
                @wraps(response)
                def profiled_response(*args, **kwargs):
                    if not kwargs.get('include_geometry'):
                        return response(*args, **kwargs)
                    profiler = cProfile.Profile()
                    started = perf_counter()
                    result = profiler.runcall(response, *args, **kwargs)
                    elapsed = (perf_counter() - started) * 1000
                    stats = pstats.Stats(profiler)
                    rows = sorted(stats.stats.items(), key=lambda row: row[1][3], reverse=True)[:50]
                    app.state.attachment_refresh_profile = dict(wall_ms=elapsed, rows=[dict(file=k[0], line=k[1], function=k[2], calls=v[1], self_seconds=v[2], cumulative_seconds=v[3]) for k, v in rows])
                    return result
                route.dependant.call = profiled_response
            return
    raise RuntimeError('Missing design read route for isolated experiment')
