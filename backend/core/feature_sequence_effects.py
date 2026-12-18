"""Separate base-identity effects from topology and solved placement.

Unknown commands remain sequence-sensitive until their native contract proves
otherwise. This inventory is descriptive; it never skips native command replay
or certifies atomistic chemistry from a coarse geometry match.
"""
from backend.core.part_history_contract import FIELD_ROLES

SEQUENCE_COMMANDS = frozenset({'assign-scaffold-sequence', 'assign-staple-sequences', 'assign-unpaired-t', 'strand-sequence'})
# These operations use explicit geometric/presentation inputs, not base identity.
SEQUENCE_INDEPENDENT_COMMANDS = frozenset({
    'deformation', 'placement-poses', 'cluster_op', 'cluster_create',
    'joint-place', 'joint-update', 'joint-delete', 'strands-color-bulk',
})
STRAND_SEQUENCE_FIELDS = frozenset({'sequence', 'custom_scaffold_length'})


def sequence_effect(kind):
    if kind in SEQUENCE_COMMANDS:
        return {'reads_sequence': kind in {'assign-staple-sequences', 'assign-unpaired-t'},
                'writes_sequence': True, 'geometry_reads_sequence': False}
    if kind in SEQUENCE_INDEPENDENT_COMMANDS:
        return {'reads_sequence': False, 'writes_sequence': False,
                'geometry_reads_sequence': False}
    return {'reads_sequence': None, 'writes_sequence': None, 'geometry_reads_sequence': None}


def only_strand_sequences_changed(previous, current):
    """Exact conservative comparison, including every authoring geometry field.

    History and branch bookkeeping may differ. Length/connectivity, all solved
    placement records and physical references must still match. Base identities
    may change atom inventories: those displays/exports still refresh chemistry.
    """
    # Fitted tails orient replacement bases with the current sequence.
    if any(h.phase_miter for h in current.helices):
        return False
    if previous.id != current.id or previous.atomistic_reference != current.atomistic_reference:
        return False
    if len(previous.strands) != len(current.strands):
        return False
    changed = False
    for before, after in zip(previous.strands, current.strands):
        if before == after:
            continue
        if before != after.model_copy(update={key: getattr(before, key) for key in STRAND_SEQUENCE_FIELDS}):
            return False
        changed = True
    if not changed:
        return False
    return all(getattr(previous, key) == getattr(current, key)
               for key, role in FIELD_ROLES.items() if role == 'authoring' and key != 'strands')
