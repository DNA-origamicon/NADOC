"""Register helix axes and duplex phases in the local bend frame."""

from dataclasses import dataclass
import math

import numpy as np

from backend.core import phase_miter as m


def basis(direction):
    """Columns are lateral, inward and forward. Multiply row vectors on the right."""
    a = math.radians(direction)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


@dataclass(frozen=True)
class BendFrame:
    matrix: np.ndarray
    support: float
    depths: np.ndarray
    parity: np.ndarray
    phase_shift: float


def register(cells, honeycomb, direction):
    row, col = np.asarray(cells, dtype=int).T
    parity = (row + col) % 2
    pitch = m.HONEYCOMB_COL_PITCH if honeycomb else m.PITCH
    height = (
        row * m.HONEYCOMB_ROW_PITCH + parity * m.HONEYCOMB_LATTICE_RADIUS
        if honeycomb
        else row * m.PITCH
    )
    matrix = basis(direction)
    projection = col * pitch * matrix[0, 1] + height * matrix[1, 1]
    # Existing 0° honeycomb tables use the even axis even if it is vacant.
    support = float(
        row.min() * m.HONEYCOMB_ROW_PITCH
        if honeycomb and not direction
        else projection.min()
    )
    twist = 360 * (2 / 21 if honeycomb else 3 / 32)
    return BendFrame(matrix, support, projection - support, parity, -direction / twist)
