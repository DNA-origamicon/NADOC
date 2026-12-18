"""Resolve viewport selections in chemical order for reading and replayable edits."""

from collections import defaultdict

from fastapi import HTTPException
from pydantic import BaseModel

from backend.core.sequences import (
    _assemble_overhang_5to3,
    complement_base,
    normalize_sequence_input,
    strand_sequence_segments,
)
from backend.physics.oxdna_interface import _walk_strand_nucleotides


class SequenceSelection(BaseModel):
    strand_id: str | None = None
    domain_indices: list[int] | None = None
    base_keys: list[str] | None = None


def _key(step):
    key = step.key
    return ":".join(map(str, key[:3] if len(key) == 4 and not key[3] else key))


def _resolve(design, selection):
    """Reuse the routed nucleotide walk, including separately owned inserts."""
    keys = None if selection.base_keys is None else set(selection.base_keys)
    domains = (
        None if selection.domain_indices is None else set(selection.domain_indices)
    )
    if (domains is not None or keys is None) and not selection.strand_id:
        raise ValueError("Choose bases, domains or one strand.")
    selected = []
    matched_keys = set()
    matched_domains = set()
    positions = {}
    bounds = {}
    offsets = defaultdict(int)
    for i, step in enumerate(_walk_strand_nucleotides(design)):
        sid = step.strand.id
        if step.strand.circular:
            bounds[sid] = (bounds.get(sid, (i,))[0], i)
        offset = offsets[sid]
        if step.domain_index is not None:
            offsets[sid] += 1
            seq = step.strand.sequence or ""
            if offset < len(seq):
                if not step.strand.is_reference or step.key not in positions:
                    positions[step.key] = seq[offset]
        if selection.strand_id is not None and sid != selection.strand_id:
            continue
        if keys is not None or domains is not None:
            by_key = keys is not None and (key := _key(step)) in keys
            by_domain = domains is not None and step.domain_index in domains
            if not by_key and not by_domain:
                continue
            if by_key:
                if key in matched_keys:
                    raise ValueError("A selected base belongs to multiple strands.")
                matched_keys.add(key)
            if by_domain:
                matched_domains.add(step.domain_index)
        selected.append((i, step, offset))

    contiguous = bool(selected) and selected[-1][0] - selected[0][0] + 1 == len(
        selected
    )
    if selected and not contiguous and selected[0][1].strand.circular:
        # A closed chain can wrap once across its stored sequence origin.
        first, last = bounds[selected[0][1].strand.id]
        gaps = [
            j
            for j in range(1, len(selected))
            if selected[j][0] != selected[j - 1][0] + 1
        ]
        if len(gaps) == 1 and selected[0][0] == first and selected[-1][0] == last:
            selected = selected[gaps[0] :] + selected[: gaps[0]]
            contiguous = True
    if (
        not contiguous
        or selected[0][1].strand.id != selected[-1][1].strand.id
        or (keys is not None and matched_keys != keys)
        or (domains is not None and matched_domains != domains)
    ):
        raise ValueError("Select one continuous run of bases on a single strand.")
    strand = selected[0][1].strand
    segments = strand_sequence_segments(design, strand)
    length = sum(s["length"] for s in segments)
    if offsets[strand.id] != length:
        raise ValueError("The strand sequence does not match its routed bases.")
    letters = list((strand.sequence or "").ljust(length, "N"))
    specs = {o.id: o for o in design.overhangs}
    for seg in segments:
        spec = specs.get(seg["overhang_id"])
        if spec and (not strand.sequence or not seg["editable"]):
            start, size = seg["start"], seg["length"]
            letters[start : start + size] = _assemble_overhang_5to3(spec, size)
    return strand, selected, positions, segments, letters


