"""Derived preview pipeline. Only an isolated child may run numerical adapters."""
from time import perf_counter


def score(matched, total, text, pending, **extra):
    return dict(value=100 * matched / total if total else None,
                coverage=f'{matched}/{total} seam pairs match the compact library exactly.',
                routing='Passed native preview routing checks.',
                motif='Exact endpoint and ordered atom identities; assembled checks are separate.',
                geometry=text, geometry_pending=pending, **extra)


def run(design, angle, emit, *, on_validated=None, preview=True, allow_repair=True):
    from backend.library.corner_preview_library import PreviewLookup, endpoint_sites
    from backend.api.corner_background_geometry import geometry
    from backend.api.corner_preview_projection import display_topology
    from experiments.corner_campaign_repair import repair
    from scripts.study_corner_angle_library import audit
    from backend.core.corner_seam_projection import _project_model
    from backend.core.corner_seam_placement import corner_insert_links

    original = design.model_dump_json()
    times = {}; start = perf_counter()
    def timed(name, fn):
        t = perf_counter(); value = fn(); times[name] = 1000 * (perf_counter() - t); return value
    lookup = timed('library_load_ms', lambda: PreviewLookup(design, angle))
    sparse = timed('endpoint_build_ms', lambda: lookup.build(design, sites=endpoint_sites(design))) if preview else None
    if not preview:
        model = timed('whole_build_ms', lambda: lookup.build(design))
    matched, total = len(lookup.events), len(lookup.events) + len(lookup.misses)
    if not allow_repair and lookup.misses:
        return dict(status='unverified', fallback_reason='exact-library-miss', issues=[], provider=lookup.provider_status,
            matched=matched, total=total, timings=times,
            score=score(matched, total, 'Exact library coverage is incomplete; use native placement.', False,
                        geometry_valid=False))
    def component(model, validated):
        return dict(**geometry(design, model), display_topology=display_topology(design),
                    component_kind='corner-preview-dna', component_version=1,
                    provisional=not validated, representation='native-full-v1', units='nm', seam_inserts=[],
                    placement_source='compact-library', geometry_validated=validated)
    # Misses retain the native shape until a complete local repair passes.
    # Never present unfit native seed inserts as solved library coordinates.
    preview_projection = None
    if preview and not lookup.misses:
        preview_projection = _project_model(sparse, corner_insert_links(design))
        packet = timed('projection_ms', lambda: component(sparse, False))
        times['library_ready_ms'] = 1000 * (perf_counter() - start)
        emit(dict(type='placement', candidate=packet,
                  score=score(matched, total, 'Checking individual seams and the whole model…', True), timings=dict(times)))
    if preview:
        model = timed('whole_build_ms', lambda: lookup.build(design))
    verdict = timed('validation_ms', lambda: audit(design, model))
    trials = []
    if not verdict['passed'] and allow_repair:
        def record(name, row, changed, xyz, elapsed):
            # Bounded in-memory numerical execution record; no authored file.
            trials.append(dict(name=name, method=row['method'], selected=row['selected'],
                               passed=row['audit']['passed'], elapsed_ms=1000*elapsed,
                               outside_selected_exact=row['outside_selected_exact']))
        model, repair_result = timed('local_repair_ms', lambda: repair(design, model, lookup,
            dict(rounds=1, stored_trials=2, starts=1, maxiter=120), 0, record, initial_audit=verdict))
        verdict = repair_result['final']
    passed = bool(verdict['passed'])
    # Validation alone must not rebuild the entire browser scene a third time.
    # Only a changed seam projection (e.g. local repair) needs another placement.
    unchanged = preview_projection is not None and preview_projection == _project_model(model, corner_insert_links(design))
    assert design.model_dump_json() == original
    if passed and on_validated is not None:
        timed('cache_publish_ms', lambda: on_validated(model, verdict, dict(method='compact-library',
            matched=matched, total=total, provider=lookup.provider_status, trials=trials,
            timings={**times, 'total_ms': 1000 * (perf_counter() - start)})))
    if preview and passed and not unchanged:
        packet = timed('final_projection_ms', lambda: component(model, True))
        emit(dict(type='placement', candidate=packet,
                  score=score(matched, total, 'Passed seam and whole-model clash, piercing, bond and angle checks.', False,
                              geometry_valid=True), timings=dict(times)))
    assert design.model_dump_json() == original
    times['total_ms'] = 1000 * (perf_counter() - start)
    return dict(status='verified' if passed else 'failed', issues=[], timings=times,
        provider=lookup.provider_status, matched=matched, total=total, trials=trials,
        preview_unchanged=unchanged,
        defects=dict(clashes=len(verdict['whole']['clashes']), piercings=len(verdict['whole']['piercings'])),
        score=score(matched, total,
            'Passed seam and whole-model clash, piercing, bond and angle checks.' if passed else
            ('Unresolved after bounded local fitting.' if allow_repair else 'Exact library geometry failed assembled checks.') +
            ' Geometry is not validated; Apply uses the normal solver.',
            False, geometry_valid=passed))
