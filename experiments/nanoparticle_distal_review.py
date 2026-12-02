"""Isolated distal-placement evidence composed from native editor operations.

No production fitter imports this module. The candidate first tries a rigid rotation about the graft joint, then searches
fully extended centers using Move/Rotate and fixed-center Attach to Overhang.
It is accepted for review only if existing coarse collision checks are clear.
"""

from pathlib import Path
from uuid import UUID, uuid4
import gzip
import json

import numpy as np
from scipy.spatial.transform import Rotation

from backend.api.part_evaluation import evaluate
from backend.core.models import Design
from backend.core.design_geometry import fitting_geometry
from backend.core.nanoparticle_attachment_fit import attachment_joint
from backend.core.nanoparticle_attachment_obstacles import (
    particle_clearance,
    duplex_obstacles,
    protein_points,
)
from backend.core.overhang_root_constraints import overhang_root_bond
from backend.core.protein import _rotation_between
from experiments.recorded_review_process import Process


def append_fit(design, kind, params):
    result = evaluate(
        design,
        {
            "request": {
                "operation": "append",
                "kind": kind,
                "params": params,
                "expected_revision": 0,
            },
            "header": {
                "identity": str(uuid4()),
                "timestamp": "2026-11-21T12:00:00+00:00",
                "source_revision": 0,
                "source_design_id": design.id,
            },
        },
    )
    if result["status"] != "ready":
        raise ValueError(result)
    return Design.model_validate(result["candidate"])


def distal_move(root, joint, center):
    """Exact maximum |center-root| for a fixed root→graft joint segment."""
    root, joint, center = (np.asarray(p, dtype=float) for p in (root, joint, center))
    if not np.isfinite([root, joint, center]).all():
        raise ValueError("Attachment points must be finite")
    axis = joint - root
    if np.linalg.norm(axis) < 1e-9 or np.linalg.norm(center - joint) < 1e-9:
        raise ValueError("Attachment requires nonzero duplex and graft radii")
    rotation = _rotation_between(center - joint, axis)
    return {
        "pivot": joint.tolist(),
        "translation": [0.0, 0.0, 0.0],
        "rotation": Rotation.from_matrix(rotation).as_quat().tolist(),
    }


def measure(design):
    (version,) = [v for v in design.nanoparticle_connection_versions if v.applied]
    geometry = fitting_geometry(design)
    root = np.asarray(version.constraint_root_nm)
    joint, local = attachment_joint(design, version, geometry)
    (particle,) = design.nanoparticles
    center = particle.pose.to_array()[:3, 3]
    tree = duplex_obstacles(geometry, version, root, protein_points(design, geometry))
    points = [
        n[k]
        for n in geometry
        if n.get("strand_id") == version.strand_id
        or n.get("overhang_id") == version.overhang_id
        for k in ("backbone_position", "base_position")
    ]
    return {
        "anchor_distance_nm": float(np.linalg.norm(center - root)),
        "upper_bound_nm": float(np.linalg.norm(joint - root) + np.linalg.norm(local)),
        "core_clearance_nm": particle_clearance(design, geometry, particle.id),
        "duplex_clearance_nm": float(tree.query(points)[0].min() - 0.5)
        if tree.n
        else None,
        "joint_error_nm": float(
            np.linalg.norm(joint - (particle.pose.to_array() @ np.r_[local, 1])[:3])
        ),
        "roots_nm": {
            name: overhang_root_bond(
                design, version.overhang_id, fast_bridges=fast
            ).length_nm
            for name, fast in [("viewer", True), ("export", False)]
        },
    }


def candidate(current, base=None):
    (version,) = [v for v in current.nanoparticle_connection_versions if v.applied]
    (particle,) = current.nanoparticles
    geometry = fitting_geometry(current)
    joint, _ = attachment_joint(current, version, geometry)
    move = distal_move(
        version.constraint_root_nm, joint, particle.pose.to_array()[:3, 3]
    )
    result = append_fit(
        current,
        "nanoparticle-bound-move",
        {"nanoparticle_id": particle.id, "gizmo_move": move},
    )
    before, after = measure(current), measure(result)
    if any(
        abs(before["roots_nm"][k] - after["roots_nm"][k]) > 1e-7
        for k in before["roots_nm"]
    ):
        raise ValueError("Candidate changed a covalent root bond")
    if (
        after["joint_error_nm"] > 0.02
        or abs(after["anchor_distance_nm"] - after["upper_bound_nm"]) > 1e-6
    ):
        raise ValueError("Candidate did not attain the closed-link upper bound")
    if after["core_clearance_nm"] < -1e-6 or (
        after["duplex_clearance_nm"] is not None
        and after["duplex_clearance_nm"] < -1e-6
    ):
        if base is None:
            raise ValueError(
                f"Distal pose collides; a directional search is still required: {after}"
            )
        return directional_candidate(base, current)
    return result


