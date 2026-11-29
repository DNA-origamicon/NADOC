"""Run public Autoscaffold/Autostaple on isolated copies of every shared Corner source.

Only JSON evidence is saved. Original parts and molecular review archives are
read-only; no routed structures are published by this audit.
"""

import argparse
from collections import Counter
from hashlib import sha256
import gzip
import json
from pathlib import Path
import signal
from time import monotonic
from unittest.mock import patch

ROOT = Path("workspace/Shared Designs/Corner Studies")


def inventory():
    return [*sorted(ROOT.rglob("*.nadoc")), *sorted(ROOT.rglob("*.json.gz"))]


def read_source(path):
    import orjson

    if path.suffix == ".nadoc":
        return path.read_bytes(), None
    data = orjson.loads(gzip.decompress(path.read_bytes()))
    if isinstance(data.get("current_design"), dict):
        return orjson.dumps(data["current_design"]), "current_design"
    return None, None


def occupied(design):
    return Counter(
        (d.helix_id, bp, d.direction.value)
        for s in design.strands
        for d in s.domains
        for bp in range(min(d.start_bp, d.end_bp), max(d.start_bp, d.end_bp) + 1)
    )


def metrics(design, before):
    from backend.core.validator import validate_design
    from backend.core.corner_seam_placement import corner_insert_links

    old, new = occupied(before), occupied(design)
    links = {l.id: l.model_dump() for l in corner_insert_links(design)}
    lost = [
        l.id for l in corner_insert_links(before) if links.get(l.id) != l.model_dump()
    ]
    errors = [r.message for r in validate_design(design).results if not r.ok]
    return {
        "scaffold_strands": sum(s.is_scaffold for s in design.strands),
        "staple_strands": sum(not s.is_scaffold for s in design.strands),
        "missing_occupied_sites": sum((old - new).values()),
        "added_occupied_sites": sum((new - old).values()),
        "changed_corner_seams": len(lost),
        "validation_errors": errors,
        "feature_count": len(design.feature_log),
    }


def run_case(design, seamless):
    from backend.api import headless_build as hb, state
    from backend.api.routes_assign_sequences import (
        full_autostaple_endpoint,
        _FullAutostapleBody,
    )
    from backend.api.part_proof_commands import dependencies, execute
    from backend.core.part_history_contract import assess_part_history

    result = {}
    with hb.scratch_session(design.lattice_type):
        state.set_design(design.model_copy(deep=True))
        for name, operation in [
            ("autoscaffold", lambda: hb.auto_scaffold(seamless=seamless)),
            ("autostaple", lambda: full_autostaple_endpoint(_FullAutostapleBody())),
        ]:
            start = monotonic()
            before = state.get_or_404().model_copy(deep=True)
            signal.alarm(90)
            try:
                response = operation()
                after = state.get_or_404()
                measured = metrics(after, before)
                result[name] = {
                    "status": "passed"
                    if not (
                        measured["validation_errors"]
                        or measured["missing_occupied_sites"]
                        or measured["changed_corner_seams"]
                    )
                    else "issues",
                    **measured,
                }
                if (
                    name == "autoscaffold"
                    and measured["scaffold_strands"] != 1
                    and result[name]["status"] == "passed"
                ):
                    result[name]["status"] = "multiple-scaffolds"
                if isinstance(response, dict):
                    result[name]["report"] = response.get("full_autostaple", {})
            except Exception as error:
                result[name] = {
                    "status": "failed",
                    "error": str(getattr(error, "detail", error)),
                    "exception": type(error).__name__,
                }
                # Failure is checked for atomicity, never silently reset.
                result[name]["unchanged_on_failure"] = (
                    state.get_or_404().model_dump() == before.model_dump()
                )
            finally:
                signal.alarm(0)
            result[name]["seconds"] = round(monotonic() - start, 3)
        result["autostaple"]["input"] = (
            "autoscaffold result"
            if result["autoscaffold"]["status"] != "failed"
            else "original (Autoscaffold failed)"
        )
        if any(row["status"] != "failed" for row in result.values()):
            signal.alarm(90)
            try:
                proof = assess_part_history(
                    state.get_or_404(), execute=execute, dependencies=dependencies
                )
                result["replay"] = proof
            except Exception as error:
                result["replay"] = {"status": "failed", "error": str(error)}
            finally:
                signal.alarm(0)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    from backend.core.models import Design

    # UI response drawing is unrelated to routing; the real recording commands
    # and validators still run. Never launch background geometry jobs in an audit.
    def response(design, report, *a, **kw):
        return {}

    signal.signal(
        signal.SIGALRM,
        lambda *_: (_ for _ in ()).throw(TimeoutError("90-second audit stage limit")),
    )
    records, seen = [], {}
    inputs = inventory()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with (
        patch(
            "backend.api.routes_scaffold_routing._design_response_with_geometry",
            response,
        ),
        patch(
            "backend.api.routes_assign_sequences._design_response_with_geometry",
            response,
        ),
        patch("backend.api.corner_background.ensure", return_value=None),
    ):
        for path in inputs:
            raw, member = read_source(path)
            if raw is None:
                continue
            path = str(path)
            row = {
                "path": path,
                "member": member,
                "file_sha256": sha256(Path(path).read_bytes()).hexdigest(),
            }
            try:
                design = Design.model_validate_json(raw)
                identity = sha256(design.model_dump_json().encode()).hexdigest()
                row["design_sha256"] = identity
                if identity in seen:
                    row["same_design_as"] = seen[identity]
                else:
                    seen[identity] = path
                    row["lattice"] = design.lattice_type.value
                    row["helices"] = len(design.helices)
                    row["seamed"] = run_case(design, False)
                    row["seamless"] = run_case(design, True)
            except Exception as error:
                row["load_error"] = str(error)
            records.append(row)
            args.output.write_text(
                json.dumps(
                    {
                        "inputs": len(inputs),
                        "processed": len(records),
                        "records": records,
                    },
                    indent=2,
                    default=str,
                )
            )
            print(
                f"{len(records)}/{len(inputs)} {path}: "
                + (
                    json.dumps(
                        {
                            k: {s: v.get("status") for s, v in row[k].items()}
                            for k in ("seamed", "seamless")
                            if k in row
                        }
                    )
                    or "duplicate/load error"
                ),
                flush=True,
            )
            if args.limit and len(records) >= args.limit:
                break


if __name__ == "__main__":
    main()
