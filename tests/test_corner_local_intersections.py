"""Coverage-key regressions for the read-only local intersection audit."""
import math
import pytest
from scripts.audit_corner_local_intersections import phase_distance


def test_local_phase_wraps_without_rounding():
    assert phase_distance(31.99, .01) == pytest.approx(.02)
    assert phase_distance(110.13154318973713, 142.13154318973713) < 1e-12
    # The nearest donor has the same integer station but is not an exact key.
    target, donor = 110.13154318973713, 110.1736913620526
    assert math.floor(target) % 32 == math.floor(donor) % 32
    assert phase_distance(target, donor) == pytest.approx(.042148172315464194)


def test_incoming_near_match_does_not_imply_outgoing_phase_match():
    assert phase_distance(110.13154318973713, 110.1736913620526) < .05
    assert phase_distance(81.86845681026287, 115.82630863794746) > 1.9
