"""Native replay must preserve every member of a multi-anchor distal proposal."""

import numpy as np
import pytest
from backend.api.part_proof_commands import execute_long, dependencies
from backend.core.part_history_contract import assess_part_history
from backend.core.models import Design
from backend.core.overhang_root_constraints import overhang_root_bond
from backend.core.design_geometry import fitting_geometry
from experiments.nanoparticle_multi_distal_review import (
    source,
    candidate,
    measure,
    apply_all,
    acceptable,
)

pytestmark = [pytest.mark.headless, pytest.mark.slow]


@pytest.mark.parametrize("count", [2, 3, 4])
def test_multi_anchor_candidate_closes_preserves_roots_and_independently_replays(count):
    base, selections = source(count)
    original = base.model_dump_json()
    result, proposal = candidate(base, selections)
    report = measure(result)
    from experiments.nanoparticle_distal_review import append_fit

    baseline = append_fit(
        apply_all(base, selections),
        "nanoparticle-connection-relax",
        {"nanoparticle_id": "gold"},
    )
    baseline_report = measure(baseline)
    if acceptable(measure(apply_all(base, selections)), baseline_report):
        assert (
            report["nearest_anchor_nm"] >= baseline_report["nearest_anchor_nm"] - 1e-7
        )
    assert base.model_dump_json() == original
    assert len(result.duplexes) == len(report["anchors"]) == count
    assert len(result.nanoparticle_conjugations[0].surface_strands) == 128
    assert {
        (v.overhang_id, v.strand_id)
        for v in result.nanoparticle_connection_versions
        if v.applied
    } == set(selections)
    assert report["core_clearance_nm"] >= -1e-6
    for row in report["anchors"]:
        assert row["closure_nm"] < 0.02
        assert row["duplex_clearance_nm"] >= -1e-6
        for name, fast in [("viewer", True), ("export", False)]:
            assert row["roots_nm"][name] == pytest.approx(
                overhang_root_bond(
                    base, row["overhang_id"], fast_bridges=fast
                ).length_nm,
                abs=1e-7,
            )

    def stationary(design):
        return np.array(
            [
                n["backbone_position"]
                for n in fitting_geometry(design)
                if n.get("strand_id", "").startswith(("scaffold-", "staple-"))
                and not n.get("overhang_id")
            ]
        )

    assert stationary(result) == pytest.approx(stationary(base), abs=1e-8)
    reopened = Design.model_validate_json(result.model_dump_json())
    assert (
        assess_part_history(reopened, execute=execute_long, dependencies=dependencies)[
            "status"
        ]
        == "verified"
    )
    assert measure(reopened)["nearest_anchor_nm"] == pytest.approx(
        report["nearest_anchor_nm"], abs=1e-9
    )


def test_failed_search_cannot_publish_partial_attachment_or_mutate_source(monkeypatch):
    import experiments.nanoparticle_multi_distal_review as review

    base, selections = source(2)
    original = base.model_dump_json()
    monkeypatch.setattr(review, "distal_poses", lambda *args, **kwargs: [])

    def unreachable(*args, **kwargs):
        raise ValueError("No reachable attachment pose")

    monkeypatch.setattr(review, "append_fit", unreachable)
    with pytest.raises(ValueError, match="No collision-free"):
        candidate(base, selections)
    assert base.model_dump_json() == original
    assert not base.nanoparticle_connection_versions and not base.duplexes
