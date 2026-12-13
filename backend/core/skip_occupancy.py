"""Deletion marks require an authored scaffold or staple domain at that site.

Use inclusive domain ranges, not realized nucleotides: a valid skip removes the
nucleotide itself. Reference DNA still owns its displayed domain sites; synthetic linkers do not.
"""
from bisect import bisect_right
from collections import defaultdict

from backend.core.models import StrandType


def covered_sites(design):
    ranges = defaultdict(list)
    for strand in design.strands:
        if strand.strand_type not in (StrandType.SCAFFOLD, StrandType.STAPLE):
            continue
        for domain in strand.domains:
            ranges[domain.helix_id].append(sorted((domain.start_bp, domain.end_bp)))
    index = {}
    for hid, intervals in ranges.items():
        merged = []
        for lo, hi in sorted(intervals):
            if merged and lo <= merged[-1][1] + 1:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        index[hid] = ([lo for lo, _ in merged], [hi for _, hi in merged])

    def covered(hid, bp):
        starts, ends = index.get(hid, ((), ()))
        i = bisect_right(starts, bp) - 1
        return i >= 0 and bp <= ends[i]
    return covered


def empty_skip_sites(design):
    if not any(mark.delta < 0 for helix in design.helices for mark in helix.loop_skips):
        return []
    covered = covered_sites(design)
    return [{'helix_id': helix.id, 'bp_index': mark.bp_index}
            for helix in design.helices for mark in helix.loop_skips
            if mark.delta < 0 and not covered(helix.id, mark.bp_index)]


def require_occupied_skips(design):
    sites = empty_skip_sites(design)
    if sites:
        where = '; '.join(f"{s['helix_id']} bp {s['bp_index']}" for s in sites[:5])
        raise ValueError(f"Skip on empty location: {where}. Each skip requires at least one scaffold or staple domain.")


def prune_cut_skips(design, helix_ids, *, include_loops=False):
    """Drop deletion marks and optionally insertions whose material was removed by a scoped native cut.

    This is part of Corner/Bevel construction, before their output is accepted.
    It never repairs unrelated helices or alters retained domain/sequence data.
    """
    selected = set(helix_ids)
    covered = covered_sites(design)
    helices = []
    changed = False
    for helix in design.helices:
        if helix.id not in selected:
            helices.append(helix)
            continue
        marks = [mark for mark in helix.loop_skips
                 if (not include_loops and mark.delta >= 0) or covered(helix.id, mark.bp_index)]
        changed |= len(marks) != len(helix.loop_skips)
        helices.append(helix if len(marks) == len(helix.loop_skips)
                       else helix.model_copy(update={'loop_skips': marks}))
    return design.copy_with(helices=helices) if changed else design
