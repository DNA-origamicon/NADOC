"""Native Corner → Autoscaffold must preserve bridges and replay its routing."""
from unittest.mock import patch

import pytest

from backend.api import headless_build as hb, state
from backend.api.part_proof_commands import dependencies, execute
from backend.core.corner_scaffold_policy import (
    CORNER_CROSSOVER_CLEARANCE_BP, native_corner_links,
)
from backend.core.part_history_contract import assess_part_history
from backend.core.scaffold_safety import _has_backbone_edge
from backend.core.topology_integrity import forced_edge
from experiments.honeycomb_corner_sources import source
from scripts.audit_corner_routing import metrics


@pytest.fixture(autouse=True)
def no_display():
    with patch('backend.api.crud._design_response_with_geometry', return_value={}), patch(
        'backend.api.routes_scaffold_routing._design_response_with_geometry', return_value={}
    ):
        yield


@pytest.mark.parametrize('direction', [0, 30])
@pytest.mark.parametrize('seamless', [False, True])
def test_native_corner_routes_and_replays(direction, seamless):
    before = source(60, direction)
    with hb.scratch_session(before.lattice_type):
        state.set_design(before.model_copy(deep=True))
        hb.auto_scaffold(seamless=seamless)
        after = state.get_or_404().model_copy(deep=True)
        measured = metrics(after, before)
        assert measured['scaffold_strands'] == 1
        assert measured['missing_occupied_sites'] == 0
        assert measured['changed_corner_seams'] == 0
        assert measured['validation_errors'] == []
        assert after.forced_ligations == before.forced_ligations
        assert all(_has_backbone_edge(after, forced_edge(fl)) for fl in before.forced_ligations)
        assert after.cluster_transforms == before.cluster_transforms
        assert [s for s in after.strands if not s.is_scaffold] == [s for s in before.strands if not s.is_scaffold]
        ends = {}
        for fl in native_corner_links(before):
            for end in ('three_prime', 'five_prime'):
                ends.setdefault(getattr(fl, end + '_helix_id'), set()).add(getattr(fl, end + '_bp'))
        for xo in after.crossovers:
            for half in (xo.half_a, xo.half_b):
                assert all(abs(half.index - bp) > CORNER_CROSSOVER_CLEARANCE_BP for bp in ends.get(half.helix_id, ()))
        old_helices = {h.id: h for h in before.helices}
        for h in after.helices:
            old = old_helices[h.id]
            if old.bp_start in ends.get(h.id, ()):
                assert h.bp_start == old.bp_start
            if old.bp_start + old.length_bp - 1 in ends.get(h.id, ()):
                assert h.bp_start + h.length_bp == old.bp_start + old.length_bp
        proof = assess_part_history(after, execute=execute, dependencies=dependencies)
        assert proof['status'] == 'verified', proof
        hb.auto_scaffold(seamless=seamless)
        again = state.get_or_404()
        assert again.strands == after.strands
        assert again.crossovers == after.crossovers
        assert again.helices == after.helices


def test_legacy_route_retains_legacy_behavior():
    from backend.api.part_auto_commands import scaffold
    before = source(60, 0)
    after, _ = scaffold('auto-scaffold-seamed', before)
    assert len(after.scaffolds()) == len(before.scaffolds()) == 6


