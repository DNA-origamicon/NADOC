"""Inspect native HC donor sources, then publish through the mandatory guard.

Read-only evaluation journals carry the actual native feature histories; candidate
coordinates are never attached to the authored part.
"""

import argparse
from contextlib import contextmanager
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile

ROOT = Path("workspace/Shared Designs/Corner Studies/HC Lookup")


@contextmanager
def stable_snapshot_compression():
    """Keep native snapshot payloads reproducible across inspection/publication."""
    from unittest.mock import patch

    compress = gzip.compress

    def stable_compress(data, *args, **kwargs):
        kwargs.setdefault("mtime", 0)
        return compress(data, *args, **kwargs)

    with patch("gzip.compress", side_effect=stable_compress):
        yield


@stable_snapshot_compression()
def publication_revision(design, folder, stage):
    """Finish native Save As with portable revision evidence in disposable storage."""
    if not design.loadouts:
        return design
    from datetime import datetime, timezone
    import socket
    from unittest.mock import patch
    from backend.core.project_revisions import refresh_active_revision

    path = folder / "save-as-revision.json"
    source_hash = sha256(design.model_dump_json().encode()).hexdigest()
    if not path.exists():
        if stage != "inspect":
            raise ValueError("Inspect the complete native Save As revision first")
        record = {"input_sha256": source_hash,
                  "created_at": datetime.now(timezone.utc).isoformat(),
                  "created_by": socket.gethostname()}
        with path.open("x") as stream:
            json.dump(record, stream, indent=2)
    record = json.loads(path.read_text())
    assert record["input_sha256"] == source_hash
    with tempfile.TemporaryDirectory(prefix="nadoc-hc-save-as-") as scratch, patch(
        "backend.core.project_revisions.datetime"
    ) as clock, patch("backend.core.project_revisions.socket.gethostname", return_value=record["created_by"]):
        clock.now.return_value = datetime.fromisoformat(record["created_at"])
        saved = refresh_active_revision(Path(scratch), design)
    assert saved.feature_log == design.feature_log
    assert saved.document_history == design.document_history
    return saved


def publication_provenance(design, review_path, folder, stage):
    """Record repository/input provenance through the native metadata command."""
    import subprocess
    from unittest.mock import patch
    from backend.api import headless_build as hb, state
    from backend.api.crud import MetadataUpdateRequest, update_metadata

    record_path = folder / "publication-provenance.json"
    review_hash = sha256(review_path.read_bytes()).hexdigest()
    if not record_path.exists():
        if stage != "inspect":
            raise ValueError("Inspect recorded provenance before publication")
        evidence = json.loads(gzip.decompress(review_path.read_bytes()))
        record = {
            "design_git_commit": None,
            "design_git_status": "new task artifact; not committed",
            "nadoc_git_commit": subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            "nadoc_worktree_dirty": bool(
                subprocess.check_output(
                    ["git", "status", "--porcelain"], text=True
                ).strip()
            ),
            "provider_sha256": evidence["review_feature_log"][0][
                "implementation_sha256"
            ],
            "generator": "scripts.prepare_honeycomb_corner_lookup + native Corner commands",
            "review": str(review_path),
            "review_sha256": review_hash,
            "construction_input_sha256": evidence["review_feature_log"][0][
                "source_sha256"
            ],
            "corner_parameters": dict(design.feature_log[-1].params),
        }
        with record_path.open("x") as stream:
            json.dump(record, stream, indent=2)
    record = json.loads(record_path.read_text())
    assert record["review_sha256"] == review_hash
    description = (
        (design.metadata.description or "")
        + "\nHC study generation provenance:\n"
        + json.dumps(record, sort_keys=True)
    )
    with (
        hb.scratch_session(design.lattice_type),
        patch("backend.api.crud._design_response", return_value={}),
    ):
        state.set_design(design.model_copy(deep=True))
        update_metadata(MetadataUpdateRequest(description=description))
        updated = state.get_or_404().model_copy(deep=True)
    assert updated.feature_log == design.feature_log
    assert updated.document_history[-1].kind == "document-metadata"
    return updated


