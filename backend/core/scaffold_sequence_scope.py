"""Whole-scaffold assignment scopes shared by authoring and independent replay."""
from hashlib import shake_256

from backend.core.cluster_reconcile import _build_coverage_map
from backend.core.models import StrandType
from backend.core.sequences import (
    SCAFFOLD_LIBRARY, _resolve_scaffold_strand,
    assign_custom_scaffold_sequence, assign_scaffold_sequence, strand_nucleotide_count,
)


def resolve_targets(design, *, strand_id=None, cluster_id=None):
    if strand_id is not None and cluster_id is not None:
        raise ValueError('Choose a scaffold strand or a cluster, not both.')
    if cluster_id is None:
        return [_resolve_scaffold_strand(design, strand_id)]
    coverage = _build_coverage_map(design).get(cluster_id)
    if coverage is None:
        raise ValueError('Selected cluster no longer exists.')
    targets = []
    for strand in design.strands:
        if strand.strand_type != StrandType.SCAFFOLD or strand.is_reference:
            continue
        contained, touches = bool(strand.domains), False
        for domain in strand.domains:
            lo, hi = sorted((domain.start_bp, domain.end_bp))
            claim = coverage.get(domain.helix_id, [])
            if claim == 'whole':
                touches = True
                continue
            touches |= any(a <= hi and lo <= b for a, b in claim)
            cursor = lo
            for a, b in sorted(claim):
                if a > cursor:
                    break
                cursor = max(cursor, b + 1)
            contained &= cursor > hi
        if touches and not contained:
            raise ValueError('A scaffold crosses the selected cluster boundary. Select that scaffold strand explicitly to assign its whole sequence.')
        if contained:
            targets.append(strand)
    if not targets:
        raise ValueError('Selected cluster contains no editable scaffold strands.')
    return targets


# Stable replay format. Each target gets its own stream so extending one
# scaffold leaves the other scaffolds in the same cluster unchanged.
_BASES = b"ACGT" * 64


def _random_sequence(seed, index, length):
    if not isinstance(seed, str) or len(seed) != 32 or any(c not in "0123456789abcdef" for c in seed):
        raise ValueError("Random scaffold assignment requires a valid recorded seed.")
    stream = shake_256(f"nadoc-scaffold-v1:{seed}:{index}".encode("ascii"))
    return stream.digest(length).translate(_BASES).decode("ascii")


def assign_scoped_sequence(design, params):
    targets = resolve_targets(design, strand_id=params.get('strand_id'), cluster_id=params.get('cluster_id'))
    sequence, name = params.get('custom_sequence'), params.get('scaffold_name', 'M13mp18')
    use_custom = bool(sequence and sequence.strip())
    randomize = name == "random" and not use_custom
    rows = []
    for index, strand in enumerate(targets):
        if randomize:
            length = strand_nucleotide_count(strand, design)
            bases = _random_sequence(params.get("random_seed"), index, length)
            design, total, padded = assign_custom_scaffold_sequence(design, bases, strand_id=strand.id)
        elif use_custom:
            design, total, padded = assign_custom_scaffold_sequence(design, sequence, strand_id=strand.id)
        else:
            design, total, padded = assign_scaffold_sequence(design, name, strand_id=strand.id)
        rows.append({'strand_id': strand.id, 'total_nt': total, 'padded_nt': padded})
    if randomize:
        length = sum(row['total_nt'] for row in rows)
    elif use_custom:
        length = len(''.join(sequence.split()))
    else:
        length = next((n for label, n, _ in SCAFFOLD_LIBRARY if label == name), 0)
    return design, {'total_nt': sum(r['total_nt'] for r in rows), 'padded_nt': sum(r['padded_nt'] for r in rows),
                    'scaffold_len': length, 'assigned_strands': rows}
