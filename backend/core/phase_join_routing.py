"""Discrete routing of the straight part of a T-bar.

Index a core end by its position along the crossbar (slice) and across its
width. A staple cut exposes two chemically opposite ports. Two neighboring
slices consume the ports together. Scaffold turns are independent lattice
edges on the stem, never jumps onto the crossbar.
"""

from dataclasses import dataclass
from itertools import accumulate

from backend.core.constants import SQ_CROSSOVER_PERIOD, HC_CROSSOVER_PERIOD
from backend.core.crossover_positions import crossover_neighbor
from backend.core.models import Direction, LatticeType
from backend.core.scaffold_invariants import MIN_SSDNA_MARGIN
from backend.core.seamed_router import _nick_bp, _SQ_SCAF_BOW_RIGHT


@dataclass(frozen=True)
class Turn:
    source: str
    target: str
    bp: int


@dataclass(frozen=True)
class Window:
    through: str
    lower: str
    upper: str
    forward: bool
    center: float

    def ports(self, cut):
        """Cut between cut and cut+1. Return (stem, host bp, from stem) in host order."""
        left = self.lower, cut, not self.forward
        right = self.upper, cut + 1, self.forward
        return (left, right) if self.forward else (right, left)


def legal_turns(source, target, sign, start, *, hc=False):
    """Enumerate the first repeat of directed, reciprocal lattice sites into the stem."""
    if (source.direction == Direction.FORWARD) != (
        sign < 0
    ) or source.direction == target.direction:
        return
    if source.lattice_frame_id != target.lattice_frame_id:
        return
    from backend.core.seamed_router import _HC_SCAF_BOW_RIGHT

    period = HC_CROSSOVER_PERIOD if hc else SQ_CROSSOVER_PERIOD
    lattice = LatticeType.HONEYCOMB if hc else LatticeType.SQUARE
    for delta in range(period):
        bp = start + sign * delta
        if not (
            0
            <= bp + sign * (MIN_SSDNA_MARGIN + 1)
            < min(source.length_bp, target.length_bp)
        ):
            continue
        if not 0 <= bp < min(source.length_bp, target.length_bp):
            continue
        if (
            _nick_bp(
                bp,
                source.direction,
                period,
                _HC_SCAF_BOW_RIGHT if hc else _SQ_SCAF_BOW_RIGHT,
            )
            != bp
        ):
            continue
        if all(
            crossover_neighbor(lattice, *a.grid_pos, bp, is_scaffold=True) == b.grid_pos
            for a, b in ((source, target), (target, source))
        ):
            yield bp


def last_return_sites(helices):
    """Furthest usable scaffold turn from each end, by adjacent partner.

    Only the last repeat before the free-end margin can contain the last
    legal site. The slider later discards partners consumed by the flanks.
    """
    grid = {tuple(h.grid_pos): h for h in helices}
    result = {h.id: {"start": {}, "end": {}} for h in helices}

    cache = {}

    def furthest(a, b, sign):
        # Legality is periodic and depends on relative position and parity.
        length = a.length_bp
        last = length - 2 - MIN_SSDNA_MARGIN
        start = max(0, last - SQ_CROSSOVER_PERIOD + 1)
        first = 0 if sign == 1 else length - 1
        return max(
            (abs(bp - first) for bp in legal_turns(a, b, sign, first + sign * start)),
            default=None,
        )

    for (row, col), a in grid.items():
        sign = -1 if a.direction == Direction.FORWARD else 1
        end = "start" if sign == 1 else "end"
        for dr, dc in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            b = grid.get((row + dr, col + dc))
            if (
                b is None
                or a.lattice_frame_id != b.lattice_frame_id
                or a.direction == b.direction
                or a.length_bp != b.length_bp
            ):
                continue
            key = sign, a.length_bp, (row + col) % 2, dr, dc
            if key not in cache:
                cache[key] = furthest(a, b, sign)
            site = cache[key]
            if site is not None:
                result[a.id][end][b.id] = result[b.id][end][a.id] = site
    return result


def stem_turns(core, sign, start, *, beam=None, span=8):
    """Pair across the width so the two ends can share a second turn at the free end."""
    if not core:
        return []
    if sign not in (-1, 1):
        raise ValueError("Invalid stem direction.")
    # Preserve the original width-wise pairs wherever possible. Narrow,
    # odd and perforated cores can also turn to a neighbor along the stem face.
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import maximum_bipartite_matching

    sources = []
    targets = {}
    for pos, h in sorted(core.items()):
        if (h.direction == Direction.FORWARD) == (sign < 0):
            sources.append(pos)
        else:
            targets[pos] = len(targets)
    if len(sources) != len(targets):
        raise ValueError("The residual stem has unmatched scaffold directions.")
    choices = {}
    hc = bool(beam and beam.transverse)
    positions = {tuple(h.grid_pos): pos for pos, h in core.items()} if hc else {}
    for k, (i, w) in enumerate(sources):
        a = core[i, w]
        neighbors = [(i, w ^ 1), (i, w - 1), (i, w + 1), (i - 1, w), (i + 1, w)]
        if hc:
            r, c = a.grid_pos
            neighbors = [
                positions.get(key)
                for key in [(r, c - 1), (r, c + 1), (r - 1, c), (r + 1, c)]
            ]
        for pos in neighbors:
            if pos not in targets or (k, targets[pos]) in choices:
                continue
            b = core[pos]
            station = start
            if beam and beam.angle != 90:
                from backend.core.phase_miter import PITCH, RISE
                from math import ceil

                # Both axes of a legal return need clearance at the same station.
                delta = max(
                    beam.shift(
                        beam.transverse[k] if hc else (k - (span - 1) / 2) * PITCH
                    )
                    for k in (i, pos[0])
                )
                station += sign * ceil(delta / RISE)
            bp = next(legal_turns(a, b, sign, station, hc=hc), None)
            if bp is not None:
                choices[k, targets[pos]] = Turn(a.id, b.id, bp)
    if not choices:
        raise ValueError("No registered scaffold turn fits the remaining stem length.")
    # CSR in preference order so the old 8-wide route is reproduced exactly.
    columns = [[] for _ in sources]
    for k, j in choices:
        columns[k].append(j)
    indices = [j for row in columns for j in row]
    graph = csr_matrix(
        ([1] * len(indices), indices, list(accumulate(map(len, columns), initial=0))),
        shape=(len(sources), len(targets)),
    )
    matched = maximum_bipartite_matching(graph, perm_type="column")
    if min(matched) < 0:
        raise ValueError(
            "No complete set of legal adjacent scaffold returns fits this stem."
        )
    target_positions = list(targets)
    return [
        choices[k, j]
        for k, j in sorted(
            enumerate(matched),
            key=lambda item: min(sources[item[0]], target_positions[item[1]]),
        )
    ]


def staple_windows(through, core, depth, attachment_bp, *, span=8, beam=None):
    from backend.core.phase_miter import PITCH, RISE

    windows = []
    for w, host in sorted(through.items()):
        slices = sorted(i for i, col in core if col == w)
        if len(slices) % 2:
            raise ValueError("Residual staple ports must occur in pairs.")
        for i, j in zip(slices[::2], slices[1::2], strict=True):
            a, b = core[i, w], core[j, w]
            u = (i + j - span + 1) * 0.5 * PITCH
            if beam and beam.transverse:
                u = (beam.transverse[i] + beam.transverse[j]) / 2
            center = attachment_bp + (beam.station(u) if beam else u) / RISE
            windows.append(
                Window(host.id, a.id, b.id, host.direction == Direction.REVERSE, center)
            )
    return windows