@stable_snapshot_compression()
def publication_identity(design, target, folder, stage):
    """Use native Save As identity semantics without changing construction history.

    Capture the nondeterministic document UUID/signoff so inspection and guarded
    publication operate on the same exact document. This is a file operation,
    not a synthetic molecular feature or a replacement construction root.
    """
    from datetime import datetime
    from unittest.mock import patch
    from uuid import UUID
    from backend.api.part_save_identity import prepare_part_save_identity

    destination = str(target.relative_to(Path("workspace")))
    record_path = folder / "save-as-identity.json"
    source_hash = sha256(design.model_dump_json().encode()).hexdigest()
    if not record_path.exists():
        if stage != "inspect":
            raise ValueError("Inspect the exact Save As identity before publication")
        saved, disposition, previous = prepare_part_save_identity(design, destination)
        record = {
            "operation": "File / Save As",
            "destination": destination,
            "source_sha256": source_hash,
            "source_document_id": design.id,
            "document_id": saved.id,
            "confirmed_at": saved.metadata.identity_confirmed_at,
            "disposition": disposition,
            "previous_path": previous,
        }
        with record_path.open("x") as stream:
            json.dump(record, stream, indent=2)
    record = json.loads(record_path.read_text())
    assert record["source_sha256"] == source_hash
    assert record["destination"] == destination
    with (
        patch(
            "backend.core.design_identity.uuid.uuid4",
            return_value=UUID(record["document_id"]),
        ),
        patch("backend.core.design_identity.datetime") as clock,
    ):
        clock.now.return_value = datetime.fromisoformat(record["confirmed_at"])
        saved, disposition, previous = prepare_part_save_identity(design, destination)
    assert disposition == record["disposition"] == "save_as"
    assert previous == record["previous_path"]
    assert saved.id != design.id
    assert saved.feature_log == design.feature_log
    return saved


