"""Multi-anchor distal evidence using recorded editor construction and fitting."""

from uuid import UUID
import numpy as np

from experiments.recorded_review_process import Process
from experiments.nanoparticle_distal_review import append_fit
from experiments.nanoparticle_distal_solver import distal_poses
from backend.core.design_geometry import fitting_geometry
from backend.core.nanoparticle_kinematics import _collect_anchors
from backend.core.nanoparticle_attachment_obstacles import (
    particle_clearance,
    duplex_obstacles,
    protein_points,
)
from backend.core.nanoparticle_attachment_fit import attachment_joint
from backend.core.overhang_root_constraints import overhang_root_bond


def source(count=2):
    from tests.conftest import valid_overhang_sites

    p = Process("Gold multiple-anchor distal review")
    seed = lambda n: str(UUID(int=n))

    def add(kind, params, label):
        p.append(kind, params, f"F{len(p.design.feature_log) + 1}: {label}")

    for i, (row, col) in enumerate([(0, 1), (0, 3), (2, 1), (2, 3)]):
        add(
            "helix-add-at-cell",
            {
                "_proof_version": 1,
                "row": row,
                "col": col,
                "length_bp": 42,
                "populate_strands": True,
                "_helix_id": seed(7700 + i),
                "_scaffold_id": f"scaffold-{i}",
                "_staple_id": f"staple-{i}",
            },
            f"Add Helix {i + 1} — scaffold and staple",
        )
    used = set()
    targets = []
    first_bp = None
    for i in range(count):

        def available(site):
            if site["is_five_prime"]:
                return False
            return any(
                s.id not in used
                and s.domains[-1].helix_id == site["helix_id"]
                and s.domains[-1].end_bp == site["bp_index"]
                and s.domains[-1].direction == site["direction"]
                for s in p.design.strands
            )

        sites = [s for s in valid_overhang_sites(p.design) if available(s)]
        site = (
            min(sites, key=lambda s: abs(s["bp_index"] - first_bp))
            if first_bp is not None
            else sites[0]
        )
        if first_bp is None:
            first_bp = site["bp_index"]
        before = {o.id for o in p.design.overhangs}
        add(
            "overhang-extrude",
            {
                "_proof_version": 1,
                "history_seed": seed(7810 + i),
                **site,
                "direction": site["direction"].value,
                "length_bp": 20,
            },
            f"Extrude {i + 1} — 20-base overhang",
        )
        target = next(o for o in p.design.overhangs if o.id not in before)
        used.add(target.strand_id)
        targets.append(target.id)
    add(
        "assign-scaffold-sequence",
        {"_proof_version": 1, "scaffold_name": "M13mp18"},
        "Assign Scaffold Sequence 1",
    )
    for i, target in enumerate(targets):
        add(
            "overhang-sequence",
            {
                "_proof_version": 1,
                "overhang_id": target,
                "sequence": "ACGT" * 5,
                "defer_reassign": False,
            },
            f"Overhang Sequence {i + 1}",
        )
    add(
        "nanoparticle-create",
        {
            "_proof_version": 1,
            "nanoparticle_version": 1,
            "nanoparticle_id": "gold",
            "diameter_nm": 20.0,
        },
        "Add Gold Nanoparticle 1",
    )
    from scipy.spatial.transform import Rotation

    roots = np.asarray([overhang_root_bond(p.design, o).fixed for o in targets])
    initial = np.eye(4)
    initial[:3, :3] = Rotation.from_euler("x", -90, degrees=True).as_matrix()
    initial[:3, 3] = roots.mean(axis=0) + [0.0, 0.0, 14.0]
    add(
        "nanoparticle-patch",
        {
            "_proof_version": 1,
            "nanoparticle_version": 1,
            "nanoparticle_id": "gold",
            "pose": initial.reshape(-1).tolist(),
        },
        "Move/Rotate 1 — initial gold pose above the anchors",
    )
    add(
        "nanoparticle-conjugate",
        {
            "_proof_version": 1,
            "thiol_version": 1,
            "history_seed": seed(7840),
            "nanoparticle_id": "gold",
            "conjugation_id": "gold-graft",
            "replace_conjugation_ids": [],
            "scheme": "direct_thiol",
            "sequence": "ACGT" * 5,
            "count": 128,
            "attach_end": "5p",
            "spacer_nm": None,
            "seed": 17,
        },
        "Conjugate DNA 1 — 128 handles",
    )
    records = p.design.nanoparticle_conjugations[0].surface_strands
    # Choose explicit, spatially corresponding free handles for the review fixture.
    # Once selected, optimization cannot rewire or exchange any attachment.
    from scipy.optimize import linear_sum_assignment

    roots = np.asarray([overhang_root_bond(p.design, o).fixed for o in targets])
    center = roots.mean(axis=0) + [0.0, 0.0, 17.0]
    frame = Rotation.from_euler("x", -90, degrees=True).as_matrix()
    desired = (roots - center) @ frame
    desired /= np.linalg.norm(desired, axis=1)[:, None]
    sites = np.asarray([r.site_local for r in records])
    _, indices = linear_sum_assignment(
        np.linalg.norm(desired[:, None, :] - sites[None, :, :], axis=2)
    )
    return p.design, list(zip(targets, [records[i].strand_id for i in indices]))


