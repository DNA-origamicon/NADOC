"""Reconstruct an imported lattice design as ordinary recorded NADOC editor features.

The existing caDNAno/scadnano importers remain the parsers: their output is the
*target*. This module compiles that target's directed topology into the same
ordinary editor operations a user would perform (add helix at cell, add
loop/skip, draw domains, place crossovers, forced ligations, assign sequences)
and accepts the result only when the rebuilt part reproduces the target:

* identical helices (cell, loop/skips; rebuilt tracks cover the imported ones),
* identical strands (type, ordered directed domains, sequence, color, name),
* identical crossover / forced-ligation junctions and their extra bases,
* identical native overhangs (re-detected by the same native editor rules),
* identical per-nucleotide geometry up to one rigid translation (the import
  recentring is presentation, so the translation is reported, never hidden).

Nothing is captured from the target as an import root, and nothing is guessed:
every target property without a native editor operation is listed and the
reconstruction is refused. The construction executor is injected.
"""
from __future__ import annotations

import hashlib
import re
from itertools import pairwise
from uuid import NAMESPACE_URL, uuid5

from backend.core.part_command_errors import CommandContractError

GEOMETRY_TOLERANCE_NM = 1e-4
MAX_OPERATIONS = 3_800


class ReconstructionRefused(CommandContractError):
    """The import cannot be rebuilt from native features; the caller falls back or reports."""

    def __init__(self, detail, *, code="reconstruction_refused", items=None):
        super().__init__(detail, code=code)
        self.items = list(items or [])[:50]

    def as_issue(self):
        issue = super().as_issue()
        if self.items:
            issue["items"] = self.items
        return issue


def _direction(domain):
    return getattr(domain.direction, "value", domain.direction)


# ── scope ─────────────────────────────────────────────────────────────────────

def unsupported_features(target):
    """Target properties that no admitted editor operation reproduces (empty = supported).

    Items are counts and descriptions only; internal identities are never user-facing.
    """
    issues = []
    lattice = getattr(target.lattice_type, "value", target.lattice_type)
    if lattice not in {"HONEYCOMB", "SQUARE"}:
        issues.append(f"lattice {lattice}")
    counts = {
        "off-lattice helices": sum(h.grid_pos is None for h in target.helices),
        "helices in a secondary lattice frame": sum(h.lattice_frame_id is not None for h in target.helices),
        "strands without domains": sum(not s.domains for s in target.strands),
        "strands with drawn scaffold loops": sum(bool(s.loops) for s in target.strands),
        "strands with a custom scaffold length": sum(bool(getattr(s, "custom_scaffold_length", None))
                                                     for s in target.strands),
    }
    issues.extend(f"{n} {label}" for label, n in counts.items() if n)
    unassigned = sum(1 for x in [*target.crossovers, *target.forced_ligations]
                     if x.extra_bases and re.fullmatch("[ACGTNacgtn]*", x.extra_bases) is None)
    if unassigned:
        issues.append(f"{unassigned} crossover extra-base runs with characters other than A/C/G/T/N")
    for name in ("overhang_connections", "protein_attachments", "nanoparticles", "deformations"):
        if getattr(target, name, None):
            issues.append(f"{len(getattr(target, name))} {name.replace('_', ' ')}")
    return issues


# ── compile ───────────────────────────────────────────────────────────────────

def _junctions(target):
    crossovers, ligations = {}, {}
    for xo in target.crossovers:
        a, b = (xo.half_a.helix_id, xo.half_a.index), (xo.half_b.helix_id, xo.half_b.index)
        crossovers[frozenset((a, b))] = xo
    for fl in target.forced_ligations:
        ligations[((fl.three_prime_helix_id, fl.three_prime_bp),
                   (fl.five_prime_helix_id, fl.five_prime_bp))] = fl
    return crossovers, ligations


def identity_maps(target, source_sha256):
    """Fresh deterministic native identities for every imported record (importer ids are not reused)."""
    identity = lambda label: str(uuid5(NAMESPACE_URL, f"nadoc:import-reconstruction:{source_sha256}:{label}"))
    return {
        "helix": {h.id: identity(f"helix:{h.id}") for h in target.helices},
        "strand": {s.id: identity(f"strand:{s.id}") for s in target.strands},
        "crossover": {x.id: identity(f"crossover:{x.id}") for x in target.crossovers},
        "forced_ligation": {f.id: identity(f"forced-ligation:{f.id}") for f in target.forced_ligations},
        "extension": {e.id: identity(f"extension:{e.id}") for e in target.extensions},
    }