def test_radial_18hb_prefers_one_seam_per_continuous_helix():
    from collections import Counter
    from pathlib import Path
    from time import monotonic
    from backend.core.models import Design
    from backend.core.corner_scaffold_policy import (
        continuous_scaffold_tracks, interior_scaffold_crossovers,
        unpaired_interior_crossovers,
    )
    from backend.core.sequences import domain_bp_range
    from backend.core.topology_integrity import slot

    path = Path('workspace/18hb_corner_test.nadoc')
    if not path.exists():
        pytest.skip('Local 18HB corner review design is unavailable')
    before = Design.model_validate_json(path.read_text())
    # The review artifact keeps the user's original route in Main even when
    # the improved loadout is active on disk.
    from backend.core.design_loadouts import decode_snapshot
    main = next((branch for branch in before.loadouts if branch.name == 'Main'), None)
    if main is not None:
        before = decode_snapshot(main.design_snapshot_gz_b64)
    originals = {slot(d.helix_id, bp, d.direction) for s in before.scaffolds()
                 for d in s.domains for bp in domain_bp_range(d)}
    fixed = {forced_edge(f) for f in before.forced_ligations if forced_edge(f)[0] in originals}
    tracks = continuous_scaffold_tracks(originals, sorted(fixed))

    def incidence(design):
        return Counter(tracks[h.helix_id, h.strand.value]
                       for x in interior_scaffold_crossovers(design)
                       for h in (x.half_a, x.half_b))

    assert max(incidence(before).values()) > 2
    with hb.scratch_session(before.lattice_type):
        state.set_design(before.model_copy(deep=True))
        started = monotonic()
        hb.auto_scaffold()
        after = state.get_or_404().model_copy(deep=True)
        elapsed = monotonic() - started
        assert max(incidence(after).values()) <= 2
        assert len(interior_scaffold_crossovers(after)) >= 16
        assert unpaired_interior_crossovers(after) == []
        measured = metrics(after, before)
        assert measured['scaffold_strands'] == 1
        assert measured['missing_occupied_sites'] == 0
        assert measured['validation_errors'] == []
        assert after.forced_ligations == before.forced_ligations
        assert assess_part_history(after, execute=execute, dependencies=dependencies)['status'] == 'verified'
        # The user's correction moves end-adjacent seams into the middle of
        # each arm. Use scaffold occupancy, not the helix display extents (which
        # span both sides of this corner), as the independent location oracle.
        from collections import defaultdict
        occupied = defaultdict(set)
        for strand in after.scaffolds():
            for domain in strand.domains:
                occupied[domain.helix_id].update(domain_bp_range(domain))
        labels = {h.id: h.label if h.label is not None else i
                  for i, h in enumerate(after.helices)}
        moved_pairs = {frozenset(pair) for pair in ((5, 6), (14, 15), (26, 27), (28, 29), (30, 31))}
        seam_sites = defaultdict(list)
        for xo in interior_scaffold_crossovers(after):
            pair = frozenset((labels[xo.half_a.helix_id], labels[xo.half_b.helix_id]))
            seam_sites[pair].append(xo.half_a.index)
            if pair in moved_pairs:
                common = occupied[xo.half_a.helix_id] & occupied[xo.half_b.helix_id]
                assert abs(xo.half_a.index - (min(common) + max(common)) / 2) <= 11
        assert moved_pairs <= seam_sites.keys()
        print('18HB centered seams:', sorted((sorted(pair), sorted(bps)) for pair, bps in seam_sites.items()))
        hb.auto_scaffold()
        assert state.get_or_404().crossovers == after.crossovers
        print(f'18HB: {len(after.crossovers)} crossovers, {len(interior_scaffold_crossovers(after))} interior, route {elapsed:.3f}s')


def test_failed_corner_route_is_atomic():
    before = source(60, 0)
    with hb.scratch_session(before.lattice_type):
        state.set_design(before.model_copy(deep=True))
        snapshot = state.get_or_404().model_dump()
        with patch('backend.core.join_scaffold_router.milp', return_value=type('NoRoute', (), {'x': None})()):
            with pytest.raises(Exception, match='complete scaffold route'):
                hb.auto_scaffold()
        assert state.get_or_404().model_dump() == snapshot


def test_over_limit_current_version_route_is_not_treated_as_finished():
    from pathlib import Path
    from types import SimpleNamespace
    from backend.api.part_auto_commands import scaffold
    from backend.core.models import Design
    from backend.core.design_loadouts import decode_snapshot

    path = Path('workspace/18hb_corner_test.nadoc')
    if not path.exists():
        pytest.skip('Local 18HB corner review design is unavailable')
    saved = Design.model_validate_json(path.read_text())
    main = next(b for b in saved.loadouts if b.name == 'Main')
    before = decode_snapshot(main.design_snapshot_gz_b64)
    # Isolated fixture representing an over-limit result produced by v5's
    # bounded fallback. It must attempt a new solve, not take the fast return.
    before = before.model_copy(update={'crossovers': [
        x.model_copy(update={'process_id': 'auto_scaffold_corner_v5'})
        for x in before.crossovers]})
    with patch('backend.core.join_scaffold_router.milp', return_value=SimpleNamespace(x=None)) as solve:
        with pytest.raises(ValueError, match='No complete scaffold route'):
            scaffold('auto-scaffold-seamed', before, corner_routing=5)
        assert solve.called


@pytest.mark.parametrize('status', [1, 2, 3])
@pytest.mark.parametrize('version', [4, 6, 7])
def test_helix_seam_preference_reports_fallback_reason(status, version):
    from types import SimpleNamespace
    from scipy.optimize import milp as real_milp
    from backend.api.part_auto_commands import scaffold

    before = source(60, 0)
    calls = []

    def solve(*args, **kwargs):
        calls.append(kwargs['constraints'].ub.copy())
        if len(calls) == 1:
            return SimpleNamespace(x=None, status=status, message=(
                'Infeasible' if status == 2 else
                'Iteration limit reached' if status == 1 else 'Time limit reached'))
        return real_milp(*args, **kwargs)

    with patch('backend.core.join_scaffold_router.milp', side_effect=solve):
        if status == 3:
            with pytest.raises(ValueError, match='No complete scaffold route'):
                scaffold('auto-scaffold-seamed', before, corner_routing=version)
            assert len(calls) == 1
        else:
            after, result = scaffold('auto-scaffold-seamed', before, corner_routing=version)
            assert len(calls) >= 2
            if status == 2:
                changed = calls[0] != calls[1]
                assert changed.any()
                assert (calls[0][changed] == 2).all()
                assert (calls[1][changed] == float('inf')).all()
                assert any('allowed additional paired seams' in w for w in result.warnings)
            else:
                assert any('preference may still exist' in w for w in result.warnings)
            assert metrics(after, before)['missing_occupied_sites'] == 0
            assert after.forced_ligations == before.forced_ligations