def apply_all(base, selections, pose=None):
    from backend.api.nanoparticle_attachment import attachment_candidates

    p = Process(base.metadata.name)
    p.design = base
    if pose is not None:
        p.append(
            "nanoparticle-patch",
            {
                "_proof_version": 1,
                "nanoparticle_version": 1,
                "thiol_version": 1,
                "nanoparticle_id": "gold",
                "conjugation_ids": ["gold-graft"],
                "pose": pose.reshape(-1).tolist(),
            },
            f"F{len(p.design.feature_log) + 1}: Move/Rotate 1 — candidate gold pose",
        )
    for i, (target, strand) in enumerate(selections):
        record = next(
            r
            for r in p.design.nanoparticle_conjugations[0].surface_strands
            if r.strand_id == strand
        )
        _, variant = attachment_candidates(p.design, "gold", target, strand)[0]
        params = {
            "_proof_version": 1,
            "nanoparticle_connection_version": 1,
            "nanoparticle_application_version": 2,
            "nanoparticle_id": "gold",
            "conjugation_id": "gold-graft",
            "strand_id": strand,
            "overhang_id": target,
            "version_id": f"anchor-{i}",
            "name": f"Attachment {i + 1}",
            "created_at": 1.0,
            "connection_type": "direct",
            "direct_variant": variant,
            "applied": True,
            "handle_overhang_id": record.overhang_id,
            "history_seed": str(UUID(int=7900 + i)),
            "prior_duplex_id": None,
            "conflict_version_ids": [],
            "duplex_id": f"duplex-{i}",
            "duplex_created_at": 1.0,
        }
        p.append(
            "nanoparticle-connection-version-create",
            params,
            f"F{len(p.design.feature_log) + 1}: Apply Connection {i + 1}",
        )
    return p.design


def measure(design):
    anchors = _collect_anchors(design, "gold")
    geometry = fitting_geometry(design)
    (particle,) = design.nanoparticles
    pose = particle.pose.to_array()
    rows = []
    for a in anchors:
        v = next(
            v for v in design.nanoparticle_connection_versions if v.id == a.version_id
        )
        joint, local = attachment_joint(design, v, geometry)
        tree = duplex_obstacles(geometry, v, a.root, protein_points(design, geometry))
        points = [
            n[k]
            for n in geometry
            if n.get("strand_id") == v.strand_id
            or n.get("overhang_id") == v.overhang_id
            for k in ("backbone_position", "base_position")
        ]
        rows.append(
            {
                "overhang_id": a.overhang_id,
                "strand_id": a.strand_id,
                "root_nm": a.root.tolist(),
                "joint_nm": joint.tolist(),
                "distance_nm": float(np.linalg.norm(pose[:3, 3] - a.root)),
                "closure_nm": float(
                    np.linalg.norm(joint - (pose @ np.r_[local, 1])[:3])
                ),
                "duplex_clearance_nm": float(tree.query(points)[0].min() - 0.5),
                "roots_nm": {
                    name: overhang_root_bond(
                        design, a.overhang_id, fast_bridges=fast
                    ).length_nm
                    for name, fast in [("viewer", True), ("export", False)]
                },
            }
        )
    return {
        "anchors": rows,
        "nearest_anchor_nm": min(a["distance_nm"] for a in rows),
        "core_clearance_nm": particle_clearance(design, geometry, "gold"),
    }


