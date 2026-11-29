"""Plot recorded HC ring-repair evidence without creating or changing structures."""

import gzip
import json
from pathlib import Path


def main():
    import numpy as np
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Line3DCollection

    root = Path("workspace/Shared Designs/Corner Studies/HC Lookup/platform-reviews")
    out = Path(".development-artifacts/hc-corner-lookup/repairs")
    out.mkdir(exist_ok=True)
    for path in sorted(root.glob("*.json.gz")):
        evidence = json.loads(gzip.decompress(path.read_bytes()))
        defects = evidence["current"]["diagnostics"]["piercing"]["pierced"]
        if not defects:
            continue
        rows = len(defects)
        fig = plt.figure(figsize=(10, 4 * rows), layout="constrained")
        xyz = {
            side: np.array(
                [[a[k] for k in ("x", "y", "z")] for a in evidence[side]["atoms"]]
            )
            for side in ("current", "candidate")
        }
        for row, defect in enumerate(defects):
            center = xyz["current"][defect["ring_serials"]].mean(0)
            for col, side in enumerate(("current", "candidate")):
                ax = fig.add_subplot(rows, 2, row * 2 + col + 1, projection="3d")
                points = xyz[side]
                nearby = np.linalg.norm(points - center, axis=1) < 1.1
                bonds = [b for b in evidence[side]["bonds"] if nearby[b].all()]
                ax.add_collection3d(
                    Line3DCollection(
                        points[np.array(bonds)], colors="#aaaaaa", linewidths=0.7
                    )
                )
                ring = defect["ring_serials"] + [defect["ring_serials"][0]]
                ax.plot(*points[ring].T, color="#2166ac", linewidth=2)
                ax.plot(
                    *points[defect["bond_serials"]].T,
                    color="#b2182b" if col == 0 else "#238b45",
                    linewidth=3,
                )
                ax.set(
                    xlim=(center[0] - 0.8, center[0] + 0.8),
                    ylim=(center[1] - 0.8, center[1] + 0.8),
                    zlim=(center[2] - 0.8, center[2] + 0.8),
                    title=f"{side.title()} — original pierced ring {row + 1}",
                )
                ax.set_box_aspect((1, 1, 1))
                ax.view_init(elev=24, azim=-60)
        name = path.name.removesuffix(".json.gz")
        fig.suptitle(
            f"{name}: recorded repair; native {len(defects)} piercings → candidate "
            + str(evidence["candidate"]["diagnostics"]["piercing"]["n_pierced"])
            + "\nBlue: original pierced ring; red/green: same bond in current/candidate"
        )
        fig.savefig(out / (name + ".png"), dpi=160)
        plt.close(fig)
        print(out / (name + ".png"), flush=True)


if __name__ == "__main__":
    main()
