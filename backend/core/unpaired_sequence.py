"""Assign thymine from physical strand coverage, independent of base identity."""
from backend.core.duplex import overhang_pairing_map
from backend.core.flexible_segments import unpaired_bead_keys
from backend.core.sequences import (
    _assemble_overhang_5to3, _build_loop_skip_map, _domain_seq_span, domain_bp_range,
)
from backend.core.topology_integrity import forced_edge, half_slot, slot


def assign_unpaired_t(design):
    active = design.active_strands()
    physical = design.model_copy(update={"strands": active})
    single = unpaired_bead_keys(physical)
    marks = _build_loop_skip_map(physical)
    specs = {o.id: o for o in design.overhangs}
    overhang_edits = {}
    bridges = {}
    ends = set()
    changed = 0
    strands = []

    for strand in design.strands:
        if strand.is_reference:
            strands.append(strand)
            continue
        offset = 0
        chunks = []
        edited = False
        for d in strand.domains:
            h = d.helix_id
            ends.add(slot(h, d.start_bp, d.direction))
            ends.add(slot(h, d.end_bp, d.direction))
            size = _domain_seq_span(d, marks)
            spec = specs.get(d.overhang_id)
            # A designed duplex can join two distinct overhang helices.
            pairing = overhang_pairing_map(design, spec.id) if spec and design.duplexes else {}
            raw = (strand.sequence or '')[offset:offset + size]
            bases = (_assemble_overhang_5to3(spec, size) if spec and not raw
                     else list(raw.ljust(size, 'N')))
            offset += size
            i = 0
            indices = []
            for bp in domain_bp_range(d):
                key = (h, bp, d.direction)
                tip = d.overhang_id is not None or d.binds_overhang_id is not None
                copies = 1 if tip else max(0, 1 + marks.get((h, bp), 0))
                loop = 0 if tip else marks.unpaired.get(key, 0)
                if key in single and pairing.get(bp, 'unpaired') == 'unpaired':
                    indices.extend(range(i, i + copies))
                i += copies
                indices.extend(range(i, i + loop))
                i += loop
            if i != size:
                raise ValueError("Unpaired sequence assignment could not resolve a loop or skip.")
            for j in indices:
                if bases[j] != 'T':
                    changed += 1
                    edited = True
                    bases[j] = 'T'
            if indices and spec:
                overhang_edits[spec.id] = (size, indices)
            if indices and h.startswith('__lnk__'):
                bridges[h] = size
            chunks.extend(bases)
        strands.append(strand.model_copy(update={'sequence': ''.join(chunks)}) if edited else strand)

    def update_spec(spec):
        if spec.id not in overhang_edits:
            return spec
        size, indices = overhang_edits[spec.id]
        bases = _assemble_overhang_5to3(spec, size)
        for j in indices:
            bases[j] = 'T'
        subs = []
        for sd in spec.sub_domains:
            if sd.sequence_override is not None:
                start = sd.start_bp_offset
                sd = sd.model_copy(update={'sequence_override': ''.join(bases[start:start + sd.length_bp])})
            subs.append(sd)
        return spec.model_copy(update={'sequence': ''.join(bases), 'sub_domains': subs})

    def fill(record, field):
        nonlocal changed
        value = getattr(record, field)
        if not value:
            return record
        changed += len(value) - value.count('T')
        return record.model_copy(update={field: 'T' * len(value)})

    ids = {s.id for s in active}
    return design.model_copy(update={
        'strands': strands,
        'overhangs': [update_spec(o) for o in design.overhangs],
        'overhang_connections': [
            c.model_copy(update={'bridge_sequence': 'T' * bridges[f'__lnk__{c.id}']})
            if c.linker_type == 'ss' and f'__lnk__{c.id}' in bridges else c
            for c in design.overhang_connections],
        'extensions': [fill(e, 'sequence') if e.strand_id in ids else e for e in design.extensions],
        'crossovers': [fill(x, 'extra_bases') if half_slot(x.half_a) in ends and half_slot(x.half_b) in ends
                       else x for x in design.crossovers],
        'forced_ligations': [fill(f, 'extra_bases') if all(k in ends for k in forced_edge(f)) else f
                             for f in design.forced_ligations],
    }), changed
