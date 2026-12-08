"""Corner and Bevel own their skip transfer/removal, before invariant checks."""
import pytest
from backend.api import headless_build as hb, state
from backend.api.part_proof_commands import dependencies, execute
from backend.api.routes_corner import CreateCornerRequest, create_corner
from backend.api.routes_bevel import CreateBevelRequest, create_bevel
from backend.core.models import Design, LatticeType
from backend.core.part_history_contract import assess_part_history
from backend.core.skip_occupancy import empty_skip_sites, covered_sites
from tests.conftest import SIX_HB_CELLS


@pytest.mark.parametrize('tool', ['corner', 'bevel', 'bevel-start'])
def test_native_cut_keeps_only_owned_skips_and_replays(tool):
    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle(SIX_HB_CELLS, 168, lattice=LatticeType.HONEYCOMB,
                         separate_fresh_extrusions=False)
        for helix in list(state.get_or_404().helices):
            hb.loop_skip(helix.id, 40, -1)
            hb.loop_skip(helix.id, 140, -1)
        hb.add_cluster('Cut source', [h.id for h in state.get_or_404().helices], log=True)
        source, revision = state.copy_for_persist()
        args = dict(cluster_id=source.cluster_transforms[-1].id, position_bp=84,
                    direction_deg=15, expected_design_id=source.id, expected_revision=revision)
        if tool == 'corner':
            create_corner(CreateCornerRequest(angle_deg=90, **args))
        else:
            create_bevel(CreateBevelRequest(angle_deg=30, trim_end='start' if tool == 'bevel-start' else 'end', **args))
        result = state.get_or_404()
        assert not empty_skip_sites(result)
        marks = [(h.id, mark.bp_index) for h in result.helices for mark in h.loop_skips if mark.delta < 0]
        assert len(marks) == (12 if tool == 'corner' else 6)
        assert all(covered_sites(result)(hid, bp) for hid, bp in marks)
        if tool != 'corner':
            assert all(bp == (140 if tool == 'bevel-start' else 40) for _, bp in marks)
            import numpy as np
            from backend.core.design_geometry import native_full_arrays_for_helix
            for old_helix, new_helix in zip(source.helices, result.helices):
                old = native_full_arrays_for_helix(old_helix, source)
                new = native_full_arrays_for_helix(new_helix, result)
                old_points = {(int(bp),bool(dr)): point for bp,dr,point in zip(old['bp_indices'],old['directions'],old['positions'])}
                covered = covered_sites(result)
                for bp,dr,point in zip(new['bp_indices'],new['directions'],new['positions']):
                    if covered(new_helix.id,int(bp)):
                        np.testing.assert_allclose(point, old_points[int(bp),bool(dr)],atol=1e-9,rtol=0)
        # Each long-side mark is transferred once, not copied to both halves.
        if tool == 'corner':
            assert sum(bp == 140 for _, bp in marks) == 6
            assert all(hid not in {h.id for h in source.helices} for hid, bp in marks if bp == 140)
        reopened = Design.model_validate_json(result.model_dump_json())
        proof = assess_part_history(reopened, execute=execute, dependencies=dependencies)
        assert proof['status'] == 'verified', proof
        assert source.helices[0].loop_skips[1].bp_index == 140


def test_cut_cleanup_does_not_mask_invalid_unrelated_helices():
    from backend.core.lattice import make_bundle_design
    from backend.core.models import LoopSkip
    from backend.core.skip_occupancy import prune_cut_skips
    design = make_bundle_design([(0, 0), (0, 1)], length_bp=24)
    helices = [h.model_copy(update={'loop_skips': [LoopSkip(bp_index=5, delta=-1)]})
               for h in design.helices]
    design = design.copy_with(helices=helices, strands=[])
    changed = prune_cut_skips(design, {helices[0].id})
    assert not changed.helices[0].loop_skips
    assert changed.helices[1] == design.helices[1]
    assert empty_skip_sites(changed) == [{'helix_id': helices[1].id, 'bp_index': 5}]
