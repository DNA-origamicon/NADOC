"""Directed arrangement enumeration, selection and replay-compatible versioning."""

import pytest
from backend.core.join_t_matcher import corner_rails, arrangement_catalog
from backend.core.join_t_plan import plan_t_layers
from backend.core.join_end_side import (
    EndSideJoinRequest,
    place_end_side,
    end_side_arrangements,
)
from tests.test_cluster_join_t import native_source


def test_corner_direction_depends_on_which_ends_meet():
    assert list(corner_rails(-1, True)) == [
        ("FORWARD", "REVERSE", True),
        ("REVERSE", "FORWARD", False),
    ]
    assert list(corner_rails(1, True)) == [
        ("FORWARD", "FORWARD", False),
        ("REVERSE", "REVERSE", True),
    ]
    assert list(corner_rails(-1, False)) == [
        ("FORWARD", "FORWARD", True),
        ("REVERSE", "REVERSE", False),
    ]


@pytest.mark.slow
def test_native_arrangements_are_explicit_deterministic_and_polarity_filtered(
    monkeypatch,
):
    design, host, stem = native_source()
    original = design.model_dump_json()
    body = EndSideJoinRequest(
        algorithm_version=2,
        method="end_to_side",
        fixed_cluster_id=host,
        moving_cluster_id=stem,
        expected_design_id=design.id,
        expected_revision=0,
        side_face="row-",
        end_face="end",
    )
    catalog = end_side_arrangements(design, body)
    options = catalog["arrangements"]
    print("Matcher layouts:", len(options), [a["label"] for a in options[:8]])
    assert len(options) > 1 and not catalog["truncated"]
    assert len({a["id"] for a in options}) == len(options)
    assert any(
        a["pairs"][0]["host_layer"] != a["pairs"][1]["host_layer"] for a in options
    )
    posed, _ = place_end_side(design, body)
    for option in options:
        selected = body.model_copy(update={"arrangement_id": option["id"]})
        plan = plan_t_layers(posed, selected)
        assert plan["arrangement"] == option
        assert len(plan["pairs"]) == 8
        assert len({p["stem"] for p in plan["pairs"]}) == 8
    legacy = plan_t_layers(posed, body.model_copy(update={"algorithm_version": 1}))
    modern = plan_t_layers(posed, body)
    assert [(p["host"], p["stem"], p["side"]) for p in legacy["pairs"]] == [
        (p["host"], p["stem"], p["side"]) for p in modern["pairs"]
    ]
    with pytest.raises(ValueError, match="unavailable"):
        plan_t_layers(posed, body.model_copy(update={"arrangement_id": "m2:999,0,-1"}))
    with pytest.raises(ValueError, match="version 2"):
        plan_t_layers(
            posed,
            body.model_copy(
                update={"algorithm_version": 1, "arrangement_id": options[0]["id"]}
            ),
        )
    bounded = arrangement_catalog(posed, legacy, 1, limit=1)
    assert bounded["truncated"] and len(bounded["arrangements"]) == 1
    with monkeypatch.context() as patch:
        patch.setattr(
            "backend.core.join_t_matcher.scaffold_directions", lambda *args: {}
        )
        unavailable = arrangement_catalog(posed, legacy, 1)
        assert unavailable["arrangements"] == []
        assert "Mixed or incomplete" in unavailable["reason"]
    assert design.model_dump_json() == original


@pytest.mark.slow
@pytest.mark.parametrize("end", ["start", "end"])
def test_native_matcher_all_quarter_turns_and_depths(end):
    design, host, stem = native_source()
    for turn in range(4):
        for depth in (1, 2):
            body = EndSideJoinRequest(
                algorithm_version=2,
                method="end_to_side",
                fixed_cluster_id=host,
                moving_cluster_id=stem,
                expected_design_id=design.id,
                expected_revision=0,
                side_face="row-",
                end_face=end,
                quarter_turns=turn,
                corner_depth=depth,
            )
            a = end_side_arrangements(design, body)
            b = end_side_arrangements(
                design, body.model_copy(update={"attachment_bp": 40})
            )
            assert a["arrangements"] == b["arrangements"]
            assert a["arrangements"]
            for option in a["arrangements"]:
                assert len(option["pairs"]) == 2 * depth
                assert len({p["stem_layer"] for p in option["pairs"]}) == 2 * depth


def test_unversioned_history_keeps_legacy_join_algorithm(monkeypatch):
    from types import SimpleNamespace
    from backend.api.part_join_command import build

    seen = []
    source = SimpleNamespace(id="source")

    def propose(design, values, *, identity_seed):
        seen.append(values)
        return source, {}

    monkeypatch.setattr("backend.core.join_end_side.propose_end_side", propose)
    build(source, {"method": "end_to_side", "bridge_identity_seed": "seed"})
    build(
        source,
        {
            "method": "end_to_side",
            "bridge_identity_seed": "seed",
            "algorithm_version": 2,
        },
    )
    assert [v["algorithm_version"] for v in seen] == [1, 2]


@pytest.mark.slow
def test_v3_catalog_preserves_all_three_outer_sections_and_rejects_legacy_alternatives():
    from backend.core.join_t_envelope import (
        preserves_outer_sections,
        check_retained_sections,
    )

    design, host, stem = native_source()
    for depth in (1, 2):
        body = EndSideJoinRequest(
            method="end_to_side",
            fixed_cluster_id=host,
            moving_cluster_id=stem,
            expected_design_id=design.id,
            expected_revision=0,
            side_face="row-",
            end_face="end",
            corner_depth=depth,
        )
        catalog = end_side_arrangements(design, body)
        assert len(catalog["arrangements"]) == 1 and not catalog["truncated"]
        option = catalog["arrangements"][0]
        assert preserves_outer_sections(option["pairs"], depth, 4)
        posed, _ = place_end_side(design, body)
        plan = plan_t_layers(posed, body)
        keep = {hid: [span] for hid, span in plan["spans"].items()}
        check_retained_sections(plan, keep)
        h = plan["host"].helix_ids[0]
        lo, hi = plan["spans"][h]
        keep[h] = [(lo + 4, hi)]
        with pytest.raises(ValueError, match="outer cross-section"):
            check_retained_sections(plan, keep)
        legacy = end_side_arrangements(
            design, body.model_copy(update={"algorithm_version": 2})
        )
        for a in legacy["arrangements"]:
            if not preserves_outer_sections(a["pairs"], depth, 4):
                with pytest.raises(ValueError, match="unavailable"):
                    plan_t_layers(
                        posed,
                        body.model_copy(
                            update={"arrangement_id": a["id"].replace("m2:", "m3:")}
                        ),
                    )
        near_end = end_side_arrangements(
            design, body.model_copy(update={"attachment_bp": 0})
        )
        assert near_end["arrangements"] == []
        assert "cross-section" in near_end["reason"]
