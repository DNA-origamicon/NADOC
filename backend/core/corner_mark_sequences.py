"""Preserve retained base identities across a loop/skip edit on a cornered part."""


def mark_policy(design):
    """Record the policy explicitly. Old recipes retain their original sequence behavior."""
    if any(h.phase_miter or ":incoming-frame:" in (h.lattice_frame_id or "")
           for h in design.helices):
        return {"preserve_mark_sequences": True}
    return {}


def retain_bases(before, after, params):
    """Reindex each changed station in chemical order, leaving new copies unassigned."""
    if not params.get("preserve_mark_sequences"):
        return after
    from backend.core.sequences import _build_loop_skip_map, domain_bp_range

    old, new = _build_loop_skip_map(before), _build_loop_skip_map(after)
    changed = {hid for hid, bp in old.keys() | new.keys() if old.get((hid, bp)) != new.get((hid, bp))}
    if not changed:
        return after

    def reindex(strand):
        if strand.is_reference or not strand.sequence or not any(d.helix_id in changed for d in strand.domains):
            return strand
        parts = []
        offset = 0
        for d in strand.domains:
            for bp in domain_bp_range(d):
                key = d.helix_id, bp, d.direction
                if d.overhang_id or d.binds_overhang_id:
                    n = count = 1
                else:
                    n, count = 1 + old.get(key, 0), 1 + new.get(key, 0)
                bases = strand.sequence[offset:offset + n]
                offset += n
                # Copy zero is last on a reverse track, first on a forward track.
                if d.direction.value == "REVERSE":
                    parts.append(bases[::-1][:count].ljust(count, "N")[::-1])
                else:
                    parts.append(bases[:count].ljust(count, "N"))
        if offset != len(strand.sequence):
            raise ValueError("Repair the existing sequence length before editing loop or skip marks.")
        return strand.model_copy(update={"sequence": "".join(parts)})

    return after.copy_with(strands=[reindex(s) for s in after.strands])
