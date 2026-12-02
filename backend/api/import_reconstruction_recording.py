"""Import option "Reconstruct features for NADOC": rebuild an import from native features.

The ordinary importer output is the target. The rebuilt part is constructed in a
private scratch session from ordinary editor operations, then accepted only if it
reproduces the target (topology, native overhangs, geometry up to the import's
recentring translation), passes the import bond review gate, and its history is
verified by independent replay. Nothing is published unless every check passes;
callers keep the ordinary import on refusal and report why.
"""
from __future__ import annotations

from backend.core.import_reconstruction import (
    ReconstructionRefused,
    compile_reconstruction,
    geometry_offset,
    identity_maps,
    nucleotide_positions,
    renamed,
    source_digest,
    topology_differences,
    track_notes,
)

EXTENSION_BATCH = 256


def _cluster_key(cluster):
    return (cluster.name, tuple(sorted(cluster.helix_ids or ())),
            tuple(sorted((d.strand_id, d.domain_index) for d in cluster.domain_ids or ())))


def _authored_clusters(design):
    return [c for c in design.cluster_transforms if not c.is_default]


def _record_after_construction(rebuilt, target, extension_entries):
    """Record terminal extensions and the importer's detected groupings as ordinary features."""
    from backend.api import headless_build as author
    from backend.api import state
    from backend.api.feature_recording import record_feature
    from backend.api.part_extension_commands import UPSERT_VERSION
    from backend.api.part_extension_commands import build as build_extensions

    clusters = _authored_clusters(target)
    posed = [c.name for c in clusters if any(c.translation) or list(c.rotation) != [0, 0, 0, 1]]
    if posed:
        raise ReconstructionRefused(f"{len(posed)} posed imported clusters need a recorded relaxation first",
                                    code="reconstruction_unsupported")
    if not clusters and not extension_entries:
        return rebuilt
    with author.scratch_session():
        state.load_design(rebuilt)
        for start in range(0, len(extension_entries), EXTENSION_BATCH):
            params = {"_proof_version": UPSERT_VERSION, "entries": extension_entries[start:start + EXTENSION_BATCH]}
            with state._lock:
                record_feature(state._session(), "extension-upsert", "Edit terminal extensions", params,
                               lambda source, p=params: build_extensions("extension-upsert", source, p))
        for cluster in clusters:
            author.add_cluster(cluster.name, cluster.helix_ids,
                               domain_ids=[ref.model_dump(mode="json") for ref in cluster.domain_ids or ()])
        return state.get_or_404().model_copy(deep=True)


