"""Render existing continuity evidence; does not solve or change geometry."""

import argparse, json, gzip, sys, os, subprocess
from pathlib import Path
import numpy as np


def closeup(path, positions, bonds, ids, title):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Line3DCollection

    selected = set(ids)
    edges = np.array(
        [(a, b) for a, b in bonds if a in selected and b in selected], dtype=int
    )
    points = np.concatenate([p[ids] for p in positions])
    center = points.mean(axis=0)
    bound = np.max(np.abs(points - center)) * 1.08
    fig = plt.figure(figsize=(15, 5))
    colors = ["#007a94", "#c13d69"]
    for index, name in enumerate(
        ("Stored solution", "Diagnostic candidate", "Displacement overlay")
    ):
        ax = fig.add_subplot(1, 3, index + 1, projection="3d")
        for side in [index] if index < 2 else [0, 1]:
            xyz = positions[side]
            ax.scatter(*xyz[ids].T, s=3, c=colors[side], alpha=0.5)
            if len(edges):
                ax.add_collection3d(
                    Line3DCollection(
                        xyz[edges], colors=colors[side], linewidths=0.6, alpha=0.5
                    )
                )
        if index == 2:
            moved = [
                i
                for i in ids
                if np.linalg.norm(positions[1][i] - positions[0][i]) > 1e-5
            ]
            if moved:
                ax.add_collection3d(
                    Line3DCollection(
                        np.stack([positions[0][moved], positions[1][moved]], axis=1),
                        colors="#555555",
                        linewidths=0.4,
                        alpha=0.4,
                    )
                )
        ax.set(
            xlim=(center[0] - bound, center[0] + bound),
            ylim=(center[1] - bound, center[1] + bound),
            zlim=(center[2] - bound, center[2] + bound),
            xlabel="x (nm)",
            ylabel="y (nm)",
            zlabel="z (nm)",
            title=name,
        )
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=20, azim=-55)
    fig.suptitle(
        title
        + " — reciprocal seam and terminal residues\nA/B diagnostic; not approved production geometry"
    )
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    args = p.parse_args()
    if os.environ.get("NADOC_VALIDATION_SCOPE") != "1":
        return subprocess.call(
            ["scripts/validation_guard.sh", sys.executable, __file__, *sys.argv[1:]]
        )
    root = args.root.resolve()
    m = json.loads((root / "manifest.json").read_text())
    sys.path.insert(0, m["frozen"])
    from scripts.study_corner_phase_library import load_input
    from backend.core.atomistic import Atom, AtomisticModel
    from scripts.benchmark_corner_warm_start import compare
    from scripts.render_corner_warm_start import plot
    from scripts.run_corner_angle_campaign_fast import cached_screen
    from scripts import benchmark_corner_warm_start as benchmark

    benchmark.screen = cached_screen
    rows = []
    for s in m["plan"]:
        folder = root / "cases" / s["name"]
        if not (folder / "complete.json").exists():
            continue
        r = json.loads((folder / "report.json").read_text())
        chosen = next(
            (t for t in r["trials"] if t["stage"] == r["chosen"]), r["trials"][-1]
        )
        target = s["target"]
        rows.append(
            dict(
                case=s["name"],
                mode=s["mode"],
                bucket=s.get("bucket"),
                family=target["family"],
                dimension=s["dimension"],
                angle=target["angle"],
                bp=target["position"],
                helices=target["helix_labels"],
                accepted=r["accepted"],
                chosen=r["chosen"],
                before_neighbor_nm=r["before"]["neighbor_rmsd_nm"],
                after_neighbor_nm=chosen["metrics"]["neighbor_rmsd_nm"],
                **chosen["metrics"],
            )
        )
    # Eight largest changes plus representative direct interpolation and rejected trials.
    selected = sorted(
        [r for r in rows if r["mode"] == "refit"],
        key=lambda r: r["before_neighbor_nm"] - r["after_neighbor_nm"],
        reverse=True,
    )[:4]
    selected += [
        next(r for r in rows if r["mode"] == "interpolate" and r["chosen"] == kind)
        for kind in ("raw", "projected", "original")
        if any(r["mode"] == "interpolate" and r["chosen"] == kind for r in rows)
    ]
    body = [
        "<h1>Corner continuity qualification</h1>",
        f"<p>{m['label']}</p>",
        "<p>Endpoint-aligned neighboring seeds; rigid-body interpolation; unchanged whole-model clash, piercing, backbone and angle gates. Withheld fit coordinates were poisoned before seed construction. Projection uses local optimization. Unobserved fractions remain unqualified.</p>",
        '<p><a href="qualification.json">All-context checks</a> · <a href="qualification-replay.json">Independent package replay</a> · <a href="storage.json">Storage accounting</a></p>',
    ]
    for row in selected:
        folder = root / "cases" / row["case"]
        r = json.loads((folder / "report.json").read_text())
        s = r["spec"]
        target = s["target"]
        atompath = next(
            Path(p)
            for p in r["source_hashes"]
            if p.endswith(f"{target['size']}-atoms.json.gz")
        )
        design = load_input(atompath.parent / (target["size"] + "-input.json.gz"))
        with gzip.open(atompath, "rt") as f:
            raw = json.load(f)
        with np.load(folder / "coordinates.npz") as z:
            positions = [
                z["baseline"],
                z[r["chosen"] if r["accepted"] else "projected"],
            ]
        models = []
        for xyz in positions:
            model = AtomisticModel(
                [Atom(**a) for a in raw["atoms"]], [tuple(b) for b in raw["bonds"]]
            )
            for a, point in zip(model.atoms, xyz):
                a.x, a.y, a.z = map(float, point)
            models.append(model)
        (folder / "junction-review.json").write_text(
            json.dumps(compare(design, *models), indent=2) + "\n"
        )
        title = f"{row['family']} {row['angle']} degrees, bp {row['bp']}, helices {row['helices']} ({row['chosen']})"
        plot(
            folder / "review.png",
            positions,
            models[0].bonds,
            raw["atoms"],
            title,
            titles=["Stored solution", "Diagnostic candidate", "Displacement overlay"],
        )
        localids = next(
            t["atom_serials"]
            for t in r["baseline"]["templates"]
            if t["helix_labels"] == target["helix_labels"]
        )
        closeup(folder / "seam.png", positions, models[0].bonds, localids, title)
        body += [
            f"<h2>{title}</h2>",
            f'<p>Accepted: {row["accepted"]}; reconstruction RMSD {row["rmsd_nm"]:.4f} nm. <a href="cases/{row["case"]}/report.json">Geometry gates and atom identities</a> · <a href="cases/{row["case"]}/junction-review.json">Per-junction bond deltas</a></p>',
            f'<img width="1200" src="cases/{row["case"]}/review.png">',
            f'<img width="1200" src="cases/{row["case"]}/seam.png">',
        ]
        trial = next(
            t
            for t in r["trials"]
            if t["stage"] == (r["chosen"] if r["accepted"] else "projected")
        )
        for i, hit in enumerate(trial["audit"]["whole"]["piercings"][:3]):
            plot(
                folder / f"piercing-{i}.png",
                positions,
                models[0].bonds,
                raw["atoms"],
                title,
                hit=hit,
            )
            body.append(
                f'<img width="1200" src="cases/{row["case"]}/piercing-{i}.png">'
            )
    (root / "review.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Corner continuity</title><style>body{font:16px system-ui;margin:32px;max-width:1300px}img{max-width:100%}</style>'
        + "\n".join(body)
    )
    (root / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    print("rendered", len(selected), "comparisons;", len(rows), "result rows")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
