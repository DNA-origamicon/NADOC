"""Native radial 18HB authoring using the existing 18hb fixture cell order."""

from experiments.honeycomb_corner_sources import source

# Same cross-section/order as tests.conftest.EIGHTEEN_HB_CELLS and workspace/18hb.
RADIAL_18_CELLS = [
    (1, 3), (0, 3), (0, 2), (0, 1), (1, 1), (1, 2),
    (2, 2), (2, 1), (3, 1), (3, 2), (3, 3), (2, 3),
    (2, 4), (2, 5), (2, 6), (1, 6), (1, 5), (1, 4),
]


def radial_source(angle, direction, *, position=84):
    return source(angle, direction, position=position, cells=RADIAL_18_CELLS)