def directional_candidate(base, current):
    from backend.core.nanoparticle import fibonacci_sites
    from scipy.spatial import cKDTree

    (version,) = current.nanoparticle_connection_versions
    root = np.asarray(version.constraint_root_nm)
    bound = measure(current)["upper_bound_nm"]
    geometry = fitting_geometry(base)
    owned = {r.strand_id for r in base.nanoparticle_conjugations[0].surface_strands}
    obstacles = cKDTree(
        [
            n[k]
            for n in geometry
            if n.get("strand_id") not in owned
            and n.get("overhang_id") != version.overhang_id
            for k in ("backbone_position", "base_position")
        ]
    )
    (particle,) = base.nanoparticles
    attempted = 0
    for direction in fibonacci_sites(128):
        center = root + bound * np.asarray(direction)
        if obstacles.query(center)[0] < particle.diameter_nm / 2:
            continue
        p = Process(base.metadata.name)
        p.design = base
        pose = particle.pose.to_array().copy()
        pose[:3, 3] = center
        p.append(
            "nanoparticle-patch",
            {
                "_proof_version": 1,
                "nanoparticle_version": 1,
                "thiol_version": 1,
                "nanoparticle_id": particle.id,
                "conjugation_ids": [base.nanoparticle_conjugations[0].id],
                "pose": pose.reshape(-1).tolist(),
            },
            "F7: Move/Rotate 1 — fully extended trial center",
        )
        attempted += 1
        try:
            result = append_fit(
                p.design,
                "nanoparticle-attach-overhang",
                {
                    "nanoparticle_id": particle.id,
                    "overhang_id": version.overhang_id,
                    "strand_id": version.strand_id,
                    "fixed_center": True,
                },
            )
            after = measure(result)
            before = measure(current)
            roots_preserved = all(
                abs(before["roots_nm"][k] - after["roots_nm"][k]) < 1e-7
                for k in before["roots_nm"]
            )
            closed_maximum = (
                after["joint_error_nm"] < 0.02
                and abs(after["anchor_distance_nm"] - bound) < 1e-6
            )
            if (
                roots_preserved
                and closed_maximum
                and after["core_clearance_nm"] >= -1e-6
                and after["duplex_clearance_nm"] >= -1e-6
            ):
                print(
                    "Accepted direction",
                    direction,
                    "after",
                    attempted,
                    "native trials",
                    flush=True,
                )
                return result
            print("Rejected clearance", after, flush=True)
        except ValueError as error:
            print("Rejected direction", str(error)[:180], flush=True)
    raise ValueError("No collision-free maximum-distance pose found in 128 directions")


def source():
    from tests.conftest import valid_overhang_sites

    p = Process("Gold distal attachment review")
    seed = lambda n: str(UUID(int=n))
    p.append(
        "bundle-create",
        {
            "_proof_version": 1,
            "history_seed": seed(701),
            "cells": [[0, 1], [0, 2], [0, 3], [1, 1], [1, 2], [1, 3]],
            "length_bp": 42,
            "name": "Gold distal attachment review",
            "lattice_type": "HONEYCOMB",
        },
        "F1: Create Bundle 1",
    )
    site = next(s for s in valid_overhang_sites(p.design) if not s["is_five_prime"])
    p.append(
        "overhang-extrude",
        {
            "_proof_version": 1,
            "history_seed": seed(702),
            **site,
            "direction": site["direction"].value,
            "length_bp": 12,
        },
        "F2: Extrude 1 — 12-base overhang",
    )
    target = p.design.overhangs[0].id
    p.append(
        "assign-scaffold-sequence",
        {"_proof_version": 1, "scaffold_name": "M13mp18"},
        "F3: Assign Scaffold Sequence 1",
    )
    p.append(
        "overhang-sequence",
        {
            "_proof_version": 1,
            "overhang_id": target,
            "sequence": "ACGT" * 3,
            "defer_reassign": False,
        },
        "F4: Overhang Sequence 1",
    )
    p.append(
        "nanoparticle-create",
        {
            "_proof_version": 1,
            "nanoparticle_version": 1,
            "nanoparticle_id": "gold",
            "diameter_nm": 20.0,
        },
        "F5: Add Gold Nanoparticle 1 — 20 nm",
    )
    p.append(
        "nanoparticle-conjugate",
        {
            "_proof_version": 1,
            "thiol_version": 1,
            "history_seed": seed(704),
            "nanoparticle_id": "gold",
            "conjugation_id": "gold-graft",
            "replace_conjugation_ids": [],
            "scheme": "direct_thiol",
            "sequence": "ACGT" * 3,
            "count": 32,
            "attach_end": "5p",
            "spacer_nm": None,
            "seed": 17,
        },
        "F6: Conjugate DNA 1 — 32 strands",
    )
    return p.design, append_fit(
        p.design,
        "nanoparticle-attach-overhang",
        {
            "nanoparticle_id": "gold",
            "overhang_id": target,
            "strand_id": p.design.nanoparticle_conjugations[0]
            .surface_strands[0]
            .strand_id,
        },
    )