def selection_context(design, selection):
    from backend.core.duplex import classify_duplex_pairing
    from backend.core.sequences import build_overhang_bp_bases

    strand, selected, positions, segments, letters = _resolve(design, selection)
    duplex = {}
    for dx in design.duplexes:
        for p in classify_duplex_pairing(design, dx)["positions"]:
            duplex[dx.left.overhang_id, p["left_bp"]] = p["right_base"]
            duplex[dx.right.overhang_id, p["right_bp"]] = p["left_base"]
    tips = build_overhang_bp_bases(design)
    spans, bases, partners = [], [], []
    last = None
    for j, (_, step, offset) in enumerate(selected):
        di = step.domain_index
        if di is None:
            seg = {"kind": "insert", "editable": True, "overhang_id": None}
            base, partner = step.base_override, "-"
        else:
            seg = segments[di]
            dom = strand.domains[di]
            base = letters[offset]
            opposite = "REVERSE" if step.direction == "FORWARD" else "FORWARD"
            partner = positions.get(
                (step.helix_id, step.bp, opposite, *step.key[3:]), "-"
            )
            if dom.binds_overhang_id:
                partner = tips.get(dom.binds_overhang_id, {}).get(step.bp, partner)
            elif dom.overhang_id:
                partner = duplex.get((dom.overhang_id, step.bp), partner)
        if not spans or last != di:
            spans.append({**seg, "start": j, "length": 0})
        last = di
        spans[-1]["length"] += 1
        bases.append(base)
        partners.append(partner or "-")
    derived = "".join(
        complement_base(p) if p in "ACGT" else b for p, b in zip(partners, bases)
    )
    # Retain the existing derived prefill for an unassigned duplex.
    unassigned = not strand.sequence and all(s["kind"] == "duplex" for s in spans)
    return dict(
        strand_id=strand.id,
        strand_type=strand.strand_type.value,
        is_scaffold=strand.is_scaffold,
        length=len(bases),
        segments=spans,
        sequence=None if unassigned else "".join(bases),
        partner="".join(partners),
        derived=derived if any(p in "ACGT" for p in partners) else None,
        sequence_keys=[_key(s) for _, s, _ in selected],
    )


def apply_selection(design, strand_id, body):
    """Resolve again at apply/replay. Only splice selected residues into each owner."""
    try:
        if body.sequence is None:
            raise ValueError("A selection requires a sequence.")
        typed = normalize_sequence_input(body.sequence)
        strand, selected, _, segments, letters = _resolve(
            design, SequenceSelection(strand_id=strand_id, base_keys=body.sequence_keys)
        )
        if len(typed) != len(selected) or body.sequence_keys != [
            _key(s) for _, s, _ in selected
        ]:
            raise ValueError("The selected bases changed. Reopen the sequence editor.")
    except ValueError as exc:
        raise HTTPException(422, detail=str(exc)) from exc

    insert_edits, extension_edits = defaultdict(dict), defaultdict(dict)
    touched = set()
    ext_lengths = {x.id: len(x.sequence or "") for x in design.extensions}
    for (_, step, offset), base in zip(selected, typed):
        if step.is_extra_base:
            insert_edits[step.key[1]][step.eb_k] = base
        elif step.is_extension:
            k = (
                step.ext_k
                if step.ext_end == "three_prime"
                else ext_lengths[step.ext_id] - 1 - step.ext_k
            )
            extension_edits[step.ext_id][k] = base
        else:
            if not segments[step.domain_index]["editable"]:
                if letters[offset] != base:
                    raise HTTPException(
                        422, detail="Edit override bases in the Domain Designer."
                    )
                continue
            letters[offset] = base
            touched.add(step.domain_index)

    def splice(owner, edits, field):
        if owner.id not in edits:
            return owner
        seq = list(getattr(owner, field))
        for k, base in edits[owner.id].items():
            seq[k] = base
        return owner.model_copy(update={field: "".join(seq)})

    updates = {}
    if touched:
        seq = "".join(letters)
        updates["strands"] = [
            s.model_copy(update={"sequence": seq}) if s.id == strand_id else s
            for s in design.strands
        ]
        tip_edits = {
            s["overhang_id"]: seq[s["start"] : s["start"] + s["length"]]
            for i, s in enumerate(segments)
            if i in touched and s["overhang_id"]
        }
        if tip_edits:
            updates["overhangs"] = [
                o.model_copy(update={"sequence": tip_edits[o.id]})
                if o.id in tip_edits
                else o
                for o in design.overhangs
            ]
    if insert_edits:
        for field in ("crossovers", "forced_ligations"):
            updates[field] = [
                splice(o, insert_edits, "extra_bases") for o in getattr(design, field)
            ]
    if extension_edits:
        updates["extensions"] = [
            splice(o, extension_edits, "sequence") for o in design.extensions
        ]
    return design.model_copy(update=updates), {}, True, False, typed
