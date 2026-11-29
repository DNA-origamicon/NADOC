"""Summarize measured HC transfer coverage, timings and endpoint equivalence."""

import csv
import gzip
import json
from pathlib import Path

ROOT = Path("workspace/Shared Designs/Corner Studies/HC Lookup")
EVIDENCE = Path(".development-artifacts/hc-corner-lookup")


def main():
    import numpy as np
    from experiments.corner_endpoint_templates import EndpointCloud, compare_endpoints
    from experiments.corner_lookup import tuples

    summary = {
        "scope": "45–90 degrees in 5-degree increments; two representative direction families, 0 and 30 degrees. Additional direction/phase probes are explicitly listed.",
        "timing_scope": "Cold geometry caches in a warm Python process; construction and screening reported separately. Startup, file opening and UI excluded.",
        "physical_validation": "None; no oxDNA or NAMD qualification.",
        "donors": [],
        "benchmarks": {},
    }
    for folder in ("reviews", "platform-reviews"):
        for path in sorted((ROOT / folder).glob("*.json.gz")):
            evidence = json.loads(gzip.decompress(path.read_bytes()))
            representatives = []
            groups = []
            for row in evidence["lookup_templates"]:
                anchor = EndpointCloud(
                    tuples(row["anchor_keys"]), np.array(row["anchors"])
                )
                for index, other in enumerate(representatives):
                    match = compare_endpoints(other, anchor)
                    if match and match["max_nm"] <= 1e-6:
                        groups[index].append(row["labels"])
                        break
                else:
                    representatives.append(anchor)
                    groups.append([row["labels"]])
            summary["donors"].append(
                {
                    "review": str(path.relative_to(ROOT)),
                    "screen": evidence["table_screen"],
                    "endpoint_classes": groups,
                    "independent_replay": evidence["independent_replay"]["status"],
                    "native_contacts": evidence["current"]["diagnostics"]["n_clashes"],
                    "native_ring_piercings": evidence["current"]["diagnostics"][
                        "piercing"
                    ]["n_pierced"],
                    "repair_trials": len(
                        [
                            event
                            for event in evidence["evaluation_events"]
                            if event.get("stage") == "ring-repair"
                        ]
                    ),
                    "max_displacement_nm": evidence["displacement"]["max_nm"],
                }
            )
    rows = []
    for path in sorted(EVIDENCE.glob("*.json")):
        data = json.loads(path.read_text())
        if "cases" not in data:
            continue
        cases = data["cases"]
        summary["benchmarks"][path.name] = data
        for case in cases:
            rows.append(
                {
                    "experiment": path.stem,
                    **{
                        key: case.get(key)
                        for key in (
                            "angle",
                            "direction",
                            "position",
                            "platform",
                            "rings",
                            "coherent_context",
                            "native_seconds",
                            "native_screen_seconds",
                            "lookup_seconds",
                            "lookup_screen_seconds",
                            "matched_pairs",
                            "total_pairs",
                        )
                    },
                    "native_pass": case.get("native_screen", {}).get("passed"),
                    "lookup_pass": case.get("lookup_screen", {}).get("passed"),
                    "error": case.get("error", ""),
                }
            )
    out = EVIDENCE / "summary"
    out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps(summary, indent=2))
    with (out / "timings-and-coverage.csv").open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    baseline = summary["benchmarks"].get("6hb-baseline.json", {}).get("cases", [])
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    for direction, color in ((0, "#2166ac"), (30, "#b2182b")):
        subset = sorted(
            (r for r in baseline if r["direction"] == direction),
            key=lambda r: r["angle"],
        )
        ax.plot(
            [r["angle"] for r in subset],
            [r["native_seconds"] for r in subset],
            "o-",
            color=color,
            label=f"Native, direction {direction}°",
        )
        ax.plot(
            [r["angle"] for r in subset],
            [r["lookup_seconds"] for r in subset],
            "s--",
            color=color,
            label=f"Lookup, direction {direction}°",
        )
    ax.set(
        xlabel="Corner angle (degrees)",
        ylabel="Model construction (seconds)",
        title="HC 6HB: cold geometry caches, warm process; screening excluded",
    )
    ax.legend()
    fig.savefig(out / "6hb-timing.png", dpi=160)
    plt.close(fig)
    platform = (
        summary["benchmarks"].get("platform-extended-table.json", {}).get("cases", [])
    )
    coherent = (
        summary["benchmarks"].get("platform-coherent-table.json", {}).get("cases", [])
    )
    if platform and coherent:
        names, builds, screens = [], [], []
        for direction in (0, 30):
            for title, records, prefix in (
                ("Native", platform, "native"),
                ("Coherent lookup", coherent, "lookup"),
            ):
                subset = [row for row in records if row["direction"] == direction]
                names.append(f"{title}\nDirection {direction}°")
                builds.append(
                    float(np.median([row[prefix + "_seconds"] for row in subset]))
                )
                screens.append(
                    float(
                        np.median([row[prefix + "_screen_seconds"] for row in subset])
                    )
                )
        fig, ax = plt.subplots(figsize=(9, 4), layout="constrained")
        ax.bar(names, builds, color="#2166ac", label="Model construction")
        ax.bar(
            names,
            screens,
            bottom=builds,
            color="#bdbdbd",
            label="Whole-model screening",
        )
        ax.set(
            ylabel="Median stage time (seconds)",
            title="HC platform, 45–90°: cold geometry caches, warm process",
        )
        ax.legend()
        fig.text(
            0.5,
            0.01,
            "Native timing includes five rejected geometries; coherent lookup passes 20/20. Startup/UI excluded.",
            ha="center",
            fontsize=8,
        )
        fig.get_layout_engine().set(rect=(0, 0.065, 1, 0.935))
        fig.savefig(out / "platform-timing.png", dpi=160)
        plt.close(fig)
    print(out)


if __name__ == "__main__":
    main()
