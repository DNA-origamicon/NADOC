"""Atomic manual Move/Rotate of an NP and its rigid overhang duplex followers.

These are explicit user-visible rigid transforms, as in cluster Move/Rotate.
Native attachment constraints are checked before accepting the rigid transforms.
No attachment fitting, root reconstruction or topology edits occur here.
"""
import numpy as np
from scipy.spatial.transform import Rotation

from backend.core.nanoparticle import replace_gold_nanosphere
from backend.core.overhang_root_constraints import rotate_overhang_about


def move_tethered_nanoparticle(design, nanoparticle_id, gizmo_move, duplex_moves):
    from backend.core.nanoparticle_motion_constraints import (
        motion_constraints, check_motion_constraints, check_graft_joints,
    )
    before = motion_constraints(design, nanoparticle_id)
    check_graft_joints(design, nanoparticle_id, before)
    out = design
    for selected in duplex_moves:
        move = selected.gizmo_move
        out = rotate_overhang_about(out, selected.overhang_id,
            Rotation.from_quat(move.rotation).as_matrix(), np.asarray(move.pivot),
            translation=np.asarray(move.translation))
    out = replace_gold_nanosphere(out, nanoparticle_id, gizmo_move=gizmo_move.model_dump())
    after = motion_constraints(out, nanoparticle_id)
    check_motion_constraints(before, after)
    check_graft_joints(out, nanoparticle_id, after)
    return out, {'overhang_ids': [m.overhang_id for m in duplex_moves], 'motion': 'rigid-tether-network'}