def build(output):
    from backend.api.part_proof_commands import execute_long, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.atomistic import build_atomistic_model, atomistic_to_json
    from backend.core.molecular_placement_audit import (
        _model_diagnostics,
        _defect_serials,
    )

    base, current = source()
    other = candidate(current, base)
    bundle = {
        "label": "Gold attachment — maximum anchor distance",
        "read_only": True,
        "construction": [row.label for row in current.feature_log[:-1]]
        + [
            "Current F7: Attach to Overhang 1 — automatic placement from the shared F1–F6 input",
            "Candidate F7: Move/Rotate 1 — move the free gold particle to the selected fully extended center",
            "Candidate F8: Attach to Overhang 1 — fix the gold center; swing the duplex while preserving both root bonds",
        ],
        "limitations": [
            "Isolated proposal; the production Attach to Overhang tool is unchanged.",
            "Single attachment only: 20 nm gold, 32 graft strands, one 12-base overhang on a six-helix bundle.",
            "Collision values use NADOC nucleotide landmarks. Exact atom clashes and ring piercings remain visible.",
            "Search checks up to 128 directions on the maximum-distance sphere; it does not yet search shorter distances if all are blocked.",
            "This is a placement comparison, not a claim of an atomistically clash-free or simulation-ready structure. Existing clean/pierced 2HB controls remain available separately.",
        ],
    }
    for side, d in [("current", current), ("candidate", other)]:
        # Verify actual serialized/reopened native construction, without recovery snapshots.
        reopened = Design.model_validate_json(d.model_dump_json())
        proof = assess_part_history(
            reopened, execute=execute_long, dependencies=dependencies
        )
        if proof["status"] != "verified":
            raise ValueError(f"AGENT_PROCESS_REQUIRED: {proof}")
        bundle[side + "_design"] = reopened.model_dump(mode="json")
        model = build_atomistic_model(reopened)
        diag = _model_diagnostics(reopened, model)
        bundle[side] = {
            **atomistic_to_json(model),
            "diagnostics": diag,
            "nucleotides": fitting_geometry(reopened),
        }
        bundle.setdefault("measurements", {})[side] = measure(reopened)
        bundle.setdefault("proof", {})[side] = proof
        bundle.setdefault("defect_atom_serials", {})[side] = _defect_serials(diag)
    xyz = {
        s: np.array([[a[k] for k in ("x", "y", "z")] for a in bundle[s]["atoms"]])
        for s in ("current", "candidate")
    }
    identity = lambda a: tuple(
        a[k] for k in ("strand_id", "helix_id", "bp_index", "direction", "name")
    )
    if [identity(a) for a in bundle["current"]["atoms"]] != [
        identity(a) for a in bundle["candidate"]["atoms"]
    ]:
        raise ValueError("Review atom correspondence changed")
    delta = np.linalg.norm(xyz["candidate"] - xyz["current"], axis=1)
    affected = np.flatnonzero(delta > 1e-7).tolist()
    bundle["affected_atom_serials"] = affected
    bundle["displacement"] = {
        "n_displaced": len(affected),
        "max_nm": float(delta.max()),
        "rms_nm": float(np.sqrt(np.mean(delta**2))),
        "vectors": [
            {
                "serial": i,
                "from": xyz["current"][i].tolist(),
                "to": xyz["candidate"][i].tolist(),
            }
            for i in affected
        ],
    }
    bundle["provider"] = {"label": bundle["label"]}
    bundle["midpoint_constraint_planes"] = []
    output.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(output, "wt") as stream:
        json.dump(bundle, stream)
    print(json.dumps(bundle["measurements"], indent=2))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
