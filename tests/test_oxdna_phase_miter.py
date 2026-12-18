"""Check native fitted corners at the physical export boundary."""
from copy import deepcopy

import numpy as np
import pytest

from backend.api import headless_build as editor
from backend.core.atomistic import _build_sequence_map, _native_local_defs
from backend.core.constants import OXDNA_LENGTH_UNIT
from backend.core.design_geometry import _geometry_for_design
from backend.core.models import LatticeType
from backend.core.native_full_placement import NativePlacementError
from backend.core.phase_miter import tail_sites, world_sites
from backend.physics.native_oxdna import native_full_to_oxdna_geometry
from backend.physics.oxdna_interface import effective_a3, oxdna_native_seed_map, resolved_nuc_map
from tests.test_phase_miter_transport import beam, cut


def test_fitted_corner_particles_keep_polarity_and_reject_stale_landmarks():
    with editor.scratch_session(LatticeType.SQUARE):
        beam(LatticeType.SQUARE)
        design, _ = cut()
        geometry = _geometry_for_design(design)
        tails = [r for r in geometry if r.get("placement_source") == "authored-residue-o5-v1"]
        before = deepcopy(tails)
        sequence = _build_sequence_map(design)
        atoms = world_sites(design, tail_sites(design), sequence)
        mapped = resolved_nuc_map(design, geometry)
        seed = oxdna_native_seed_map(design, mapped)
        assert {r["direction"] for r in tails} == {"FORWARD", "REVERSE"}
        for record in tails:
            key = record["helix_id"], record["bp_index"], record["direction"]
            particle = seed[key]
            assert particle == mapped[key]
            a1, a3 = np.array(particle["base_normal"]), effective_a3(particle)
            assert abs(a1 @ a3) < 1e-8
            # The articulated phosphate can fold back at the seam. Use
            # ordered ring atoms to test handedness independently of that joint.
            base = sequence.get(key, "T")
            defs = _native_local_defs("D" + (base if base in "ACGT" else "T"), key[2])
            pos = {row[0]: x for row, x in zip(defs, atoms[key], strict=True)}
            first, left, right = ("N9", "C4", "C8") if "N9" in pos else ("N1", "C2", "C6")
            assert a3 @ np.cross(pos[left] - pos[first], pos[right] - pos[first]) > 0
            np.testing.assert_allclose(np.array(particle["backbone_position"]) +
                                       0.4 * OXDNA_LENGTH_UNIT * a1, particle["base_position"])
        assert before == tails
        stale = {**tails[0], "backbone_position": [0, 0, 0]}
        with pytest.raises(NativePlacementError, match="Fitted join"):
            native_full_to_oxdna_geometry(design, [stale])
