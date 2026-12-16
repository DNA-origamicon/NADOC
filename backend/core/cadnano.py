"""
caDNAno v2 import/export for NADOC.

Export note (bp offset + canonical width)
    NADOC domains carry *global* bp indices that can fall outside a helix's
    nominal ``length_bp`` — scaffold overhangs extruded through the helix
    boundary, extra bases, and negative-bp editor segments all produce bp values
    that are negative or larger than ``length_bp``.  caDNAno arrays are 0-based
    and fixed-width, so ``export_cadnano`` shifts every bp by a single non-negative
    offset (a non-negative lattice-period multiple, uniform across all helices to
    preserve crossover and loop/skip alignment) and sizes the array to the true
    span rounded up to the lattice period (21 bp HC / 32 bp SQ).  Absolute bp
    labels are therefore relabelled on export; only the origin is free — relative
    geometry and crossover register are exact.

caDNAno v2 JSON format
══════════════════════
Top-level:
    {"name": str, "vstrands": [vstrand, ...]}

Each vstrand:
    {
        "row": int,            # grid row in caDNAno canvas
        "col": int,            # grid column
        "num": int,            # helix number (0-based ordering)
        "scaf": [[ph,pp,nh,np], ...],   # scaffold linked list, length = N bp
        "stap": [[ph,pp,nh,np], ...],   # staple linked list, length = N bp
        "loop": [int, ...],    # per-bp loop counts (+n = n extra bases inserted)
        "skip": [int, ...],    # per-bp skip flags (-1 = deletion)
        "stap_colors": [[bp_index, color_int], ...],  # color at 5′ of each staple
        "scaf_colors": [[bp_index, color_int], ...]   # scaffold color hints (unused)
    }

Linked-list entry format
    [prev_helix_num, prev_bp, next_helix_num, next_bp]
    -1 in any position = no connection (5′ or 3′ terminus).

Direction convention
    vstrand.num % 2 == 0 → scaffold runs FORWARD (5′→3′, bp increasing)
    vstrand.num % 2 == 1 → scaffold runs REVERSE (5′→3′, bp decreasing)

Global bp coordinate system
    length_bp = last_active_bp - first_active_bp + 1.
    bp_start  = first active bp index (e.g. 30 for M13 18HB designs).
    Domain start_bp / end_bp values are caDNAno bp array indices (global bp).
    axis_start.z = bp_start * RISE, axis_end.z = (last_active_bp + 1) * RISE.
    phase_offset is the native lattice phase plus bp_start * lattice twist;
    the local geometry index therefore preserves the source global bp register.
    Import versions 1 and 2 retain their historical array-length/phase semantics
    solely for replay of existing recorded imports.

XY convention
    Version 3 uses the native lattice position for each source cell together
    with the native phase and exact lattice twist. The legacy reflected HC axes
    and importer phase constants remain available only to versioned replay.

Colour
    stap_colors stores a 24-bit RGB integer (e.g. 0xF7931E = orange).
    We convert to "#RRGGBB" and store in Strand.color for roundtrip fidelity.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Set, Tuple

from backend.core.constants import (
    BDNA_RISE_PER_BP,
    BDNA_TWIST_PER_BP_RAD,
    HONEYCOMB_COL_PITCH,
    HONEYCOMB_LATTICE_RADIUS,
    SQUARE_COL_PITCH,
    SQUARE_ROW_PITCH,
    SQUARE_TWIST_PER_BP_RAD,
)
from backend.core.models import (
    Design,
    DesignMetadata,
    Direction,
    Domain,
    Helix,
    LatticeType,
    LoopSkip,
    Strand,
    StrandType,
    Vec3,
)
from backend.core.crossover_positions import extract_crossovers_from_strands
from backend.core.sequences import domain_bp_range

# caDNAno grid dimensions (from cadnano2/views/styles.py defaults).
# HC: 30 rows × 32 cols, centre (15, 16).
# SQ: 50 rows × 50 cols, centre (25, 25).
_CADNANO_HC_MAX_ROWS: int = 30
_CADNANO_HC_MAX_COLS: int = 32
_CADNANO_HC_CENTER_ROW: int = _CADNANO_HC_MAX_ROWS // 2  # 15
_CADNANO_HC_CENTER_COL: int = _CADNANO_HC_MAX_COLS // 2  # 16

_CADNANO_SQ_MAX_ROWS: int = 50
_CADNANO_SQ_MAX_COLS: int = 50
_CADNANO_SQ_CENTER_ROW: int = _CADNANO_SQ_MAX_ROWS // 2  # 25
_CADNANO_SQ_CENTER_COL: int = _CADNANO_SQ_MAX_COLS // 2  # 25

# ── Helical phase offsets ─────────────────────────────────────────────────────
#
# DO NOT CHANGE THESE VALUES without explicit approval from the project owner.
# Phase constants affect every downstream system: 3D geometry, crossover arc
# routing, atomistic template alignment, FEM pre-stress, and XPBD constraints.
# A change that appears to fix one metric (e.g. crossover arc distance) will
# silently break many others.  Any proposed change must be approved first.
#
# Legacy HC import phase offsets (radians), pinned for v1/v2 replay.
# Current import geometry obtains the native phase from lattice.py instead.
_PHASE_FORWARD = math.radians(322.2)
_PHASE_REVERSE = math.radians(252.2)

# SQ phase offsets (radians).
_SQ_PHASE_FORWARD = math.radians(337.0)
_SQ_PHASE_REVERSE = math.radians(287.0)

# HC crossover period = 21 bp; SQ = 32 bp.  Used for lattice detection.
_HC_PERIOD: int = 21
_SQ_PERIOD: int = 32

# caDNAno2 HC row step (from honeycombpart.py: y = row * radius * 3 + stagger).
# This is 3 × LATTICE_RADIUS = 3.375 nm — NOT the NADOC ROW_PITCH of 2.25 nm.
_HC_ROW_STEP: float = 3.0 * HONEYCOMB_LATTICE_RADIUS  # 3.375 nm


def _cadnano_y_hc(row: int, col: int) -> float:
    """Physical Y (Y-down) of a caDNAno HC vstrand, per caDNAno2 source.

    honeycombpart.py::latticeCoordToPositionXY:
        if isOddParity(row, col):   # (row%2) ^ (col%2)
            y = row * radius * 3 + radius
        else:
            y = row * radius * 3
    """
    odd_parity = (row % 2) ^ (col % 2)
    return row * _HC_ROW_STEP + (HONEYCOMB_LATTICE_RADIUS if odd_parity else 0.0)


# ── Lattice detection ─────────────────────────────────────────────────────────


def _detect_lattice(vstrands: List[dict]) -> LatticeType:
    """Return HONEYCOMB or SQUARE based on the vstrand array length.

    Both HC and SQ use the same direction-parity rule ((row+col)%2==0 →
    FORWARD), so parity alone cannot distinguish the two lattice types.

    The reliable signal is the crossover period baked into the array length:
      - HC designs are created in 21-bp steps  → array_len % 21 == 0
      - SQ designs are created in 32-bp steps  → array_len % 32 == 0
      LCM(21, 32) = 672 bp, an astronomically large design; in practice all
      real designs are unambiguous.

    Fallback for ambiguous lengths (divisible by both or neither): treat as HC,
    which is the caDNAno default.
    """
    if not vstrands:
        return LatticeType.HONEYCOMB
    array_len = len(vstrands[0]["scaf"])
    is_hc = array_len % _HC_PERIOD == 0
    is_sq = array_len % _SQ_PERIOD == 0
    if is_sq and not is_hc:
        return LatticeType.SQUARE
    return LatticeType.HONEYCOMB


# ── Position helpers ──────────────────────────────────────────────────────────


def _helix_xy(
    cadnano_row: int,
    cadnano_col: int,
    max_row: int,
    min_col: int,
    max_y_cad: float,
    lattice: LatticeType,
) -> Tuple[float, float, int, int]:
    """Return (x_nm, y_nm, nadoc_nr, nadoc_nc) for a caDNAno vstrand.

    Honeycomb
    ---------
    Uses the exact caDNAno2 physical formula (honeycombpart.py):
        x    = col  * COL_PITCH                         (COL_PITCH = R√3)
        y_dn = row  * 3R + (R if odd_parity else 0)     (Y-down, R = 1.125 nm)

    The row step is 3R = 3.375 nm — NOT NADOC's 2.25 nm ROW_PITCH.
    Adjacent HC rows (row ± 1) within the same column are 2.25 nm or 4.5 nm
    apart depending on which direction gives an antiparallel neighbour.
    Each helix has exactly 3 antiparallel neighbours at 2.25 nm with 120° gaps.

    After Y-flip (NADOC is Y-up):  y = max_y_cad - y_dn
    max_y_cad is the maximum y_dn across all vstrands (precomputed by caller).

    Square
    ------
    x = (col - min_col) * 2.25 nm; y = -(max_row - row) * 2.25 nm (Y-negated so
    north = lower cadnano row = lower y, matching crossover offset table convention).
    """
    nc = cadnano_col - min_col
    nr = max_row - cadnano_row
    if lattice == LatticeType.HONEYCOMB:
        x = nc * HONEYCOMB_COL_PITCH
        y = max_y_cad - _cadnano_y_hc(cadnano_row, cadnano_col)
    else:
        x = nc * SQUARE_COL_PITCH
        y = -nr * SQUARE_ROW_PITCH
    return x, y, nr, nc


# ── Colour conversion ─────────────────────────────────────────────────────────


def _int_to_hex(color_int: int) -> str:
    """Convert a caDNAno 24-bit RGB integer to '#RRGGBB' string."""
    r = (color_int >> 16) & 0xFF
    g = (color_int >> 8) & 0xFF
    b = color_int & 0xFF
    return f"#{r:02X}{g:02X}{b:02X}"


def _hex_to_int(hex_color: str) -> int:
    """Convert '#RRGGBB' string to a 24-bit RGB integer."""
    h = hex_color.lstrip("#")
    return int(h, 16)


# ── Strand tracing ────────────────────────────────────────────────────────────


def _count_circular_strands(
    by_num: Dict[int, dict],
    strand_key: str,
    visited: Set[Tuple[int, int]],
) -> int:
    """Count circular strands: active positions with no 5′ end, not already visited.

    A circular strand has every position connected on both sides (prev != -1 and
    next != -1).  These are never found by _find_5primes and are silently skipped
    during normal tracing.  This function counts how many distinct circular strands
    exist among positions not already covered by linear strand tracing.
    """
    n_circular = 0
    remaining = set()
    for num, vs in by_num.items():
        for bp, (ph, pp, nh, np_) in enumerate(vs[strand_key]):
            if nh != -1 and ph != -1:  # both ends connected → candidate
                key = (num, bp)
                if key not in visited:
                    remaining.add(key)

    while remaining:
        start = next(iter(remaining))
        # Trace the cycle, consuming all positions in it.
        cur = start
        while cur in remaining:
            remaining.discard(cur)
            num, bp = cur
            _, _, nh, np_ = by_num[num][strand_key][bp]
            if nh == -1:
                break
            cur = (nh, np_)
        n_circular += 1

    return n_circular


def _find_5primes(by_num: Dict[int, dict], strand_key: str) -> List[Tuple[int, int]]:
    """Find all 5′ ends: positions where prev == (-1, -1) but next is valid."""
    starts: List[Tuple[int, int]] = []
    for num, vs in sorted(by_num.items()):
        for bp, (ph, pp, nh, np_) in enumerate(vs[strand_key]):
            if ph == -1 and nh != -1:
                starts.append((num, bp))
    return starts


def _trace(
    by_num: Dict[int, dict],
    start_num: int,
    start_bp: int,
    strand_key: str,
) -> List[Tuple[int, int]]:
    """Walk the linked list from (start_num, start_bp) to 3′ end.

    Returns ordered list of (helix_num, bp_index) pairs, 5′→3′.
    """
    path: List[Tuple[int, int]] = []
    visited: Set[Tuple[int, int]] = set()
    cur_num, cur_bp = start_num, start_bp
    while True:
        key = (cur_num, cur_bp)
        if key in visited:
            break  # circular — shouldn't happen in well-formed files
        visited.add(key)
        path.append(key)
        ph, pp, nh, np_ = by_num[cur_num][strand_key][cur_bp]
        if nh == -1:
            break
        cur_num, cur_bp = nh, np_
    return path


def _path_to_domains_and_xovers(
    path: List[Tuple[int, int]],
    helix_by_num: Dict[int, Helix],
    strand_id: str,
    strand_key: str = "scaf",
) -> Tuple[List[Domain], List[Tuple[int, int, int]]]:
    """Convert a 5′→3′ path to Domain list and raw crossover info.

    Returns:
        domains   — list of Domain objects
        xover_raw — list of (domain_index_before, next_helix_num, next_bp)
                    for each cross-helix step in the path.  The domain at
                    domain_index_before is the one ENDING at the crossover.
    """
    if not path:
        return [], []

    domains: List[Domain] = []
    xover_raw: List[Tuple[int, int, int]] = []

    seg_start_num, seg_start_bp = path[0]
    prev_num, prev_bp = path[0]

    for i in range(1, len(path)):
        cur_num, cur_bp = path[i]

        step = 1 if (prev_num % 2 == 0) == (strand_key == "scaf") else -1
        if cur_num == prev_num and cur_bp == prev_bp + step:
            # Still on same helix — extend current segment.
            prev_num, prev_bp = cur_num, cur_bp
            continue

        # Cross-helix jump: close the current domain.
        direction = Direction.FORWARD if (seg_start_num % 2 == 0) == (strand_key == "scaf") else Direction.REVERSE
        domains.append(
            Domain(
                helix_id=helix_by_num[seg_start_num].id,
                start_bp=seg_start_bp,
                end_bp=prev_bp,
                direction=direction,
            )
        )
        # Record crossover: (index of domain just closed, next helix num, next bp)
        xover_raw.append((len(domains) - 1, cur_num, cur_bp))

        # Start new segment.
        seg_start_num, seg_start_bp = cur_num, cur_bp
        prev_num, prev_bp = cur_num, cur_bp

    # Close final domain.
    direction = Direction.FORWARD if (seg_start_num % 2 == 0) == (strand_key == "scaf") else Direction.REVERSE
    domains.append(
        Domain(
            helix_id=helix_by_num[seg_start_num].id,
            start_bp=seg_start_bp,
            end_bp=path[-1][1],
            direction=direction,
        )
    )

    return domains, xover_raw


# ── Public import entry point ─────────────────────────────────────────────────


def import_cadnano(data: dict, *, importer_version: int = 3) -> Tuple["Design", List[str]]:
    """Parse a caDNAno v2 JSON dict and return a NADOC Design.

    Parameters
    ----------
    data : dict
        Parsed JSON from a .json caDNAno v2 file.
    importer_version : int
        Version 3 uses coherent native lattice axes, phase, twist and extents.
        Versions 1 and 2 are retained unchanged for recorded feature replay;
        version 2 preserves source lattice cells for crossover classification.

    Returns
    -------
    Design
        Fully populated topological Design.  Geometry (nucleotide positions)
        is computed on demand from the Helix axes as usual.
    """
    if type(importer_version) is not int or importer_version not in (1, 2, 3):
        raise ValueError("Unsupported caDNAno importer version")
    if importer_version < 3 and isinstance(data, dict) and "nadoc_roundtrip" in data:
        raise ValueError("NADOC caDNAno round-trip metadata requires importer version 3")
    from backend.core.conversion_integrity import validate_cadnano_source
    validate_cadnano_source(data)
    vstrands: List[dict] = data.get("vstrands", [])
    if not vstrands:
        raise ValueError("caDNAno file contains no vstrands.")

    # Keep a full reference dict for all vstrands (including stap-only ones) so
    # that circular-strand detection can scan them even if their scaf is empty.
    all_vstrands_by_num: Dict[int, dict] = {v["num"]: v for v in vstrands}

    # Drop empty vstrands — caDNAno files often include placeholder vstrands
    # with no active bases.  Keep any vstrand that has at least one active
    # scaffold OR staple entry; designs like the "Ultimate Polymer Hinge" have
    # structural arm helices that carry staples but no scaffold at all.
    vstrands = [
        v
        for v in vstrands
        if any(nh != -1 or ph != -1 for ph, pp, nh, np_ in v["scaf"])
        or any(nh != -1 or ph != -1 for ph, pp, nh, np_ in v["stap"])
    ]
    if not vstrands:
        raise ValueError("caDNAno file contains no vstrands with active bases.")

    lattice = _detect_lattice(vstrands)

    # ── Build helices ─────────────────────────────────────────────────────────
    # All helices share the same bp array length (caDNAno convention).
    array_len = len(vstrands[0]["scaf"])

    # Coordinate normalisation anchors.
    max_row = max(v["row"] for v in vstrands)
    min_col = min(v["col"] for v in vstrands)

    # For HC: precompute the Y-down maximum so Y-flip gives min y = 0.
    if lattice == LatticeType.HONEYCOMB:
        max_y_cad = max(_cadnano_y_hc(v["row"], v["col"]) for v in vstrands)
    else:
        max_y_cad = 0.0

    helices: List[Helix] = []
    helix_by_num: Dict[int, Helix] = {}

    for v in vstrands:
        row, col, num = v["row"], v["col"], v["num"]
        x, y, nr, nc = _helix_xy(row, col, max_row, min_col, max_y_cad, lattice)

        # Trim axis to the actual active bp range so blunt-end rings sit at
        # the real DNA ends, not the empty caDNAno array boundaries.
        scaf_arr = v["scaf"]
        stap_arr = v["stap"]
        _inactive = [-1, -1, -1, -1]
        active_bps = [
            bp
            for bp in range(array_len)
            if scaf_arr[bp] != _inactive or stap_arr[bp] != _inactive
        ]
        first_bp = active_bps[0] if active_bps else 0
        last_bp = active_bps[-1] if active_bps else array_len - 1

        direction = Direction.FORWARD if num % 2 == 0 else Direction.REVERSE
        if importer_version >= 3:
            from backend.core.lattice import (
                _lattice_direction,
                _lattice_phase_offset,
                _lattice_position,
                _lattice_twist,
            )

            # Source numbering fixes strand polarity; the lattice fixes the
            # neighbour/phase convention. A disagreement cannot be repaired by
            # silently changing one or by substituting forced ligations.
            if direction != _lattice_direction(row, col, lattice):
                raise ValueError(
                    f"caDNAno source helix {num} numbering contradicts lattice parity."
                )
            x, y = _lattice_position(row, col, lattice)
            twist = _lattice_twist(lattice)
            base_phase = _lattice_phase_offset(direction, lattice)
        elif lattice == LatticeType.SQUARE:
            twist = SQUARE_TWIST_PER_BP_RAD
            base_phase = (
                _SQ_PHASE_FORWARD
                if direction == Direction.FORWARD
                else _SQ_PHASE_REVERSE
            )
        else:
            twist = BDNA_TWIST_PER_BP_RAD
            base_phase = (
                _PHASE_FORWARD if direction == Direction.FORWARD else _PHASE_REVERSE
            )
        # geometry.py uses local_bp (0-based from first_bp) for the twist angle,
        # but caDNAno defines phase at bp=0 of the full array.  Bake in the shift
        # so that local_bp=0 yields the correct global phase at first_bp.
        phase = base_phase + first_bp * twist

        # Loop/skip: sum both arrays; caDNAno stores them separately but they
        # act at the same bp column.
        loop_skips: List[LoopSkip] = []
        for bp in range(array_len):
            lv = v["loop"][bp] if bp < len(v["loop"]) else 0
            sv = v["skip"][bp] if bp < len(v["skip"]) else 0
            if lv != 0:
                loop_skips.append(LoopSkip(bp_index=bp, delta=int(lv)))
            if sv != 0:
                # caDNAno skip is stored as -1 per base deleted
                loop_skips.append(LoopSkip(bp_index=bp, delta=int(sv)))

        helix = Helix(
            id=f"h_XY_{nr}_{nc}",
            axis_start=Vec3(x=x, y=y, z=first_bp * BDNA_RISE_PER_BP),
            axis_end=Vec3(
                x=x, y=y,
                z=(last_bp + (1 if importer_version >= 3 else 0)) * BDNA_RISE_PER_BP,
            ),
            phase_offset=phase,
            twist_per_bp_rad=twist,
            length_bp=(last_bp - first_bp + 1) if importer_version >= 3 else array_len,
            bp_start=first_bp,
            loop_skips=loop_skips,
            # Classification uses source lattice parity and neighbour orientation,
            # independently of the normalized display axes/IDs. Version 1 is
            # retained solely for replay of already-recorded imports.
            grid_pos=(row, col) if importer_version >= 2 or lattice == LatticeType.SQUARE else (nr, nc),
            direction=direction,
        )
        helices.append(helix)
        helix_by_num[num] = helix

    # ── Build stap_colors lookup: (vstrand_num, bp) → "#RRGGBB" ──────────────
    stap_color_map: Dict[Tuple[int, int], str] = {}
    for v in vstrands:
        for bp_idx, color_int in v.get("stap_colors", []):
            if color_int > 0:  # skip near-zero placeholder values
                stap_color_map[(v["num"], bp_idx)] = _int_to_hex(color_int)

    by_num: Dict[int, dict] = {v["num"]: v for v in vstrands}

    # ── Trace scaffold strands ────────────────────────────────────────────────
    strands: List[Strand] = []
    xover_raw_by_strand: Dict[str, List[Tuple[int, int, int]]] = {}
    scaf_visited: Set[Tuple[int, int]] = set()

    for start_num, start_bp in _find_5primes(by_num, "scaf"):
        path = _trace(by_num, start_num, start_bp, "scaf")
        scaf_visited.update(path)
        strand_id = f"scaf_{start_num}_{start_bp}"
        domains, raw = _path_to_domains_and_xovers(path, helix_by_num, strand_id)
        strand = Strand(
            id=strand_id,
            domains=domains,
            strand_type=StrandType.SCAFFOLD,
            sequence=None,
            color=None,
        )
        strands.append(strand)
        xover_raw_by_strand[strand_id] = raw

    # ── Trace staple strands ──────────────────────────────────────────────────
    stap_visited: Set[Tuple[int, int]] = set()

    for start_num, start_bp in _find_5primes(by_num, "stap"):
        path = _trace(by_num, start_num, start_bp, "stap")
        stap_visited.update(path)
        strand_id = f"stap_{start_num}_{start_bp}"
        domains, raw = _path_to_domains_and_xovers(path, helix_by_num, strand_id, strand_key="stap")
        color = stap_color_map.get((start_num, start_bp))
        strand = Strand(
            id=strand_id,
            domains=domains,
            strand_type=StrandType.STAPLE,
            sequence=None,
            color=color,
        )
        strands.append(strand)
        xover_raw_by_strand[strand_id] = raw

    # ── Detect circular strands ───────────────────────────────────────────────
    warnings: List[str] = []
    n_circ_scaf = _count_circular_strands(all_vstrands_by_num, "scaf", scaf_visited)
    n_circ_stap = _count_circular_strands(all_vstrands_by_num, "stap", stap_visited)
    if n_circ_stap:
        raise ValueError(f"{n_circ_stap} circular non-scaffold strands are unsupported; import would delete molecules.")
    if n_circ_scaf:
        for num, vs in sorted(by_num.items()):
            for bp, entry in enumerate(vs["scaf"]):
                if entry == [-1, -1, -1, -1] or (num, bp) in scaf_visited:
                    continue
                path = _trace(by_num, num, bp, "scaf")
                scaf_visited.update(path)
                sid = f"scaf_{num}_{bp}"
                domains, _ = _path_to_domains_and_xovers(path, helix_by_num, sid)
                strands.append(Strand(id=sid, domains=domains, strand_type=StrandType.SCAFFOLD))
        warnings.append(f"{n_circ_scaf} circular scaffold(s) imported as linear at a deterministic sequence origin; all bases retained.")

    if importer_version >= 3:
        from backend.core.cadnano_roundtrip import restore_roundtrip_metadata

        helices, strands = restore_roundtrip_metadata(
            data, helices, strands, lattice, helix_by_num
        )

    # ── Classify cross-helix transitions: real DX crossovers vs forced ligations ──
    crossovers, forced_ligations = extract_crossovers_from_strands(
        strands, helices, lattice
    )

    from backend.core.conversion_integrity import add_same_helix_junctions
    forced_ligations = add_same_helix_junctions(strands, forced_ligations)

    # ── Assemble Design ───────────────────────────────────────────────────────
    name = data.get("name", "Imported Design")
    # Strip .json extension if present
    if name.endswith(".json"):
        name = name[: -len(".json")]

    design = Design(
        helices=helices,
        strands=strands,
        lattice_type=lattice,
        crossovers=crossovers,
        forced_ligations=forced_ligations,
        metadata=DesignMetadata(name=name),
    )
    from backend.core.conversion_integrity import require_import_integrity
    require_import_integrity(design)
    return design, warnings


# ── Public export entry point ─────────────────────────────────────────────────


def check_cadnano_compatibility(design: Design) -> List[str]:
    """Return a list of informational/warning strings about the design's
    compatibility with caDNAno v2 export.  An empty list means clean export.
    Strings prefixed with 'ERROR' indicate export will fail outright.
    """
    from backend.core.interchange_compatibility import compatibility_report
    msgs = [("ERROR: " if i["severity"] == "error" else "WARNING: ") + i["label"] + ": " + i["effect"]
            for i in compatibility_report(design, "cadnano")["issues"]]
    if design.lattice_frames:
        msgs.append("INFO: Independent lattice frames are laid out separately in caDNAno. "
                    "Rigid 3D placements remain in the NADOC document, not caDNAno v2 JSON.")
    return msgs


def _assign_grid_coords(
    helices: List[Helix],
    helix_scaffold_dir: Dict[str, Optional[Direction]],
    lattice: LatticeType,
) -> tuple:
    """Recover caDNAno (row, col) and direction for each helix.

    Returns (rows, cols, export_dirs) — dicts keyed by helix_id.

    HC geometry
    -----------
    col pitch = HONEYCOMB_COL_PITCH (≈1.9486 nm); row step = 3R (3.375 nm).
    FORWARD rows have no stagger; REVERSE rows are staggered by +R in y_cad.
    Parity rule: (row+col)%2 == 0 → FORWARD.

    SQ geometry
    -----------
    col pitch = row pitch = SQUARE_COL_PITCH (2.25 nm); no stagger.
    Parity rule identical to HC: (row+col)%2 == 0 → FORWARD.
    """

    R = HONEYCOMB_LATTICE_RADIUS  # 1.125 nm (HC stagger unit)
    max_y = max(h.axis_start.y for h in helices)

    rows: Dict[str, int] = {}
    cols: Dict[str, int] = {}
    export_dirs: Dict[str, Direction] = {}

    def _direction_for_cell(row: int, col: int) -> Direction:
        return Direction.FORWARD if (row + col) % 2 == 0 else Direction.REVERSE

    def _center_rows_cols() -> None:
        # Centre in the caDNAno grid.  Offsets must have equal parity to
        # preserve FORWARD/REVERSE assignments (parity rule: (row+col)%2).
        if lattice == LatticeType.SQUARE:
            center_row, center_col = _CADNANO_SQ_CENTER_ROW, _CADNANO_SQ_CENTER_COL
        else:
            center_row, center_col = _CADNANO_HC_CENTER_ROW, _CADNANO_HC_CENTER_COL

        all_rows = list(rows.values())
        all_cols = list(cols.values())
        raw_row_off = center_row - (min(all_rows) + max(all_rows)) / 2
        raw_col_off = center_col - (min(all_cols) + max(all_cols)) / 2

        # Python's round() is banker-rounded at .5.  Search nearby integer
        # offsets instead so we pick the closest parity-preserving placement
        # deterministically without accidentally flipping every helix parity.
        base_row = math.floor(raw_row_off)
        base_col = math.floor(raw_col_off)
        candidates: list[tuple[float, int, int, int, int]] = []
        for row_off in range(base_row - 2, base_row + 4):
            for col_off in range(base_col - 2, base_col + 4):
                if (row_off + col_off) % 2 != 0:
                    continue
                err = (row_off - raw_row_off) ** 2 + (col_off - raw_col_off) ** 2
                candidates.append((err, abs(row_off), abs(col_off), row_off, col_off))
        _, _, _, row_off, col_off = min(candidates)
        for h_id in rows:
            rows[h_id] += row_off
            cols[h_id] += col_off

    # Native NADOC helices and modern imports carry the intended lattice cell.
    # Prefer it over recovering cells from XY, because XY recovery has to infer a
    # Y-flip and can move a honeycomb row by one, flipping parity and therefore
    # the caDNAno neighbor/crossover lattice.
    if all(h.grid_pos is not None for h in helices):
        from backend.core.lattice_frame_layout import packed_frame_cells
        frame_cells = (packed_frame_cells(helices)
                       if any(h.lattice_frame_id is not None for h in helices) else {})
        for h in helices:
            row, col = frame_cells.get(h.id, h.grid_pos)  # type: ignore[misc]
            rows[h.id] = int(row)
            cols[h.id] = int(col)
            export_dirs[h.id] = _direction_for_cell(int(row), int(col))
        # Normalizing imported lattice cells can flip the common parity origin.
        # A uniform cell translation restores numbering without reversing DNA.
        desired = {h.id: helix_scaffold_dir[h.id] or h.direction for h in helices}
        if desired and all(desired[h.id] is not None and desired[h.id] != export_dirs[h.id] for h in helices):
            for h in helices:
                cols[h.id] += 1
                export_dirs[h.id] = desired[h.id]
        _center_rows_cols()
        return rows, cols, export_dirs

    if lattice == LatticeType.SQUARE:
        col_pitch = SQUARE_COL_PITCH  # 2.25 nm
        row_step = SQUARE_ROW_PITCH  # 2.25 nm (uniform, no stagger)
    else:
        col_pitch = HONEYCOMB_COL_PITCH
        row_step = _HC_ROW_STEP  # 3.375 nm

    for h in helices:
        nc = round(abs(h.axis_start.x) / col_pitch)
        col = nc
        cols[h.id] = col
        delta_y = max_y - h.axis_start.y

        direction = helix_scaffold_dir[h.id]

        if lattice == LatticeType.SQUARE:
            # SQ: no stagger — both directions use the same row formula.
            # Only the parity constraint differs.
            row = round(delta_y / row_step)
            if direction is None:
                # Infer: pick whichever parity gives better fit (same formula,
                # just choose parity that rounds more cleanly).
                if (row + col) % 2 == 0:
                    export_dirs[h.id] = Direction.FORWARD
                else:
                    export_dirs[h.id] = Direction.REVERSE
                rows[h.id] = row
            elif direction == Direction.FORWARD:
                if (row + col) % 2 != 0:
                    row += 1
                rows[h.id] = row
                export_dirs[h.id] = Direction.FORWARD
            else:  # REVERSE
                if (row + col) % 2 != 1:
                    row += 1
                rows[h.id] = row
                export_dirs[h.id] = Direction.REVERSE
        else:
            # HC: FORWARD rows have y_cad = row*3R; REVERSE = row*3R + R.
            if direction is None:
                row_f = round(delta_y / row_step)
                if (row_f % 2) != (col % 2):
                    row_f += 1
                err_f = abs(delta_y - row_f * row_step)

                row_r = round((delta_y - R) / row_step)
                if (row_r % 2) == (col % 2):
                    row_r += 1
                err_r = abs(delta_y - R - row_r * row_step)

                if err_f <= err_r:
                    rows[h.id] = row_f
                    export_dirs[h.id] = Direction.FORWARD
                else:
                    rows[h.id] = row_r
                    export_dirs[h.id] = Direction.REVERSE

            elif direction == Direction.FORWARD:
                row = round(delta_y / row_step)
                if (row % 2) != (col % 2):
                    row += 1
                rows[h.id] = row
                export_dirs[h.id] = Direction.FORWARD

            else:  # REVERSE
                row = round((delta_y - R) / row_step)
                if (row % 2) == (col % 2):
                    row += 1
                rows[h.id] = row
                export_dirs[h.id] = Direction.REVERSE

    _center_rows_cols()

    return rows, cols, export_dirs


def _export_layout(design: Design) -> dict:
    """Compute the caDNAno grid layout + bp offset shared by every exporter.

    Returns a dict with the pieces both ``export_cadnano`` (array building) and
    ``export_cadnano_with_labels`` (node-identity map for the SNUPI comparator)
    need, so the two never drift:

        helices          — design.helices
        rows, cols       — {helix_id: int} caDNAno grid cell
        export_dirs      — {helix_id: Direction}
        sorted_helices   — helices in (row, col) order == the vstrands array order
        helix_num_map    — {helix_id: caDNAno num}  (even=FORWARD, odd=REVERSE)
        offset           — uniform non-negative bp shift applied on export
        array_len        — canonical fixed array width (lattice-period multiple)
    """
    helices = design.helices
    if not helices:
        raise ValueError("Design has no helices.")

    # ── Scaffold direction per helix ────────────────────────────────────────────
    helix_scaffold_dir: Dict[str, Optional[Direction]] = {h.id: None for h in helices}
    for strand in design.strands:
        if strand.strand_type != StrandType.SCAFFOLD:
            continue
        for domain in strand.domains:
            helix_scaffold_dir[domain.helix_id] = domain.direction

    # ── Assign (row, col) from XY positions ────────────────────────────────────
    rows, cols, export_dirs = _assign_grid_coords(
        helices, helix_scaffold_dir, design.lattice_type
    )

    # ── Assign caDNAno num (even=FORWARD, odd=REVERSE) ─────────────────────────
    sorted_helices = sorted(helices, key=lambda h: (rows[h.id], cols[h.id]))
    helix_num_map: Dict[str, int] = {}
    fwd_i = rev_i = 0
    for h in sorted_helices:
        if export_dirs[h.id] == Direction.FORWARD:
            helix_num_map[h.id] = fwd_i * 2
            fwd_i += 1
        else:
            helix_num_map[h.id] = rev_i * 2 + 1
            rev_i += 1

    # ── Determine bp offset + canonical array width ─────────────────────────────
    min_bp = 0
    max_bp = 0
    seen_any = False
    for strand in design.strands:
        for domain in strand.domains:
            if domain.helix_id not in helix_num_map:
                continue
            for bp in domain_bp_range(domain):
                if not seen_any:
                    min_bp = max_bp = bp
                    seen_any = True
                else:
                    min_bp = min(min_bp, bp)
                    max_bp = max(max_bp, bp)
    for h in helices:
        for ls in h.loop_skips:
            min_bp = min(min_bp, ls.bp_index)
            max_bp = max(max_bp, ls.bp_index)

    period = _SQ_PERIOD if design.lattice_type == LatticeType.SQUARE else _HC_PERIOD
    offset = 0
    if min_bp < 0:
        offset = math.ceil((-min_bp) / period) * period
    needed = max_bp + offset + 1
    array_len = max(math.ceil(needed / period), 1) * period

    return {
        "helices": helices,
        "rows": rows,
        "cols": cols,
        "export_dirs": export_dirs,
        "sorted_helices": sorted_helices,
        "helix_num_map": helix_num_map,
        "offset": offset,
        "array_len": array_len,
    }


def export_cadnano(design: Design) -> dict:
    """Convert a NADOC Design to a caDNAno v2 JSON dict.

    Supports HC and SQ designs (native or imported).  Raises ValueError if
    helix positions cannot be mapped to valid caDNAno grid coordinates.

    Algorithm
    ---------
    1. Recover caDNAno (row, col) via _assign_grid_coords():
       HC  — col = round(|x|/COL_PITCH); FORWARD row via 3R step+stagger.
       SQ  — col = round(|x|/2.25nm);    row via uniform 2.25 nm step.
       Both: centre result in the caDNAno default grid.
    2. Assign unique num: even for FORWARD, odd for REVERSE.
    3. Build scaf/stap linked-list arrays from Domain objects.
    4. Write loop/skip from Helix.loop_skips; stap_colors from Strand.color.
    """
    if design.lattice_type not in (LatticeType.HONEYCOMB, LatticeType.SQUARE):
        raise NotImplementedError("caDNAno export only supports HC and SQ lattices.")

    helices = design.helices
    if not helices:
        raise ValueError("Design has no helices.")

    # Grid layout + bp offset (shared with export_cadnano_with_labels).
    #
    # NADOC domains carry GLOBAL bp indices that can be negative (e.g. a scaffold
    # overhang extruded before bp 0) or exceed the helix length_bp (extra bases,
    # resize-through-boundary).  caDNAno arrays are 0-based and fixed-width, so the
    # layout shifts every bp by one uniform non-negative offset — uniform across all
    # helices to keep crossover / loop-skip columns aligned — and sizes the array to
    # the true span rounded up to the lattice period so the caDNAno app renders it.
    from backend.core.interchange_compatibility import require_exportable
    require_exportable(design, "cadnano")
    design = design.model_copy(update={"strands": design.active_strands()})
    layout = _export_layout(design)
    rows, cols = layout["rows"], layout["cols"]
    sorted_helices = layout["sorted_helices"]
    helix_num_map = layout["helix_num_map"]
    offset = layout["offset"]
    array_len = layout["array_len"]

    # ── Build linked-list arrays ────────────────────────────────────────────────
    scaf_arrs: Dict[str, List[List[int]]] = {
        h.id: [[-1, -1, -1, -1] for _ in range(array_len)] for h in helices
    }
    stap_arrs: Dict[str, List[List[int]]] = {
        h.id: [[-1, -1, -1, -1] for _ in range(array_len)] for h in helices
    }

    def _fill_strand(strand: Strand, arrays: Dict[str, List[List[int]]]) -> None:
        domains = strand.domains
        n_domains = len(domains)
        for d_idx, domain in enumerate(domains):
            if domain.helix_id not in helix_num_map:
                continue  # overhang on a helix not in design.helices — skip
            h_num = helix_num_map[domain.helix_id]
            # Shift all bp indices by the global offset so nothing is negative.
            bp_list = [b + offset for b in domain_bp_range(domain)]
            n = len(bp_list)
            prev_d = domains[d_idx - 1] if d_idx > 0 or strand.circular else None
            next_d = domains[(d_idx + 1) % n_domains] if d_idx < n_domains - 1 or strand.circular else None
            for i, bp in enumerate(bp_list):
                if i > 0:
                    ph, pp = h_num, bp_list[i - 1]
                elif prev_d is not None and prev_d.helix_id in helix_num_map:
                    ph = helix_num_map[prev_d.helix_id]
                    pp = prev_d.end_bp + offset
                else:
                    ph, pp = -1, -1
                if i < n - 1:
                    nh, np_ = h_num, bp_list[i + 1]
                elif next_d is not None and next_d.helix_id in helix_num_map:
                    nh = helix_num_map[next_d.helix_id]
                    np_ = next_d.start_bp + offset
                else:
                    nh, np_ = -1, -1
                arrays[domain.helix_id][bp] = [ph, pp, nh, np_]

    for strand in design.strands:
        if strand.is_scaffold:
            _fill_strand(strand, scaf_arrs)
        else:
            _fill_strand(strand, stap_arrs)

    # ── stap_colors ────────────────────────────────────────────────────────────
    stap_colors_map: Dict[str, List[List[int]]] = {h.id: [] for h in helices}
    for strand in design.strands:
        if strand.strand_type != StrandType.STAPLE or not strand.domains:
            continue
        color_int = _hex_to_int(strand.color) if strand.color else 0xF7931E
        bp_5p = strand.domains[0].start_bp + offset
        h_id = strand.domains[0].helix_id
        if h_id in stap_colors_map:
            stap_colors_map[h_id].append([bp_5p, color_int])

    # ── loop / skip arrays ─────────────────────────────────────────────────────
    loop_map: Dict[str, List[int]] = {}
    skip_map: Dict[str, List[int]] = {}
    for h in helices:
        loop_arr = [0] * array_len
        skip_arr = [0] * array_len
        for ls in h.loop_skips:
            bp_i = ls.bp_index + offset
            if 0 <= bp_i < array_len:
                if ls.delta > 0:
                    loop_arr[bp_i] = ls.delta
                elif ls.delta < 0:
                    skip_arr[bp_i] = ls.delta
        loop_map[h.id] = loop_arr
        skip_map[h.id] = skip_arr

    # ── Assemble vstrands ──────────────────────────────────────────────────────
    vstrands = []
    for h in sorted_helices:
        vstrands.append(
            {
                "row": rows[h.id],
                "col": cols[h.id],
                "num": helix_num_map[h.id],
                "scaf": scaf_arrs[h.id],
                "stap": stap_arrs[h.id],
                "loop": loop_map[h.id],
                "skip": skip_map[h.id],
                "stap_colors": stap_colors_map[h.id],
                "scaf_colors": [],
            }
        )

    result = {
        "name": design.metadata.name or "NADOC Export",
        "vstrands": vstrands,
    }
    from backend.core.cadnano_roundtrip import attach_roundtrip_metadata
    return attach_roundtrip_metadata(result, design, layout)


def export_cadnano_with_labels(design: Design) -> Tuple[dict, List[dict]]:
    """Export caDNAno JSON *and* a per-node identity map for the SNUPI comparator.

    Returns ``(cadnano_dict, labels)``.  ``labels`` is ordered exactly like the
    exported ``vstrands`` array — which is the order SNUPI assigns its ``H1``,
    ``H2``, … chains — so ``labels[k]`` describes SNUPI chain ``f"H{k+1}"``:

        {
          "snupi_chain_index": k,        # 0-based; SNUPI chain id == f"H{k+1}"
          "num": int,                    # caDNAno vstrand num
          "helix_id": str,               # NADOC Helix.id
          "direction": "FORWARD"|"REVERSE",
          "bases": [
            {"cadnano_base": b, "global_bp": b - offset, "duplex": bool}, ...
          ],                             # ascending caDNAno base order
        }

    ``duplex`` is True where both a scaffold and a staple occupy the column — the
    base-pair nodes SNUPI's FE (and NADOC's mimic mesh) place one node on.  This
    is the topological anchor for node correspondence: it maps SNUPI's opaque
    (chain, resSeq) node labels back to NADOC ``(helix_id, global_bp)`` keys
    without relying on geometry (so it survives symmetric bundles).  The caller
    validates it spatially before trusting any RMSD/RMSF/MAC number.
    """
    cad = export_cadnano(design)
    layout = _export_layout(design)
    offset = layout["offset"]
    export_dirs = layout["export_dirs"]
    helix_num_map = layout["helix_num_map"]
    num_to_hid = {num: hid for hid, num in helix_num_map.items()}
    _inactive = [-1, -1, -1, -1]

    labels: List[dict] = []
    for k, vs in enumerate(cad["vstrands"]):
        num = vs["num"]
        hid = num_to_hid.get(num)
        scaf, stap = vs["scaf"], vs["stap"]
        bases: List[dict] = []
        for b in range(len(scaf)):
            has_scaf = scaf[b] != _inactive
            has_stap = stap[b] != _inactive
            if not (has_scaf or has_stap):
                continue
            bases.append(
                {
                    "cadnano_base": b,
                    "global_bp": b - offset,
                    "duplex": bool(has_scaf and has_stap),
                }
            )
        direction = export_dirs.get(hid)
        labels.append(
            {
                "snupi_chain_index": k,
                "num": num,
                "helix_id": hid,
                "direction": direction.value if direction is not None else None,
                "bases": bases,
            }
        )
    return cad, labels