@pytest.mark.parametrize('rows,cols,angle', [(2, 3, 80), (3, 6, 60)])
def test_square_corner_seamed_coverage(rows, cols, angle):
    from scripts.benchmark_corner_lookup import build_source
    before = build_source(rows, cols, angle)
    with hb.scratch_session(before.lattice_type):
        state.set_design(before.model_copy(deep=True))
        hb.auto_scaffold()
        after = state.get_or_404()
        measured = metrics(after, before)
        assert measured['scaffold_strands'] == 1
        assert measured['missing_occupied_sites'] == 0
        assert measured['changed_corner_seams'] == 0
        assert measured['validation_errors'] == []
        assert after.forced_ligations == before.forced_ligations
        from backend.core.corner_scaffold_policy import interior_scaffold_crossovers, unpaired_interior_crossovers
        assert len(interior_scaffold_crossovers(after)) >= rows * cols - 2
        assert unpaired_interior_crossovers(after) == []
        proof = assess_part_history(after, execute=execute, dependencies=dependencies)
        assert proof['status'] == 'verified', proof


def test_routed_corner_background_uses_native_fit_when_needed(monkeypatch, tmp_path):
    from backend.api.corner_background_worker import CornerBackgroundWorker
    from backend.library.corner_runtime_store import key_for, load
    from backend.core.models import Design
    from pathlib import Path
    from time import monotonic

    monkeypatch.setenv('NADOC_DISPLAY_CACHE_DIR', str(tmp_path))
    path = Path('workspace/Shared Designs/Corner Studies/Scaffold Routing/HC 6HB - 60deg - scaffold routed.nadoc')
    design = Design.model_validate_json(path.read_text())
    worker = CornerBackgroundWorker(design, key_for(design))
    started = monotonic()
    try:
        worker.start()
        while not worker.wait(.1):
            assert monotonic() - started < 120
        result = worker.result()
        assert result['status'] == 'verified', result
    finally:
        worker.close()
    result = load(key_for(design))
    assert result['status'] in ('validated', 'issues')
    assert 'screen' in result, result
    assert result['provenance']['method'] == 'native'
    assert result['geometry']['nucleotides']
    print('Routed HC background:', result['status'], result['elapsed_seconds'])


def test_corrected_six_hb_crossover_regression():
    """Ten is the reviewed fixture result, never a solver parameter."""
    import json
    from pathlib import Path
    from time import monotonic
    from backend.core.models import Design
    from backend.core.scaffold_invariants import _staple_coverage, _staple_clearance

    path = Path('workspace/Shared Designs/Corner Studies/Scaffold Routing/HC 6HB - 60deg - scaffold routed.nadoc')
    raw = json.loads(path.read_text())
    corrected = Design.model_validate(raw)
    assert len(corrected.crossovers) == 10
    proof = assess_part_history(corrected, execute=execute, dependencies=dependencies)
    assert proof['status'] == 'verified', proof
    # Navigate through the recorded command, preserving construction history.
    with hb.scratch_session(corrected.lattice_type):
        state.set_design(corrected.model_copy(deep=True))
        from backend.api.part_history_navigation import replay_prefix
        before = replay_prefix(corrected, corrected.feature_log[:3], executor=execute)
        state.set_design(before)
        started = monotonic()
        hb.auto_scaffold()
        after = state.get_or_404()
        elapsed = monotonic() - started
        assert len(after.crossovers) == 10
        coverage = _staple_coverage(after)
        interior = [xo for xo in after.crossovers if any(
            _staple_clearance(h.index, coverage.get(h.helix_id, [])) < 3
            for h in (xo.half_a, xo.half_b))]
        assert len(interior) == 4
        assert sum(x.half_a.index < 0 for x in after.crossovers) == 3
        assert sum(x.half_a.index >= 168 for x in after.crossovers) == 3
        for xo in interior:
            assert any(other.half_a.helix_id == xo.half_b.helix_id
                       and other.half_b.helix_id == xo.half_a.helix_id
                       and abs(other.half_a.index - xo.half_a.index) == 1
                       for other in interior)
        assert metrics(after, before)['missing_occupied_sites'] == 0
        assert after.forced_ligations == before.forced_ligations
        assert assess_part_history(after, execute=execute, dependencies=dependencies)['status'] == 'verified'
        print(f'Reviewed 6HB: 10 crossovers, four paired interior seam crossovers; {elapsed:.3f}s')


