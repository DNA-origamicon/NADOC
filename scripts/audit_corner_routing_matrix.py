"""Re-run historical parameter-only Corner benchmarks through native routing commands."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import signal
from unittest.mock import patch

import orjson

from scripts.audit_corner_routing import run_case


def inventory():
    cases = {}
    for family, root in [
        ("square", ".development-artifacts/corner-lookup"),
        ("hc", ".development-artifacts/hc-corner-lookup"),
        ("hc", ".development-artifacts/hc-radial-18"),
    ]:
        for path in sorted(Path(root).glob("*.json")):
            data = orjson.loads(path.read_bytes())
            rows = data.get("cases") if isinstance(data, dict) else None
            if not isinstance(rows, list):
                continue
            keys = (
                ("rows", "cols", "angle", "position", "direction")
                if family == "square"
                else ("angle", "direction", "position", "platform", "rings")
            )
            for index, row in enumerate(rows):
                if not isinstance(row, dict) or not all(k in row for k in keys):
                    continue
                parameters = {k: row[k] for k in keys}
                if family == "hc":
                    parameters["radial_18"] = row.get("radial_18", False)
                key = family, json.dumps(parameters, sort_keys=True)
                entry = cases.setdefault(
                    key, {"family": family, "parameters": parameters, "evidence": []}
                )
                entry["evidence"].append(
                    {
                        "path": str(path),
                        "case": index,
                        "sha256": sha256(path.read_bytes()).hexdigest(),
                    }
                )
    return list(cases.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    from scripts.benchmark_corner_lookup import build_source
    from experiments.honeycomb_corner_sources import source
    from experiments.honeycomb_radial_sources import RADIAL_18_CELLS
    from backend.api.part_proof_commands import dependencies, execute
    from backend.core.part_history_contract import assess_part_history

    rows = inventory()
    results = json.loads(args.output.read_text())["records"] if args.resume else []
    if any(
        (old["family"], old["parameters"]) != (new["family"], new["parameters"])
        for old, new in zip(results, rows)
    ):
        raise ValueError("Resume inventory differs from recorded parameters")
    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("90-second audit stage limit")),
    )

    def response(*args, **kwargs):
        return {}

    with (
        patch(
            "backend.api.routes_scaffold_routing._design_response_with_geometry",
            response,
        ),
        patch(
            "backend.api.routes_assign_sequences._design_response_with_geometry",
            response,
        ),
        patch("backend.api.crud._design_response_with_geometry", response),
        patch("backend.api.corner_background.ensure", return_value=None),
    ):
        for row in rows[len(results) :]:
            parameters = dict(row["parameters"])
            signal.alarm(90)
            try:
                if row["family"] == "square":
                    design = build_source(**parameters)
                else:
                    radial = parameters.pop("radial_18")
                    design = source(
                        **parameters, cells=RADIAL_18_CELLS if radial else None
                    )
                signal.alarm(90)
                row["source_replay"] = assess_part_history(
                    design, execute=execute, dependencies=dependencies
                )
                signal.alarm(0)
                row["source_sha256"] = sha256(
                    design.model_dump_json().encode()
                ).hexdigest()
                row["helices"] = len(design.helices)
                row["seamed"] = run_case(design, False)
                row["seamless"] = run_case(design, True)
            except Exception as error:
                row["authoring_error"] = str(getattr(error, "detail", error))
            finally:
                signal.alarm(0)
            results.append(row)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(
                    {
                        "inputs": len(rows),
                        "processed": len(results),
                        "records": results,
                    },
                    indent=2,
                    default=str,
                )
            )
            print(
                f"{len(results)}/{len(rows)} {row['family']} {parameters}: "
                + json.dumps(
                    {
                        k: {s: v.get("status") for s, v in row[k].items()}
                        for k in ("seamed", "seamless")
                        if k in row
                    }
                ),
                flush=True,
            )


if __name__ == "__main__":
    main()
