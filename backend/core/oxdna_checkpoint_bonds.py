"""Checkpoint backbone health from exported particle topology, without key collapse."""
import numpy as np
from backend.core.constants import OXDNA_LENGTH_UNIT
from backend.core.oxdna_torsion import read_configuration
from backend.physics.oxdna_interface import oxdna_backbone_sites


def native_backbone_health(checkpoint, topology, rmax):
    lines = topology.read_text().splitlines()
    count = int(lines[0].split()[0])
    rows = [line.split() for line in lines[1:] if line.strip()]
    if count != len(rows) or any(len(row) < 4 for row in rows):
        raise ValueError('Incomplete native topology for backbone health.')
    edges = []
    for i, row in enumerate(rows):
        j = int(row[3])
        if j < -1 or j >= count:
            raise ValueError('Invalid native backbone neighbor.')
        if j >= 0 and int(row[0]) > 0 and int(rows[j][0]) > 0:
            edges.append((i, j))
    with checkpoint.open('rb') as stream:
        _, box, frame = read_configuration(stream, count)
        if stream.read().strip():
            raise ValueError('Checkpoint particle count differs from native topology.')
    sites = oxdna_backbone_sites(frame[:, :3]*OXDNA_LENGTH_UNIT, frame[:, 3:6], frame[:, 6:9])/OXDNA_LENGTH_UNIT
    bonds = np.asarray(edges, dtype=int).reshape(-1, 2)
    delta = sites[bonds[:, 1]]-sites[bonds[:, 0]]
    lengths = np.linalg.norm(delta-box*np.round(delta/box), axis=1)
    return float(lengths.max(initial=0)), int(np.count_nonzero(lengths >= rmax))
