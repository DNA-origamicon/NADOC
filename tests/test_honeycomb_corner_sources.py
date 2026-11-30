"""HC studies preserve the requested source and use native Corner recording."""

from backend.api.part_proof_commands import dependencies, execute
from backend.core.part_history_contract import assess_part_history
from experiments.honeycomb_corner_sources import source


def test_platform_corner_preserves_upstream_process_and_original_file():
    from backend.api import headless_build as hb, state
    from backend.core.models import LatticeType

    cells = [(r, c) for r in (0, 1) for c in range(1, 8)]
    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle(
            cells,
            140,
            lattice=LatticeType.HONEYCOMB,
            name="HC platform test",
            separate_fresh_extrusions=True,
        )
        original = state.get_or_404().model_copy(deep=True)
    raw = original.model_dump_json()
    design = source(60, 30, position=70, platform=True, platform_source=original)
    assert original.model_dump_json() == raw
    assert [f.op_kind for f in design.feature_log] == ["bundle-create", "corner"]
    assert len(design.helices) == 28
    assert design.feature_log[0].params["length_bp"] == 140
    assert design.feature_log[-1].params["position_bp"] == 70
    assert design.feature_log[-1].params["direction_deg"] == 30
    assert (
        assess_part_history(design, execute=execute, dependencies=dependencies)[
            "status"
        ]
        == "verified"
    )


def test_six_hb_donor_records_both_direction_classes():
    for direction in (0, 30):
        design = source(60, direction)
        assert [
            getattr(f, "op_kind", None) or f.feature_type for f in design.feature_log
        ] == ["bundle-create", "cluster_create", "corner"]
        assert len(design.helices) == 12
        assert design.feature_log[-1].params["direction_deg"] == direction
        assert (
            assess_part_history(design, execute=execute, dependencies=dependencies)[
                "status"
            ]
            == "verified"
        )


def test_publication_save_as_is_repeatable_and_preserves_source(tmp_path):
    from pathlib import Path
    from backend.api import headless_build as hb, state
    from backend.core.models import LatticeType
    from backend.core.design_identity import prepare_workspace_save
    from backend.core.document_operations import initialize
    from backend.core.project_revisions import refresh_active_revision
    from scripts.agent_structure_guard import audit
    from scripts.publish_honeycomb_lookup_sources import (
        publication_identity,
        publication_provenance,
        publication_revision,
    )

    with hb.scratch_session(LatticeType.HONEYCOMB):
        hb.create_bundle(
            [(0, 1), (1, 1)],
            21,
            lattice=LatticeType.HONEYCOMB,
            name="Native Save As source",
            separate_fresh_extrusions=True,
        )
        original, _, _ = prepare_workspace_save(
            state.get_or_404().model_copy(deep=True), "original.nadoc"
        )
    original = initialize(original, identity="main", name="Main")
    original = refresh_active_revision(tmp_path / "source-workspace", original)
    before = original.model_dump_json()
    target = Path("workspace/Shared Designs/test-copy.nadoc")
    from unittest.mock import patch

    with patch("gzip.time.time", return_value=1000000000):
        inspected = publication_identity(original, target, tmp_path, "inspect")
    with patch("gzip.time.time", return_value=1000000100):
        published = publication_identity(original, target, tmp_path, "publish")
    assert inspected.model_dump_json() == published.model_dump_json()
    assert original.model_dump_json() == before
    assert published.id != original.id
    assert published.feature_log == original.feature_log
    assert (
        assess_part_history(published, execute=execute, dependencies=dependencies)[
            "status"
        ]
        == "verified"
    )
    import gzip
    import json
    from hashlib import sha256

    review_path = tmp_path / "review-fixture.json.gz"
    review_path.write_bytes(
        gzip.compress(
            json.dumps(
                {
                    "review_feature_log": [
                        {
                            "implementation_sha256": "0" * 64,
                            "source_sha256": sha256(
                                original.model_dump_json().encode()
                            ).hexdigest(),
                        }
                    ]
                }
            ).encode()
        )
    )
    first = publication_provenance(published, review_path, tmp_path, "inspect")
    second = publication_provenance(published, review_path, tmp_path, "publish")
    with patch("gzip.time.time", return_value=1000000000):
        first = publication_revision(first, tmp_path, "inspect")
    with patch("gzip.time.time", return_value=1000000100):
        second = publication_revision(second, tmp_path, "publish")
    assert first.model_dump_json() == second.model_dump_json()
    assert first.feature_log == published.feature_log
    assert first.document_history[-1].kind == "document-metadata"
    assert audit(first)["status"] == "verified"
