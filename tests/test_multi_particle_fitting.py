"""Multiple particle owners retain independent grafts, anchors and native replay."""

from uuid import uuid4

import numpy as np
import pytest

from backend.api import part_np_fitting_commands as commands
from backend.api.part_proof_commands import execute_long, dependencies
from backend.core.models import Design
from backend.core.part_history_contract import assess_part_history
from backend.core.nanoparticle_attachment_obstacles import particle_clearance
from backend.core.design_geometry import fitting_geometry
from experiments.recorded_review_process import Process
from experiments.nanoparticle_multi_distal_review import source
from experiments.nanoparticle_distal_review import append_fit
from tests.conftest import valid_overhang_sites

pytestmark = [pytest.mark.headless, pytest.mark.slow]


def test_two_attached_particles_keep_independent_ownership_and_replay():
    base, selections = source(2)
    p = Process("Two independently attached gold particles")
    p.design = base

    def add(kind, params):
        p.append(kind, params, f"F{len(p.design.feature_log) + 1}: {kind}")

    # A native second host, far enough away that neither particle shares its DNA.
    host = str(uuid4())
    add(
        "helix-add-at-cell",
        {
            "_proof_version": 1,
            "row": 100,
            "col": 0,
            "length_bp": 42,
            "populate_strands": True,
            "_helix_id": host,
            "_scaffold_id": "second-scaffold",
            "_staple_id": "second-staple",
        },
    )
    site = next(
        s
        for s in valid_overhang_sites(p.design)
        if s["helix_id"] == host and not s["is_five_prime"]
    )
    old = {o.id for o in p.design.overhangs}
    add(
        "overhang-extrude",
        {
            "_proof_version": 1,
            "history_seed": str(uuid4()),
            **site,
            "direction": site["direction"].value,
            "length_bp": 20,
        },
    )
    target = next(o.id for o in p.design.overhangs if o.id not in old)
    add(
        "overhang-sequence",
        {
            "_proof_version": 1,
            "overhang_id": target,
            "sequence": "ACGT" * 5,
            "defer_reassign": False,
        },
    )
    add(
        "nanoparticle-create",
        {
            "_proof_version": 1,
            "nanoparticle_version": 1,
            "nanoparticle_id": "second",
            "diameter_nm": 10.0,
        },
    )
    pose = np.eye(4)
    h = next(h for h in p.design.helices if h.id == host)
    pose[:3, 3] = [h.axis_start.x, h.axis_start.y, h.axis_start.z + 25]
    add(
        "nanoparticle-patch",
        {
            "_proof_version": 1,
            "nanoparticle_version": 1,
            "nanoparticle_id": "second",
            "pose": pose.reshape(-1).tolist(),
        },
    )
    # Fit the first particle while the second is still bare.
    first_oh, first_handle = selections[0]
    p.design = append_fit(
        p.design,
        "nanoparticle-attach-overhang",
        {"nanoparticle_id": "gold", "overhang_id": first_oh, "strand_id": first_handle},
    )
    add(
        "nanoparticle-conjugate",
        {
            "_proof_version": 1,
            "thiol_version": 1,
            "history_seed": str(uuid4()),
            "nanoparticle_id": "second",
            "conjugation_id": "second-graft",
            "replace_conjugation_ids": [],
            "scheme": "direct_thiol",
            "sequence": "ACGT" * 5,
            "count": 1,
            "attach_end": "5p",
            "spacer_nm": None,
            "seed": 17,
        },
    )
    before = p.design
    from backend.core.part_command_errors import CommandContractError

    with pytest.raises(CommandContractError):
        commands.prepare_command(
            "nanoparticle-attach-overhang",
            before,
            {
                "nanoparticle_id": "second",
                "overhang_id": target,
                "strand_id": first_handle,
            },
            history_seed=str(uuid4()),
            created_at=1.0,
        )
    duplicate = before.model_copy(
        update={
            "nanoparticle_conjugations": [
                *before.nanoparticle_conjugations,
                before.nanoparticle_conjugations[0].model_copy(
                    update={"id": "duplicate-graft"}
                ),
            ]
        }
    )
    with pytest.raises(CommandContractError):
        commands._source(duplicate, "second")
    handle = (
        next(
            c for c in before.nanoparticle_conjugations if c.nanoparticle_id == "second"
        )
        .surface_strands[0]
        .strand_id
    )
    params = commands.prepare_command(
        "nanoparticle-attach-overhang",
        before,
        {"nanoparticle_id": "second", "overhang_id": target, "strand_id": handle},
        history_seed=str(uuid4()),
        created_at=1.0,
    )
    assert params["applied_version_ids"] == []  # The first NP's anchor is not ours.
    out = append_fit(
        before,
        "nanoparticle-attach-overhang",
        {"nanoparticle_id": "second", "overhang_id": target, "strand_id": handle},
    )
    for field in (
        "nanoparticles",
        "nanoparticle_conjugations",
        "nanoparticle_connection_versions",
        "duplexes",
    ):
        after_by_id = {v.id: v for v in getattr(out, field)}
        for item in getattr(before, field):
            if (field == "nanoparticles" and item.id == "second") or getattr(
                item, "nanoparticle_id", None
            ) == "second":
                continue
            assert after_by_id[item.id] == item
    first_ids = {
        r.strand_id
        for c in before.nanoparticle_conjugations
        if c.nanoparticle_id == "gold"
        for r in c.surface_strands
    }
    first_geometry = lambda d: [
        n
        for n in fitting_geometry(d)
        if n.get("strand_id") in first_ids or n.get("overhang_id") == first_oh
    ]
    assert first_geometry(before) == first_geometry(out)
    assert particle_clearance(out, fitting_geometry(out), "second") >= -1e-6
    assert len(out.nanoparticle_connection_versions) == 2
    reopened = Design.model_validate_json(out.model_dump_json())
    assert (
        assess_part_history(reopened, execute=execute_long, dependencies=dependencies)[
            "status"
        ]
        == "verified"
    )