def acceptable(reference, actual):
    key = lambda row: (row["overhang_id"], row["strand_id"])
    before = {key(row): row for row in reference["anchors"]}
    after = {key(row): row for row in actual["anchors"]}
    if before.keys() != after.keys() or len(after) != len(actual["anchors"]):
        return False
    if (
        not np.isfinite(actual["core_clearance_nm"])
        or actual["core_clearance_nm"] < -1e-6
    ):
        return False
    for identity, row in after.items():
        values = [
            row["distance_nm"],
            row["closure_nm"],
            row["duplex_clearance_nm"],
            *row["roots_nm"].values(),
        ]
        if (
            not np.isfinite(values).all()
            or not 0 <= row["closure_nm"] < 0.02
            or row["duplex_clearance_nm"] < -1e-6
        ):
            return False
        if any(
            abs(row["roots_nm"][k] - before[identity]["roots_nm"][k]) >= 1e-7
            for k in ("viewer", "export")
        ):
            return False
    return True


def candidate(base, selections, *, starts=24):
    applied = apply_all(base, selections)
    anchors = _collect_anchors(applied, "gold")
    owned = {r.strand_id for r in base.nanoparticle_conjugations[0].surface_strands}
    targets = {o for o, s in selections}
    points = [
        n[k]
        for n in fitting_geometry(base)
        if n.get("strand_id") not in owned and n.get("overhang_id") not in targets
        for k in ("backbone_position", "base_position")
    ]
    proposals = distal_poses(
        base.nanoparticles[0].pose.to_array(),
        [a.local_joint for a in anchors],
        [a.root for a in anchors],
        [a.link_radius for a in anchors],
        points,
        10.0,
        starts=starts,
    )
    from experiments.nanoparticle_distal_clearance import pose_clearances

    clearance = pose_clearances(applied, anchors)
    proposals = distal_poses(
        base.nanoparticles[0].pose.to_array(),
        [a.local_joint for a in anchors],
        [a.root for a in anchors],
        [a.link_radius for a in anchors],
        points,
        10.0,
        starts=starts,
        pose_constraints=clearance,
        seed_poses=[p["pose"] for p in proposals],
    )
    reference = measure(applied)
    best = None
    best_score = -float("inf")
    # Retaining an already-valid native fit is always an admissible alternative.
    # A finite multistart search must not make a good current pose worse.
    try:
        baseline = append_fit(
            applied, "nanoparticle-connection-relax", {"nanoparticle_id": "gold"}
        )
        baseline_report = measure(baseline)
        if acceptable(reference, baseline_report):
            best = baseline, {"retained_existing_fit": True}
            best_score = baseline_report["nearest_anchor_nm"]
    except ValueError:
        pass
    for proposal in proposals:
        try:
            result = append_fit(
                apply_all(base, selections, proposal["pose"]),
                "nanoparticle-connection-relax",
                {"nanoparticle_id": "gold"},
            )
            after = measure(result)
            good = acceptable(reference, after)
            if good and after["nearest_anchor_nm"] > best_score:
                best = result, proposal
                best_score = after["nearest_anchor_nm"]
            continue
        except ValueError:
            continue
    if best is not None:
        return best
    raise ValueError("No collision-free root-preserving multi-anchor candidate found")


