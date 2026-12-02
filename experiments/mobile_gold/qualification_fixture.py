"""Public-operation fixtures for the mobile-gold numerical campaign.

Every authored pose is a native Move/Rotate operation. Simulation files are
derived from guarded/reopened parts; no captured/import root or private feature.
"""

import json
from pathlib import Path
from uuid import uuid4

import numpy as np
from scipy.spatial.transform import Rotation

from backend.core.models import Design
from experiments.recorded_review_process import Process
from scripts.agent_structure_guard import audit, publish


def fixture(
    *,
    diameter=10.0,
    end="5p",
    rotation=(0.0, 0.0, 0.0),
    translation=(0.0, 0.0, 0.0),
    nucleotide_move=None,
    second_center=None,
    scheme="direct_thiol",
    spacer_nm=0.7,
    sequence="T",
):
    p = Process("Gold numerical qualification — terminal DNA graft")
    p.append(
        "nanoparticle-create",
        {
            "_proof_version": 1,
            "nanoparticle_version": 1,
            "nanoparticle_id": "gold",
            "diameter_nm": float(diameter),
        },
        "Create gold sphere",
    )
    p.append(
        "nanoparticle-conjugate",
        {
            "_proof_version": 1,
            "thiol_version": 1,
            "history_seed": str(uuid4()),
            "nanoparticle_id": "gold",
            "replace_conjugation_ids": [],
            "conjugation_id": "graft",
            "scheme": scheme,
            "sequence": sequence,
            "count": 1,
            "attach_end": end,
            "spacer_nm": spacer_nm,
            "seed": 17,
        },
        "Create terminal thiol DNA strand",
    )
    p.append(
        "nanoparticle-patch",
        {
            "_proof_version": 1,
            "nanoparticle_version": 1,
            "thiol_version": 1,
            "nanoparticle_id": "gold",
            "conjugation_ids": ["graft"],
            "gizmo_move": {
                "pivot": [0.0, 0.0, 0.0],
                "translation": list(translation),
                "rotation": Rotation.from_rotvec(rotation).as_quat().tolist(),
            },
        },
        "Move/Rotate gold and owned graft",
    )
    if nucleotide_move is not None:
        domain = p.design.strands[0].domains[0]
        p.append(
            "nucleotide-transform",
            {
                "_proof_version": 1,
                "history_seed": str(uuid4()),
                "kind": "base",
                "helix_id": domain.helix_id,
                "bp_index": domain.start_bp,
                "direction": domain.direction.value,
                **nucleotide_move,
            },
            "Move/Rotate terminal nucleotide for mechanics check",
        )
    if second_center is not None:
        p.append(
            "nanoparticle-create",
            {
                "_proof_version": 1,
                "nanoparticle_version": 1,
                "nanoparticle_id": "second",
                "diameter_nm": float(diameter),
            },
            "Create second collision-test core",
        )
        p.append(
            "nanoparticle-patch",
            {
                "_proof_version": 1,
                "nanoparticle_version": 1,
                "nanoparticle_id": "second",
                "gizmo_move": {
                    "pivot": [0.0, 0.0, 0.0],
                    "translation": list(second_center),
                    "rotation": [0.0, 0.0, 0.0, 1.0],
                },
            },
            "Move second core to nonoverlapping collision start",
        )
    return p.design


def export(design, directory, *, c6_linkers=None):
    from backend.api.crud import _geometry_for_design
    from backend.physics.oxdna_interface import write_configuration, write_topology
    from backend.physics.oxdna_mobile_gold import append_mobile_gold

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / "source.nadoc"
    receipt = publish(design, path)
    reopened = Design.model_validate_json(path.read_text())
    replay = audit(reopened)
    write_topology(reopened, directory / "topology.top")
    write_configuration(
        reopened,
        _geometry_for_design(reopened),
        directory / "conf.dat",
        box_nm=40.0,
        oxdna_native_seed=True,
    )
    model = append_mobile_gold(reopened, directory, c6_linkers=c6_linkers)
    (directory / "process_audit.json").write_text(
        json.dumps(
            {
                "publication": receipt,
                "saved_reopened_replay": replay,
                "derivation": [
                    "write_topology",
                    "write_configuration(box_nm=40, oxdna_native_seed=True)",
                    {
                        "append_mobile_gold": {
                            "c6_linkers": {
                                key: value.manifest()
                                for key, value in (c6_linkers or {}).items()
                            }
                        }
                    },
                ],
            },
            indent=2,
        )
        + "\n"
    )
    return model, np.loadtxt(directory / "conf.dat", skiprows=3, ndmin=2)


def ensemble_fixture(count=32, *, scheme="direct_thiol", spacer_nm=0.7):
    """Independent graft/core pairs on a 30 nm grid, made by editor operations."""
    p = Process("Gold equilibrium qualification — independent graft/core pairs")
    rng = np.random.default_rng(91821)
    for j in range(count):
        identity = f"gold-{j}"
        p.append(
            "nanoparticle-create",
            {
                "_proof_version": 1,
                "nanoparticle_version": 1,
                "nanoparticle_id": identity,
                "diameter_nm": 10.0,
            },
            f"Create gold sphere {j + 1}",
        )
        p.append(
            "nanoparticle-patch",
            {
                "_proof_version": 1,
                "nanoparticle_version": 1,
                "nanoparticle_id": identity,
                "gizmo_move": {
                    "pivot": [0.0, 0.0, 0.0],
                    "translation": [
                        30.0 * (j % 4),
                        30.0 * ((j // 4) % 4),
                        30.0 * (j // 16),
                    ],
                    "rotation": Rotation.random(random_state=rng).as_quat().tolist(),
                },
            },
            f"Move/Rotate independent core {j + 1}",
        )
        p.append(
            "nanoparticle-conjugate",
            {
                "_proof_version": 1,
                "thiol_version": 1,
                "history_seed": str(uuid4()),
                "nanoparticle_id": identity,
                "replace_conjugation_ids": [],
                "conjugation_id": f"graft-{j}",
                "scheme": scheme,
                "sequence": "T",
                "count": 1,
                "attach_end": "5p" if j % 2 == 0 else "3p",
                "spacer_nm": spacer_nm,
                "seed": 17,
            },
            f"Create terminal thiol nucleotide {j + 1}",
        )
    return p.design
