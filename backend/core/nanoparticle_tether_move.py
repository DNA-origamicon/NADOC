"""Atomic manual Move/Rotate of an NP and its rigid overhang duplex followers.

These are explicit user-visible rigid transforms, as in cluster Move/Rotate.
No attachment fitting, root reconstruction or topology edits occur here.
"""
import numpy as np
from scipy.spatial.transform import Rotation

from backend.core.nanoparticle import replace_gold_nanosphere
from backend.core.overhang_root_constraints import rotate_overhang_about


def move_tethered_nanoparticle(design, nanoparticle_id, gizmo_move, duplex_moves):
    out = design
    for selected in duplex_moves:
        move = selected.gizmo_move
        out = rotate_overhang_about(out, selected.overhang_id,
            Rotation.from_quat(move.rotation).as_matrix(), np.asarray(move.pivot),
            translation=np.asarray(move.translation))
    out = replace_gold_nanosphere(out, nanoparticle_id, gizmo_move=gizmo_move.model_dump())
    return out, {'overhang_ids': [m.overhang_id for m in duplex_moves], 'motion': 'rigid-tether-network'}