def renamed(design, maps):
    """Copy of ``design`` with imported identities replaced through ``maps`` (comparison only)."""
    H, S = maps["helix"], maps["strand"]
    h, s_ = (lambda i: H.get(i, i)), (lambda i: S.get(i, i))
    strands = [st.model_copy(update={"id": s_(st.id), "domains": [
        d.model_copy(update={"helix_id": h(d.helix_id)}) for d in st.domains]}) for st in design.strands]
    crossovers = [x.model_copy(update={
        "id": maps["crossover"].get(x.id, x.id),
        "half_a": x.half_a.model_copy(update={"helix_id": h(x.half_a.helix_id)}),
        "half_b": x.half_b.model_copy(update={"helix_id": h(x.half_b.helix_id)})}) for x in design.crossovers]
    ligations = [f.model_copy(update={
        "id": maps["forced_ligation"].get(f.id, f.id), "three_prime_helix_id": h(f.three_prime_helix_id),
        "five_prime_helix_id": h(f.five_prime_helix_id)}) for f in design.forced_ligations]
    overhangs = [o.model_copy(update={"helix_id": h(o.helix_id), "strand_id": s_(o.strand_id)})
                 for o in design.overhangs]
    extensions = [e.model_copy(update={"id": maps["extension"].get(e.id, e.id), "strand_id": s_(e.strand_id)})
                  for e in design.extensions]
    clusters = [c.model_copy(update={
        "helix_ids": [h(i) for i in c.helix_ids or []],
        "domain_ids": [r.model_copy(update={"strand_id": s_(r.strand_id)}) for r in c.domain_ids or []]})
        for c in design.cluster_transforms]
    return design.copy_with(
        helices=[x.model_copy(update={"id": h(x.id)}) for x in design.helices], strands=strands,
        crossovers=crossovers, forced_ligations=ligations, overhangs=overhangs, extensions=extensions,
        cluster_transforms=clusters)


def _flush_crossovers(add, title, batch, extras):
    """One native placement per strand run of consecutive crossovers (batch when several)."""
    if len(batch) == 1:
        add("crossover-place", batch[0][0], batch[0][1])
    elif batch:
        add("crossover-place-batch", f"Connect {title} ({len(batch)} crossovers)",
            {"placements": [params for _, params in batch]})
    for item in extras:
        add(*item)
    batch.clear()
    extras.clear()


