"""Shared-frame review from sealed representative-consolidation evidence."""

import argparse, json, gzip, sys, os, subprocess, importlib.util
from pathlib import Path
import numpy as np


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--max-cases", type=int, default=6)
    a = p.parse_args()
    if os.environ.get("NADOC_VALIDATION_SCOPE") != "1":
        return subprocess.call(
            ["scripts/validation_guard.sh", sys.executable, __file__, *sys.argv[1:]]
        )
    root = a.root.resolve()
    m = json.loads((root / "manifest.json").read_text())
    summary = json.loads((root / "summary.json").read_text())
    sys.path.insert(0, m["frozen"])
    from scripts.render_corner_warm_start import plot

    spec = importlib.util.spec_from_file_location(
        "continuity_review", Path(__file__).with_name("report_corner_continuity.py")
    )
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    body = [
        "<h1>Shared representatives at fixed position and angle</h1>",
        f"<p>{m['label']}</p>",
        "<p>Classes have identical ordered endpoint and fit chemistry keys. All substitutions in a configuration are tested together in every recorded affected context. Originals remain for incompatible classes or rejected candidates. This is not certification of unseen designs.</p>",
        f"<p>Stored conformations removed: {summary['removed_conformers']}. Package bytes saved: {summary['saved_bytes']}.</p>",
        "<table><tr><th>Configuration</th><th>Before</th><th>After</th><th>Endpoint classes</th><th>Refitted representatives</th></tr>",
    ]
    for row in summary["configurations"]:
        body.append(
            f"<tr><td>{row['configuration']}</td><td>{row['before']}</td><td>{row['after']}</td><td>{row['endpoint_classes']}</td><td>{row['refitted_representatives']}</td></tr>"
        )
    body.append("</table>")
    illustrated = []
    for key in (
        lambda r: r["removed_conformers"],
        lambda r: r["refitted_representatives"],
        lambda r: r["after"] - r["endpoint_classes"],
    ):
        for family in ("hc", "square"):
            candidates = [
                r
                for r in summary["configurations"]
                if r["configuration"].startswith(family + "-")
                and r["removed_conformers"]
                and r["configuration"] not in illustrated
            ]
            if candidates:
                illustrated.append(max(candidates, key=key)["configuration"])
    illustrated = illustrated[: max(0, a.max_cases)]
    for s in m["plan"]:
        if s["name"] not in illustrated:
            continue
        folder = root / "cases" / s["name"]
        r = json.loads((folder / "report.json").read_text())
        candidates = [(i, c) for i, c in enumerate(r["contexts"]) if c["changed_atoms"]]
        if not candidates:
            continue
        n, c = max(candidates, key=lambda p: len(p[1]["changed_atoms"]))
        path, stage = c["key"].rsplit("/", 1)
        size = "small" if stage.startswith("small") else "large"
        with gzip.open(Path(path) / (size + "-atoms.json.gz"), "rt") as f:
            atoms = json.load(f)
        with np.load(folder / "coordinates.npz") as z:
            xyz = [z[f"context-{n}-baseline"], z[f"context-{n}-final"]]
        plot(
            folder / "whole.png",
            xyz,
            atoms["bonds"],
            atoms["atoms"],
            s["name"],
            titles=[
                "Stored solutions",
                "Shared representatives",
                "Displacement overlay",
            ],
        )
        delta = np.linalg.norm(xyz[1] - xyz[0], axis=1)
        template = max(
            c["baseline"]["templates"],
            key=lambda t: float(delta[t["atom_serials"]].max()),
        )
        helper.closeup(
            folder / "seam.png",
            xyz,
            atoms["bonds"],
            template["atom_serials"],
            s["name"] + " helices " + str(template["helix_labels"]),
        )
        body += [
            f"<h2>{s['name']}</h2>",
            f'<p>Context: {stage}. <a href="cases/{s["name"]}/report.json">All trial verdicts and per-junction bond deltas</a> · <a href="cases/{s["name"]}/replay.json">Exact replay</a></p>',
            f'<img src="cases/{s["name"]}/whole.png"><img src="cases/{s["name"]}/seam.png">',
        ]
    (root / "review.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>Corner representatives</title><style>body{font:16px system-ui;margin:30px;max-width:1400px}img{width:100%}td,th{padding:8px;border:1px solid #aaa}table{border-collapse:collapse}</style>'
        + "\n".join(body)
    )
    print("review", root / "review.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