def reconstruct(target, raw, *, name, source_label, construct=None):
    """Return (rebuilt design, receipt) or raise ReconstructionRefused. Pure w.r.t. live sessions."""
    from backend.api.part_proof_commands import dependencies, execute
    from backend.core.design_geometry import _geometry_for_design
    from backend.core.part_history_contract import assess_part_history

    if construct is None:
        from tools.design_archive.recorded_authoring import construct
    from experiments.recorded_review_process import ProcessRequired

    digest = source_digest(raw)
    maps = identity_maps(target, digest)
    recipe = compile_reconstruction(target, name=name, source_sha256=digest, source_label=source_label, maps=maps)
    target = renamed(target, maps)  # every comparison below is in native identities
    try:
        rebuilt = construct(recipe)
        rebuilt = _record_after_construction(rebuilt, target, recipe["extension_entries"])
    except ProcessRequired as error:
        raise ReconstructionRefused(str(error)[:1000], code="reconstruction_construction_failed") from error
    except Exception as error:  # A native command or the publication guard refused: report, never publish.
        if "DESIGN_BOND_REVIEW_REQUIRED" in str(error):
            raise ReconstructionRefused(
                "More than 20% of the rebuilt backbone or interhelix junction bonds are forced ligations or "
                "stretched; a bond review is required before a reconstruction can be accepted",
                code="reconstruction_bond_review_required") from error
        raise ReconstructionRefused(f"A native operation refused the reconstruction: {str(getattr(error, 'detail', error))[:1000]}",
                                    code="reconstruction_construction_failed") from error
    differences = topology_differences(target, rebuilt)
    if differences:
        raise ReconstructionRefused("The rebuilt part does not match the import", code="reconstruction_mismatch",
                                    items=differences)
    expected = sorted(_cluster_key(c) for c in _authored_clusters(target))
    if sorted(_cluster_key(c) for c in _authored_clusters(rebuilt)) != expected:
        raise ReconstructionRefused("Rebuilt clusters do not match the import", code="reconstruction_mismatch",
                                    items=["clusters"])
    notes = track_notes(target, rebuilt)
    positions = nucleotide_positions(_geometry_for_design)
    offset, residual = geometry_offset(positions(target), positions(rebuilt))
    if any(abs(v) > 1e-9 for v in offset):
        notes.append("Rebuilt in native lattice coordinates; the importer's recentring translation "
                     f"({offset[0]:.2f}, {offset[1]:.2f}, {offset[2]:.2f}) nm is not applied")
    proof = assess_part_history(rebuilt, execute=execute, dependencies=dependencies)
    if proof["status"] != "verified" or not proof.get("native_editable"):
        raise ReconstructionRefused("The rebuilt history did not pass independent replay",
                                    code="reconstruction_proof_failed")
    receipt = {"status": "reconstructed", "source": {"label": source_label, "sha256": digest},
               "operations": len(recipe["operations"]) + -(-len(recipe["extension_entries"]) // EXTENSION_BATCH),
               "features": len(rebuilt.feature_log),
               "notes": notes, "geometry_residual_nm": residual,
               "proof": {"status": proof["status"], "checked_commands": proof["checked_commands"]}}
    return rebuilt, receipt


def refusal(error):
    issue = error.as_issue() if isinstance(error, ReconstructionRefused) else {"code": "reconstruction_failed",
                                                                                "detail": str(error)[:1000]}
    return {"status": "refused", **issue}


def reconstructed_import(run_plain, body, *, source_label):
    """Route helper: ordinary import as the target, then publish the verified rebuild.

    ``run_plain`` is the ordinary import route function; it loads the target into
    this document's session exactly as a plain import would. On refusal that
    ordinary import stays (re-run with relaxation when requested) and the
    response explains why reconstruction was not used.
    """
    from backend.api import state
    from backend.api.crud import _design_response
    from backend.api.import_bond_review import assess_import_bonds, attach_import_review
    from backend.api.part_import_relaxation import prepare as prepare_relaxation
    from backend.core.validator import validate_design

    plain = run_plain(body.model_copy(update={"reconstruct": False, "relax_origami": False}))
    target = state.get_or_404().model_copy(deep=True)
    try:
        rebuilt, receipt = reconstruct(target, body.content.encode("utf-8"),
                                       name=target.metadata.name or "Imported design", source_label=source_label)
    except ReconstructionRefused as error:
        response = run_plain(body.model_copy(update={"reconstruct": False})) if body.relax_origami else plain
        response["reconstruction"] = refusal(error)
        return response
    rebuilt, relaxation = prepare_relaxation(rebuilt, enabled=body.relax_origami)
    bond_review = assess_import_bonds(rebuilt)
    state.load_design(rebuilt)
    response = _design_response(rebuilt, validate_design(rebuilt), full_feature_log=True)
    attach_import_review(response, bond_review)
    warnings = list(plain.get("import_warnings") or [])
    if relaxation is not None:
        response["relaxation"] = relaxation
        if relaxation["status"] == "skipped":
            warnings.append("Automatic relaxation skipped: " + relaxation["message"])
    if warnings:
        response["import_warnings"] = warnings
    response["reconstruction"] = receipt
    response["import_history"] = {"status": "verified", "native_editable": True}
    response["revision"] = state.revision()
    return response