def build(output, count=4):
    import gzip, json
    from backend.api.part_proof_commands import execute_long, dependencies
    from backend.core.part_history_contract import assess_part_history
    from backend.core.models import Design
    from backend.core.atomistic import build_atomistic_model, atomistic_to_json
    from backend.core.molecular_placement_audit import (
        _model_diagnostics,
        _defect_serials,
        _affected_serials,
    )

    base, selections = source(count)
    current = append_fit(
        apply_all(base, selections),
        "nanoparticle-connection-relax",
        {"nanoparticle_id": "gold"},
    )
    other, proposal = candidate(base, selections)
    bundle = {
        "label": f"Gold attachment — {count} anchors",
        "read_only": True,
        "multi_anchor": True,
        "notice": "Current: existing collective Relax. Candidate: jointly maximize the nearest-anchor distance, then replay Move/Rotate, Apply Connection for every anchor, and collective Relax.",
        "construction": [row.label for row in base.feature_log]
        + [
            f"Current F{len(base.feature_log) + 1}: Apply Connection 1–{count} — exact selected overhang/handle pairs",
            f"Current F{len(base.feature_log) + count + 1}: Relax Connections 1 — existing closure-only fitting",
            f"Candidate F{len(base.feature_log) + 1}: Move/Rotate 1 — free gold particle to jointly optimized pose",
            f"Candidate F{len(base.feature_log) + 2}: Apply Connection 1–{count} — same selected overhang/handle pairs",
            f"Candidate F{len(base.feature_log) + count + 2}: Relax Connections 1 — all anchors together",
        ],
        "limitations": [
            "Isolated multi-anchor proposal; no production fitter changed.",
            "20 nm gold, 128 handles, four independently authored 42-base-pair host duplexes, 20-base overhangs.",
            "Nearest-anchor distance is maximized across feasible sampled rigid poses. This nonconvex search is not a proof of the global optimum.",
            "Core, host DNA, free corona and mutual duplex collisions are checked; no bond stretch can buy clearance.",
            "All selected identities and graft locations are fixed during search. No attachment is dropped or exchanged.",
            "Atom-level defects remain visible; landmark clearance is not simulation qualification.",
        ],
    }
    models = {}
    for side, d in [("current", current), ("candidate", other)]:
        reopened = Design.model_validate_json(d.model_dump_json())
        proof = assess_part_history(
            reopened, execute=execute_long, dependencies=dependencies
        )
        if proof["status"] != "verified":
            raise ValueError(f"AGENT_PROCESS_REQUIRED: {proof}")
        bundle[side + "_design"] = reopened.model_dump(mode="json")
        models[side] = build_atomistic_model(reopened)
        diag = _model_diagnostics(reopened, models[side])
        bundle[side] = {
            **atomistic_to_json(models[side]),
            "diagnostics": diag,
            "nucleotides": fitting_geometry(reopened),
        }
        bundle.setdefault("measurements", {})[side] = measure(reopened)
        bundle.setdefault("proof", {})[side] = proof
        bundle.setdefault("defect_atom_serials", {})[side] = _defect_serials(diag)
    identity = lambda a: tuple(
        a[k] for k in ("strand_id", "helix_id", "bp_index", "direction", "name")
    )
    if [identity(a) for a in bundle["current"]["atoms"]] != [
        identity(a) for a in bundle["candidate"]["atoms"]
    ]:
        raise ValueError("Atom correspondence changed")
    affected, displacement = _affected_serials(
        models["current"],
        models["candidate"],
        bundle["current"]["diagnostics"],
        bundle["candidate"]["diagnostics"],
    )
    bundle.update(
        affected_atom_serials=affected,
        displacement=displacement,
        provider={"label": bundle["label"]},
        midpoint_constraint_planes=[],
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(output, "wt") as stream:
        json.dump(bundle, stream)
    print(json.dumps(bundle["measurements"], indent=2))


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--count", type=int, default=4, choices=[2, 3, 4])
    args = parser.parse_args()
    build(args.output, args.count)