def run(stage, platform=False, reuse_plots=False):
    from backend.core.models import Design
    from scripts.agent_structure_guard import audit, publish
    from scripts.agent_bond_review import bond_report
    from backend.core.corner_seam_placement import corner_insert_links
    from backend.api.corner_fit_review import implementation_digest
    import numpy as np
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Line3DCollection

    results = []
    for path in sorted(
        (ROOT / ("platform-reviews" if platform else "reviews")).glob("*.json.gz")
    ):
        e = json.loads(gzip.decompress(path.read_bytes()))
        assert e["review_feature_log"][0]["implementation_sha256"] == implementation_digest()
        d = Design.model_validate(e["current_design"])
        key = path.name.removesuffix(".json.gz")
        folder = ROOT / ("platform-part-reviews" if platform else "part-reviews") / key
        folder.mkdir(parents=True, exist_ok=True)
        target = ROOT / ("Platform Parts" if platform else "Parts") / (key + ".nadoc")
        target.parent.mkdir(parents=True, exist_ok=True)
        if platform:
            d = publication_identity(d, target, folder, stage)
        d = publication_provenance(d, path, folder, stage)
        d = publication_revision(d, folder, stage)
        diagnostics = e["current"]["diagnostics"]
        if stage == "publish" and (
            diagnostics["n_clashes"] or diagnostics["piercing"]["n_pierced"]
        ):
            results.append(
                {
                    "source_review": str(path.relative_to(ROOT)),
                    "status": "withheld-native-geometry",
                    "native_contacts": diagnostics["n_clashes"],
                    "native_ring_piercings": diagnostics["piercing"]["n_pierced"],
                    "note": "Repaired coordinates remain in the isolated recorded review; no atomistic override attached to a part.",
                }
            )
            print("WITHHELD NATIVE DEFECT", key, flush=True)
            continue
        if stage == "inspect":
            report = bond_report(d)
            (folder / "bond-report.json").write_text(json.dumps(report, indent=2))
            labels = {
                h.id: h.label if h.label is not None else i
                for i, h in enumerate(d.helices)
            }
            links = corner_insert_links(d)
            census = {
                "source_review": str(path.relative_to(ROOT)),
                "connections": [
                    {
                        "from_label": labels[l.three_prime_helix_id],
                        "to_label": labels[l.five_prime_helix_id],
                        "from_bp": l.three_prime_bp,
                        "to_bp": l.five_prime_bp,
                        "insert_length": len(l.extra_bases),
                    }
                    for l in links
                ],
                "deformations": [v.model_dump(mode="json") for v in d.deformations],
            }
            (folder / "junction-census.json").write_text(json.dumps(census, indent=2))
            if reuse_plots:
                if not (folder / "native-inspection.png").is_file():
                    raise ValueError("Native inspection plot is missing")
                # publication_provenance verifies the immutable review bytes;
                # only document ownership/metadata changed in this refresh.
                print("REFRESHED REPORT", key, flush=True)
                continue
            atoms = e["current"]["atoms"]
            xyz = np.array([[a[k] for k in ("x", "y", "z")] for a in atoms])
            fig = plt.figure(figsize=(12, 5), layout="constrained")
            for panel, zoom in enumerate((False, True), 1):
                ax = fig.add_subplot(1, 2, panel, projection="3d")
                segments = []
                colors = []
                for i, j in e["current"]["bonds"]:
                    a, b = atoms[i], atoms[j]
                    seam = a.get("crossover_id") or b.get("crossover_id")
                    if zoom and not seam:
                        continue
                    if (
                        not zoom
                        and not seam
                        and a["name"] != "O5'"
                        and b["name"] != "O5'"
                    ):
                        continue
                    segments.append(xyz[[i, j]])
                    colors.append("#287db2" if seam else "#999999")
                ax.add_collection3d(
                    Line3DCollection(segments, colors=colors, linewidths=0.6)
                )
                pts = np.concatenate(segments)
                lo, hi = pts.min(0), pts.max(0)
                c = (lo + hi) / 2
                s = max(hi - lo) * 0.55
                ax.set(
                    xlim=(c[0] - s, c[0] + s),
                    ylim=(c[1] - s, c[1] + s),
                    zlim=(c[2] - s, c[2] + s),
                )
                ax.set_box_aspect((1, 1, 1))
                ax.view_init(elev=24, azim=-60)
            fig.suptitle(key + " — native source")
            fig.savefig(folder / "native-inspection.png", dpi=140)
            plt.close(fig)
            print(
                "INSPECT",
                key,
                e["current"]["diagnostics"]["n_clashes"],
                e["current"]["diagnostics"]["piercing"]["n_pierced"],
                flush=True,
            )
        else:
            receipt = folder / "publication-review.json"
            if target.exists():
                if (
                    Design.model_validate_json(target.read_text()).model_dump_json()
                    != d.model_dump_json()
                ):
                    previous_audit = ROOT / (
                        "platform-parts-audit.json" if platform else "parts-audit.json"
                    )
                    previous = next(
                        (
                            row
                            for row in json.loads(previous_audit.read_text())
                            if row.get("file") == str(target.relative_to(ROOT))
                        ),
                        None,
                    )
                    if (
                        previous is None
                        or sha256(target.read_bytes()).hexdigest() != previous["sha256"]
                    ):
                        raise ValueError("Existing source changed outside this task")
                    result = publish(
                        d,
                        target,
                        expected_existing_sha256=previous["sha256"],
                        bond_review=receipt,
                    )
                else:
                    result = audit(d, bond_review=receipt)
            else:
                result = publish(d, target, bond_review=receipt)
            reopened = audit(
                Design.model_validate_json(target.read_text()), bond_review=receipt
            )
            results.append(
                {
                    "file": str(target.relative_to(ROOT)),
                    "source_review": str(path.relative_to(ROOT)),
                    "sha256": sha256(target.read_bytes()).hexdigest(),
                    "publication": result,
                    "reopened_audit": reopened,
                }
            )
            print("PUBLISHED AND REPLAYED", key, flush=True)
    if stage == "publish":
        (
            ROOT / ("platform-parts-audit.json" if platform else "parts-audit.json")
        ).write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["inspect", "publish"])
    p.add_argument("--platform", action="store_true")
    p.add_argument("--radial-18", action="store_true")
    p.add_argument("--reuse-plots", action="store_true", help="Refresh reports for unchanged, already-inspected immutable review geometry")
    args = p.parse_args()
    if args.radial_18:
        if args.platform:
            p.error("--radial-18 cannot be combined with --platform")
        ROOT = ROOT.parent / "HC Radial 18HB"
    with tempfile.TemporaryDirectory(prefix="nadoc-hc-publication-") as scratch:
        os.environ.update(
            NADOC_WORKSPACE=str(Path(scratch) / "workspace"),
            NADOC_DISPLAY_CACHE_DIR=str(Path(scratch) / "cache"),
            NADOC_DISABLE_SESSION_CACHE="1",
            NADOC_CORNER_WORKER="1",
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
        )
        print("Scratch:", scratch, flush=True)
        run(args.stage, args.platform, args.reuse_plots)
    assert not Path(scratch).exists()
