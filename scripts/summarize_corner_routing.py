"""Tabular routing audit evidence; successful API execution is not routing completion."""

import csv
import json
from collections import Counter
from pathlib import Path

ROOT = Path(".development-artifacts/corner-routing-audit")


def main():
    saved = json.loads((ROOT / "results.json").read_text())
    matrix = json.loads((ROOT / "matrix.json").read_text())
    assert (
        saved["inputs"] == saved["processed"]
        and matrix["inputs"] == matrix["processed"]
    )
    flat = []
    for batch, data in [("stored", saved), ("benchmark", matrix)]:
        by_path = {r.get("path"): r for r in data["records"]}
        for original in data["records"]:
            row = (
                by_path[original["same_design_as"]]
                if "same_design_as" in original
                else original
            )
            label = (
                original.get("path")
                or f"{row['family']} {json.dumps(row['parameters'], sort_keys=True)}"
            )
            for mode in ["seamed", "seamless"]:
                result = row.get(mode, {})
                scaffold, staple = (
                    result.get("autoscaffold", {}),
                    result.get("autostaple", {}),
                )
                report = staple.get("report", {})
                locked = report.get("precursors", {}).get("locked_strand_count")
                all_locked = (
                    locked is not None
                    and locked == staple.get("staple_strands")
                    and locked > 0
                )
                flat.append(
                    {
                        "design": label,
                        "batch": batch,
                        "alias": bool(original.get("same_design_as")),
                        "saved_part": original.get("member") is None
                        if batch == "stored"
                        else False,
                        "mode": mode,
                        "autoscaffold": scaffold.get("status", "not-run"),
                        "scaffold_strands": scaffold.get("scaffold_strands", ""),
                        "autoscaffold_seconds": scaffold.get("seconds", ""),
                        "autostaple_seconds": staple.get("seconds", ""),
                        "autostaple_command": staple.get("status", "not-run"),
                        "all_staples_protected": all_locked,
                        "locked_staples": locked,
                        "new_staple_crossovers": report.get("auto_crossover", {}).get(
                            "placed"
                        ),
                        "replay": result.get("replay", {}).get("status", ""),
                        "error": scaffold.get("error")
                        or staple.get("error")
                        or row.get("load_error")
                        or row.get("authoring_error")
                        or "",
                    }
                )
    with (ROOT / "routing-results.csv").open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(flat[0]))
        writer.writeheader()
        writer.writerows(flat)
    lines = [
        "CORNER ROUTING AUDIT",
        "",
        "Public native Autoscaffold (both modes), then Full Autostaple (default M13mp18).",
        "Autostaple is attempted on the unchanged original when Autoscaffold fails.",
        "All copies are isolated. No routed structures or modified original files are published.",
        "Checks: native validation, occupied-site preservation, unchanged corner seam records, independent feature replay.",
        "Scoring coverage does not certify automatic routing or geometry.",
        "",
        f"Stored inventory: {saved['processed']} inputs (58 parts + 157 review sources); exact duplicate designs are aliased.",
        f"Reconstructed benchmark parameter cases: {matrix['processed']} (native commands; current provider, historical parameters).",
        "",
    ]
    for group, predicate in [
        (
            "Saved parts (includes unbent platform control)",
            lambda r: r["batch"] == "stored" and r["saved_part"],
        ),
        (
            "Unique archived source designs",
            lambda r: r["batch"] == "stored" and not r["saved_part"] and not r["alias"],
        ),
        ("Historical benchmark parameters", lambda r: r["batch"] == "benchmark"),
    ]:
        lines.append(group)
        for mode in ["seamed", "seamless"]:
            rows = [r for r in flat if predicate(r) and r["mode"] == mode]
            lines.append(
                f"  {mode}: Autoscaffold {dict(Counter(r['autoscaffold'] for r in rows))}; Autostaple command {dict(Counter(r['autostaple_command'] for r in rows))}; all staples protected {sum(r['all_staples_protected'] for r in rows)}."
            )
        lines.append("")
    lines += [
        "Interpretation",
        "Seamed routing protects entire scaffold strands containing forced-ligation anchors; it can complete while leaving multiple scaffold strands.",
        "Seamless routing is rejected when it would change a protected forced ligation. Rejected commands retain the original design.",
        "Full Autostaple locks staples touching forced ligations: they are not linearized, nicked, merged or woven by new crossovers.",
        "Thus a successful command with all staples protected is not a newly completed staple routing.",
        "No whole-model physical validation or simulation is claimed by this routing audit.",
        "",
        "Seamed command failures and authoring failures (full identifiers and both modes in routing-results.csv):",
    ]
    for row in flat:
        if (
            row["mode"] == "seamed"
            and row["autoscaffold"] in ("failed", "not-run")
            and not row["alias"]
        ):
            lines.append(f"  {row['design']}: {row['error']}")
    lines += ['', 'Routing timeouts (90-second per-stage budget):']
    for row in flat:
        if 'audit stage limit' in row['error']:
            lines.append(f"  {row['design']} [{row['mode']}]: {row['autoscaffold_seconds']} seconds")
    (ROOT / "report.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:24]))


if __name__ == "__main__":
    main()
