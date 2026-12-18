"""Bounded reuse of native display arrays before topology and fitted port projection.

Only whole-helix transforms without strand-dependent carriers qualify. The
deformation frame can depend on every arm member, including an unoccupied
one. Individual loop/skip marks change sampling on their own helix only.
"""
from collections import OrderedDict
from hashlib import sha256
from threading import Lock

import numpy as np


class ArrayCache:
    def __init__(self, capacity=96 * 1024**2):
        self.capacity = capacity
        self.entries = OrderedDict()
        self.size = 0
        self.lock = Lock()

    def get(self, key, compute):
        with self.lock:
            if key in self.entries:
                self.entries.move_to_end(key)
                return self.entries[key][0]
        value = compute()
        size = sum(a.nbytes for a in value.values() if isinstance(a, np.ndarray)) + 1024
        if size > self.capacity:
            return value
        for a in value.values():
            if isinstance(a, np.ndarray):
                a.flags.writeable = False
        with self.lock:
            if key not in self.entries:
                self.entries[key] = value, size
                self.size += size
                while self.size > self.capacity:
                    self.size -= self.entries.popitem(last=False)[1][1]
        return value


cache = ArrayCache()


def placement_keys(design):
    from backend.core.design_geometry import native_full_phase_roll_rad

    if (design.overhangs or design.nanoparticles or any(h.native_residues for h in design.helices)
            or any(c.domain_ids or c.base_ids or c.parent_cluster_id or c.overhang_duplex_driver_id
                   for c in design.cluster_transforms)
            or any(op.target_ranges is not None for op in design.deformations)):
        return None
    # Hash only numerical placement inputs, never strand identities, sequence
    # or display metadata. Miter residues are applied again after each lookup.
    common = sha256()
    common.update(design.lattice_type.value.encode())
    common.update(native_full_phase_roll_rad(design).hex().encode())
    if design.deformations:
        for op in design.deformations:
            common.update(op.model_dump_json().encode())
        for helix in design.helices:
            common.update(helix.model_dump_json(exclude={'loop_skips'}).encode())
    clusters = [(frozenset(c.helix_ids), c.model_dump_json().encode()) for c in design.cluster_transforms]
    def key(helix):
        digest = common.copy()
        for members, cluster in clusters:
            if design.deformations or helix.id in members:
                digest.update(cluster)
        digest.update(helix.model_dump_json().encode())
        return digest.digest()
    return key
