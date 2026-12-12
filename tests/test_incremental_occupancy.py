from types import SimpleNamespace as NS
import random
import pytest

from backend.core.incremental_occupancy import OccupancyIndex, occupancy_resource
from backend.core.occupancy import _occupancy_conflicts

pytestmark = pytest.mark.headless


def strand(identity, *domains, reference=False):
    return NS(id=identity, is_reference=reference, domains=[
        NS(helix_id=h, start_bp=a, end_bp=b, direction=d) for h, a, b, d in domains])


def canonical(result):
    rows, total = result
    return sorted((r['helix_id'], r['direction'], r['bp'], r['bp_end'], tuple(r['strand_ids'])) for r in rows), total


def test_incremental_edits_match_native_sweep_including_self_overlap_and_references():
    rng = random.Random(739)
    strands = {}
    index = OccupancyIndex([])
    for revision in range(150):
        identity = str(rng.randrange(20))
        if identity in strands and rng.random() < .25:
            del strands[identity]
            index.update([], [identity], expected_revision=revision)
        else:
            domains = [(str(rng.randrange(5)), rng.randrange(-10, 10), rng.randrange(-10, 10),
                        rng.choice(['FORWARD', 'REVERSE'])) for _ in range(rng.randrange(4))]
            value = strand(identity, *domains, reference=rng.random() < .1)
            strands[identity] = value
            index.update([value], expected_revision=revision)
        assert canonical(index.conflicts(limit=10000)) == canonical(
            _occupancy_conflicts(NS(strands=list(strands.values())), limit=10000))


def test_move_invalidates_old_and_new_occupancy_lanes_and_clears_conflicts():
    a = strand('a', ('h', 0, 4, 'FORWARD'))
    b = strand('b', ('h', 4, 0, 'FORWARD'))
    index = OccupancyIndex([a, b])
    assert index.conflicts()[1] == 5
    changes = index.update([strand('b', ('other', 0, 4, 'REVERSE'))], expected_revision=0)
    assert occupancy_resource(('h', 'FORWARD')) in changes.writes
    assert occupancy_resource(('other', 'REVERSE')) in changes.writes
    assert index.conflicts() == ([], 0)


def test_failed_patch_is_atomic_and_limit_does_not_change_total():
    a = strand('a', ('h', -1000000, 1000000, 'FORWARD'))
    b = strand('b', ('h', -1000000, 1000000, 'FORWARD'))
    index = OccupancyIndex([a, b])
    assert index.conflicts(limit=0) == ([], 2000001)
    before = index.conflicts()
    for replacements, deleted, revision in [([a, a], [], 0), ([a], ['a'], 0),
                                            ([], ['absent'], 0), ([], ['a'], 9)]:
        with pytest.raises(ValueError):
            index.update(replacements, deleted, expected_revision=revision)
        assert index.conflicts() == before
    index.update([], ['a'], expected_revision=0)
    assert index.conflicts() == ([], 0)
    with pytest.raises(ValueError, match='Duplicate'):
        OccupancyIndex([a, a])


def test_only_changed_lanes_are_revalidated(monkeypatch):
    from backend.core import incremental_occupancy as module
    strands = [strand(str(i), (str(i), 0, 20, 'FORWARD')) for i in range(1000)]
    index = OccupancyIndex(strands)
    native = module._sweep
    visited = []
    def sweep(lane, claims):
        visited.append(lane)
        return native(lane, claims)
    monkeypatch.setattr(module, '_sweep', sweep)
    index.update([strand('0', ('0', 0, 40, 'FORWARD'))], expected_revision=0)
    assert visited == [('0', 'FORWARD')]


def test_rejected_candidate_does_not_change_live_index_and_stale_commit_is_refused():
    a = strand('a', ('h', 0, 4, 'FORWARD'))
    index = OccupancyIndex([a])
    rejected = index.prepare([strand('b', ('h', 0, 4, 'FORWARD'))], expected_revision=0)
    assert index.preview_conflicts(rejected)[1] == 5
    assert index.conflicts() == ([], 0)
    accepted = index.prepare([strand('b', ('other', 0, 4, 'FORWARD'))], expected_revision=0)
    assert index.preview_conflicts(accepted) == ([], 0)
    index.commit(accepted)
    with pytest.raises(ValueError, match='stale'):
        index.commit(rejected)
    with pytest.raises(ValueError, match='stale'):
        index.preview_conflicts(rejected)
    with pytest.raises(ValueError, match='another index'):
        OccupancyIndex([a]).commit(rejected)
    assert index.conflicts() == ([], 0)