def compile_reconstruction(target, *, name, source_sha256, source_label, maps=None):
    """Return a version-1 editor-operation recipe that rebuilds ``target`` under ``maps``."""
    issues = unsupported_features(target)
    if issues:
        raise ReconstructionRefused("This import has features without a native editor operation yet",
                                    code="reconstruction_unsupported", items=issues)
    maps = maps or identity_maps(target, source_sha256)
    target = renamed(target, maps)
    lattice = getattr(target.lattice_type, "value", target.lattice_type)
    identity = lambda label: str(uuid5(NAMESPACE_URL, f"nadoc:import-reconstruction:{source_sha256}:{label}"))
    evidence = f"{source_label} (SHA-256 {source_sha256[:12]}…)"
    operations = []

    def add(kind, label, params):
        operations.append({"kind": kind, "label": label, "params": params, "evidence": [evidence]})

    # Helices in source order. A cell helix copies its nearest neighbour's track
    # (Manhattan distance, first in order on ties; the first helix takes the
    # requested length from bp 0), so each one is then extended if needed and
    # trimmed to the importer's exact range. Mirrors part_cell_commands.cell().
    added = []  # (row, col, lo, hi) of helices already placed
    for number, helix in enumerate(target.helices):
        row, col = helix.grid_pos
        lo, hi = helix.bp_start, helix.bp_start + helix.length_bp - 1
        visible = helix.label if helix.label not in (None, "") else str(number)  # viewer label fallback
        add("helix-add-at-cell", f"Add helix {visible}",
            {"row": row, "col": col, "length_bp": max(hi + 1, 1), "populate_strands": False,
             "_helix_id": helix.id})
        if added:
            ref = min(added, key=lambda a: abs(a[0] - row) + abs(a[1] - col))
            have = (ref[2], ref[3])
        else:
            have = (0, max(hi + 1, 1) - 1)
        if lo < have[0] or hi > have[1]:
            add("helix-extend", f"Extend helix {visible}", {"helix_id": helix.id, "lo_bp": lo, "hi_bp": hi})
            have = (min(lo, have[0]), max(hi, have[1]))
        if have != (lo, hi):
            add("helix-trim", f"Trim helix {visible} to {lo}–{hi}", {"helix_id": helix.id, "lo_bp": lo, "hi_bp": hi})
        added.append((row, col, lo, hi))
        if helix.label not in (None, ""):
            add("helix-label", f"Label helix {number} as {visible}", {"helix_id": helix.id, "label": helix.label})
    for helix in target.helices:
        for mark in helix.loop_skips:
            add("loop-skip-insert", "Insert" + (" loop" if mark.delta > 0 else " skip"),
                {"helix_id": helix.id, "bp_index": mark.bp_index, "delta": mark.delta})

    crossovers, ligations = _junctions(target)
    used_crossovers, used_ligations = set(), set()
    sequences = []  # assigned once the whole topology exists, so native overhang detection sees every pair
    for number, strand in enumerate(target.strands):
        kind = getattr(strand.strand_type, "value", strand.strand_type)
        title = "scaffold" if strand.is_scaffold else f"strand {number}"
        ids = [strand.id, *(identity(f"strand:{strand.id}:domain:{i}") for i in range(1, len(strand.domains)))]
        for i, domain in enumerate(strand.domains):
            add("strand-add", f"Draw {title}, domain {i + 1}", {
                "_strand_id": ids[i], "strand_type": kind,
                "domains": [{"helix_id": domain.helix_id, "start_bp": domain.start_bp,
                             "end_bp": domain.end_bp, "direction": _direction(domain)}]})
        batch, extras = [], []
        flush = lambda b=batch, e=extras, t=title: _flush_crossovers(add, t, b, e)

        for i, (a, b) in enumerate(pairwise(strand.domains)):
            end, start = (a.helix_id, a.end_bp), (b.helix_id, b.start_bp)
            xo = crossovers.get(frozenset((end, start)))
            fl = ligations.get((end, start))
            if xo is not None:
                used_crossovers.add(xo.id)
                batch.append((f"Connect {title} domains {i + 1}/{i + 2}", {
                    "crossover_id": xo.id,
                    "half_a": {"helix_id": a.helix_id, "index": a.end_bp, "strand": _direction(a)},
                    "half_b": {"helix_id": b.helix_id, "index": b.start_bp, "strand": _direction(b)},
                    "nick_bp_a": a.end_bp,
                    "nick_bp_b": b.start_bp - (1 if _direction(b) == "FORWARD" else -1)}))
                if xo.extra_bases:
                    extras.append(("crossover-extra-bases", f"Extra bases on {title} crossover {i + 1}",
                                   {"crossover_id": xo.id, "sequence": xo.extra_bases}))
                continue
            # Ligations name the strand that already holds every earlier domain.
            flush()
            if fl is not None:
                used_ligations.add(fl.id)
                add("forced-ligation-create", f"Join {title} domains {i + 1}/{i + 2}",
                    {"_fl_id": fl.id, "three_prime_strand_id": ids[0], "five_prime_strand_id": ids[i + 1]})
                if fl.extra_bases:
                    add("forced-ligation-extra-bases", f"Extra bases on {title} ligation {i + 1}",
                        {"fl_id": fl.id, "sequence": fl.extra_bases})
            elif a.helix_id == b.helix_id and _direction(a) == _direction(b) and \
                    b.start_bp == a.end_bp + (1 if _direction(a) == "FORWARD" else -1):
                add("ligate", f"Ligate {title} domains {i + 1}/{i + 2}",
                    {"helix_id": a.helix_id, "bp_index": a.end_bp, "direction": _direction(a)})
            else:
                raise ReconstructionRefused(
                    f"A {title} junction at bp {a.end_bp} → {b.start_bp} has no crossover or ligation record",
                    code="reconstruction_unclassified_junction")
        flush()
        patch = {"strand_id": ids[0]}
        for field in ("sequence", "color", "name", "notes"):
            if getattr(strand, field, None) is not None:
                patch[field] = getattr(strand, field)
        if len(patch) > 1:
            sequences.append((f"Assign {title}", patch))
    for label, patch in sequences:
        add("strand-sequence", label, patch)
    orphans = sorted({x.id for x in target.crossovers} - used_crossovers) + \
        sorted({x.id for x in target.forced_ligations} - used_ligations)
    if orphans:
        raise ReconstructionRefused(f"{len(orphans)} crossover/ligation records are not realized by any strand "
                                    "and cannot be authored", code="reconstruction_orphan_junction")
    if len(operations) + -(-len(target.extensions) // 256) > MAX_OPERATIONS:
        raise ReconstructionRefused(f"Reconstruction needs {len(operations):,} operations; the bounded "
                                    f"limit is {MAX_OPERATIONS:,}", code="reconstruction_limit")
    # Terminal extensions are recorded after construction by the extension
    # command itself (its inputs are closed; see import_reconstruction_recording).
    extension_entries = [{"create": True, "extension": {
        "id": e.id, "strand_id": e.strand_id, "end": e.end, "sequence": e.sequence,
        "modification": e.modification, "label": e.label}} for e in target.extensions]
    return {"version": 1, "design_id": name, "name": name, "lattice": lattice, "unresolved": [],
            "sources": [{"label": source_label, "sha256": source_sha256}], "operations": operations,
            "extension_entries": extension_entries}


# ── verify ────────────────────────────────────────────────────────────────────

def _strand_signature(strand):
    return (getattr(strand.strand_type, "value", strand.strand_type),
            tuple((d.helix_id, d.start_bp, d.end_bp, _direction(d)) for d in strand.domains),
            strand.sequence, strand.color, strand.name, strand.notes)


def topology_signature(design):
    """Order-insensitive, identity-faithful comparison form of an authored part."""
    helices = {h.id: (tuple(h.grid_pos or ()), h.label,
                      tuple(sorted((m.bp_index, m.delta) for m in h.loop_skips)),
                      round(h.twist_per_bp_rad, 12))
               for h in design.helices}
    strands = {s.id: _strand_signature(s) for s in design.strands}
    crossovers = {frozenset(((x.half_a.helix_id, x.half_a.index), (x.half_b.helix_id, x.half_b.index))):
                  (x.id, x.extra_bases) for x in design.crossovers}
    ligations = {((f.three_prime_helix_id, f.three_prime_bp), (f.five_prime_helix_id, f.five_prime_bp)):
                 (f.id, f.extra_bases) for f in design.forced_ligations}
    # Overhang identities derive from their strand's identity; compare what they are.
    overhangs = {}
    for o in design.overhangs:
        key = (o.helix_id, o.strand_id, o.sequence)
        overhangs[key] = overhangs.get(key, 0) + 1
    extensions = {e.id: (e.strand_id, e.end, e.sequence, e.modification, e.label) for e in design.extensions}
    return {"helices": helices, "strands": strands, "crossovers": crossovers,
            "forced_ligations": ligations, "overhangs": overhangs, "extensions": extensions}


def topology_differences(target, rebuilt):
    """Human-readable list of differences (empty = identical)."""
    a, b = topology_signature(target), topology_signature(rebuilt)
    out = []
    for field in a:
        missing, extra = a[field].keys() - b[field].keys(), b[field].keys() - a[field].keys()
        changed = [k for k in a[field].keys() & b[field].keys() if a[field][k] != b[field][k]]
        for label, keys in (("missing", missing), ("extra", extra), ("changed", changed)):
            if keys:
                out.append(f"{len(keys)} {label} {field.replace('_', ' ')}")
    return out


def track_notes(target, rebuilt):
    """Rebuilt helix tracks must equal the import's (extend + trim reproduce them exactly)."""
    rebuilt_by_id = {h.id: h for h in rebuilt.helices}
    differing = sum(1 for helix in target.helices
                    if (other := rebuilt_by_id.get(helix.id)) is not None
                    and (other.bp_start, other.length_bp) != (helix.bp_start, helix.length_bp))
    if differing:
        raise ReconstructionRefused(f"{differing} rebuilt helix tracks differ from the imported tracks",
                                    code="reconstruction_track_mismatch")
    return []


def geometry_offset(target_positions, rebuilt_positions, *, tolerance=GEOMETRY_TOLERANCE_NM):
    """Return the rigid translation mapping rebuilt → target, or raise when positions differ otherwise."""
    if target_positions.keys() != rebuilt_positions.keys():
        raise ReconstructionRefused("Rebuilt nucleotides differ from the import",
                                    code="reconstruction_geometry_mismatch")
    if not target_positions:
        return (0.0, 0.0, 0.0), 0.0
    keys = sorted(target_positions)
    n = len(keys)
    offset = tuple(sum(target_positions[k][i] - rebuilt_positions[k][i] for k in keys) / n for i in range(3))
    residual = max(max(abs(target_positions[k][i] - rebuilt_positions[k][i] - offset[i]) for i in range(3))
                   for k in keys)
    if residual > tolerance:
        raise ReconstructionRefused(
            f"Rebuilt geometry differs from the import by up to {residual:.4f} nm after one translation",
            code="reconstruction_geometry_mismatch")
    return offset, residual


def nucleotide_positions(geometry_for_design):
    def positions(design):
        out = {}
        for nuc in geometry_for_design(design):
            key = (nuc["helix_id"], nuc["bp_index"], nuc["direction"], nuc.get("strand_id"))
            for name in ("backbone_position", "base_position"):
                out[(*key, name)] = tuple(nuc[name])
        return out
    return positions


def source_digest(raw):
    return hashlib.sha256(raw).hexdigest()