def test_interior_seam_pair_guard_rejects_orphan():
    from pathlib import Path
    from backend.core.models import Design
    from backend.core.corner_scaffold_policy import unpaired_interior_crossovers
    design = Design.model_validate_json(Path('workspace/Shared Designs/Corner Studies/Scaffold Routing/HC 6HB - 60deg - scaffold routed.nadoc').read_text())
    assert unpaired_interior_crossovers(design) == []
    # Guard-only mutation: never authored or published as a structure.
    xo = next(x for x in design.crossovers if any(
        y.half_a.helix_id == x.half_b.helix_id
        and y.half_b.helix_id == x.half_a.helix_id
        and abs(y.half_a.index - x.half_a.index) == 1 for y in design.crossovers))
    broken = design.model_copy(update={'crossovers': [x for x in design.crossovers if x.id != xo.id]})
    assert len(unpaired_interior_crossovers(broken)) == 1


def test_bounded_extension_search_keeps_connected_route():
    from types import SimpleNamespace
    from backend.core import join_scaffold_router as router
    from backend.core.corner_scaffold_policy import unpaired_interior_crossovers

    before = source(60, 0)
    solve = router.milp

    def bounded_extensions(objective, **kwargs):
        if max(objective) > 1:  # Extension cost counts both endpoints of an edge.
            return SimpleNamespace(x=None, status=4, message='Solution limit reached')
        return solve(objective, **kwargs)

    with hb.scratch_session(before.lattice_type), patch.object(router, 'milp', side_effect=bounded_extensions):
        state.set_design(before)
        hb.auto_scaffold()
        after = state.get_or_404()
        assert len(after.crossovers) == 10
        assert len(after.scaffolds()) == 1
        assert metrics(after, before)['missing_occupied_sites'] == 0
        assert unpaired_interior_crossovers(after) == []
        assert after.forced_ligations == before.forced_ligations
        assert assess_part_history(after, execute=execute, dependencies=dependencies)['status'] == 'verified'


def test_square_2x8_seamed_matches_corrected_loadout():
    from pathlib import Path
    from time import monotonic
    from backend.core.models import Design
    from backend.core.design_loadouts import decode_snapshot
    from backend.core.corner_scaffold_policy import (
        interior_scaffold_crossovers, minimum_seamed_crossovers,
        unpaired_interior_crossovers,
    )
    from backend.core.sequences import domain_bp_range
    from backend.core.topology_integrity import slot

    path = Path('workspace/Shared Designs/Corner Studies/Square 2x8 - Corner 75deg - direction 0 - bp100.nadoc')
    saved = Design.model_validate_json(path.read_text())
    branches = {b.name: decode_snapshot(b.design_snapshot_gz_b64) for b in saved.loadouts}
    before, corrected = branches['Main'], branches['Scaffold correction']
    assert len(interior_scaffold_crossovers(before)) == 2
    assert len(interior_scaffold_crossovers(corrected)) == 14
    assert unpaired_interior_crossovers(corrected) == []
    originals = {slot(d.helix_id, bp, d.direction) for s in before.scaffolds()
                 for d in s.domains for bp in domain_bp_range(d)}
    fixed = {forced_edge(f) for f in before.forced_ligations if forced_edge(f)[0] in originals}
    assert len(before.helices) == 32
    assert minimum_seamed_crossovers(originals, fixed) == 14
    assert assess_part_history(corrected, execute=execute, dependencies=dependencies)['status'] == 'verified'
    with hb.scratch_session(before.lattice_type):
        state.set_design(before)
        started = monotonic()
        hb.auto_scaffold()
        elapsed = monotonic() - started
        after = state.get_or_404().model_copy(deep=True)
        interior = interior_scaffold_crossovers(after)
        assert len(interior) >= 14
        assert len(interior) % 2 == 0
        assert unpaired_interior_crossovers(after) == []
        measured = metrics(after, before)
        assert measured['scaffold_strands'] == 1
        assert measured['missing_occupied_sites'] == 0
        assert measured['validation_errors'] == []
        assert after.forced_ligations == before.forced_ligations
        assert assess_part_history(after, execute=execute, dependencies=dependencies)['status'] == 'verified'
        hb.auto_scaffold()
        assert state.get_or_404().crossovers == after.crossovers
        print(f'2x8: {len(after.crossovers)} crossovers, {len(interior)} interior, route {elapsed:.3f}s')
