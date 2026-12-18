"""A scaffold gap must not evict its backing helix from a bend."""
import numpy as np

from backend.api import headless_build as hb
from backend.core.deformation import deformed_helix_axes
from backend.core.models import Direction, LatticeType


def test_bent_helix_with_gap_keeps_its_axis_beside_unbent_helix():
    with hb.scratch_session():
        design = hb.create_bundle([(0, 0), (0, 3)], 121, lattice=LatticeType.SQUARE)
        ring = design.helices[0].id

        def axis(part):
            return np.array(next(a["samples"] for a in deformed_helix_axes(part)
                                 if a["helix_id"] == ring))

        bent = hb.add_bend(0, 120, curvature_deg_per_bp=3, affected_helix_ids=[ring])
        expected = axis(bent)
        assert np.linalg.norm(expected[0] - expected[-1]) < 1
        hb.nick(ring, 50, Direction.FORWARD)
        nicked = hb.nick(ring, 55, Direction.FORWARD)
        segment = next(s for s in nicked.scaffolds() if s.domains[0].helix_id == ring
                       and s.domains[0].start_bp == 51)
        routed = hb.delete_strand(segment.id)
        assert any(o.id.startswith("ovhg_gap_") and o.helix_id == ring for o in routed.overhangs)
        np.testing.assert_allclose(axis(routed), expected, atol=1e-8)
