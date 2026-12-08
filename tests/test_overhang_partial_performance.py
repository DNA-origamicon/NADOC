"""Overhang partial feeds must reconstruct the complete canonical display exactly."""
import json

import pytest

from backend.api import crud, headless_build as hb, state
from backend.core.design_geometry import _geometry_for_design, _compact_geometry_from_nucleotides
from backend.core.deformation import deformed_helix_axes, _apply_ovhg_rotations_to_axes
from backend.core.native_compact_geometry import native_compact_geometry, geometry_arrays_to_lists
from experiments.recorded_review_process import verify
from tests.conftest import valid_overhang_sites


@pytest.mark.parametrize('five_prime', [False, True])
def test_repeated_recorded_overhangs_match_full_geometry_and_survive_undo(five_prime):
    with hb.scratch_session():
        crud.create_bundle(crud.BundleRequest(cells=[[0, 4*i] for i in range(4)], length_bp=42))
        design = state.get_or_404()
        merged = _compact_geometry_from_nucleotides(_geometry_for_design(design))
        sites = [s for s in valid_overhang_sites(design) if s['is_five_prime'] == five_prime]
        assert len(sites) >= 4
        for site in sites[:4]:
            payload = json.loads(crud.overhang_extrude(crud.OverhangExtrudeRequest(**site, length_bp=8)).body)
            design = state.get_or_404()
            for hid in payload['changed_helix_ids']:
                merged.pop(hid, None)
            merged.update(payload['nucleotides_compact'])
            complete = _geometry_for_design(design)
            assert merged == _compact_geometry_from_nucleotides(complete)
            selected = frozenset(payload['changed_helix_ids'])
            columns = native_compact_geometry(design, helix_ids=selected, allow_overhangs=True)
            assert columns is not None
            assert geometry_arrays_to_lists(columns) == payload['nucleotides_compact']
            axes = deformed_helix_axes(design)
            _apply_ovhg_rotations_to_axes(design, axes, complete)
            assert payload['helix_axes'] == [a for a in axes if a['helix_id'] in selected]
        expected = design.model_dump(mode='json')
        state.undo()
        assert len(state.get_or_404().overhangs) == 3
        state.redo()
        assert state.get_or_404().model_dump(mode='json') == expected
        assert verify(state.get_or_404())['status'] == 'verified'
        crud.patch_overhang_rotations_batch(crud.PatchOverhangRotationsBatchBody(
            ops=[dict(overhang_id=design.overhangs[0].id, rotation=[0, 0, 1, 1])]))
        rotated = state.get_or_404()
        columns = native_compact_geometry(rotated, allow_overhangs=True)
        assert columns is not None
        assert geometry_arrays_to_lists(columns) == _compact_geometry_from_nucleotides(_geometry_for_design(rotated))
        assert verify(rotated)['status'] == 'verified'
