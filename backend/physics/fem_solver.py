"""
CanDo-style Finite Element Method (FEM) solver for DNA origami.

Models each helix as a sequence of Euler-Bernoulli beam elements.  Crossovers
are either rigid penalty springs (standard DX crossovers) or compliant WLC
springs (crossovers with extra ssDNA bases — NADOC extension over CanDo).

Reference parameters from Castro et al., Nature Methods 8, 221-229 (2011):
  EA  = 1100 pN      stretch stiffness
  EI  = 230  pN·nm²  bending stiffness (isotropic)
  GJ  = 460  pN·nm²  torsional stiffness

ssDNA WLC spring constant (Marko & Siggia 1995):
  k_ss = 3 k_BT / (2 L_c L_p)   (low-force regime, translational spring only)
  L_p  = 1.5 nm, L_c = n_bases × 0.63 nm/base, k_BT = 4.11 pN·nm @ 310 K

Architecture notes
──────────────────
- FEM nodes sit on the helix axis, one per active bp.
- Node DOF ordering: [u_x, u_y, u_z, θ_x, θ_y, θ_z] (translations then rotations).
  The beam axis is the LOCAL z direction.
- Global stiffness K is assembled as a scipy lil_matrix (n_dof × n_dof) then
  converted to csr for solving.
- Boundary condition: pin all 6 DOF at node 0 of the first helix to remove
  the 6 rigid-body modes.
- Crossovers couple connected axis nodes as stiff rigid links (u_B = u_A + θ_A×r_AB).
- Pre-stress (assemble_prestress_force): loop/skip eigenstrain + the square-lattice
  register over-twist (SQ helices are intrinsically over-wound vs their natural helicity,
  so they carry a global twist even with no loop/skips — see assemble_prestress_force).
  Honeycomb without loop/skips relaxes to u ≈ 0.
- RMSF is computed from the 30 lowest eigenmodes of the free-DOF stiffness
  matrix: RMSF_i = sqrt(k_BT × Σ_m φ²_m,i / λ_m)
"""

from __future__ import annotations

from backend.core.solver_progress import DYNAMICS_STEPS

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.sparse import coo_matrix, lil_matrix
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import eigsh, spsolve

from backend.core.constants import (
    BDNA_RISE_PER_BP,
    BDNA_TWIST_PER_BP_RAD,
    SQUARE_TWIST_PER_BP_RAD,
)
from backend.core.geometry import _frame_from_helix_axis
from backend.physics.fem_posed import (
    PosedReference, default_prestress, relative_spring_block, requires_pose,
)
from backend.core.models import Design, Direction, LatticeType, StrandType
from backend.core.sequences import domain_bp_range


# ── Duplex-core bp extraction ─────────────────────────────────────────────────


def _duplex_bp_per_helix(design: Design) -> Dict[str, set]:
    """Per helix, the bp indices that behave as double-stranded DNA (the duplex core).

    Two duplex sources, UNIONED:

    * ``scaffold ∧ staple`` — the classic origami duplex. Excludes ssDNA overhangs,
      the auto_scaffold cap extension past the staples, and single-stranded scaffold,
      matching CanDo's "nodes = base pairs" convention.
    * ``(forward ∧ reverse) ∧ linker`` — a LINKER strand (materialized by
      ``connect_overhangs``) hybridizes to a partner backbone: a linked overhang is
      *staple ∧ linker* and a ds ``__lnk__`` bridge is *linker ∧ linker*. A bp is
      linker-duplex when a FORWARD and a REVERSE backbone both cover it AND at least
      one of them is the linker. The ``∧ linker`` gate makes this term **empty on any
      design with no linker strands**, so the classic term is returned byte-for-byte
      unchanged there (no exp36-calibration shift). A ss linker's ``__lnk__`` bridge
      has only ONE backbone → excluded (it is the compliant ssDNA tether, not duplex).
    """
    scaf: Dict[str, set] = {h.id: set() for h in design.helices}
    stap: Dict[str, set] = {h.id: set() for h in design.helices}
    fwd: Dict[str, set] = {h.id: set() for h in design.helices}
    rev: Dict[str, set] = {h.id: set() for h in design.helices}
    link: Dict[str, set] = {h.id: set() for h in design.helices}
    for s in design.strands:
        if s.is_reference:
            continue
        target = scaf if s.strand_type == StrandType.SCAFFOLD else stap
        is_linker = s.strand_type == StrandType.LINKER
        for dm in s.domains:
            if dm.helix_id not in scaf:
                continue
            rng = set(
                domain_bp_range(dm)
            )  # materialize: reused across the buckets below
            target[dm.helix_id].update(rng)
            (fwd if dm.direction == Direction.FORWARD else rev)[dm.helix_id].update(rng)
            if is_linker:
                link[dm.helix_id].update(rng)
    return {
        hid: (scaf[hid] & stap[hid]) | (fwd[hid] & rev[hid] & link[hid]) for hid in scaf
    }


def _nick_bps_per_helix(design: Design) -> Dict[str, set]:
    """Per helix, the bp indices at a strand 5'/3' terminus (a nick).

    A nick is a break in one of the two duplex backbones; CanDo softens the local
    bending + torsional stiffness there by NICK_FACTOR (0.01). We take every strand's
    first-domain 5' bp and last-domain 3' bp on their respective helices.
    """
    nicks: Dict[str, set] = {h.id: set() for h in design.helices}
    for s in design.strands:
        if s.is_reference or not s.domains:
            continue
        d5, d3 = s.domains[0], s.domains[-1]
        if d5.helix_id in nicks:
            nicks[d5.helix_id].add(d5.start_bp)
        if d3.helix_id in nicks:
            nicks[d3.helix_id].add(d3.end_bp)
    return nicks


# ── CanDo default geometry + mechanics (cando-dna-origami.org defaults) ────────
# These are the exact CanDo submission defaults so the FEM matches the reference solver.
FEM_RISE_PER_BP = 0.34  # nm — axial rise per bp (CanDo; NADOC's BDNA_RISE_PER_BP=0.334)
HELIX_DIAMETER = 2.25  # nm — helix diameter (cross-section geometry from NADOC axes)
BP_PER_TURN = 10.5  # bp — crossover spacing / helicity

# Square-lattice REGISTER over-twist (emergent global twist that exists with ZERO loop/skips).
# The square-lattice crossover geometry demands ~10.67 bp/turn (SQUARE_TWIST_PER_BP = 33.75°/bp)
# while the duplex's natural helicity is ~10.5 bp/turn (BDNA = 34.3°/bp). That per-bp mismatch is
# a rest-twist eigenstrain the crossovers cannot relax → a global bundle twist, which CanDo
# reproduces (e.g. 3x6x400 unskipped ≈ +64°) and which deletions are placed to relieve. Honeycomb
# has natural == lattice helicity, so this term is exactly zero there (battery untouched). Lattice-
# INVARIANT physics: the twist is emergent from the crossover register, not a per-lattice constant.
_SQ_REGISTER_TWIST_PER_BP_RAD = (
    BDNA_TWIST_PER_BP_RAD - SQUARE_TWIST_PER_BP_RAD
)  # ≈ +0.55°/bp
# Fraction of one bp of natural twist that a single deletion relieves from the register over-twist.
# The exact per-skip register recipe is not published (the least-documented CanDo step); this is
# calibrated to the CanDo web solver on 3x6x400 (unskipped +64° → 150-skip +24.8°) and cross-checked
# for direction/magnitude on 2x3x100. Exposed as a constant so it can be refined against more data.
SQ_SKIP_RELIEF_FACTOR = 0.5

EA_DS = 1100.0  # pN — dsDNA axial stretch stiffness
EI_DS = 230.0  # pN·nm² — dsDNA bending stiffness (isotropic)
GJ_DS = 460.0  # pN·nm² — dsDNA torsional stiffness
NICK_FACTOR = (
    0.01  # nicked backbone: bending + torsional stiffness ×0.01, axial retained
)
L_P_SS = 1.5  # nm — ssDNA persistence length
RISE_SS = 0.63  # nm — ssDNA rise per base (single-stranded)
KBT = 4.11  # pN·nm — thermal energy at ~298 K (CanDo RMSF reference temperature)
SNUPI_DEFAULT_MGCL2_M = (
    0.02  # SNUPI's 20 mM MgCl₂ buffer — default salt for the ES Debye length (G12)
)

K_PENALTY = 1.0e6  # pN/nm — effective spring constant for "rigid" crossovers
# E-field body load: the shared field descriptor stores force-per-NUCLEOTIDE in pN
# (the cross-engine-comparable value; oxDNA applies exactly this per bead — see
# oxdna_interface.OXDNA_FORCE_PN + project_oxdna_efield). A duplex FEM axis node
# carries BOTH strands of one bp = two charged backbones, so its nodal load is
# 2 × force_per_nt along the field direction (same convention, doubled per node).
FEM_FIELD_CHARGES_PER_NODE = 2
N_RMSF_MODES = (
    200  # lowest eigenmodes for RMSF (CanDo uses 200 modes + equipartition @ 298 K)
)
N_THERMAL_FRAMES = (
    48  # compact, deterministic 298 K NMA ensemble for CanDo-style playback
)
_MIN_FEM_NODES = (
    2  # a beam FEM needs ≥1 element (2 nodes); fewer duplex bp → nothing to solve
)

# Crossover = rigid zero-length link (CanDo). Modeled as a stiff beam spanning the
# inter-helix offset: it couples the two duplex nodes with the correct rigid-link geometry
# (u_B = u_A + θ_A × r_AB), so the bundle bends as a composite AND the axial differential
# that creates the bend is preserved — unlike a zero-relative-displacement spring, which
# over-constrains the axial DOF and suppresses the bend.
XOVER_STIFF_SCALE = (
    100.0  # crossover-link stiffness relative to DNA (≈10× stiffer coupling)
)


# ── Mesh data structures ───────────────────────────────────────────────────────


@dataclass
class FEMNode:
    """One node on the helix axis; 6 DOF.

    ``kind`` distinguishes the two node classes (SS-0, see ``snupi_ssdna`` and
    ``memory/project_snupi_ssdna.md``):

    * ``"bp"`` — a duplex-core base pair. The ONLY class SNUPI has, and the only class
      that enters the static stiffness matrix and the NMA. Every node is this today.
    * ``"ss"`` — a single-stranded nucleotide on a free tail (overhang / dangling scaffold
      end). A NADOC extension beyond published SNUPI, added in SS-2. It participates in the
      Langevin dynamics only — **never** in ``assemble_global_stiffness`` / the NMA, because
      a floppy tail's near-zero eigenvalues would flood the 200-mode basis and destroy the
      validated duplex-core RMSF.

    ``direction`` is set on ``ss`` nodes so a tail bead maps back to its render bead key
    ``(helix_id, bp, direction)``; it stays None on ``bp`` nodes (a bp has both backbones).
    """

    helix_id: str
    global_bp: int  # global bp index (matches NucleotidePosition.bp_index)
    position: np.ndarray  # 3D axis position, nm
    kind: str = "bp"  # "bp" | "ss"
    direction: Optional[str] = None  # ss nodes only: the backbone this nucleotide is on


@dataclass
class FEMElement:
    """Two-node beam element. Used both for the DNA duplex (default DNA stiffness) and
    for crossover rigid links (stiff, spanning the inter-helix offset)."""

    node_i: int  # index into FEMMesh.nodes
    node_j: int  # index into FEMMesh.nodes (j = i+1 along helix for DNA)
    length: float  # nm
    R: np.ndarray  # 3×3 rotation: columns = [x̂, ŷ, ẑ_local] in global frame
    ea: float = (
        EA_DS  # per-element stiffness (crossover links override with rigid values)
    )
    ei: float = EI_DS
    gj: float = GJ_DS
    # SNUPI motif family for material="snupi" (see snupi_material). Intra-helix duplex steps
    # only: "regular_bp" or "nicked_bp". Ignored by the cando (isotropic ea/ei/gj) path.
    motif_family: str = "regular_bp"
    # G1: the element's specific bp-step motif key (e.g. "AG/CT") resolved from the design
    # sequence, for the SEQUENCE-specific 6×6 (material="snupi"). None → the assembler uses
    # the family sequence-mean (unassigned sequence, an N base, or a non-addressable family).
    motif: Optional[str] = None
    # G2: bp-frame-registered element frame (cols [x̂,ŷ,ẑ], ẑ=axis) with the transverse axes tied
    # to the base-pair orientation (local y = C1'–C1' cross-strand dir → Roll/EIy), so the
    # anisotropic bending EIy≠EIz is oriented per-bp instead of in an arbitrary phase. Used ONLY
    # by the RMSF NMA under material="snupi" (bp_registered_frame=True); None → fall back to el.R.
    R_bp: Optional[np.ndarray] = None
    # G9/SS-1: SNUPI's ssDNA element. When set, this beam is not duplex at all — it is the
    # single collapsed beam SNUPI puts across a run of `ss_nt` UNPAIRED nucleotides bridging
    # two bp nodes (an interior scaffold gap or a cross-helix ssDNA hop). It is ISOTROPIC:
    # `ea`/`ei`/`gj` come from snupi_material.ssdna_element and are assembled with the plain
    # Euler-Bernoulli `_beam_stiffness_local`, bypassing the anisotropic motif 6×6 entirely.
    # `length` is then the WLC RMS end-to-end REST length (SNUPI's), not the node separation —
    # so the element carries the real pre-tension in the corotational solve. Only emitted for
    # material="snupi"; None on every duplex/crossover beam and on the whole cando path.
    ss_nt: Optional[int] = None


@dataclass
class FEMSpring:
    """
    Spring constraint between two nodes (crossover junction).

    Enforces zero *relative* displacement: both nodes must move by the same
    amount.  k_rot = 0 for ssDNA linkers (translational spring only).
    No pre-stress force is stored here; the spring contributes only to K.
    """

    node_i: int
    node_j: int
    k_trans: float
    k_rot: float


@dataclass
class FEMRigidLink:
    """Crossover as a RIGID zero-length link (CanDo). Enforces exact rigid-body
    kinematics between the two duplex nodes: u_j = u_i + θ_i × r_ij and θ_j = θ_i,
    where r_ij is the inter-helix offset. Applied as a penalty on the constraint
    residual C·d = 0 — unlike a stiff beam it has NO residual compliance, so the bundle
    bends as a true composite and the twist damping is not defeated by soft (nicked) helices."""

    node_i: int
    node_j: int
    offset: np.ndarray  # r_ij = pos_j − pos_i (nm)
    # G3: SNUPI crossover class for material="snupi" — "double_co" (both backbones tether the
    # helix pair — a reciprocal DX) or "single_co" (a lone backbone crossing, ~much softer).
    # ds linker bridges + the cando path ignore this (they use double_co / rigid penalty).
    co_type: str = "double_co"


@dataclass
class FEMMesh:
    nodes: List[FEMNode] = field(default_factory=list)
    elements: List[FEMElement] = field(default_factory=list)
    springs: List[FEMSpring] = field(default_factory=list)
    rigid_links: List[FEMRigidLink] = field(default_factory=list)
    posed: Optional[PosedReference] = None


# ── Mesh builder ──────────────────────────────────────────────────────────────


def _forward_base_map(design: Design) -> Dict[Tuple[str, int], str]:
    """``{(helix_id, global_bp): base}`` giving the FORWARD-strand base (5'→3' in
    increasing bp — the NADOC convention, models.py) at each scaffold position.

    Sourced from the scaffold sequence (``build_scaffold_base_map``): where the scaffold
    runs FORWARD the base is taken directly; where it runs REVERSE the forward-strand base
    is its Watson-Crick complement.  The FEM duplex core is scaffold ∩ staple, so the
    scaffold covers every duplex node.  Loop positions (2 bases at one bp) contribute their
    first base.  Empty when the scaffold is unsequenced → G1 falls back to the family mean.
    """
    from backend.core.sequences import build_scaffold_base_map, complement_base

    scaf = build_scaffold_base_map(design)
    out: Dict[Tuple[str, int], str] = {}
    for (h, bp, dval), bases in scaf.items():
        if not bases:
            continue
        b = bases[0].upper()
        out[(h, bp)] = b if dval == Direction.FORWARD.value else complement_base(b)
    return out


def _bp_cross_strand_map(design: Design) -> Dict[Tuple[str, int], np.ndarray]:
    """``{(helix_id, global_bp): C1'–C1' cross-strand unit vector}`` (G2).

    The base-pair long axis (3DNA y / Slide direction) at each bp, from NADOC's own locked
    groove geometry (``nucleotide_positions_arrays`` FORWARD ``base_normals`` =
    ``normalize(rev_backbone − fwd_backbone)``). It rotates with the helical twist (~34°/bp), so
    registering the element's transverse frame to it (local y ∥ this) orients the anisotropic
    bending EIy (Roll, about the long axis) vs EIz (Tilt) per-bp instead of in an arbitrary phase.
    """
    from backend.core.geometry import nucleotide_positions_arrays

    out: Dict[Tuple[str, int], np.ndarray] = {}
    for helix in design.helices:
        try:
            arr = nucleotide_positions_arrays(helix)
        except Exception:  # noqa: BLE001 — degenerate helix (zero axis) → skip
            continue
        dirs = arr["directions"]
        bps = arr["bp_indices"]
        bn = arr["base_normals"]
        fwd = dirs == 0
        for gbp, v in zip(bps[fwd], bn[fwd]):
            out[(helix.id, int(gbp))] = np.asarray(v, dtype=float)
    return out


def _register_bp_frame(axis_hat: np.ndarray, cross_strand: np.ndarray) -> np.ndarray:
    """Element frame (cols [x̂,ŷ,ẑ]) with ẑ=axis and ŷ = the bp cross-strand direction projected
    ⊥ to the axis (the Roll/EIy bending axis, SI eq 3.18); x̂ = ŷ×ẑ. Falls back to an arbitrary
    perpendicular frame if the cross-strand vector is (near-)parallel to the axis (degenerate)."""
    z = axis_hat / (np.linalg.norm(axis_hat) or 1.0)
    y = cross_strand - float(cross_strand @ z) * z  # project ⊥ axis
    ny = float(np.linalg.norm(y))
    if ny < 1e-6:
        return _frame_from_helix_axis(z)
    y = y / ny
    x = np.cross(y, z)
    return np.column_stack([x, y, z])


def _classify_crossovers(design: Design) -> Dict[str, str]:
    """``{crossover.id: "double_co" | "single_co"}`` (G3, SNUPI S4).

    A **double crossover** (reciprocal DX) is two backbone crossings tethering the SAME helix
    pair at adjacent bp; a **single crossover** is a lone crossing (one backbone connects the two
    helices — typically at a helix end / seam). Classify structurally: group crossovers by helix
    pair, sort by bp index, and cluster runs whose consecutive indices differ by ≤1. A crossover
    in a cluster of ≥2 → ``double_co``; a solitary crossing → ``single_co``. (Confirmed with the
    user 2026-07-12; validated against real designs + exp42. Both family means are PD, so using
    the family mean sidesteps the single_co per-motif indefiniteness — see snupi_material.)
    """
    from collections import defaultdict

    groups: Dict[frozenset, List[Tuple[int, str]]] = defaultdict(list)
    out: Dict[str, str] = {}
    for xo in design.crossovers:
        if xo.extra_bases:
            out[xo.id] = (
                "extra_base_co"  # extra-base CO → compliant SNUPI CO-beam (soft rotational hinge)
            )
            continue
        pair = frozenset((xo.half_a.helix_id, xo.half_b.helix_id))
        groups[pair].append((xo.half_a.index, xo.id))
    for members in groups.values():
        members.sort()
        run: List[str] = []
        prev = None
        for idx, xid in members:
            if prev is not None and idx - prev > 1:
                co = "double_co" if len(run) >= 2 else "single_co"
                for r in run:
                    out[r] = co
                run = []
            run.append(xid)
            prev = idx
        co = "double_co" if len(run) >= 2 else "single_co"
        for r in run:
            out[r] = co
    return out


def build_fem_mesh(design: Design, material: str = "cando") -> FEMMesh:
    """
    Build an FEMMesh from a NADOC Design.

    One FEMNode is placed at each active bp position along every helix axis.
    Beam elements connect consecutive nodes within a helix.
    Crossover springs connect the matched bp positions at each crossover.
    Crossovers with extra_bases get WLC ssDNA springs; standard crossovers
    get rigid penalty springs.

    Crossover indices that fall just outside a helix's bp range (e.g. scaffold
    routing junctions) are clamped to the nearest helix endpoint so they
    still contribute mechanical coupling between adjacent helix ends.

    ``material="snupi"`` additionally gives every BRIDGING ssDNA run — a stretch of unpaired
    nucleotides with a meshed bp node on both sides — SNUPI's real ssDNA element (G9/SS-1;
    see :func:`_add_snupi_ssdna_bridges`).  Under ``"cando"`` (the default) the mesh is
    byte-identical to before: an interior gap keeps its full-stiffness duplex beam and a
    cross-helix hop keeps its crude L_P_SS = 1.5 nm axial spring.
    """
    if material not in ("cando", "snupi"):
        raise ValueError(
            f"unknown FEM material {material!r} (expected 'cando' or 'snupi')"
        )
    snupi_ss = material == "snupi"
    mesh = FEMMesh()
    # Map (helix_id, global_bp) → node index for crossover wiring.
    node_map: Dict[Tuple[str, int], int] = {}
    # Per-helix bp range for clamping out-of-range crossover indices.
    helix_bp_range: Dict[str, Tuple[int, int]] = {}

    # Duplex-core bp per helix: positions covered by BOTH a scaffold and a staple.
    # Meshing the full axis (round(len/rise)) over-counts — auto_scaffold extends the
    # helix ~21 bp past the staples at the caps, and those crossover-free cantilever
    # tails produce huge (unphysical) RMSF. CanDo nodes = base pairs (duplex), so we
    # restrict FEM nodes to the duplex core.
    duplex_bp = _duplex_bp_per_helix(design)
    nick_bp = _nick_bps_per_helix(design)  # strand 5'/3' termini → softened beams
    fwd_base = _forward_base_map(
        design
    )  # G1: per-bp forward base for sequence-specific D
    co_class = _classify_crossovers(
        design
    )  # G3: crossover.id → "double_co" | "single_co"
    bp_cross = _bp_cross_strand_map(design)  # G2: per-bp C1'–C1' cross-strand direction

    # ── Nodes & beam elements ──────────────────────────────────────────────────
    for helix in design.helices:
        start = np.array([helix.axis_start.x, helix.axis_start.y, helix.axis_start.z])
        end = np.array([helix.axis_end.x, helix.axis_end.y, helix.axis_end.z])
        axis_v = end - start
        length = float(np.linalg.norm(axis_v))
        if length < 1e-9:
            continue
        axis_hat = axis_v / length
        R = _frame_from_helix_axis(axis_hat)  # cols = [x̂, ŷ, ẑ=axis_hat]

        bps = sorted(duplex_bp.get(helix.id, ()))
        if len(bps) < 2:
            continue
        helix_bp_range[helix.id] = (bps[0], bps[-1])

        first_node_idx = len(mesh.nodes)
        for global_bp in bps:
            pos = start + axis_hat * ((global_bp - helix.bp_start) * FEM_RISE_PER_BP)
            idx = len(mesh.nodes)
            mesh.nodes.append(
                FEMNode(helix_id=helix.id, global_bp=global_bp, position=pos.copy())
            )
            node_map[(helix.id, global_bp)] = idx

        # Beam elements between consecutive duplex nodes (length scales with the bp gap).
        # A beam spanning a nick (strand terminus in either backbone) gets bending +
        # torsional stiffness ×NICK_FACTOR (axial retained) — CanDo's nick model.
        nicks = nick_bp.get(helix.id, set())
        for k in range(len(bps) - 1):
            gap = bps[k + 1] - bps[k]
            if snupi_ss and gap > 1:
                # Not a duplex step at all — the intervening bp carry no base pair. Whatever
                # DOES connect these two blocks (an interior ssDNA gap, or nothing at all when
                # the strand physically leaves the helix and comes back) is emitted by
                # _add_snupi_ssdna_bridges from the real strand path. Welding them with a
                # full-stiffness duplex beam here — the cando behaviour — is what produced
                # VoltronCore's two 22.1 nm rigid beams through 54 bp of vacuum.
                continue
            nicked = bps[k] in nicks or bps[k + 1] in nicks
            family = "nicked_bp" if nicked else "regular_bp"
            # G1: resolve the element's bp-step motif from the forward-strand sequence.
            # Step read 5'→3' = (base at the lower bp, base at the higher bp). Only the
            # sequence-addressable duplex families (regular_bp) resolve to a key; nicked_bp
            # (its own 'n' token grammar) and any N/unsequenced position return None → the
            # assembler uses the family sequence-mean.
            b0 = fwd_base.get((helix.id, bps[k]))
            b1 = fwd_base.get((helix.id, bps[k + 1]))
            motif = None
            if b0 and b1 and "N" not in (b0, b1):
                from backend.physics.snupi_material import motif_key_for_step

                motif = motif_key_for_step(family, b0 + b1)
            # G2: bp-registered transverse frame at the element midpoint (mean of the two nodes'
            # cross-strand directions), for the anisotropic-bending RMSF NMA.
            c0 = bp_cross.get((helix.id, bps[k]))
            c1 = bp_cross.get((helix.id, bps[k + 1]))
            R_bp = None
            if c0 is not None and c1 is not None:
                R_bp = _register_bp_frame(axis_hat, c0 + c1)
            mesh.elements.append(
                FEMElement(
                    node_i=first_node_idx + k,
                    node_j=first_node_idx + k + 1,
                    length=gap * FEM_RISE_PER_BP,
                    R=R.copy(),
                    ei=EI_DS * (NICK_FACTOR if nicked else 1.0),
                    gj=GJ_DS * (NICK_FACTOR if nicked else 1.0),
                    motif_family=family,
                    motif=motif,
                    R_bp=R_bp,
                )
            )

    # ── Crossover springs ─────────────────────────────────────────────────────
    def _resolve_node(helix_id: str, bp_idx: int) -> Optional[int]:
        """
        Look up node index for (helix_id, bp_idx).  If bp_idx is outside the
        helix range (scaffold routing junctions can sit a few bp beyond the
        terminus), clamp to the nearest endpoint node so the structural
        coupling is preserved.
        """
        if (helix_id, bp_idx) in node_map:
            return node_map[(helix_id, bp_idx)]
        if helix_id not in helix_bp_range:
            return None
        bp_lo, bp_hi = helix_bp_range[helix_id]
        clamped = max(bp_lo, min(bp_hi, bp_idx))
        return node_map.get((helix_id, clamped))

    for xo in design.crossovers:
        ni = _resolve_node(xo.half_a.helix_id, xo.half_a.index)
        nj = _resolve_node(xo.half_b.helix_id, xo.half_b.index)
        if ni is None or nj is None:
            continue
        if ni == nj:
            continue  # degenerate spring (same node after clamping)

        n_extra = len(xo.extra_bases) if xo.extra_bases else 0
        if n_extra > 0:
            if snupi_ss:
                # extra-base CO → compliant SNUPI CO-beam (family_mean_D('extra_base_co'): stretch/shear
                # crossover-typical, torsion+bending ~5-10x softer = the unpaired-insert rotational hinge,
                # MD-derived — replaces the old translational-only k_rot=0 guess). See project_extra_base_4fs.
                offset = mesh.nodes[nj].position - mesh.nodes[ni].position
                mesh.rigid_links.append(
                    FEMRigidLink(
                        node_i=ni,
                        node_j=nj,
                        offset=offset,
                        co_type=co_class.get(xo.id, "extra_base_co"),
                    )
                )
            else:
                # cando: ssDNA WLC spring — translational only, no rotational stiffness.
                L_c = n_extra * RISE_SS
                k_trans = 3.0 * KBT / (2.0 * L_c * L_P_SS)
                mesh.springs.append(
                    FEMSpring(node_i=ni, node_j=nj, k_trans=k_trans, k_rot=0.0)
                )
            continue

        # Standard DX crossover — rigid zero-length link (exact constraint, no compliance).
        offset = mesh.nodes[nj].position - mesh.nodes[ni].position
        mesh.rigid_links.append(
            FEMRigidLink(
                node_i=ni,
                node_j=nj,
                offset=offset,
                co_type=co_class.get(xo.id, "double_co"),
            )
        )  # G3: single vs double CO

    # Assembly-periodic polymer seams are ordinary axial DNA steps, not infinitely
    # rigid crossover constraints.  Their endpoints live on namespaced helices from
    # different part instances, so the normal per-helix element walk cannot see the
    # consecutive bp pair. Restore that missing beam explicitly. This is what makes
    # an N-repeat polymer mechanically equivalent to one N-times-long bundle.
    for ligation in design.forced_ligations:
        if not ligation.id.startswith("polymer-ligation::"):
            continue
        ni = _resolve_node(
            ligation.three_prime_helix_id, ligation.three_prime_bp
        )
        nj = _resolve_node(ligation.five_prime_helix_id, ligation.five_prime_bp)
        if ni is None or nj is None or ni == nj:
            continue
        n_extra = len(ligation.extra_bases or "")
        if n_extra:
            contour = n_extra * RISE_SS
            mesh.springs.append(FEMSpring(
                node_i=ni, node_j=nj,
                k_trans=3.0 * KBT / (2.0 * contour * L_P_SS), k_rot=0.0,
            ))
            continue
        chord = mesh.nodes[nj].position - mesh.nodes[ni].position
        chord_length = float(np.linalg.norm(chord))
        if chord_length < 1e-9:
            continue
        nicked = (
            ligation.three_prime_bp
            in nick_bp.get(ligation.three_prime_helix_id, set())
            or ligation.five_prime_bp
            in nick_bp.get(ligation.five_prime_helix_id, set())
        )
        mesh.elements.append(FEMElement(
            node_i=ni, node_j=nj, length=FEM_RISE_PER_BP,
            R=_frame_from_helix_axis(chord / chord_length),
            ei=EI_DS * (NICK_FACTOR if nicked else 1.0),
            gj=GJ_DS * (NICK_FACTOR if nicked else 1.0),
            motif_family="nicked_bp" if nicked else "regular_bp",
        ))

    # ── ssDNA helix hops (the general ssDNA-connected-block coupling) ────────────
    # The duplex-core mesh only nodes PAIRED regions, so a strand that leaves a duplex,
    # threads through UNMESHED single-stranded domains (a ssDNA stub / overhang / linker),
    # and re-enters a duplex on a DIFFERENT helix leaves the two meshed endpoints
    # mechanically UNCOUPLED. Whole sub-bundles joined to the body only by the scaffold or a
    # staple crossing through such stubs then float free (→ they explode in the nonlinear
    # solve, and add spurious rigid modes to the RMSF NMA). Couple every such hop explicitly.
    _add_ssdna_hops(
        design, mesh, helix_bp_range, _resolve_node, ss_springs=not snupi_ss
    )

    # ── SNUPI's ssDNA element (G9/SS-1) ─────────────────────────────────────────
    if snupi_ss:
        _add_snupi_ssdna_bridges(design, mesh, node_map)

    if not snupi_ss and mesh.nodes and requires_pose(design):
        mesh.posed = PosedReference(design, mesh, node_map)
    return mesh


def _add_snupi_ssdna_bridges(design, mesh, node_map) -> None:
    """Give every BRIDGING ssDNA run SNUPI's real ssDNA element (material="snupi" only).

    SNUPI's third connection type — after the bp step and the crossover step — is the
    "end-to-end connection of single-stranded DNA": each contiguous run of unpaired
    nucleotides collapses to exactly ONE 2-node beam between the two base-pair nodes that
    flank it (verified by bijection against the real binary — see project_snupi_ssdna).  The
    beam is isotropic and soft, and its rest length is the worm-like-chain RMS end-to-end
    distance, NOT the contour: 24 nt spans 4.15 nm, not 16 nm.  Properties come from
    :func:`snupi_material.ssdna_element`, which is measured from SNUPI itself.

    This replaces two wrong models at once (both kept on the cando path):
      * an INTERIOR gap (both flanks on the same helix) used to be spanned by a
        full-stiffness dsDNA beam — rigid where the structure is actually floppy;
      * a cross-helix HOP used to get a translational-only WLC spring at L_P_SS = 1.5 nm —
        the right idea, wrong constants, and with no bending or torsional stiffness at all.

    Runs are enumerated by :func:`snupi_ssdna.classify_ssdna_runs`, which walks the strand
    path at NUCLEOTIDE granularity.  TAIL runs (overhangs, dangling ends — one meshed
    neighbour) are skipped: they bear no load between duplexes and published SNUPI cannot
    represent them at all.  They are a NADOC extension that lives in the Langevin dynamics
    only (SS-2/3/4), never in this stiffness matrix.
    """
    from backend.physics.snupi_material import ssdna_element
    from backend.physics.snupi_ssdna import classify_ssdna_runs

    for run in classify_ssdna_runs(design):
        if run.kind != "bridge":
            continue
        a5, a3 = run.anchor_5, run.anchor_3
        ni = node_map.get((a5.helix_id, a5.bp))
        nj = node_map.get((a3.helix_id, a3.bp))
        if ni is None or nj is None or ni == nj:
            continue
        prop = ssdna_element(run.n_nt)
        chord = mesh.nodes[nj].position - mesh.nodes[ni].position
        norm = float(np.linalg.norm(chord))
        # Rest length is SNUPI's, not the node separation — so the element carries the real
        # pre-tension (short gaps sit taut). The frame only needs an axial direction; the
        # element is isotropic, so the transverse phase is immaterial.
        axis_hat = chord / norm if norm > 1e-9 else np.array([0.0, 0.0, 1.0])
        mesh.elements.append(
            FEMElement(
                node_i=ni,
                node_j=nj,
                length=prop["l_rest"],
                R=_frame_from_helix_axis(axis_hat),
                ea=prop["ea"],
                ei=prop["ei"],
                gj=prop["gj"],
                ss_nt=run.n_nt,
            )
        )


def _add_ssdna_hops(
    design, mesh, helix_bp_range, resolve_node, ss_springs: bool = True
) -> None:
    """Close the FEM load path across every strand's ssDNA HELIX HOPS — the general
    mechanism for ssDNA-connected blocks (any strand type, not just LINKER).

    Walk each strand's domains in 5'→3' order. Wherever it leaves a duplex-meshed domain,
    runs through one or more UNMESHED single-stranded domains, and re-enters a meshed duplex
    on a DIFFERENT helix, couple the two meshed endpoints:

      • flanked by ≥1 UNMESHED ssDNA base → a compliant WLC spring (contour = the ssDNA run) —
        this is what tethers an otherwise-free ssDNA-connected block to the body;
      • directly adjacent duplex on another helix (a ds bridge) → RIGID link, but ONLY for
        LINKER strands: scaffold/staple ds helix-crossings are already ``Design.crossovers``,
        so a rigid link here too would double-count them.

    Endpoint polarity follows the strand path (prev domain's 3' exit → next domain's 5'
    entry), reusing the proven traversal — no independent geometry reasoning. Strand-END
    overhangs never couple (``prev`` is None until the first meshed domain), and same-helix
    ssDNA gaps are skipped (only cross-helix hops are real mechanical couplings).

    ``ss_springs=False`` (material="snupi") suppresses the ssDNA WLC spring branch: those hops
    get SNUPI's real ssDNA BEAM instead, from :func:`_add_snupi_ssdna_bridges`. The ds LINKER
    rigid bridges below are unaffected — they are duplex, not ssDNA."""
    for s in design.strands:
        if s.is_reference or len(s.domains) < 2:
            continue
        is_linker = s.strand_type == StrandType.LINKER
        # Ordered (domain, meshed?, ss-base-count) view of the strand's path.
        steps = [
            (dm, dm.helix_id in helix_bp_range, len(set(domain_bp_range(dm))))
            for dm in s.domains
        ]

        prev = None  # last meshed domain seen
        ss_between = 0  # ssDNA bases accumulated since `prev`
        for dm, meshed, n_bp in steps:
            if not meshed:
                ss_between += n_bp
                continue
            if prev is not None and prev.helix_id != dm.helix_id:
                ni = resolve_node(prev.helix_id, prev.end_bp)  # 3' exit of prev
                nj = resolve_node(dm.helix_id, dm.start_bp)  # 5' entry of dm
                if ni is not None and nj is not None and ni != nj:
                    if ss_between > 0:
                        # ss hop: compliant WLC tether across the ssDNA run.
                        if not ss_springs:
                            prev = dm
                            ss_between = 0
                            continue  # snupi: a real ssDNA beam covers this hop instead
                        L_c = ss_between * RISE_SS
                        k_trans = 3.0 * KBT / (2.0 * L_c * L_P_SS)
                        mesh.springs.append(
                            FEMSpring(node_i=ni, node_j=nj, k_trans=k_trans, k_rot=0.0)
                        )
                    elif is_linker:
                        # ds bridge: rigid duplex link (LINKER only — scaffold/staple ds
                        # crossings are Design.crossovers already; don't double-count).
                        offset = mesh.nodes[nj].position - mesh.nodes[ni].position
                        mesh.rigid_links.append(
                            FEMRigidLink(node_i=ni, node_j=nj, offset=offset)
                        )
            prev = dm
            ss_between = 0


def _mesh_component_labels(mesh: FEMMesh) -> Tuple[int, np.ndarray]:
    """Connected components of the mesh over ALL couplings — beam elements + rigid links +
    WLC springs.  A spring-coupled (ssDNA-tethered) block counts as CONNECTED: the spring
    gives a finite restoring force (a soft elastic mode, not a zero rigid mode), so its
    fluctuation is bounded.  Only genuinely edge-less bodies are separate components.
    Returns ``(n_components, labels)`` with ``labels`` shape (len(nodes),)."""
    n = len(mesh.nodes)
    if n == 0:
        return 0, np.zeros(0, dtype=int)
    rows: List[int] = []
    cols: List[int] = []
    for el in mesh.elements:
        rows.append(el.node_i)
        cols.append(el.node_j)
    for lk in mesh.rigid_links:
        rows.append(lk.node_i)
        cols.append(lk.node_j)
    for sp in mesh.springs:
        rows.append(sp.node_i)
        cols.append(sp.node_j)
    if rows:
        adj = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
    else:
        adj = coo_matrix((n, n))
    return connected_components(adj, directed=False)


def _ensure_components_pinned(
    mesh: FEMMesh, fixed_nodes, labels: np.ndarray
) -> List[int]:
    """Guarantee ≥1 fully-pinned node in EVERY connected component, so no disconnected body
    is left as a free rigid body (which drifts/explodes under the nonlinear ES solve).

    Components already covered by an anchor keep only that anchor; any uncovered component
    gets the node nearest its OWN centroid.  A SINGLE-component design reduces exactly to the
    legacy behaviour — the one pin nearest the global centroid — so validated results are
    unchanged.  This is the robustness backstop; :func:`_add_ssdna_hops` should already have
    merged ssDNA-connected blocks into one component."""
    fixed = list(fixed_nodes or [])
    if len(labels) == 0:
        return fixed
    covered = {int(labels[i]) for i in fixed}
    positions = np.array([nd.position for nd in mesh.nodes])
    for c in range(int(labels.max()) + 1):
        if c in covered:
            continue
        idx = np.where(labels == c)[0]
        if len(idx) == 0:
            continue
        centroid = positions[idx].mean(axis=0)
        pick = int(idx[np.argmin(np.linalg.norm(positions[idx] - centroid, axis=1))])
        fixed.append(pick)
    return fixed


# ── Element stiffness matrices ────────────────────────────────────────────────


def _beam_stiffness_local(
    L: float, EA: float = EA_DS, EI: float = EI_DS, GJ: float = GJ_DS
) -> np.ndarray:
    """
    12×12 Euler-Bernoulli beam stiffness matrix in LOCAL frame.

    DOF ordering: [u1, v1, w1, θx1, θy1, θz1,  u2, v2, w2, θx2, θy2, θz2]
    Local beam axis = z direction.
    u = x-displacement, v = y-displacement, w = axial (z), θ_z = torsion.
    ``EA/EI/GJ`` default to dsDNA; crossover links pass rigid (scaled) values.
    """
    K = np.zeros((12, 12), dtype=float)

    ea = EA / L
    gj = GJ / L
    # Bending in x-z plane (EI_y), couples u and θ_y (indices 0,4,6,10).
    ei = EI
    c1 = 12.0 * ei / L**3
    c2 = 6.0 * ei / L**2
    c3 = 4.0 * ei / L
    c4 = 2.0 * ei / L

    # Axial: w1(2), w2(8)
    K[2, 2] = ea
    K[2, 8] = -ea
    K[8, 2] = -ea
    K[8, 8] = ea

    # Torsion: θz1(5), θz2(11)
    K[5, 5] = gj
    K[5, 11] = -gj
    K[11, 5] = -gj
    K[11, 11] = gj

    # Bending in x-z plane: u1(0), θy1(4), u2(6), θy2(10)
    K[0, 0] = c1
    K[0, 4] = c2
    K[0, 6] = -c1
    K[0, 10] = c2
    K[4, 0] = c2
    K[4, 4] = c3
    K[4, 6] = -c2
    K[4, 10] = c4
    K[6, 0] = -c1
    K[6, 4] = -c2
    K[6, 6] = c1
    K[6, 10] = -c2
    K[10, 0] = c2
    K[10, 4] = c4
    K[10, 6] = -c2
    K[10, 10] = c3

    # Bending in y-z plane: v1(1), θx1(3), v2(7), θx2(9)
    # Sign convention: positive v couples with negative θx at near end.
    K[1, 1] = c1
    K[1, 3] = -c2
    K[1, 7] = -c1
    K[1, 9] = -c2
    K[3, 1] = -c2
    K[3, 3] = c3
    K[3, 7] = c2
    K[3, 9] = c4
    K[7, 1] = -c1
    K[7, 3] = c2
    K[7, 7] = c1
    K[7, 9] = c2
    K[9, 1] = -c2
    K[9, 3] = c4
    K[9, 7] = c2
    K[9, 9] = c3

    return K


def _snupi_element_stiffness(L: float, D: np.ndarray) -> np.ndarray:
    """12×12 LOCAL stiffness of a 2-node **anisotropic Timoshenko** beam whose sectional
    constitutive law is SNUPI's 6×6 matrix ``D`` (snupi_material, DOF order
    ``[dx,dy,dz,θx,θy,θz]`` with dx=axial, θx=torsion).

    DOF ordering matches NADOC's element: ``[u,v,w,θx,θy,θz]`` per node with **local
    z = axial** (same frame as :func:`_beam_stiffness_local`, so the existing
    :func:`_transform_to_global` applies unchanged). The six constant element strains are

        s0 axial      = (w_j−w_i)/L                       ← D dx  (EA)
        s1 shear-x    = (u_j−u_i)/L − (θy_i+θy_j)/2       ← D dy  (GAy)
        s2 shear-y    = (v_j−v_i)/L + (θx_i+θx_j)/2       ← D dz  (GAz)
        s3 torsion    = (θz_j−θz_i)/L                     ← D θx  (GJ)
        s4 bend-y     = (θy_j−θy_i)/L                     ← D θy  (EIy)
        s5 bend-x     = (θx_j−θx_i)/L                     ← D θz  (EIz)

    ``K = L · Bᵀ D B`` (one-point/constant-strain integration — the standard cure for
    shear locking; the shear term is under-integrated so the stubby per-bp element stays
    compliant). Because the strains are ordered by *role* (axial, shear, shear, torsion,
    bend, bend) to match ``D``'s columns, no permutation of ``D`` is needed: the
    twist-stretch coupling ``D[0,3]`` couples axial (w) ↔ torsion (θz) directly, and it is
    frame-independent (both are helix-axis DOFs). The transverse/bending anisotropy
    couplings are in the (arbitrary) element perpendicular frame — see the bp-frame caveat
    in project_snupi_mimic.md; they largely average out over a helical turn.
    """
    B = np.zeros((6, 12), dtype=float)
    invL = 1.0 / L
    # s0 axial: w_i(2), w_j(8)
    B[0, 2] = -invL
    B[0, 8] = invL
    # s1 shear-x: u_i(0),u_j(6) minus mean θy (4,10)
    B[1, 0] = -invL
    B[1, 6] = invL
    B[1, 4] = -0.5
    B[1, 10] = -0.5
    # s2 shear-y: v_i(1),v_j(7) plus mean θx (3,9)
    B[2, 1] = -invL
    B[2, 7] = invL
    B[2, 3] = 0.5
    B[2, 9] = 0.5
    # s3 torsion: θz_i(5), θz_j(11)
    B[3, 5] = -invL
    B[3, 11] = invL
    # s4 bend-y: θy_i(4), θy_j(10)
    B[4, 4] = -invL
    B[4, 10] = invL
    # s5 bend-x: θx_i(3), θx_j(9)
    B[5, 3] = -invL
    B[5, 9] = invL
    return L * (B.T @ D @ B)


def _transform_to_global(K_local: np.ndarray, R: np.ndarray) -> np.ndarray:
    """
    Transform a 12×12 element stiffness matrix from local to global coordinates.

    R (3×3): columns are the local frame axes expressed in the global frame
             (output of _frame_from_helix_axis).
    T_3 = R.T maps a global vector to local frame, so:
        d_local = T_3 @ d_global  →  K_global = T12.T @ K_local @ T12
    where T12 = block_diag(R.T, R.T, R.T, R.T).
    """
    T12 = np.zeros((12, 12), dtype=float)
    RT = R.T
    for b in range(4):
        T12[3 * b : 3 * b + 3, 3 * b : 3 * b + 3] = RT
    return T12.T @ K_local @ T12


# ── Global stiffness assembly ──────────────────────────────────────────────────


def assemble_global_stiffness(
    mesh: FEMMesh,
    material: str = "cando",
    bp_registered_frame: bool = False,
    diagonal_material: bool = False,
) -> Tuple[lil_matrix, np.ndarray]:
    """
    Assemble global stiffness matrix K.

    Returns (K, f) as (lil_matrix, ndarray).  K has shape (n_dof, n_dof)
    where n_dof = 6 × len(mesh.nodes).  f is always zero — no pre-stress
    forces are applied.  Crossover springs contribute only to K (they enforce
    zero relative displacement, not collapse to zero absolute distance).

    ``material`` selects the intra-helix beam constitutive law:
      * ``"cando"`` (default) — isotropic Euler-Bernoulli with scalar EA/EI/GJ
        (:func:`_beam_stiffness_local`). The validated CanDo baseline, unchanged.
      * ``"snupi"`` — anisotropic Timoshenko element (:func:`_snupi_element_stiffness`)
        fed the per-element motif family's sequence-mean 6×6 SNUPI matrix (rigidities +
        15 couplings, incl. twist-stretch) for intra-helix steps, AND (P2b) each rigid
        crossover link replaced by a COMPLIANT ``double_co`` CO-step beam along the offset.
        ssDNA (extra-base) springs are identical in both paths. See project_snupi_mimic.
    """
    if material not in ("cando", "snupi"):
        raise ValueError(
            f"unknown FEM material {material!r} (expected 'cando' or 'snupi')"
        )
    n = len(mesh.nodes)
    n_dof = 6 * n
    # COO sums shared-node contributions once, avoiding temporary sparse
    # matrices for every LIL slice addition. Retain LIL for boundary edits.
    capacity = 144 * (len(mesh.elements) + len(mesh.rigid_links)) + 24 * len(
        mesh.springs
    )
    rows = np.empty(capacity, dtype=np.int64)
    cols = np.empty(capacity, dtype=np.int64)
    values = np.empty(capacity, dtype=float)
    used = 0
    local_dofs = np.arange(6)

    def add_block(node_i, node_j, block):
        nonlocal used
        dofs = np.concatenate((6 * node_i + local_dofs, 6 * node_j + local_dofs))
        r, c = np.nonzero(block)
        stop = used + len(r)
        rows[used:stop] = dofs[r]
        cols[used:stop] = dofs[c]
        values[used:stop] = block[r, c]
        used = stop

    f = np.zeros(n_dof, dtype=float)

    # ── Beam elements ─────────────────────────────────────────────────────────
    # Elements may have variable length (bp gaps) and stiffness (DNA vs crossover link).
    _kloc_cache: Dict[Tuple, np.ndarray] = {}
    for el in mesh.elements:
        L = el.length if el.length > 1e-9 else FEM_RISE_PER_BP
        if el.ss_nt is not None:
            # G9/SS-1: SNUPI's ssDNA element is the ONE isotropic element in the model — a
            # plain Euler-Bernoulli beam with scalar (EA, EI, GJ) and zero shear rigidity.
            # It has no motif and no 6×6, so it bypasses the anisotropic path entirely.
            key = ("ss", round(L, 6), el.ea, el.ei, el.gj)
            K_local = _kloc_cache.get(key)
            if K_local is None:
                K_local = _beam_stiffness_local(L, el.ea, el.ei, el.gj)
                _kloc_cache[key] = K_local
        elif material == "snupi":
            # G1: use the element's SEQUENCE-specific 6×6 when its bp-step motif is resolved
            # (motif_D), else the family sequence-mean (family_mean_D). motif is None for
            # nicked/crossover/unsequenced steps → identical to the pre-G1 mean behaviour.
            key = ("snupi", round(L, 6), el.motif_family, el.motif, diagonal_material)
            K_local = _kloc_cache.get(key)
            if K_local is None:
                from backend.physics import snupi_material as _sm

                D = (
                    _sm.motif_D(el.motif_family, el.motif)
                    if el.motif
                    else _sm.family_mean_D(el.motif_family)
                )
                if diagonal_material:
                    # SHAPE solve: drop the twist–stretch (and other off-diagonal) couplings. They
                    # are a FLEXIBILITY feature (kept in the RMSF/DCCM NMA); applied to the equilibrium
                    # shape via the isotropic-stiffness eigenstrain FORCE they over-rotate large twisted
                    # bundles (VoltronCore 11.9→1.4 nm; MD refs ~1.7). Anisotropic rigidities kept.
                    D = np.diag(np.diag(np.asarray(D, dtype=float)))
                K_local = _snupi_element_stiffness(L, D)
                _kloc_cache[key] = K_local
        else:
            key = (L, el.ea, el.ei, el.gj)
            K_local = _kloc_cache.get(key)
            if K_local is None:
                K_local = _beam_stiffness_local(L, el.ea, el.ei, el.gj)
                _kloc_cache[key] = K_local
        # G2: for the snupi RMSF NMA, orient the element by its bp-registered frame so the
        # anisotropic bending EIy≠EIz is tied to the base-pair long axis (else the arbitrary
        # perpendicular frame lets the anisotropy average out over a helical turn). cando is
        # isotropic → R vs R_bp is numerically identical for it, but we only opt in for snupi.
        R_use = (
            el.R_bp
            if (bp_registered_frame and material == "snupi" and el.R_bp is not None)
            else el.R
        )
        K_g = _transform_to_global(K_local, R_use)
        add_block(el.node_i, el.node_j, K_g)

    # ── Crossover springs ─────────────────────────────────────────────────────
    for sp in mesh.springs:
        if mesh.posed is not None and not sp.k_rot:
            delta = mesh.nodes[sp.node_j].position - mesh.nodes[sp.node_i].position
            add_block(sp.node_i, sp.node_j, relative_spring_block(delta, sp.k_trans))
            continue
        diagonal = np.diag([sp.k_trans] * 3 + [sp.k_rot] * 3)
        add_block(
            sp.node_i,
            sp.node_j,
            np.block([[diagonal, -diagonal], [-diagonal, diagonal]]),
        )

    # ── Crossover links ─────────────────────────────────────────────────────────
    if material == "snupi":
        # P2b/G3: model each crossover as a COMPLIANT SNUPI CO-step beam (Table S4/S5 mean D)
        # spanning the inter-helix offset, instead of a rigid link. SNUPI's CO step is a bridging
        # beam (its Δx≈0.95 nm half-length ⇒ ~1.9 nm axial = the inter-helix span), so the element
        # axial (local z) points along the offset. This is the key SNUPI/CanDo difference:
        # crossovers are finite-stiffness, not rigid.
        # G3: each link carries its `co_type` (`double_co` for reciprocal DX, `single_co` for a lone
        # crossing — ~much softer, EA ~8% / bending ~40% of double). Both family MEANS are PD, so we
        # use the family mean (sidesteps the single_co per-motif indefiniteness). ds linker bridges
        # default to double_co.
        from backend.physics import snupi_material as _sm

        _co_cache: Dict[Tuple, np.ndarray] = {}
        for lk in mesh.rigid_links:
            L = float(np.linalg.norm(lk.offset))
            if L < 1e-6:
                continue
            ckey = (round(L, 6), lk.co_type, diagonal_material)
            K_local = _co_cache.get(ckey)
            if K_local is None:
                D_co = _sm.family_mean_D(lk.co_type)
                if diagonal_material:
                    D_co = np.diag(np.diag(np.asarray(D_co, dtype=float)))
                K_local = _snupi_element_stiffness(L, D_co)
                _co_cache[ckey] = K_local
            R_co = _frame_from_helix_axis(lk.offset / L)  # local z = offset direction
            K_g = _transform_to_global(K_local, R_co)
            add_block(lk.node_i, lk.node_j, K_g)
    else:
        # cando: rigid links = penalty on the exact constraint C·d = 0.
        # d = [u_i, θ_i, u_j, θ_j] (12). Constraint rows:
        #   translational: u_j − u_i + skew(r)·θ_i = 0
        #   rotational:    θ_j − θ_i = 0
        # K += K_PENALTY · Cᵀ C on the (i,j) DOF block.
        for lk in mesh.rigid_links:
            rx, ry, rz = lk.offset
            skew = np.array([[0.0, -rz, ry], [rz, 0.0, -rx], [-ry, rx, 0.0]])
            I3 = np.eye(3)
            C = np.zeros((6, 12))
            C[0:3, 0:3] = -I3  # −u_i
            C[0:3, 3:6] = skew  # +skew(r)·θ_i
            C[0:3, 6:9] = I3  # +u_j
            C[3:6, 3:6] = -I3  # −θ_i
            C[3:6, 9:12] = I3  # +θ_j
            Kc = K_PENALTY * (C.T @ C)
            add_block(lk.node_i, lk.node_j, Kc)

    K = coo_matrix(
        (values[:used], (rows[:used], cols[:used])), shape=(n_dof, n_dof)
    ).tocsr()
    K.eliminate_zeros()
    return K.tolil(), f


# ── SNUPI nodal mass matrix (SI S10 — generalized eigenproblem) ─────────────────

# Deoxyribonucleotide-monophosphate molar masses (g/mol) — the per-base nodal mass source
# for SNUPI's generalized eigenproblem K·Φ = M·Φ·Λ (S10). Every bp mass ≈ 654 g/mol
# (A:T 653.4, G:C 654.4), so the sequence-dependence of M is negligible — the substantive
# change vs the K-only (stiffness-ordered) NMA is the mass metric itself (rotational vs
# translational weighting), which re-selects WHICH 200 modes dominate the RMSF by FREQUENCY.
_BASE_MOLAR_MASS = {"A": 331.2, "T": 322.2, "G": 347.2, "C": 307.2}
_MEAN_BP_MASS_G = 0.5 * (
    (331.2 + 322.2) + (347.2 + 307.2)
)  # A:T & G:C mean ≈ 654 g/mol
_N_AVOGADRO = 6.02214076e23
# Rotational inertia of a bp node = m·r_g² (nm²), giving the 3 rotational DOFs a positive, SPD
# inertia (the S10 pin — no massless DOF → no infinite-frequency mode) AND dimensionally matching
# K's pN·nm rotational block to its pN/nm translational block. Physical value: a bp ≈ a flat disk
# of radius R≈1 nm (the helix cross-section) → radius of gyration r_g² = R²/2 ≈ 0.5 nm² (isotropic
# approximation over torsion/bending). This is a modeling choice; r_g² ≠ 1 is what makes M NOT ∝ I,
# so the mass metric actually re-weights modes vs the K-only (stiffness-ordered) NMA.
_BP_GYRATION_NM2 = 0.5


def assemble_mass_matrix(mesh: FEMMesh, design: Design) -> lil_matrix:
    """Diagonal nodal MASS matrix M (6N×6N, SPD) for the SNUPI generalized eigenproblem (S10).

    Each duplex node (a base pair) gets a lumped mass = (forward base + reverse base) molar
    mass / N_A (kg); the reverse base is the Watson-Crick complement of the forward base, so a
    bp mass is ~654 g/mol regardless of sequence. The 3 translational DOFs carry that mass; the
    3 rotational DOFs carry the rotational inertia m·r_g² (:data:`_BP_GYRATION_NM`) so M is SPD
    (no massless rotational DOF → no infinite-frequency mode). Unsequenced positions use the
    mean bp mass. A global scale on M only rescales all frequencies (RMSF magnitude), not the
    mode ORDERING or the fluctuation PATTERN.
    """
    fwd_base = _forward_base_map(design)
    n = len(mesh.nodes)
    M = lil_matrix((6 * n, 6 * n), dtype=float)
    for i, node in enumerate(mesh.nodes):
        b = fwd_base.get((node.helix_id, node.global_bp))
        if b and b in _BASE_MOLAR_MASS:
            bp_g = _BASE_MOLAR_MASS[b] + _BASE_MOLAR_MASS[_COMPLEMENT_MASS[b]]
        else:
            bp_g = _MEAN_BP_MASS_G
        m = bp_g * 1e-3 / _N_AVOGADRO  # g/mol → kg per bp
        j = 6 * i
        for d in range(3):
            M[j + d, j + d] = m  # translational
        for d in range(3, 6):
            M[j + d, j + d] = m * _BP_GYRATION_NM2  # rotational inertia (m·r_g²)
    return M


_COMPLEMENT_MASS = {"A": "T", "T": "A", "G": "C", "C": "G"}


# ── Loop/skip pre-stress (eigenstrain → equivalent nodal forces) ─────────────────

# One deletion removes one base pair of helical twist (2π / bp_per_turn) and one rise of
# axial length. CanDo encodes this as a temperature eigenstrain per beam; here we build the
# equivalent nodal force vector for the LINEAR solve (K u = f_prestress).


def assemble_prestress_force(
    mesh: FEMMesh, design: Design, axial: bool = True, torsion: bool = True
) -> np.ndarray:
    """Equivalent nodal-force vector for the loop/skip eigenstrain.

    Per helix, the net loop/skip content imposes a rest-twist offset (a deletion
    OVER-twists: the remaining bases must span the same crossover register → torsional
    pre-stress) and a rest-length offset (a deletion SHORTENS). Both are distributed
    uniformly over the helix's beam elements (weighted by element length) and converted
    to equivalent local nodal loads:

        torsional:  T0 = GJ · φ0 / L   on the two θ_z DOFs (±)
        axial:      N0 = EA · δ0 / L   on the two axial DOFs (±)

    with φ0 = -Σδ · (2π/bp_per_turn)  (skip δ=-1 → +overtwist) and
         δ0 =  Σδ · rise              (skip → shorter rest length),
    then rotated to global via the element frame. Uniform per-helix content → global
    twist; a cross-section gradient → global bend (via the crossover-coupled bundle).

    SQUARE-LATTICE REGISTER OVER-TWIST (2026-07-04): a square-lattice bundle carries an
    intrinsic global twist even with ZERO loop/skips — its crossover geometry demands
    ~10.67 bp/turn while the duplex's natural helicity is ~10.5 bp/turn, and that per-bp
    mismatch (_SQ_REGISTER_TWIST_PER_BP_RAD) is a rest-twist eigenstrain the crossovers
    cannot relax. This is the emergent twist the CanDo web solver reports (3x6x400
    unskipped ≈ +64°) and that deletions are placed to RELIEVE. So for square designs the
    torsional term becomes φ0 = register·N_bp + f·Σδ·(2π/bp_per_turn), where the register
    over-twist is present at Σδ=0 and each deletion (δ=-1) subtracts a fraction
    SQ_SKIP_RELIEF_FACTOR of it (skips straighten the strut; validated vs CanDo — unskipped
    +64° → 150-skip +24.8° on 3x6x400). Honeycomb has natural == lattice helicity → the
    register term is exactly zero, so this branch leaves the honeycomb battery untouched.

    NOTE (bend under-conversion, exp36 2026-07-03): this axial-force eigenstrain converts
    ~0.68 of the programmed bend (CanDo converts ~0.95); ~67% of the eigenstrain energy
    relieves as internal axial stretch. A rest-CURVATURE reformulation (differential →
    composite bending moments) was tried and REJECTED — imposing κ as per-element moments
    leaves only net end-couples after assembly, which a long crossover-coupled bundle does
    not transmit into a uniform curvature (response is topology/length-dependent: 6HB→0.62,
    4HB→0.42, 420bp→0.32 of analytic). The bend gap lives in the discrete STIFFNESS
    response, not the eigenstrain load. See experiments/exp36 bend_diagnostics_results.md.
    """
    n_dof = 6 * len(mesh.nodes)
    f = np.zeros(n_dof, dtype=float)

    net = {h.id: sum(ls.delta for ls in h.loop_skips) for h in design.helices}
    # DNA beams only (both nodes on the same helix); crossover links span two helices
    # and carry no eigenstrain.
    elems_by_helix: Dict[str, List[FEMElement]] = {}
    for el in mesh.elements:
        if el.ss_nt is not None:
            continue  # ssDNA bridge: no duplex, so no loop/skip rest-twist eigenstrain
        hi = mesh.nodes[el.node_i].helix_id
        if hi == mesh.nodes[el.node_j].helix_id:
            elems_by_helix.setdefault(hi, []).append(el)

    twist_per_del = 2.0 * math.pi / BP_PER_TURN  # rad of over/under-twist per mark
    is_square = design.lattice_type == LatticeType.SQUARE

    for hid, elems in elems_by_helix.items():
        nd = net.get(hid, 0)
        if not elems:
            continue
        L_helix = sum(e.length for e in elems)
        if L_helix <= 0:
            continue
        if is_square:
            # Square lattice carries an intrinsic REGISTER over-twist even at nd=0 (see
            # _SQ_REGISTER_TWIST_PER_BP_RAD): distribute (natural − lattice) rest-twist over the
            # helix's duplex bp, then let deletions RELIEVE it (nd<0 subtracts a fraction
            # SQ_SKIP_RELIEF_FACTOR of one bp of natural twist per mark). This is the CanDo
            # behaviour: unskipped SQ bundles are globally twisted; skips straighten them.
            n_bp = L_helix / FEM_RISE_PER_BP
            phi0_total = (
                _SQ_REGISTER_TWIST_PER_BP_RAD * n_bp
                + SQ_SKIP_RELIEF_FACTOR * nd * twist_per_del
            )
        else:
            if nd == 0:
                continue
            phi0_total = (
                -nd * twist_per_del
            )  # honeycomb: deletion → positive over-twist
        dax_total = nd * FEM_RISE_PER_BP  # net skips (nd<0) → shorter rest length
        if phi0_total == 0.0 and dax_total == 0.0:
            continue

        for el in elems:
            frac = el.length / L_helix
            # Per-element stiffness: a nicked (soft) element applies a proportionally
            # smaller eigenstrain force, so a nick RELAXES the local over-twist rather
            # than over-rotating it — the CanDo torsional-swivel behaviour.
            T0 = el.gj * (phi0_total * frac) / el.length if torsion else 0.0
            N0 = el.ea * (dax_total * frac) / el.length if axial else 0.0
            f_local = np.zeros(12, dtype=float)
            f_local[2], f_local[8] = -N0, +N0  # axial (local z) at node i, j
            f_local[5], f_local[11] = -T0, +T0  # torsion (θ_z) at node i, j
            for b in range(4):  # 4 triplets: trans_i, rot_i, trans_j, rot_j
                fg = el.R @ f_local[3 * b : 3 * b + 3]
                node = el.node_i if b < 2 else el.node_j
                off = 6 * node + (0 if b % 2 == 0 else 3)
                f[off : off + 3] += fg
    return f


# ── External E-field body load ──────────────────────────────────────────────────


def assemble_field_force(mesh: FEMMesh, field: Optional[dict]) -> np.ndarray:
    """Equivalent nodal-force vector for a uniform electric field (E-field body load).

    A uniform field applies the SAME constant force to every charged backbone bead —
    the tethered-arm regime (Kopperger 2018): with part of the bundle anchored, the free
    region deflects along the force while the anchors absorb the net thrust (see
    ``project_oxdna_efield``; a field run WITHOUT an anchor just streams the whole COM).

    ``field`` mirrors the shared oxDNA descriptor: ``{"field_pN": <force per nucleotide,
    pN>, "dir": [x, y, z]}`` — the same per-nucleotide force oxDNA applies per bead, so the
    two engines are driven by an identical, comparable load. Each duplex axis node carries
    :data:`FEM_FIELD_CHARGES_PER_NODE` (=2) backbones, so its translational load is
    ``2 · field_pN · dir_hat`` (pN); rotational DOF get none (a pure body force, no couple).
    ``None`` / zero magnitude / zero direction → a zero vector (no field, exact no-op).

    Three-Layer Law: the field is a JOB-REQUEST annotation read here only; it never touches
    topology. Unlike the loop/skip eigenstrain (which co-rotates with the elements in the
    corotational solve), this is a DEAD load — fixed in the lab frame as the bundle bends —
    so it is assembled once in global coordinates and NOT reframed per load step.
    """
    n_dof = 6 * len(mesh.nodes)
    f = np.zeros(n_dof, dtype=float)
    if not field:
        return f
    mag_pn = float(field.get("field_pN", 0.0) or 0.0)
    direction = np.asarray(field.get("dir") or (0.0, 0.0, 0.0), dtype=float)
    dnorm = float(np.linalg.norm(direction))
    if mag_pn == 0.0 or dnorm <= 1e-12:
        return f
    force_vec = FEM_FIELD_CHARGES_PER_NODE * mag_pn * (direction / dnorm)  # pN, global
    for node in range(len(mesh.nodes)):
        f[6 * node : 6 * node + 3] += force_vec  # translational DOF only
    return f


# ── Boundary conditions ────────────────────────────────────────────────────────


def apply_boundary_conditions(
    K: lil_matrix,
    f: np.ndarray,
    mesh: FEMMesh,
    fixed_nodes: Optional[List[int]] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Pin all 6 DOF of the given ``fixed_nodes`` (Dirichlet BC), or — when none are
    supplied — the single node nearest the geometric centroid.

    ``fixed_nodes`` are anchor node indices (see :func:`resolve_anchor_nodes`): the
    physical tether holds those axis nodes clamped while the rest of the bundle
    deflects under the load. Any anchor set of ≥1 fully-clamped node also removes
    the 6 rigid-body modes, so it doubles as the constraint the solve needs.

    With NO anchors the legacy centroid pin is used: pinning the centroid node
    (rather than node 0) avoids a pure cantilever effect where RMSF increases
    monotonically from one end. The resulting RMSF is symmetric around the centre
    and reflects actual crossover-driven stiffness variation rather than distance
    from an arbitrary boundary. An empty ``fixed_nodes`` (a stale anchor selection
    that resolved to nothing) also falls back to the centroid pin, so the system
    never goes singular.

    Returns (K_free, f_free, free_dofs).
    """
    if fixed_nodes:
        pinned = {dof for node in fixed_nodes for dof in range(6 * node, 6 * node + 6)}
    else:
        positions = np.array([n.position for n in mesh.nodes])
        centroid = positions.mean(axis=0)
        fixed_node = int(np.argmin(np.linalg.norm(positions - centroid, axis=1)))
        pinned = set(range(6 * fixed_node, 6 * fixed_node + 6))

    n_dof = K.shape[0]
    free_dofs = np.array([i for i in range(n_dof) if i not in pinned], dtype=int)

    K_csr = K.tocsr()
    K_free = K_csr[free_dofs, :][:, free_dofs]
    f_free = f[free_dofs]
    return K_free, f_free, free_dofs


# ── Geometrically-nonlinear pre-stress solve (incremental corotational) ──────────


def _reframe_elements(mesh: FEMMesh, positions: List[np.ndarray]) -> None:
    """Recompute each beam element's length + frame from the CURRENT node positions
    (the corotational step): the element z-axis follows its chord, so as the bundle
    bends the element stiffness and eigenstrain load rotate with it."""
    for el in mesh.elements:
        v = positions[el.node_j] - positions[el.node_i]
        L = float(np.linalg.norm(v))
        if L < 1e-9:
            continue
        if el.ss_nt is None:
            el.length = (
                L  # ssDNA: `length` is SNUPI's REST length, not the chord — keep it
            )
        el.R = _frame_from_helix_axis(v / L)


def solve_prestress_shape(
    design: Design,
    mesh: FEMMesh,
    n_steps: int = 30,
    fixed_nodes: Optional[List[int]] = None,
    field: Optional[dict] = None,
    material: str = "cando",
    mgcl2_M: float = SNUPI_DEFAULT_MGCL2_M,
    corotational: bool = False,
    diagonal_material: bool = False,
    use_prestress: bool = True,
    rotations_out=None,
) -> np.ndarray:
    """Geometrically-nonlinear equilibrium shape under the loop/skip eigenstrain.

    Incremental corotational load-stepping: the eigenstrain force is applied in
    ``n_steps`` increments; after each increment the node positions are updated and the
    element frames recomputed from the deformed geometry (:func:`_reframe_elements`), so
    the elements co-rotate with the bending structure. This captures the large-deflection
    kinematics a single linear solve misses (a linear solve under-predicts a 90° bend as
    ~35°). Returns the final Nx3 node positions (nm). The straight/linear result is the
    ``n_steps=1`` limit.

    ``fixed_nodes`` (anchor node indices) are held clamped at every load step, so
    the anchored region stays at its rest position while the rest deflects; with
    ``None`` the centroid pin is used (pure free relaxation).

    ``field`` (optional, :func:`assemble_field_force`) adds a uniform E-field body load
    on top of the eigenstrain. It is a DEAD load — computed once in global coordinates and
    applied in the same ``n_steps`` increments — so as the bundle bends the field keeps
    pointing along the lab-frame direction (unlike the co-rotating eigenstrain). A field
    load needs an anchor to hold against (COM drift); with none, the centroid pin absorbs it.
    """
    # Phase D opt-in: the full corotational Newton (G4/G5/G11) — the genuine SI-S9 large-deflection
    # shape that CORRECTLY includes the inter-helix electrostatics (its consistent tangent stabilises
    # the repulsion). The default snupi shape below is the same corotational-PREDICTOR loop as cando
    # but with the SNUPI material, and DELIBERATELY WITHOUT electrostatics: the fixed-point S9
    # (`_solve_snupi_nonlinear`) is numerically unstable under the repulsion — with no consistent
    # tangent the lateral-soft repulsive mode runs away and the bundle stretches ~2× (a real bug).
    # The electrostatics' shape role (inter-helix spacing) is minor for display and NADOC's geometry
    # already sets it; its VALIDATED role is the flexibility/RMSF (the free-free NMA, which keeps the
    # PD axial-only electrostatic tangent) — that path is unchanged.
    if material == "snupi" and corotational:
        return _solve_snupi_corotational(
            design,
            mesh,
            n_steps=n_steps,
            fixed_nodes=fixed_nodes,
            field=field,
            mgcl2_M=mgcl2_M,
        )
    positions = [n.position.copy() for n in mesh.nodes]
    f_field = assemble_field_force(mesh, field)  # dead load: global, not reframed
    if not use_prestress and not np.any(f_field):
        return np.array(positions)
    if rotations_out is not None:
        from scipy.spatial.transform import Rotation
        orientation = Rotation.identity(len(positions))
    for _ in range(n_steps):
        _reframe_elements(mesh, positions)
        if mesh.posed is not None:
            for link in mesh.rigid_links:
                link.offset = positions[link.node_j] - positions[link.node_i]
        K, _ = assemble_global_stiffness(
            mesh, material=material, diagonal_material=diagonal_material
        )
        f = ((assemble_prestress_force(mesh, design) if use_prestress else 0) + f_field) / n_steps
        K_free, f_free, free = apply_boundary_conditions(K, f, mesh, fixed_nodes)
        du = solve_equilibrium(K_free, f_free, K.shape[0], free)
        if rotations_out is not None:
            orientation = Rotation.from_rotvec(du.reshape(-1, 6)[:, 3:]) * orientation
        for i in range(len(positions)):
            positions[i] = positions[i] + du[6 * i : 6 * i + 3]
    # restore the mesh frames to the pristine (undeformed) geometry for callers.
    if rotations_out is not None:
        rotations_out[:] = orientation.as_rotvec()
    if mesh.posed is not None:
        for link in mesh.rigid_links:
            link.offset = mesh.nodes[link.node_j].position - mesh.nodes[link.node_i].position
    _reframe_elements(mesh, [n.position for n in mesh.nodes])
    return np.array(positions)


# ── SNUPI inter-helix electrostatics (SI S6/S7) + S9 iterative solve ─────────────

# Default Debye–Hückel conditions for the mimic: SNUPI's own T = 300 K, q = 0.7 e,
# r_cut = 2.5 nm (SI Note S7). The MgCl₂ molarity sets the Debye screening length λ_D and is
# a per-run job parameter (G12); the default (``SNUPI_DEFAULT_MGCL2_M``, 20 mM) lives in the
# constants block above. Cached per molarity — the params are condition-only, not geometry-dependent.
_SNUPI_ES_PARAMS: Dict[float, object] = {}


def _snupi_es_params(mgcl2_M: float = SNUPI_DEFAULT_MGCL2_M):
    """Debye–Hückel ``ESParams`` at ``mgcl2_M`` mol/L MgCl₂ (SNUPI's q=0.7 e, T=300 K, cutoff
    2.5 nm). Higher salt → shorter λ_D → weaker/shorter-range inter-helix repulsion."""
    prm = _SNUPI_ES_PARAMS.get(mgcl2_M)
    if prm is None:
        from backend.physics.snupi_electrostatics import ESParams

        prm = ESParams.for_conditions(mgcl2_M=mgcl2_M, q_eff=0.7, T_K=300.0)
        _SNUPI_ES_PARAMS[mgcl2_M] = prm
    return prm


def _snupi_electro_sparse(
    mesh: "FEMMesh", positions, prm, *, scale: float = 1.0, axial_only: bool = False
):
    """Debye–Hückel repulsion as a sparse 6N stiffness (lil) + 6N force, at ``positions``.

    ``positions`` is a list/array of per-node 3-vectors (the current translational config).
    ``axial_only`` keeps only the PD axial tangent (for the free-free NMA); the shape solve
    uses the full consistent tangent. Returns ``(K_es lil_matrix, f_es ndarray)``."""
    from backend.physics import snupi_electrostatics as _es

    pos = np.asarray(
        [np.asarray(positions[i])[:3] for i in range(len(mesh.nodes))], float
    )
    hid = [n.helix_id for n in mesh.nodes]
    rows, cols, vals, f = _es.assemble_electrostatics(
        hid, pos, prm, scale=scale, axial_only=axial_only
    )
    n_dof = 6 * len(mesh.nodes)
    if rows:
        K_es = coo_matrix((vals, (rows, cols)), shape=(n_dof, n_dof)).tolil()
    else:
        K_es = lil_matrix((n_dof, n_dof))
    return K_es, f


def _solve_snupi_nonlinear(
    design: Design,
    mesh: "FEMMesh",
    n_steps: int = 30,
    fixed_nodes: Optional[List[int]] = None,
    field: Optional[dict] = None,
    mgcl2_M: float = SNUPI_DEFAULT_MGCL2_M,
) -> np.ndarray:
    """SNUPI nonlinear equilibrium shape (SI Note S9) — the corotational beam solve PLUS
    inter-helix Debye–Hückel electrostatics, over an ITERATIVE + ADAPTIVE load-step continuation.

    Per load level α (α: 0→1 in ~``n_steps``, ramping the eigenstrain + field load and the
    electrostatic elements):
      • the beam response is LINEAR with the element frames frozen at that level (the corotational
        assumption), so ONE solve of the reframed system applies the eigenstrain + field increment
        exactly — this IS the per-level equilibrium of the beam (no inner Newton needed);
      • the ELECTROSTATIC force f_es(x) is position-dependent → ITERATE it to self-consistency:
        each corrector re-evaluates f_es at the moved config and applies the residual until |Δx|<tol;
      • the geometric nonlinearity is captured by RE-FRAMING between levels (`_reframe_elements`);
      • a level that diverges HALVES Δα and retries from the last good config (SI S9's automatic Δt
        subdivision), growing Δα back on success.

    Why not an outer 6-DOF Newton over K_beam·u? Because our element carries the eigenstrain as an
    equivalent nodal load and tracks translations only (rotations via reframing): the internal force
    ``K_beam(x)·(x−x₀)`` is NOT a consistent corotational internal force for finite displacement
    (u is measured from x₀ while the reframed K assumes small strain from the CURRENT frame), so an
    outer Newton on it has no descent direction and oscillates. Freezing the frames per level makes
    the beam exactly linear → the single per-level solve already is that level's exact equilibrium;
    the only within-level nonlinearity left to iterate is the electrostatics, which is what we do.
    A textbook per-level Newton with in-iteration reframing needs a proper corotational element
    (nodal-rotation tracking + consistent geometric tangent) — a separate, larger addition.

    Electrostatics uses the PD axial-only tangent (the perpendicular Π'/r<0 term is indefinite and
    blows the solve up); the FORCE is the exact full repulsion, so the converged equilibrium is
    exact. CanDo is untouched — the incremental loop above still serves material='cando'.

    Returns the final Nx3 node positions (nm)."""
    prm = _snupi_es_params(mgcl2_M)
    positions = [n.position.copy() for n in mesh.nodes]
    f_field = assemble_field_force(mesh, field)  # dead load, global
    n_dof = 6 * len(mesh.nodes)

    # A displacement-increment scale for the convergence + divergence checks.
    _span = (
        float(
            np.linalg.norm(np.ptp(np.array([n.position for n in mesh.nodes]), axis=0))
        )
        or 1.0
    )
    tol = 1e-4 * _span  # self-consistency tolerance (nm)
    diverge = 5.0 * _span  # a single corrector step this big = diverged
    max_inner = 8

    def _apply_du(du: np.ndarray) -> float:
        m = 0.0
        for i in range(len(positions)):
            d = du[6 * i : 6 * i + 3]
            positions[i] = positions[i] + d
            m = max(m, float(np.linalg.norm(d)))
        return m

    def _solve_increment(alpha: float, beam_frac: float, prev_f_es: np.ndarray):
        """One load level: beam+field increment (×beam_frac) + electrostatic self-consistency
        to scale=alpha. Returns (ok, f_es_now); ok=False on divergence."""
        beam_applied = False
        cur_prev = prev_f_es
        for _ in range(max_inner):
            _reframe_elements(mesh, positions)
            K, _ = assemble_global_stiffness(mesh, material="snupi")
            K_es, f_es = _snupi_electro_sparse(
                mesh, positions, prm, scale=alpha, axial_only=True
            )
            f = f_es - cur_prev
            if not beam_applied:
                f = f + (assemble_prestress_force(mesh, design) + f_field) * beam_frac
                beam_applied = True
            K_tot = (K + K_es).tolil()
            K_free, f_free, free = apply_boundary_conditions(
                K_tot, f, mesh, fixed_nodes
            )
            du = solve_equilibrium(K_free, f_free, n_dof, free)
            if not np.all(np.isfinite(du)) or np.abs(du).max() > diverge:
                return False, cur_prev  # non-finite / runaway → subdivide
            step = _apply_du(du)
            cur_prev = f_es
            if step > diverge:
                return False, cur_prev
            if step < tol and beam_applied:
                break
        return True, cur_prev

    alpha, dalpha = 0.0, 1.0 / max(1, n_steps)
    prev_f_es = np.zeros(n_dof)
    min_dalpha = 1e-3
    guard = 0
    while alpha < 1.0 - 1e-9 and guard < 200:
        guard += 1
        target = min(1.0, alpha + dalpha)
        saved = [p.copy() for p in positions]
        ok, f_es_now = _solve_increment(target, dalpha, prev_f_es)
        if not ok and dalpha > min_dalpha:
            positions[:] = [p.copy() for p in saved]  # revert + subdivide (SI S9)
            dalpha *= 0.5
            continue
        alpha, prev_f_es = target, f_es_now
        dalpha = min(1.0 / max(1, n_steps), dalpha * 1.5)  # grow back on success

    _reframe_elements(mesh, [n.position for n in mesh.nodes])  # restore pristine frames
    return np.array(positions)


def build_corotational_elements(mesh: "FEMMesh", X0: Optional[np.ndarray] = None):
    """The corotational beam list ``[(node_i, node_j, ref, K12), ...]`` for the SNUPI anisotropic model
    — intra-helix duplex beams + crossover CO-step beams, each with the FULL SNUPI 12×12 element
    stiffness (twist–stretch + EIy≠EIz). ``ref`` from :func:`snupi_corotational.element_reference` at
    the rest config ``X0`` (defaults to the mesh node positions).

    Shared by the static corotational shape solve (:func:`_solve_snupi_corotational`) and the nonlinear
    corotational force of the Langevin loop (:func:`snupi_dynamics.corotational_internal_force`), so both
    use byte-identical elements. Returns ``(X0, elements)``."""
    from backend.physics import snupi_corotational as cr
    from backend.physics import snupi_material as _sm

    if X0 is None:
        X0 = np.array([n.position for n in mesh.nodes], dtype=float)
    elements = []
    for el in mesh.elements:
        L = el.length if el.length > 1e-9 else FEM_RISE_PER_BP
        if el.ss_nt is not None:
            # G9/SS-1: isotropic Euler-Bernoulli ssDNA beam, and its rest length is SNUPI's WLC
            # RMS end-to-end distance rather than the node separation — so a short gap enters the
            # Newton solve genuinely TAUT and pulls its two duplexes together, which is the
            # pre-tension the ssDNA paper measures (~12 pN).
            ref = cr.element_reference(
                X0[el.node_i], X0[el.node_j], np.eye(3), np.eye(3), rest_length=L
            )
            K12 = cr.local_beam_stiffness_12(L, el.ea, el.gj, el.ei, el.ei)
            elements.append((el.node_i, el.node_j, ref, K12))
            continue
        D = (
            _sm.motif_D(el.motif_family, el.motif)
            if el.motif
            else _sm.family_mean_D(el.motif_family)
        )
        ref = cr.element_reference(X0[el.node_i], X0[el.node_j], np.eye(3), np.eye(3))
        elements.append((el.node_i, el.node_j, ref, _snupi_element_stiffness(L, D)))
    _co_D = {
        ct: _sm.family_mean_D(ct) for ct in ("double_co", "single_co", "extra_base_co")
    }
    for lk in mesh.rigid_links:
        L = float(np.linalg.norm(lk.offset))
        if L < 1e-6:
            continue
        ref = cr.element_reference(X0[lk.node_i], X0[lk.node_j], np.eye(3), np.eye(3))
        elements.append(
            (lk.node_i, lk.node_j, ref, _snupi_element_stiffness(L, _co_D[lk.co_type]))
        )
    return X0, elements


def _solve_snupi_corotational(
    design: Design,
    mesh: "FEMMesh",
    n_steps: int = 20,
    fixed_nodes: Optional[List[int]] = None,
    field: Optional[dict] = None,
    mgcl2_M: float = SNUPI_DEFAULT_MGCL2_M,
) -> np.ndarray:
    """Phase D (G4/G5/G11): the FULL corotational Newton shape solve for material="snupi".

    Builds a corotational beam network (:mod:`snupi_corotational`) from the mesh — intra-helix beams
    with the FULL SNUPI anisotropic + coupled 6×6 material (twist–stretch + EIy≠EIz, via
    :func:`_snupi_element_stiffness`) and crossovers as CO-step corotational beams (co_type D) —
    driven by a global Newton with a consistent internal force + geometric tangent. The loop/skip eigenstrain + E-field are applied as
    load-stepped dead loads; the inter-helix Debye–Hückel electrostatics enter each iteration with the
    FULL consistent tangent (G11 — a real Newton tolerates its indefinite perpendicular term). This is
    the genuine large-deflection SHAPE solver the fixed-point predictor approximates; it does NOT touch
    the validated RMSF/DCCM NMA. Anchors (``fixed_nodes``) are clamped; with none, the node nearest the
    centroid is pinned (6 DOF) to remove the rigid-body modes. Returns the final Nx3 positions (nm)."""
    from backend.physics import snupi_corotational as cr

    # ── Corotational beam list ──────────────────────────────────────────────────
    # Local element = the FULL SNUPI anisotropic Timoshenko 12×12 (:func:`_snupi_element_stiffness`)
    # from the per-element 6×6 D — so the 15 couplings (esp. the load-bearing twist–stretch g(Δx,Θx))
    # AND the EIy≠EIz anisotropy enter the corotational shape solve, not just the diagonal rigidities.
    # The EICR corotational filter still removes rigid-body motion (rigid ⇒ d_local=0 ⇒ f=0 for ANY K).
    X0, elements = build_corotational_elements(mesh)

    # ── Dead loads (eigenstrain + field), applied over the load steps ───────────
    f_ext = assemble_prestress_force(mesh, design) + assemble_field_force(mesh, field)

    # ── Electrostatics (+ ssDNA springs) as the per-iteration extra force/tangent (G11) ──
    prm = _snupi_es_params(mgcl2_M)
    spr = [(sp.node_i, sp.node_j, sp.k_trans) for sp in mesh.springs if sp.k_trans]

    def _extra(Xcur, scale):
        K_es, f_es = _snupi_electro_sparse(
            mesh, Xcur, prm, scale=scale, axial_only=False
        )
        K = K_es.tolil()
        f = f_es.copy()
        for i, j, kt in spr:  # linear ssDNA relative-disp springs
            rel = (Xcur[j] - X0[j]) - (Xcur[i] - X0[i])
            fij = kt * rel
            f[6 * j : 6 * j + 3] -= fij
            f[6 * i : 6 * i + 3] += fij
            for dpos in range(3):
                K[6 * i + dpos, 6 * i + dpos] += kt
                K[6 * j + dpos, 6 * j + dpos] += kt
                K[6 * i + dpos, 6 * j + dpos] -= kt
                K[6 * j + dpos, 6 * i + dpos] -= kt
        return f, K

    # ── Boundary conditions ─────────────────────────────────────────────────────
    if fixed_nodes:
        fixed = [6 * nd + d for nd in fixed_nodes for d in range(6)]
    else:
        pin = int(np.argmin(np.linalg.norm(X0 - X0.mean(axis=0), axis=1)))
        fixed = [6 * pin + d for d in range(6)]

    # Analytic material tangent (T·K₁₂·Tᵀ) — a modified Newton that, with load-stepping + step
    # capping, converges robustly WITHOUT the O(12·n_el) finite-difference geometric tangent (which
    # is far too slow at bundle scale). The consistent internal force is what guarantees convergence.
    X, _R, _conv = cr.solve_corotational(
        X0,
        elements,
        f_ext,
        fixed,
        n_steps=max(6, n_steps // 3),
        max_iter=40,
        extra_ft=_extra,
        geometric=False,
    )
    return X


# ── Equilibrium solve ──────────────────────────────────────────────────────────


def solve_equilibrium(
    K_free,
    f_free: np.ndarray,
    n_dof: int,
    free_dofs: np.ndarray,
) -> np.ndarray:
    """
    Solve K_free · u_free = f_free for the equilibrium displacements.

    Returns the full displacement vector u (zeros at pinned DOF).
    Raises ValueError if the system is singular (disconnected structure).
    """
    # NOTE: do NOT use warnings.catch_warnings()/filterwarnings here. The warnings
    # filter list is PROCESS-GLOBAL and not thread-safe. This solver runs in a
    # background daemon thread (cando_runner); flipping the global filter to "error"
    # leaked into concurrently-served HTTP handlers and promoted FastAPI's
    # ORJSONResponse DeprecationWarning to a real exception → intermittent 500s on
    # unrelated endpoints (e.g. GET /api/cando/jobs while a solve was mid-flight).
    # A singular/under-constrained system makes spsolve emit a MatrixRankWarning and
    # return NaNs, which the NaN/Inf guard below already catches — so no
    # warning-to-error trick is needed to detect it.
    try:
        u_free = spsolve(K_free, f_free)
    except Exception as exc:
        raise ValueError(
            "Stiffness matrix is singular — the design may have disconnected helices "
            "with no crossovers. Add crossovers to create a connected structure."
        ) from exc

    if np.any(np.isnan(u_free)) or np.any(np.isinf(u_free)):
        raise ValueError(
            "Stiffness matrix is singular — the design may have disconnected helices "
            "with no crossovers. Add crossovers to create a connected structure."
        )
    u = np.zeros(n_dof, dtype=float)
    u[free_dofs] = u_free
    return u


# ── RMSF computation ───────────────────────────────────────────────────────────


def _eigsh_v0(n: int) -> np.ndarray:
    """A FIXED ARPACK start vector for :func:`scipy.sparse.linalg.eigsh`.

    Without ``v0``, eigsh draws its Lanczos start from numpy's global RNG, so two calls
    on an IDENTICAL matrix can return different eigenvectors inside a (near-)degenerate
    subspace. RMSF/DCCM/L_p sum ``φ²/λ`` over the softest modes — exactly where that
    degeneracy lives — so the result jittered run-to-run (~1e-2 nm on a 6hb). Seeding the
    start vector makes the whole NMA family deterministic: identical K → identical output.
    A seeded normal draw (not ``ones``, which can be orthogonal to a symmetric mode and
    stall ARPACK) is a generic, well-conditioned start."""
    return np.random.default_rng(0).standard_normal(n)


def compute_rmsf(
    K_free,
    free_dofs: np.ndarray,
    n_nodes: int,
    n_modes: int = N_RMSF_MODES,
) -> np.ndarray:
    """
    Estimate per-node RMSF (nm) from the n_modes lowest eigenmodes of K_free.

    RMSF_i = sqrt(k_BT × Σ_m  φ²_{m,i} / λ_m)

    Only translational DOF (x, y, z) contribute; rotational DOF are excluded.
    Returns an array of shape (n_nodes,).
    """
    n_free = len(free_dofs)
    # Clamp n_modes to a safe value below the matrix rank.
    k = min(n_modes, n_free - 2)
    if k < 1:
        return np.zeros(n_nodes, dtype=float)

    try:
        # Shift-invert mode (sigma=0): factorises K_free once via SuperLU, then
        # extracts the k smallest eigenvalues with fast Krylov convergence.
        # Typically 10-100× faster than which='SM' for sparse structural matrices.
        eigenvalues, eigenvectors = eigsh(
            K_free, k=k, sigma=0, which="LM", v0=_eigsh_v0(K_free.shape[0])
        )
    except Exception:
        return np.zeros(n_nodes, dtype=float)

    # Guard against near-zero / negative eigenvalues from numerical noise.
    eigenvalues = np.maximum(eigenvalues, 1e-12)

    # Build a set of free DOF indices for quick lookup.
    free_set = set(free_dofs.tolist())

    rmsf = np.zeros(n_nodes, dtype=float)
    for node_idx in range(n_nodes):
        variance = 0.0
        for dim in range(3):  # translational DOF only
            global_dof = 6 * node_idx + dim
            if global_dof not in free_set:
                continue
            # Position of this global DOF among the free DOFs.
            local_pos = np.searchsorted(free_dofs, global_dof)
            if local_pos >= n_free or free_dofs[local_pos] != global_dof:
                continue
            phi_row = eigenvectors[local_pos, :]  # shape (k,)
            variance += float(KBT * np.sum(phi_row**2 / eigenvalues))
        rmsf[node_idx] = math.sqrt(max(variance, 0.0))

    return rmsf


def _free_free_nma(
    K,
    n_modes: int = N_RMSF_MODES,
    n_rigid: int = 6,
    M=None,
) -> tuple[np.ndarray, np.ndarray]:
    """Return elastic eigenvalues/eigenvectors for the free-free NMA.

    The rigid-body modes are removed here so every downstream thermal observable uses
    exactly the same elastic modal basis.  On eigensolver failure both arrays are empty.
    """
    Kc = K.tocsr()
    n_dof = Kc.shape[0]
    k = min(n_modes + n_rigid, n_dof - 2)
    if k <= n_rigid:
        return np.empty(0), np.empty((n_dof, 0))
    try:
        if M is not None:
            vals, vecs = eigsh(
                Kc, k=k, M=M.tocsr(), sigma=1e-6, which="LM", v0=_eigsh_v0(n_dof)
            )
        else:
            vals, vecs = eigsh(Kc, k=k, sigma=1e-6, which="LM", v0=_eigsh_v0(n_dof))
    except Exception:
        return np.empty(0), np.empty((n_dof, 0))
    order = np.argsort(vals)
    vals, vecs = vals[order], vecs[:, order]
    return np.maximum(vals[n_rigid:], 1e-12), vecs[:, n_rigid:]


def _rmsf_from_modes(lam: np.ndarray, phi: np.ndarray, n_nodes: int) -> np.ndarray:
    """Per-node translational RMSF from an elastic modal basis."""
    if not len(lam):
        return np.zeros(n_nodes, dtype=float)
    xyz = phi.reshape(n_nodes, 6, -1)[:, :3, :]
    variance = KBT * np.sum(xyz * xyz / lam[None, None, :], axis=(1, 2))
    return np.sqrt(np.maximum(variance, 0.0))


def compute_rmsf_nma(
    K,
    n_nodes: int,
    n_modes: int = N_RMSF_MODES,
    n_rigid: int = 6,
    M=None,
) -> np.ndarray:
    """Per-node RMSF (nm) via FREE-FREE normal-mode analysis — CanDo's method.

    Unlike :func:`compute_rmsf` (which pins a node and inherits a cantilever
    RMSF-grows-with-distance artifact), this leaves the structure free and projects
    out the ``n_rigid`` (=6) rigid-body modes, then sums the equipartition
    fluctuation over the next ``n_modes`` elastic modes:

        <u_i²> = k_BT · Σ_m  φ²_{m,i} / λ_m        (m over elastic modes)
        RMSF_i = sqrt(<u_x²> + <u_y²> + <u_z²>)

    ``M=None`` (default, CanDo) solves the standard eigenproblem K·Φ = Λ·Φ → the 200
    lowest-STIFFNESS modes; the covariance is the mass-independent kBT·K⁻¹ truncated to
    those modes, matching CanDo's 200-mode equipartition RMSF at 298 K.

    ``M`` given (SNUPI, S10 — :func:`assemble_mass_matrix`) solves the GENERALIZED
    eigenproblem K·Φ = M·Φ·Λ → the 200 lowest-FREQUENCY (mass-weighted) modes, with
    M-orthonormal Φ (Φᵀ M Φ = I). The equipartition form is unchanged (Λ = ω²), but the
    mass metric re-selects which modes dominate — SNUPI's mass-weighted NMA. Takes the
    FULL (un-pinned) global stiffness ``K``.
    """
    lam, phi = _free_free_nma(K, n_modes=n_modes, n_rigid=n_rigid, M=M)
    return _rmsf_from_modes(lam, phi, n_nodes)


def compute_thermal_nma(
    K,
    n_nodes: int,
    *,
    n_modes: int = N_RMSF_MODES,
    n_rigid: int = 6,
    M=None,
    n_frames: int = N_THERMAL_FRAMES,
    seed: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """Return RMSF and deterministic 298 K harmonic fluctuation displacements.

    Each modal coordinate is sampled from ``N(0, kBT/lambda)``.  These are equilibrium
    conformations, not time-integrated dynamics; frame order therefore has no physical
    time meaning.  Shape is ``(n_frames, 6*n_nodes)`` and includes rotations so the
    normal-mode deformation can be converted through the ordinary FEM display path.
    """
    lam, phi = _free_free_nma(K, n_modes=n_modes, n_rigid=n_rigid, M=M)
    rmsf = _rmsf_from_modes(lam, phi, n_nodes)
    if not len(lam) or n_frames < 1:
        return rmsf, np.empty((0, 6 * n_nodes), dtype=float)
    rng = np.random.default_rng(seed)
    q = rng.standard_normal((n_frames, len(lam))) * np.sqrt(KBT / lam)[None, :]
    return rmsf, q @ phi.T


def _nma_modes(K, n_modes: int = N_RMSF_MODES, n_rigid: int = 6, M=None):
    """The ``n_modes`` lowest ELASTIC free-free modes → ``(lam, phi)`` (λ ascending, the
    ``n_rigid`` rigid-body modes dropped), or ``(None, None)`` on failure. ``M`` given → the
    generalized (mass-weighted, S10) problem, M-orthonormal φ; else the K-only problem. Shared
    NMA core for the RMSF, the cross-correlation matrix (G7), and the persistence length (G8)."""
    Kc = K.tocsr()
    n_dof = Kc.shape[0]
    k = min(n_modes + n_rigid, n_dof - 2)
    if k <= n_rigid:
        return None, None
    try:
        if M is not None:
            vals, vecs = eigsh(
                Kc, k=k, M=M.tocsr(), sigma=1e-6, which="LM", v0=_eigsh_v0(n_dof)
            )
        else:
            vals, vecs = eigsh(Kc, k=k, sigma=1e-6, which="LM", v0=_eigsh_v0(n_dof))
    except Exception:  # noqa: BLE001
        return None, None
    order = np.argsort(vals)
    lam = np.maximum(vals[order][n_rigid:], 1e-12)
    phi = vecs[:, order][:, n_rigid:]
    return lam, phi


def compute_correlation_matrix(
    K, n_nodes: int, n_modes: int = N_RMSF_MODES, n_rigid: int = 6, M=None
) -> np.ndarray:
    """BP–BP dynamic cross-correlation map (DCCM) — SNUPI's SECOND validation observable (S11).

    The Pearson correlation of per-bp displacement fluctuations from the free-free NMA::

        C_ij = <Δr_i · Δr_j> / sqrt(<|Δr_i|²> <|Δr_j|²>),
        <Δr_i · Δr_j> = k_BT · Σ_m (φ_{m,i} · φ_{m,j}) / λ_m      (translational DOFs)

    Returns an ``(n_nodes, n_nodes)`` matrix in [−1, 1] with unit diagonal (k_BT cancels in the
    normalization). Positive = bp move together, negative = anti-correlated. Comparable directly
    to the MD DCCM (exp42) — a shape-of-motion check the scalar RMSF magnitude can't provide.
    """
    lam, phi = _nma_modes(K, n_modes, n_rigid, M)
    if lam is None:
        return np.eye(n_nodes, dtype=float)
    # translational DOF rows (x,y,z per node), weighted by 1/sqrt(λ): ψ_{i,d,m} = φ/sqrt(λ)
    tr = np.empty(3 * n_nodes, dtype=int)
    tr[0::3] = 6 * np.arange(n_nodes)
    tr[1::3] = 6 * np.arange(n_nodes) + 1
    tr[2::3] = 6 * np.arange(n_nodes) + 2
    psi = (phi[tr] / np.sqrt(lam)[None, :]).reshape(n_nodes, 3, -1)
    cov = np.einsum("idm,jdm->ij", psi, psi)  # <Δr_i·Δr_j>/k_BT (k_BT cancels below)
    d = np.sqrt(np.clip(np.diag(cov), 1e-30, None))
    C = cov / np.outer(d, d)
    return np.clip(C, -1.0, 1.0)


def compute_generalized_correlation_matrix(
    K, n_nodes: int, n_modes: int = N_RMSF_MODES, n_rigid: int = 6, M=None
) -> np.ndarray:
    """BP–BP GENERALIZED correlation matrix (Lange–Grubmüller, SNUPI S11) — the MI-based companion
    to the Pearson DCCM (:func:`compute_correlation_matrix`).

    Unlike the Pearson coefficient (a scalar projection), the generalized coefficient captures the
    FULL 3-D correlation of the two bp displacement vectors via their mutual information, which for
    the Gaussian NMA has a closed form from the 3×3 covariance blocks::

        I_ij = ½ ln( det Σ_ii · det Σ_jj / det Σ_joint ),   Σ_joint = [[Σ_ii, Σ_ij],[Σ_jiᵀ, Σ_jj]]
        GC_ij = sqrt(1 − exp(−2 I_ij / 3))                   (d = 3 dimensions)

    with Σ_ab = Σ_m (φ_a φ_bᵀ)/λ_m (k_BT cancels in the ratio). Returns an ``(n_nodes,n_nodes)``
    matrix in [0,1], unit diagonal; GC ≥ |Pearson| always (it also sees off-axis coupling). O(N²)
    small dets — an offline observable. Zeros if the NMA fails."""
    lam, phi = _nma_modes(K, n_modes, n_rigid, M)
    if lam is None:
        return np.eye(n_nodes, dtype=float)
    tr = np.empty(3 * n_nodes, dtype=int)
    tr[0::3] = 6 * np.arange(n_nodes)
    tr[1::3] = 6 * np.arange(n_nodes) + 1
    tr[2::3] = 6 * np.arange(n_nodes) + 2
    W = (phi[tr] / np.sqrt(lam)[None, :]).reshape(
        n_nodes, 3, -1
    )  # per-node 3×M weighted modes
    eps = 1e-12
    Sii = (
        np.einsum("idm,iem->ide", W, W) + eps * np.eye(3)[None]
    )  # (N,3,3) node self-covariances
    logdet_ii = np.log(np.clip(np.linalg.det(Sii), 1e-300, None))
    GC = np.eye(n_nodes, dtype=float)
    # Batch the small determinants rather than calling NumPy once per pair.
    # A bounded row chunk avoids an additional N×N×6×6 covariance allocation;
    # the output matrix itself remains the unavoidable O(N²) storage.
    pair_batch = 2048
    for i in range(n_nodes):
        for start in range(i + 1, n_nodes, pair_batch):
            stop = min(start + pair_batch, n_nodes)
            Sij = W[i] @ W[start:stop].transpose(0, 2, 1)
            joint = np.empty((stop - start, 6, 6))
            joint[:, :3, :3] = Sii[i]
            joint[:, 3:, 3:] = Sii[start:stop]
            joint[:, :3, 3:] = Sij
            joint[:, 3:, :3] = Sij.transpose(0, 2, 1)
            dj = np.linalg.det(joint)
            mi = 0.5 * (logdet_ii[i] + logdet_ii[start:stop] - np.log(np.maximum(dj, 1e-300)))
            g = np.sqrt(np.maximum(0.0, 1.0 - np.exp(-2.0 * np.maximum(mi, 0.0) / 3.0)))
            GC[i, start:stop] = g
            GC[start:stop, i] = g
    return GC


# Free-free Euler-Bernoulli beam fundamental bending wavenumber: cosh(βL)cos(βL)=1 → β₁L.
_EB_BETA1_L = 4.730040744862704


def persistence_length_from_nma(
    K, mesh: FEMMesh, design: Design, M=None, n_modes: int = N_RMSF_MODES
) -> dict:
    """Bundle BENDING persistence length L_p from the NMA fundamental bending FREQUENCY (SI S12).

    Treats the whole bundle as an effective free-free Euler-Bernoulli beam. Its fundamental
    bending pair (the two lowest elastic modes — orthogonal bending in two planes, near-degenerate)
    has ω₁ = (β₁L)²/L² · √(EI_eff/μ), β₁L = 4.7300 (:data:`_EB_BETA1_L`). Inverting with the
    bundle length L and mass-per-length μ gives the effective bending rigidity EI_eff → the
    bending persistence length L_p = EI_eff / k_BT.

    Self-consistency (S12/S13): the degenerate bending pair must give the SAME frequency
    (``degenerate_consistency`` ≈ 1), and L_p must be ≫ a single dsDNA's ~50 nm (a bundle is far
    stiffer). Returns nm-scale floats::

        {"L_p_bend_nm", "EI_eff_pN_nm2", "bundle_length_nm", "omega1_rad_s",
         "degenerate_consistency", "L_p_twist_nm": None}

    TORSION is intentionally None: in these short/thick DNA bundles there is no separable
    low-frequency pure-twist mode (twist is far stiffer than bending, so twist modes sit high and
    mix with bending overtones — verified empirically); a torsional L_p would need targeted
    twist-mode isolation, deferred. Also note the full Euler-Bernoulli overtone series
    (β₂L=7.853…) does NOT cleanly appear for these aspect ratios, so only the fundamental is used.
    Requires ``M`` (the generalized/mass-weighted problem); returns ``{}`` without it or on failure.
    """
    if M is None:
        return {}
    lam, phi = _nma_modes(K, n_modes, M=M)
    if lam is None or len(lam) < 2:
        return {}

    pos = np.array([n.position for n in mesh.nodes], dtype=float)
    ctr = pos - pos.mean(axis=0)
    axis = np.linalg.svd(ctr, full_matrices=False)[2][0]  # bundle long axis (PCA)
    ax = ctr @ axis
    L_nm = float(ax.max() - ax.min())
    if L_nm < 1e-6:
        return {}

    # Fundamental bending = the two lowest elastic modes; confirm they are transverse-dominated.
    n = len(mesh.nodes)
    tr = np.empty(3 * n, dtype=int)
    tr[0::3] = 6 * np.arange(n)
    tr[1::3] = 6 * np.arange(n) + 1
    tr[2::3] = 6 * np.arange(n) + 2
    u0 = phi[tr, 0].reshape(n, 3)
    up = u0 - (u0 @ axis)[:, None] * axis
    if np.sum(u0**2) <= 0 or np.sum(up**2) / np.sum(u0**2) < 0.5:
        return {}  # lowest mode isn't bending → bail

    # ω₁ in SI (rad/s): the generalized eigenvalue scales uniformly by 1e-3 (K pN/nm = 1e-3 N/m,
    # and the rotational block matches — so ω²_SI = λ_raw·1e-3).
    omega1 = math.sqrt(float(np.mean(lam[:2])) * 1e-3)

    # mass-per-length μ (kg/m): total bp mass / bundle length.
    fb = _forward_base_map(design)
    mass_g = 0.0
    for node in mesh.nodes:
        b = fb.get((node.helix_id, node.global_bp))
        mass_g += (
            _BASE_MOLAR_MASS[b] + _BASE_MOLAR_MASS[_COMPLEMENT_MASS[b]]
            if b in _BASE_MOLAR_MASS
            else _MEAN_BP_MASS_G
        )
    mass_kg = mass_g * 1e-3 / _N_AVOGADRO
    L_m = L_nm * 1e-9
    mu = mass_kg / L_m

    EI_SI = mu * omega1**2 * L_m**4 / _EB_BETA1_L**4  # N·m²
    kT_J = KBT * 1e-21  # 4.11 pN·nm → J
    return {
        "L_p_bend_nm": EI_SI / kT_J * 1e9,
        "EI_eff_pN_nm2": EI_SI * 1e30,  # N·m² → pN·nm²
        "bundle_length_nm": L_nm,
        "omega1_rad_s": omega1,
        "degenerate_consistency": float(lam[1] / lam[0]),
        "L_p_twist_nm": None,  # no separable low twist mode (see docstring)
    }


# ── Deformed position output ───────────────────────────────────────────────────


def deformed_positions(design: "Design", mesh: FEMMesh, u: np.ndarray) -> List[dict]:
    """Backbone display positions only (see :func:`deformed_positions_with_axis`)."""
    return deformed_positions_with_axis(design, mesh, u)[0]


def _rmf_frames(points: np.ndarray, seed_perp: np.ndarray):
    """Rotation-minimising frame (double-reflection, Wang et al. 2008) along an ordered 3-D
    polyline ``points`` (N×3).  Returns ``(tangents, e1, e2)`` — per-vertex unit tangent + the two
    cross-section axes, transported with MINIMAL twist so no spurious roll accrues along the curve.
    ``e1[0]`` is ``seed_perp`` projected ⊥ to the first tangent (ties the winding phase to the
    straight helix frame); ``e2 = tangent × e1``."""
    pts = np.asarray(points, dtype=float)
    n = len(pts)
    tans = np.zeros((n, 3))
    for i in range(n):
        if n == 1:
            v = np.array([0.0, 0.0, 1.0])
        elif i == 0:
            v = pts[1] - pts[0]
        elif i == n - 1:
            v = pts[-1] - pts[-2]
        else:
            v = pts[i + 1] - pts[i - 1]
        nv = float(np.linalg.norm(v))
        tans[i] = (
            v / nv
            if nv > 1e-12
            else (tans[i - 1] if i > 0 else np.array([0.0, 0.0, 1.0]))
        )
    e1 = np.zeros((n, 3))
    e2 = np.zeros((n, 3))
    r = seed_perp - float(seed_perp @ tans[0]) * tans[0]
    if np.linalg.norm(r) < 1e-9:  # seed parallel to tangent → pick any ⊥
        alt = (
            np.array([1.0, 0.0, 0.0])
            if abs(tans[0][0]) < 0.9
            else np.array([0.0, 1.0, 0.0])
        )
        r = alt - float(alt @ tans[0]) * tans[0]
    e1[0] = r / np.linalg.norm(r)
    e2[0] = np.cross(tans[0], e1[0])
    for i in range(1, n):
        v1 = pts[i] - pts[i - 1]
        c1 = float(v1 @ v1)
        if c1 < 1e-18:  # coincident vertices → carry frame
            e1[i], e2[i] = e1[i - 1], np.cross(tans[i], e1[i - 1])
            continue
        rL = e1[i - 1] - (2.0 / c1) * float(v1 @ e1[i - 1]) * v1
        tL = tans[i - 1] - (2.0 / c1) * float(v1 @ tans[i - 1]) * v1
        v2 = tans[i] - tL
        c2 = float(v2 @ v2)
        ei = rL - (2.0 / c2) * float(v2 @ rL) * v2 if c2 > 1e-18 else rL
        nrm = float(np.linalg.norm(ei))
        e1[i] = ei / nrm if nrm > 1e-12 else e1[i - 1]
        e2[i] = np.cross(tans[i], e1[i])
    return tans, e1, e2


def _wound_backbones_for_helix(helix, straight_nucs, node_anchors):
    """Re-place a helix's straight backbone beads onto the FEM-DEFORMED axis with the cross-section
    frame carried along the curve (so beads wind correctly around a bent/twisted bundle instead of
    keeping their straight-frame radial direction).  Physical-layer / display only.

    ``node_anchors`` = list of ``(global_bp, straight_axis_position,
    deformed_axis_position, rotation_vector)`` for
    this helix's duplex-core FEM nodes.  A rotation-minimising frame (RMF) is transported along the
    deformed axis, seeded from the straight helix frame.  Each bead is anchored to its OWN bp's node
    (nearest node for ssDNA ends / loop copies outside the core): its straight offset is split into
    an AXIAL part (rebuilt along the local deformed tangent) and a PERPENDICULAR part (its exact
    winding angle + radius, rebuilt in the transported cross-section frame).  This preserves helix
    radius, groove, and per-bp winding EXACTLY while following the deformed bend + twist.

    Returns ``(positions, normals, tangents)`` — three lists aligned 1:1 with ``straight_nucs``.
    ``normals``/``tangents`` are each bead's DESIGN base-normal + axis-tangent transported from the
    straight helix frame ``(e1s, e2s, axis_hat)`` into the wound frame ``(e1, e2, tan)`` — the exact
    same rotation the backbone winding uses — so the base-pair SLABS follow the wound backbones
    instead of keeping their straight-frame orientation (which left slabs splayed radially on a
    bent/mark-dense bundle).  Falls back to straight positions + design normals/tangents when the
    helix has < 2 duplex-core nodes (no axis to follow)."""
    start = helix.axis_start.to_array()
    end = helix.axis_end.to_array()
    axis_hat = end - start
    axis_hat = axis_hat / (np.linalg.norm(axis_hat) or 1.0)
    frame = _frame_from_helix_axis(axis_hat)
    e1s, e2s = frame[:, 0], frame[:, 1]

    anchors = sorted(node_anchors, key=lambda a: a[0])  # by global_bp
    if len(anchors) < 2:
        return (
            [n.position for n in straight_nucs],
            [n.base_normal for n in straight_nucs],
            [n.axis_tangent for n in straight_nucs],
        )
    bps = np.array([float(a[0]) for a in anchors])
    def_pts = np.array([a[2] for a in anchors])  # DEFORMED node axis positions
    tans, E1, E2 = _rmf_frames(def_pts, e1s)
    # RMF captures centerline bending but deliberately carries no twist. The beam's
    # rotational DOFs supply that missing cross-section rotation. Use only the
    # component about the local tangent; perpendicular components are bending already
    # represented by the displaced centerline and applying them again would double it.
    rotations = np.array(
        [a[3] if len(a) > 3 else np.zeros(3, dtype=float) for a in anchors]
    )
    twist = np.sum(rotations * tans, axis=1)
    c, s = np.cos(twist), np.sin(twist)
    E1_old = E1.copy()
    E1 = c[:, None] * E1_old + s[:, None] * E2
    E2 = -s[:, None] * E1_old + c[:, None] * E2
    # ``rise_geom`` converts a bead's STRAIGHT axial coordinate ``s`` into a bp coordinate
    # (``x = bp_start + s/rise_geom``) so ``_at_bp`` anchors each bead onto its OWN bp's deformed node.
    # It MUST be the per-bp rise of the RENDERED backbone geometry — a constant BDNA_RISE_PER_BP, since
    # ``nucleotide_positions`` always spaces beads at that rise from ``axis_start`` (independent of
    # ``axis_end``). Do NOT use ``|axis_end-axis_start| / helix.length_bp``: on a helix carrying a long
    # in-line ssDNA OVERHANG tail, ``axis_end`` stops at the paired-duplex end (the last FEM node) while
    # ``length_bp`` counts the unpaired tail too, so that ratio collapses to ~½ the true rise (VoltronCore
    # 0.179 vs 0.334) → every bead misplaced axially by an amount growing linearly along the helix (~25 nm
    # at the tip → stretched overhang↔staple junction bonds). The bead↔bp registration must use the bead
    # rise, NOT the FEM node spacing (FEM_RISE_PER_BP 0.34): warping bp is invisible on a straight helix
    # but on a CURVED axis it anchors beads to the wrong node → they stop winding ⊥ the deformed tangent.
    rise_geom = BDNA_RISE_PER_BP

    def _at_bp(x: float):
        """Deformed axis position + RMF frame (e1, e2, tangent) at bp coordinate ``x`` (linear
        interp between the bracketing nodes; tangent-extrapolated in bp units beyond the ends —
        for ssDNA tips)."""
        if x <= bps[0]:
            return (
                def_pts[0] + (x - bps[0]) * rise_geom * tans[0],
                E1[0],
                E2[0],
                tans[0],
            )
        if x >= bps[-1]:
            return (
                def_pts[-1] + (x - bps[-1]) * rise_geom * tans[-1],
                E1[-1],
                E2[-1],
                tans[-1],
            )
        k = int(np.searchsorted(bps, x)) - 1
        k = max(0, min(k, len(bps) - 2))
        span = bps[k + 1] - bps[k]
        f = (x - bps[k]) / span if span > 1e-9 else 0.0
        pos = def_pts[k] * (1 - f) + def_pts[k + 1] * f
        near = k if f < 0.5 else k + 1
        return pos, E1[near], E2[near], tans[near]

    def _transport(d, e1, e2, tan):
        """Rotate a straight-frame direction into the wound frame: express in (e1s, e2s, axis_hat)
        then rebuild in (e1, e2, tan).  Both frames orthonormal → a pure rotation (norm preserved)."""
        w = float(d @ e1s) * e1 + float(d @ e2s) * e2 + float(d @ axis_hat) * tan
        n = float(np.linalg.norm(w))
        return w / n if n > 1e-12 else w

    positions, normals, tangents = [], [], []
    for nuc in straight_nucs:
        p = nuc.position
        s = float((p - start) @ axis_hat)
        perp = p - (start + s * axis_hat)  # pure radial (⊥ axis line): winding
        r = float(np.linalg.norm(perp))
        az = math.atan2(float(perp @ e2s), float(perp @ e1s))
        # axial position as a bp coordinate: bp_start + s/rise_geom (== bp for a normal bead,
        # bp ± ½ for a loop copy's ±½-rise bulge) — so loop copies stay separated along the axis.
        x = helix.bp_start + (s / rise_geom if rise_geom > 1e-9 else 0.0)
        pos, e1, e2, tan = _at_bp(x)
        positions.append(pos + r * (math.cos(az) * e1 + math.sin(az) * e2))
        # Transport the base-normal + axis-tangent through the SAME straight→wound rotation so the
        # slab frame (built from bnDir + tanDir) tracks the wound backbone.
        normals.append(
            _transport(np.asarray(nuc.base_normal, dtype=float), e1, e2, tan)
        )
        tangents.append(
            _transport(np.asarray(nuc.axis_tangent, dtype=float), e1, e2, tan)
        )
    return positions, normals, tangents


def _tail_bead_entries(
    design: "Design",
    tail_positions: Optional[np.ndarray],
    tail_nodes: Optional[List[dict]],
    cs: np.ndarray,
    cd: np.ndarray,
    R: np.ndarray,
) -> List[dict]:
    """Display entries for the SIMULATED free-ssDNA tail beads (SS-4), or ``[]``.

    ``tail_positions`` (T, 3) are absolute FEM-frame bead positions from the Langevin engine
    (``snupi_dynamics.simulate_equilibrium(tails=True)`` → ``tail_frames``); ``tail_nodes`` is
    its parallel metadata list.  They are carried through the caller's core-only Kabsch
    transform ``(cs, cd, R)`` — the tails must NOT influence that fit.

    Orientation: only the tail beads' POSITIONS are simulated (the trajectory keeps the
    translational DOF), so each bead's slab frame is rebuilt geometrically — tangent along the
    chain, base normal = the rendered normal orthogonalised against it.  A tail is drawn as a
    chain of beads; this only keeps its slabs from degenerating.
    """
    if tail_positions is None or not tail_nodes:
        return []
    pts = np.asarray(tail_positions, dtype=float)
    if pts.shape[0] != len(tail_nodes):
        raise ValueError(
            f"tail_positions has {pts.shape[0]} beads but tail_nodes has {len(tail_nodes)}"
        )

    from backend.core.geometry import nucleotide_positions

    # Rendered (straight-frame) base frames, keyed exactly like a renderer bead.  Built from the
    # design rather than from the caller's per-helix loop because a tail commonly lives on a
    # FULLY-UNMESHED helix (a dedicated overhang helix), which that loop never visits.
    hids = {nd["helix_id"] for nd in tail_nodes}
    frame_by_key: Dict[Tuple[str, int, str], Tuple[np.ndarray, np.ndarray]] = {}
    for helix in design.helices:
        if helix.id not in hids:
            continue
        for nuc in nucleotide_positions(helix):
            frame_by_key.setdefault(
                (nuc.helix_id, nuc.bp_index, nuc.direction.value),
                (
                    np.asarray(nuc.base_normal, dtype=float),
                    np.asarray(nuc.axis_tangent, dtype=float),
                ),
            )

    # Chain tangent per bead: the local direction of the ssDNA chain (central difference within
    # the run; the ends take their one bond).  A 1-nt run has no chain direction — fall back to
    # the rendered axis tangent.
    runs: Dict[int, List[int]] = {}
    for i, nd in enumerate(tail_nodes):
        runs.setdefault(int(nd.get("run", 0)), []).append(i)

    tangents = np.zeros_like(pts)
    for members in runs.values():
        members.sort(key=lambda i: int(tail_nodes[i].get("index_in_run", 0)))
        for j, i in enumerate(members):
            lo = members[max(0, j - 1)]
            hi = members[min(len(members) - 1, j + 1)]
            t = pts[hi] - pts[lo] if hi != lo else np.zeros(3)
            n = float(np.linalg.norm(t))
            if n < 1e-9:
                key = (
                    tail_nodes[i]["helix_id"],
                    tail_nodes[i]["bp_index"],
                    tail_nodes[i]["direction"],
                )
                t = frame_by_key.get(key, (None, np.array([0.0, 0.0, 1.0])))[1]
                n = float(np.linalg.norm(t)) or 1.0
            tangents[i] = t / n

    aligned = _apply_transform(pts, cs, cd, R)
    tan_aligned = tangents @ R.T

    entries: List[dict] = []
    seen: Dict[Tuple[str, int, str], int] = {}
    for i, nd in enumerate(tail_nodes):
        key = (nd["helix_id"], nd["bp_index"], nd["direction"])
        nrm = frame_by_key.get(key, (np.array([1.0, 0.0, 0.0]), None))[0]
        # Orthogonalise the rendered base normal against the chain tangent (Gram–Schmidt); a
        # degenerate result (normal ∥ tangent) takes any perpendicular.
        t = tangents[i]
        nrm = np.asarray(nrm, dtype=float) - float(nrm @ t) * t
        if float(np.linalg.norm(nrm)) < 1e-6:
            alt = (
                np.array([1.0, 0.0, 0.0])
                if abs(t[0]) < 0.9
                else np.array([0.0, 1.0, 0.0])
            )
            nrm = np.cross(t, alt)
        nrm = (nrm / float(np.linalg.norm(nrm))) @ R.T
        copy = seen.get(key, 0)
        seen[key] = copy + 1
        entries.append(
            {
                "helix_id": key[0],
                "bp_index": key[1],
                "direction": key[2],
                "copy": copy,
                "backbone_position": aligned[i].tolist(),
                "nx": float(nrm[0]),
                "ny": float(nrm[1]),
                "nz": float(nrm[2]),
                "tx": float(tan_aligned[i][0]),
                "ty": float(tan_aligned[i][1]),
                "tz": float(tan_aligned[i][2]),
            }
        )
    return entries


def _straight_core(design, mesh, u, helix_by_id):
    """Wind conventional lattice designs around the displaced FEM axis."""
    from backend.core.geometry import nucleotide_positions
    from backend.core.deformation import deformed_nucleotide_positions

    # Per-helix duplex-core FEM nodes: helix_id → [(straight_axis_pos, deformed_axis_pos)].
    # These anchor the rotation-minimising frame that carries each backbone bead's winding around
    # the DEFORMED axis (bend + global twist), instead of only translating it (which left beads
    # pointing in their straight-frame radial direction → visibly wrong on a curved bundle).
    node_anchors: Dict[str, list] = {}
    deformed_axis_pts = np.empty((len(mesh.nodes), 3), dtype=float)
    for idx, node in enumerate(mesh.nodes):
        disp = u[6 * idx : 6 * idx + 3]
        rotation = u[6 * idx + 3 : 6 * idx + 6]
        # Reconstruction is a NADOC→CanDo→NADOC round trip: apply the FEM
        # DISPLACEMENT to NADOC's authoritative reference axis, never copy CanDo's
        # absolute mesh coordinate back.  The two references intentionally differ
        # (CanDo rise 0.340 nm/bp; NADOC B-DNA rise 0.334 nm/bp), so using
        # ``node.position + disp`` stretched an undeformed 126-bp bundle by ~0.4 nm.
        # At u=0 this formulation is exactly identity before the rigid alignment.
        helix = helix_by_id[node.helix_id]
        h_start = helix.axis_start.to_array()
        h_axis = helix.axis_end.to_array() - h_start
        h_axis /= np.linalg.norm(h_axis) or 1.0
        nadoc_axis_position = (
            h_start + (node.global_bp - helix.bp_start) * BDNA_RISE_PER_BP * h_axis
        )
        deformed_axis_pts[idx] = nadoc_axis_position + disp
        node_anchors.setdefault(node.helix_id, []).append(
            (
                node.global_bp,
                nadoc_axis_position,
                nadoc_axis_position + disp,
                rotation,
            )
        )

    # LOOP-COPY INDEX: a loop insertion places several nucleotides at ONE
    # (helix, bp, direction); the renderer distinguishes them by a `copy` index =
    # appearance order within that key (helix_renderer `_copySeenBB`).  We assign the
    # SAME index here — a running per-key counter over the nucleotide_positions order
    # (verified identical to the geometry endpoint's order) — so applyFemPositions /
    # applyScalarColors address EVERY loop copy, not only copy 0 (else the extra loop
    # bases strand at their native position/colour, uncovered by the deform/flex/
    # deviation overlays).  Plain (non-loop) nucleotides are the sole copy 0.
    from collections import Counter

    # OVERHANG beads carry no duplex FEM node, so there is no FEM displacement to apply. Winding
    # them onto the straight helix axis DROPS the overhang's ball-joint rotation (applied only in
    # the render path, apply_overhang_rotation_if_needed) → the beads snap off their rotated pose
    # (stretched bonds) AND, being far from where they belong, skew the whole-structure Kabsch fit
    # (a global duplex offset). Omit every overhang-domain bead (an overhang lives on its own
    # unmeshed helix OR is an extension domain on a meshed duplex helix) plus any fully-unmeshed
    # helix (reference geometry) — applyFemPositions then keeps them at their correct RENDERED pose
    # (the snapshot geometry the overlay draws on). Clean bundles with no overhangs are unaffected.
    #
    # STRAND-COVERED beads only.  ``nucleotide_positions`` emits a bead for EVERY bp of a helix,
    # strand or no strand — and a helix is routinely declared far longer than the strands actually
    # on it (VoltronCore: a 288-bp helix carrying 48 bp of duplex).  The renderer never draws those
    # bare-lattice nucleotides (it keeps only those with a ``strand_id`` — helix_renderer's
    # ``assignedGeometry``), so emitting them was pure dead payload: 12 921 of VoltronCore's 27 687
    # beads, ~47% of every trajectory frame.  Worse, they are the beads FURTHEST outside the meshed
    # bp range, so the winding extrapolates them wildly (4.5 nm mean / 19 nm max motion across a
    # trajectory, vs 0.26 nm for a real duplex bead) and they were dragging the Kabsch fit with them
    # — the same class of bug as the overhang beads below.  Fully strand-covered designs (every
    # ordinary bundle) are unaffected: every bead is covered, so nothing is dropped.
    overhang_keys: set = set()
    strand_keys: set = set()
    for s in design.strands:
        for dm in s.domains:
            for _bp in domain_bp_range(dm):
                k = (dm.helix_id, _bp, dm.direction.value)
                strand_keys.add(k)
                if getattr(dm, "overhang_id", None):
                    overhang_keys.add(k)

    seen: Counter = Counter()
    meta: List[Tuple[str, int, str, int]] = []
    fem_pts: List[
        np.ndarray
    ] = []  # FEM-predicted (straight base + eigenstrain) position
    disp_pts: List[
        np.ndarray
    ] = []  # displayed (DeformationOp/cluster) position — Kabsch target
    fem_nrm: List[np.ndarray] = []  # wound base-normal (slab bnDir) per bead
    fem_tan: List[np.ndarray] = []  # wound axis-tangent (slab tanDir) per bead
    for helix in design.helices:
        if (
            helix.id not in node_anchors
        ):  # fully-unmeshed helix (dedicated overhang / reference)
            continue
        straight = list(nucleotide_positions(helix))
        shown = list(deformed_nucleotide_positions(helix, design))
        # deformed_nucleotide_positions transforms the same list → same order/length.
        # If they ever diverge, fall back to the straight positions as the target (no jump
        # correction, but never a mis-pairing).
        if len(shown) != len(straight):
            shown = straight
        # Wind every bead (incl. ssDNA ends + loop copies, by their axial coordinate) onto the
        # deformed axis with the transported cross-section frame — one call per helix.  The
        # normals/tangents ride the SAME rotation so the base slabs follow the wound backbones.
        wound, wnrm, wtan = _wound_backbones_for_helix(
            helix, straight, node_anchors.get(helix.id, [])
        )
        for nuc, dn, w, wn, wt in zip(straight, shown, wound, wnrm, wtan):
            k = (nuc.helix_id, nuc.bp_index, nuc.direction.value)
            if k not in strand_keys:  # bare lattice position — no strand, never drawn
                continue
            if k in overhang_keys:  # overhang extension bead on a meshed duplex helix
                continue  # (no FEM basis; keep it at its rendered pose)
            fem_pts.append(w)
            disp_pts.append(dn.position)
            fem_nrm.append(np.asarray(wn, dtype=float))
            fem_tan.append(np.asarray(wt, dtype=float))
            meta.append((*k, seen[k]))
            seen[k] += 1

    return deformed_axis_pts, fem_pts, fem_nrm, fem_tan, meta, disp_pts


def deformed_positions_with_axis(
    design: "Design",
    mesh: FEMMesh,
    u: np.ndarray,
    *,
    tail_positions: Optional[np.ndarray] = None,
    tail_nodes: Optional[List[dict]] = None,
) -> Tuple[List[dict], List[dict]]:
    """
    Apply FEM displacements to the actual backbone bead positions from the
    geometry layer and return ``(positions, axis)``: the per-nucleotide backbone
    display list AND the per-bp helix-axis (centre) node list, both rigid-body
    aligned to the displayed design frame with the SAME transform.

    For posed meshes, transport the saved backbone offsets and orientations
    with each axis node. Clamped results stay in lab coordinates. The following
    straight-lattice reconstruction applies to the legacy mesh only.

    The straight-lattice model tracks axis-level displacements only.  Each backbone bead
    sits at HELIX_RADIUS from the axis in the radial direction.  The correct
    deformed backbone position is therefore:

        deformed_backbone = original_backbone + u_axis_node

    i.e., a rigid translation of the bead by the same displacement that moved
    its helix axis node.  This preserves the radial offset and keeps beads
    visible at the correct distance from the axis.

    COVERAGE / gap-fill: the FEM mesh nodes are the DUPLEX-CORE bp only.  ssDNA
    scaffold ends and loop/skip inserted bases have no mesh node, so they carry no
    FEM displacement of their own.  Emitting only the meshed beads strands those
    nucleotides at their native positions while the duplex core swings to the
    deformed shape — the connecting bonds then stretch across the gap (visible as
    long straight lines off the ends of a bent bundle).  To keep every nucleotide
    moving CONSISTENTLY, an uncovered nucleotide rides along with the nearest
    FEM-covered bp in the SAME helix (nearest by bp index — the duplex bp it sits
    next to).  This mirrors mrDNA's display reconstruction
    (:func:`mrdna_runner._display_positions`).  Purely geometric, display-only.

    FRAME ALIGNMENT: the FEM mesh is built on the STRAIGHT helix axes, so the FEM
    shape (straight base + eigenstrain bend) lives in the straight frame.  But the
    renderer draws the DISPLAYED geometry — ``nucleotide_positions`` with the design's
    DeformationOps + cluster transforms applied (:func:`deformation.deformed_nucleotide_
    positions`), which for a bent design is a very different pose.  Emitting the raw
    straight-frame FEM shape makes the whole model JUMP frames when the display toggles
    on.  So the FEM shape is rigid-body superimposed (Kabsch) onto the displayed geometry
    over the shared beads — it overlays the design in place and shows the FEM's own
    predicted curvature without a spurious translation/rotation, exactly as the mrDNA /
    oxDNA overlays do.  Rigid alignment preserves every intrinsic quantity (bond lengths,
    twist, curvature) — only the global pose changes.  Display-only; topology untouched.

    FREE ssDNA TAILS (SS-4): overhang / toehold / dangling-scaffold-end beads carry no duplex
    FEM node, so by default they are OMITTED (see the overhang comment below) and the renderer
    keeps them at their rendered ball-joint pose.  When the Langevin engine has actually
    SIMULATED them (``snupi_dynamics.simulate_equilibrium(tails=True)``), pass their bead
    positions as ``tail_positions`` (T, 3) with the matching ``tail_nodes`` metadata (the
    ``tail_nodes`` payload that call returns: helix_id / bp_index / direction / run /
    index_in_run) and they are emitted at those positions instead — carried through the SAME
    rigid alignment as the duplex core.  The Kabsch fit is still computed on the duplex core
    ALONE: a tail is a floppy thermal coil sitting nowhere near its rendered pose, and letting
    it into the fit is exactly the bug the VoltronCore DISPLAY fix had to undo.  A simulated
    tail bead's position bears no relation to its rendered one (a coil ~2–5 nm across vs the
    extended chain the renderer draws at the duplex rise) — that is the point, and nothing here
    tries to reconcile them.

    Returns a list of dicts covering EVERY nucleotide (incl. each loop-insert copy):
    {helix_id, bp_index, direction, copy, backbone_position, nx, ny, nz, tx, ty, tz}
    where (nx,ny,nz) is the wound base-normal (slab bnDir) and (tx,ty,tz) the wound
    axis-tangent (slab tanDir) — so the renderer's base slabs follow the wound backbones.
    """
    from backend.core.deformation import deformed_nucleotide_positions

    helix_by_id = {h.id: h for h in design.helices}
    if mesh.posed is None:
        deformed_axis_pts, fem_pts, fem_nrm, fem_tan, meta, disp_pts = _straight_core(
            design, mesh, u, helix_by_id
        )
    else:
        deformed_axis_pts, fem_pts, fem_nrm, fem_tan = mesh.posed.frame(u)
        meta, disp_pts = mesh.posed.keys, mesh.posed.target
    fem_arr = np.asarray(fem_pts)
    if mesh.posed is not None and mesh.posed.anchored:
        cs, cd, R = np.zeros(3), np.zeros(3), np.eye(3)
    else:
        cs, cd, R = _kabsch_transform(fem_arr, np.asarray(disp_pts))
    aligned = _apply_transform(fem_arr, cs, cd, R)
    # Rotate the direction vectors by the SAME Kabsch rotation (translation-free) so the slab
    # frame stays consistent with the aligned backbones.
    nrm_aligned = np.asarray(fem_nrm) @ R.T if len(fem_nrm) else np.zeros((0, 3))
    tan_aligned = np.asarray(fem_tan) @ R.T if len(fem_tan) else np.zeros((0, 3))
    positions = [
        {
            "helix_id": m[0],
            "bp_index": m[1],
            "direction": m[2],
            "copy": m[3],
            "backbone_position": p.tolist(),
            "nx": float(n[0]),
            "ny": float(n[1]),
            "nz": float(n[2]),
            "tx": float(t[0]),
            "ty": float(t[1]),
            "tz": float(t[2]),
        }
        for m, p, n, t in zip(meta, aligned, nrm_aligned, tan_aligned)
    ]

    # Polymerized assembly ends are real, full polymerization strands whose missing
    # neighbour-facing domains become free ssDNA. CanDo has no free-chain mechanics,
    # but dropping those nucleotides from its position/thermal payload makes the ends
    # disappear as soon as a visualization owns the viewport. Carry each synthetic
    # terminal tail rigidly with its adjacent simulated duplex nucleotide instead.
    # This preserves the native tail conformation and the covalent anchor bond while
    # making no false claim that static FEM equilibrated the tail internally. SNUPI's
    # dynamics path below supersedes these records with explicitly simulated coils.
    if tail_positions is None:
        predicted_by_key = {
            (p["helix_id"], int(p["bp_index"]), str(p["direction"])): p
            for p in positions
            if int(p.get("copy", 0)) == 0
        }
        shown_by_key: Dict[tuple, object] = {}
        polymer_tail_helices = {
            dm.helix_id
            for strand in design.strands
            if strand.id.startswith("polymer-terminal::")
            for dm in strand.domains
            if dm.overhang_id
        }
        for helix_id in polymer_tail_helices:
            helix = helix_by_id.get(helix_id)
            if helix is None:
                continue
            for nuc in deformed_nucleotide_positions(helix, design):
                shown_by_key[(helix_id, int(nuc.bp_index), nuc.direction.value)] = nuc

        for strand in design.strands:
            if not strand.id.startswith("polymer-terminal::"):
                continue
            tail_indices = [i for i, dm in enumerate(strand.domains) if dm.overhang_id]
            if len(tail_indices) != 1:
                continue
            tail_index = tail_indices[0]
            core_index = tail_index + 1 if tail_index == 0 else tail_index - 1
            if not 0 <= core_index < len(strand.domains):
                continue
            tail_domain = strand.domains[tail_index]
            core_domain = strand.domains[core_index]
            core_bps = list(domain_bp_range(core_domain))
            if not core_bps:
                continue
            anchor_bp = core_bps[0] if tail_index == 0 else core_bps[-1]
            anchor_key = (
                core_domain.helix_id,
                int(anchor_bp),
                core_domain.direction.value,
            )
            predicted_anchor = predicted_by_key.get(anchor_key)
            anchor_helix = helix_by_id.get(core_domain.helix_id)
            if predicted_anchor is None or anchor_helix is None:
                continue
            native_anchor = next(
                (
                    nuc
                    for nuc in deformed_nucleotide_positions(anchor_helix, design)
                    if int(nuc.bp_index) == int(anchor_bp)
                    and nuc.direction == core_domain.direction
                ),
                None,
            )
            if native_anchor is None:
                continue
            delta = np.asarray(predicted_anchor["backbone_position"], dtype=float) - np.asarray(
                native_anchor.position, dtype=float
            )
            for bp in domain_bp_range(tail_domain):
                key = (tail_domain.helix_id, int(bp), tail_domain.direction.value)
                nuc = shown_by_key.get(key)
                if nuc is None:
                    continue
                p = np.asarray(nuc.position, dtype=float) + delta
                n = np.asarray(nuc.base_normal, dtype=float)
                t = np.asarray(nuc.axis_tangent, dtype=float)
                positions.append({
                    "helix_id": tail_domain.helix_id,
                    "bp_index": int(bp),
                    "direction": tail_domain.direction.value,
                    "copy": 0,
                    "backbone_position": p.tolist(),
                    "nx": float(n[0]), "ny": float(n[1]), "nz": float(n[2]),
                    "tx": float(t[0]), "ty": float(t[1]), "tz": float(t[2]),
                })

        # Authored StrandExtensions (including assembly polymer ends) use the same
        # passive-follower contract.  They are deliberately absent from the duplex
        # mesh, but must remain in CanDo's visualization payload and ride rigidly with
        # their terminal FEM anchor.  Build their native curved geometry once, then
        # apply the anchor's measured FEM displacement without admitting the floppy
        # tail into the core Kabsch fit.
        if design.extensions:
            from backend.core.design_geometry import _strand_extension_geometry

            strand_by_id = {s.id: s for s in design.strands}
            extension_by_id = {ext.id: ext for ext in design.extensions}
            native_nucs: Dict[tuple, object] = {}
            for helix in design.helices:
                for nuc in deformed_nucleotide_positions(helix, design):
                    native_nucs[(helix.id, int(nuc.bp_index), nuc.direction)] = nuc
            for bead in _strand_extension_geometry(design, native_nucs):
                if bead.get("is_modification"):
                    continue
                ext_id = bead.get("extension_id")
                extension = extension_by_id.get(ext_id)
                strand = strand_by_id.get(extension.strand_id) if extension else None
                if extension is None or strand is None or not strand.domains:
                    continue
                core_domain = (
                    strand.domains[0]
                    if extension.end == "five_prime"
                    else strand.domains[-1]
                )
                anchor_bp = (
                    core_domain.start_bp
                    if extension.end == "five_prime"
                    else core_domain.end_bp
                )
                anchor_key = (
                    core_domain.helix_id,
                    int(anchor_bp),
                    core_domain.direction.value,
                )
                predicted_anchor = predicted_by_key.get(anchor_key)
                native_anchor = native_nucs.get(
                    (core_domain.helix_id, int(anchor_bp), core_domain.direction)
                )
                if predicted_anchor is None or native_anchor is None:
                    continue
                delta = np.asarray(predicted_anchor["backbone_position"], dtype=float) - np.asarray(
                    native_anchor.position, dtype=float
                )
                p = np.asarray(bead["backbone_position"], dtype=float) + delta
                n = np.asarray(bead["base_normal"], dtype=float)
                t = np.asarray(bead["axis_tangent"], dtype=float)
                positions.append({
                    "helix_id": bead["helix_id"],
                    "bp_index": int(bead["bp_index"]),
                    "direction": bead["direction"],
                    "copy": 0,
                    "backbone_position": p.tolist(),
                    "nx": float(n[0]), "ny": float(n[1]), "nz": float(n[2]),
                    "tx": float(t[0]), "ty": float(t[1]), "tz": float(t[2]),
                })

    # SIMULATED free ssDNA tails (SS-4) — appended AFTER the Kabsch fit, which stays core-only.
    positions.extend(_tail_bead_entries(design, tail_positions, tail_nodes, cs, cd, R))

    # The FEM AXIS-node positions (one per duplex-core bp = mesh node), carried through
    # the SAME rigid alignment as the backbones so they overlay in-frame.  These are the
    # true helix-CENTRE positions (not the backbone midpoint, which precesses around the
    # axis and makes a tube wobble along the helical groove) — the CanDo-style cylinder
    # rep threads its tubes through these.  Only duplex core → no ssDNA nodes.
    axis: List[dict] = []
    if mesh.nodes:
        # Emit the exact same NADOC-reference centerline used to wind the
        # backbones above.  ``mesh.nodes[*].position`` uses CanDo's 0.340 nm/bp
        # rise, while the displayed NADOC geometry uses 0.334 nm/bp.  Mixing the
        # two references makes the reported axis drift longitudinally away from
        # its own beads as bp index grows, even though both receive the same
        # displacement and Kabsch transform.
        node_aligned = _apply_transform(deformed_axis_pts, cs, cd, R)
        axis = [
            {
                "helix_id": node.helix_id,
                "bp_index": node.global_bp,
                "position": node_aligned[i].tolist(),
            }
            for i, node in enumerate(mesh.nodes)
        ]
    return positions, axis


def _kabsch_transform(src: np.ndarray, dst: np.ndarray):
    """Return ``(cs, cd, R)`` defining the rigid transform ``x → (x - cs) @ R.T + cd``
    that least-squares best-fits ``src`` onto ``dst`` (rotation + translation, no scale/
    reflection).  Degenerate inputs (< 3 points) give ``R = I`` (pure centroid shift)."""
    cs = src.mean(0) if src.shape[0] else np.zeros(3)
    cd = dst.mean(0) if dst.shape[0] else np.zeros(3)
    if src.shape[0] < 3:
        return cs, cd, np.eye(3)
    S, D = src - cs, dst - cd
    U, _, Vt = np.linalg.svd(S.T @ D)
    d = np.sign(np.linalg.det(Vt.T @ U.T))  # guard against a reflection
    R = Vt.T @ np.diag([1.0, 1.0, d]) @ U.T
    return cs, cd, R


def _apply_transform(
    pts: np.ndarray, cs: np.ndarray, cd: np.ndarray, R: np.ndarray
) -> np.ndarray:
    """Apply a ``(cs, cd, R)`` rigid transform (from :func:`_kabsch_transform`)."""
    if pts.shape[0] == 0:
        return pts
    return (pts - cs) @ R.T + cd


def _rigid_superpose(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """Kabsch: return ``src`` rigid-body transformed to least-squares best-fit ``dst``.
    Both are (N, 3).  Used to overlay the FEM-predicted shape onto the displayed design
    frame so the deform toggle doesn't jump."""
    if src.shape[0] == 0:
        return src
    cs, cd, R = _kabsch_transform(src, dst)
    return _apply_transform(src, cs, cd, R)


# ── Public shape-prediction entry point ──────────────────────────────────────────


def resolve_anchor_nodes(
    design: "Design", mesh: FEMMesh, anchors: Optional[List[dict]]
) -> Tuple[List[int], List[Tuple[str, int]]]:
    """Resolve anchor descriptors to (sorted FEM node indices, their (helix_id, bp) keys).

    Reuses the shared oxDNA anchor-scope resolver (``resolve_anchor_particles`` —
    overhang / cluster / domain / strand / base) to turn the descriptors into
    per-nucleotide ``(helix_id, bp, direction)`` keys, then collapses each onto the
    single duplex-core AXIS node it belongs to (FEM nodes are direction-independent,
    one per bp — both strands of a bp pin the same node). Nucleotides whose bp is not
    in the meshed duplex core (ssDNA overhang, auto_scaffold cap extension, extra-base
    inserts) drop silently, matching ``resolve_anchor_particles``' stale-selection
    tolerance. Anchors are a JOB-REQUEST annotation, never a topology edit (Three-Layer
    Law): this only reads positions/keys.
    """
    if not anchors:
        return [], []
    from backend.physics.oxdna_interface import resolve_anchor_particles

    _parts, keys = resolve_anchor_particles(design, anchors)
    node_by_hb = {(n.helix_id, n.global_bp): i for i, n in enumerate(mesh.nodes)}
    selected: dict[int, Tuple[str, int]] = {}
    for k in keys:
        hb = (k[0], k[1])  # (helix_id, bp) — drop direction
        idx = node_by_hb.get(hb)
        if idx is not None:
            selected[idx] = hb
    nodes = sorted(selected)
    return nodes, [selected[i] for i in nodes]


_DYNAMICS_TRAJ_FRAMES = (
    40  # frames retained for the animation scrubber (downsampled from the run)
)


def _dynamics_trajectory_payload(
    design: "Design", mesh: "FEMMesh", out: dict, X0, reference_positions=None
) -> dict:
    """Downsample the Langevin trajectory into the {keys, frames, n_frames} wire shape the frontend
    trajectory player consumes (``framesToUpdates``): ``keys`` = per-nucleotide [helix,bp,dir,copy];
    each frame = 6 floats/key (backbone x,y,z + normal). Reconstructs each frame's backbone via the
    same :func:`deformed_positions_with_axis` used for the mean shape (translational motion only).

    When the run carried free ssDNA TAILS (SS-4), each frame's tail beads ride along at their own
    simulated positions — so the overhangs wave in the player instead of standing frozen at their
    rendered pose."""
    frames = out["frames"]  # (n_frame, n_node, 3) absolute node positions
    n_node = len(mesh.nodes)
    if frames is None or len(frames) == 0:
        return {"keys": [], "frames": [], "n_frames": 0}
    tail_frames = out.get("tail_frames")
    tail_nodes = out.get("tail_nodes")
    sel = np.unique(
        np.linspace(0, len(frames) - 1, min(_DYNAMICS_TRAJ_FRAMES, len(frames))).astype(
            int
        )
    )
    reconstruction = None
    if tail_frames is None and reference_positions is not None:
        from backend.physics.fem_thermal_reconstruction import ThermalReconstruction
        try:
            reconstruction = ThermalReconstruction(design, mesh, reference_positions)
        except (KeyError, ValueError):
            # Unknown follower ownership: preserve full reconstruction semantics.
            pass
    keys = None
    out_frames = []
    for fi in sel:
        u = np.zeros(6 * n_node, dtype=float)
        u.reshape(n_node, 6)[:, :3] = frames[fi] - X0
        if reconstruction is not None:
            xyz, normals = reconstruction.coordinates(u, with_normals=True)
            keys = reconstruction.keys
            out_frames.append(np.concatenate((xyz, normals), axis=1).reshape(-1).tolist())
            continue
        pos, _ax = deformed_positions_with_axis(
            design,
            mesh,
            u,
            tail_positions=(tail_frames[fi] if tail_frames is not None else None),
            tail_nodes=tail_nodes,
        )
        if keys is None:
            keys = [
                [p["helix_id"], p["bp_index"], p["direction"], p.get("copy", 0)]
                for p in pos
            ]
        flat: list = []
        for p in pos:
            bb = p["backbone_position"]
            flat.extend([bb[0], bb[1], bb[2], p["nx"], p["ny"], p["nz"]])
        out_frames.append(flat)
    return {"keys": keys, "frames": out_frames, "n_frames": len(out_frames)}


def _predict_shape_dynamics(
    design: "Design",
    mesh: "FEMMesh",
    *,
    material: str = "snupi",
    mgcl2_M: float = SNUPI_DEFAULT_MGCL2_M,
    hydrodynamics: bool = False,
    hydro_coarse_bp: Optional[int] = None,
    field: Optional[dict] = None,
    anchors: Optional[List[dict]] = None,
    tails: bool = False,
    tail_max_nt: Optional[int] = None,
    n_steps: int = 60000,
    with_rmsf: bool = True,
    backend="auto",
    progress_cb=None,
) -> dict:
    """Langevin-dynamics shape prediction → the standard predict_shape payload.

    Runs :func:`snupi_dynamics.simulate_equilibrium` (GJF Langevin; diagonal Stokes or RPY
    hydrodynamic friction) and packages the time-mean shape as ``positions``/``axis`` and the
    trajectory RMSF as ``rmsf`` — identical keys to the static solve, so the display layer is
    unchanged. Physical-layer/display-only (Three-Layer Law).

    ``hydro_coarse_bp`` selects the coarse blob hydrodynamics (1 bead per k bp) — REQUIRED for
    origami-scale designs, where the exact per-bp friction is a dense O(N²) matrix that will not fit
    (see :func:`snupi_hydrodynamics.check_friction_memory`, which refuses rather than OOM).

    ``tails`` (SS-4) simulates the FREE ssDNA — overhangs, toeholds, dangling scaffold ends — as
    explicit one-bead-per-nucleotide Langevin chains (:mod:`snupi_tails`; a documented NADOC
    extension, published SNUPI cannot represent them) and DISPLAYS them: the tail beads come back
    in ``positions`` and in every ``trajectory`` frame at their simulated positions, instead of
    being omitted and left at their rendered pose."""
    from backend.physics import snupi_dynamics as dyn

    out = dyn.simulate_equilibrium(
        design,
        material=material,
        backend=backend,
        hydrodynamics=hydrodynamics,
        hydro_coarse_bp=hydro_coarse_bp,
        field=field,
        anchors=anchors,
        tails=tails,
        tail_max_nt=tail_max_nt,
        with_electrostatics=(material == "snupi"),
        mgcl2_M=mgcl2_M,
        n_steps=n_steps,
        n_equil=max(1, n_steps // 5),
        sample_every=40,
        seed=0,
        progress_cb=progress_cb,
    )
    # The mean shape's tails are the LAST frame's conformation, NOT the time-mean of the tail
    # beads. Averaging a freely-fluctuating chain over its conformations shrinks it toward its
    # anchor — the mean of a coil is not a coil, and the payload would show every overhang
    # collapsed into a stub with sub-bond-length "bonds". The duplex core still reports its
    # time-mean (it fluctuates about ONE well-defined equilibrium shape, so its mean IS that
    # shape); a tail has no such mean, so we show it in an actual equilibrium conformation.
    tail_frames = out.get("tail_frames")
    positions, axis = deformed_positions_with_axis(
        design,
        mesh,
        out["mean_u"],
        tail_positions=(
            tail_frames[-1] if tail_frames is not None and len(tail_frames) else None
        ),
        tail_nodes=out.get("tail_nodes"),
    )
    if hydrodynamics:
        # Name the coarse-graining in the solver label — a coarse run is an APPROXIMATION to the RPY
        # kinetics (see snupi_hydro_coarse), so it must not read as the exact per-bp friction.
        solver = (
            f"dynamics-rpy-coarse{hydro_coarse_bp}"
            if hydro_coarse_bp
            else "dynamics-rpy"
        )
    else:
        solver = "dynamics"
    if tails:
        solver += "+tails"
    result: dict = {
        "solver": solver,
        "execution": out.get("execution", {"backend": "cpu"}),
        "n_tail_nodes": int(out.get("n_tail_nodes", 0)),
        "positions": positions,
        "axis": axis,
        "anchor_keys": out.get("anchor_keys", []),
        "n_frame": out["n_frame"],
        "dt_ns": out["dt_ns"],
        # Downsampled thermal TRAJECTORY for the animation toggle — the new visualizable feature
        # (the actual motion, not just its time-mean). Same {keys, frames} wire shape as oxDNA's
        # /trajectory (framesToUpdates), so the frontend scrubber/player is reused.
        "trajectory": _dynamics_trajectory_payload(
            design, mesh, out, X0=out["positions0"], reference_positions=positions
        ),
    }
    if with_rmsf:
        rmsf = out["rmsf"]
        result["rmsf"] = [
            {
                "helix_id": node.helix_id,
                "bp_index": node.global_bp,
                "rmsf_nm": float(rmsf[i]),
            }
            for i, node in enumerate(mesh.nodes)
        ]
    return result


def predict_shape(
    design: "Design",
    *,
    nonlinear: bool = True,
    n_steps: int = 20,
    with_rmsf: bool = True,
    with_thermal_fluctuations: Optional[bool] = None,
    use_prestress: Optional[bool] = None,
    anchors: Optional[List[dict]] = None,
    field: Optional[dict] = None,
    material: str = "cando",
    mgcl2_M: float = SNUPI_DEFAULT_MGCL2_M,
    corotational: bool = False,
    dynamics: bool = False,
    hydrodynamics: bool = False,
    hydro_coarse_bp: Optional[int] = None,
    tails: bool = False,
    tail_max_nt: Optional[int] = None,
    dynamics_steps: int = DYNAMICS_STEPS,
    dynamics_backend: str = "auto",
    progress_cb=None,
) -> dict:
    """Predict the CanDo-style equilibrium shape + flexibility of ``design`` (Physical layer).

    For CanDo, use_prestress=False measures response about the saved reference
    without internal register or mark loads. Automatic selects that reference
    for unstapled shaped parts without loop/skip marks. RMSF remains free-free.
    By default the thermal sample is generated only for prestress predictions.

    The single entry point for the in-app "Predict shape (FEM)" feature. **Defaults to the
    geometrically-NONLINEAR corotational solve** (``nonlinear=True``): validated against the
    real CanDo web service on the exp36 battery, it reproduces CanDo's bend to ~0.95 on
    moderate bends, whereas the single linear solve under-predicts by ~10% (it straightens
    the arc ends). ``nonlinear=False`` runs the fast linear solve for previews.

    ``anchors`` (optional) is a list of anchor-scope descriptors (the shared oxDNA scopes —
    overhang / cluster / domain / strand / base) resolved to duplex-core node indices via
    :func:`resolve_anchor_nodes` and clamped as Dirichlet boundary conditions: the anchored
    bp are held at their rest positions while the rest of the bundle deflects under the
    loop/skip eigenstrain. A selection that resolves to nothing falls back to the free
    centroid-pinned solve (a no-op). Anchors are a job-request annotation, never a topology
    edit. The RMSF stays the free-free NMA flexibility regardless (an intrinsic property of
    the elastic network, calibrated against CanDo).

    ``field`` (optional) is the shared uniform-E-field descriptor ``{"field_pN", "dir"}``
    (:func:`assemble_field_force`) — the same per-nucleotide force oxDNA applies — added as a
    dead body load and solved (nonlinearly by default) for the deflection. A field needs
    ≥1 anchor to hold against (COM drift): pass ``anchors`` alongside it. The comparable
    field-response descriptor is measured by ``shape_metrics.field_response_profile`` on the
    returned frame vs the same design's field-off frame (the C2 oracle). Also a job-request
    annotation, never a topology edit.

    ``mgcl2_M`` (SNUPI only, default 0.02 = SNUPI's 20 mM buffer) sets the MgCl₂ molarity →
    the Debye screening length λ_D of the inter-helix electrostatics (G12); raising it shortens
    λ_D and weakens the repulsion, so a run can match its MD/experimental buffer. Ignored by
    ``material="cando"`` (no electrostatics).

    Three-Layer Law: the returned positions are DISPLAY-ONLY (Physical layer); this never
    mutates the topological or geometric layers. Returns::

        {"solver": "nonlinear"|"linear",
         "positions": [{helix_id, bp_index, direction, backbone_position}, ...],
         "anchor_keys": [[helix_id, bp], ...],   # duplex nodes actually clamped
         "rmsf":      [{helix_id, bp_index, rmsf_nm}, ...], # omitted if with_rmsf=False
         "thermal_trajectory": {"keys": [...], "frames": [...]} # NMA ensemble
        }

    ``rmsf`` is the free-free NMA per-bp RMSF (nm), CanDo-matched (~0.9), keyed to the same
    duplex-core nodes as ``positions`` (one entry per axis node, direction-independent).

    Raises ``ValueError`` when the design has no double-helical core to solve (fewer than
    :data:`_MIN_FEM_NODES` duplex base pairs) — e.g. a lone unpaired scaffold/ssDNA strand.
    A beam FEM needs at least one element (two nodes); an empty mesh otherwise crashes deep
    in the solver with a cryptic ``AxisError``.  The job runner surfaces this message.
    """
    if progress_cb:
        progress_cb("mesh", 0.05, "Build assembly FEM mesh")
    mesh = build_fem_mesh(design, material=material)
    if progress_cb:
        progress_cb("mesh", 1.0, f"Built FEM mesh · {len(mesh.nodes)} nodes")
    if len(mesh.nodes) < _MIN_FEM_NODES:
        raise ValueError(
            f"CanDo FEM shape prediction needs a double-helical (duplex) core of at least "
            f"{_MIN_FEM_NODES} base pairs, but this design meshed {len(mesh.nodes)}. "
            "There is no paired region to solve — pair the scaffold with staples first."
        )

    if tails and not dynamics:
        # Free tails exist ONLY in the Langevin engine — they are absent from K, the static solve
        # and the NMA by decision (a floppy tail's near-zero eigenvalues would flood the 200-mode
        # RMSF basis). Refuse rather than silently drop them.
        raise ValueError(
            "tails=True requires dynamics=True — free ssDNA tails live in the Langevin engine "
            "only (they never enter the static stiffness or the NMA; see project_snupi_ssdna)."
        )

    if dynamics:
        # Langevin structural-dynamics engine (project_snupi_dynamics): run an equilibrium thermal
        # trajectory and report the time-MEAN shape + the TRAJECTORY RMSF, in the SAME payload
        # contract as the static solve — so every SNUPI display toggle (deform / flex / deviation /
        # cylinders) visualizes the dynamics result with no new display code.
        return _predict_shape_dynamics(
            design,
            mesh,
            material=material,
            mgcl2_M=mgcl2_M,
            hydrodynamics=hydrodynamics,
            hydro_coarse_bp=hydro_coarse_bp,
            field=field,
            anchors=anchors,
            tails=tails,
            tail_max_nt=tail_max_nt,
            n_steps=dynamics_steps,
            backend=dynamics_backend,
            with_rmsf=with_rmsf,
            progress_cb=progress_cb,
        )

    fixed_nodes, anchor_keys = resolve_anchor_nodes(design, mesh, anchors)

    if use_prestress is None:
        use_prestress = material != "cando" or default_prestress(design)
    if with_thermal_fluctuations is None:
        with_thermal_fluctuations = use_prestress
    if mesh.posed is not None:
        mesh.posed.anchored = bool(anchor_keys)

    # Robustness for disconnected / ssDNA-connected designs: pin one node in EVERY connected
    # component so no free-floating body drifts and explodes under the nonlinear ES solve, and
    # count the components so the free-free NMA drops the right number of rigid modes (6 per
    # body). Single-component designs are unchanged (one centroid pin, n_rigid=6).
    n_components, comp_labels = _mesh_component_labels(mesh)
    fixed_nodes = _ensure_components_pinned(mesh, fixed_nodes, comp_labels)

    if progress_cb:
        progress_cb("solve", 0.05, "Solve elastic deformation")
    u = np.zeros(6 * len(mesh.nodes), dtype=float)
    has_load = use_prestress or np.any(assemble_field_force(mesh, field))
    if nonlinear and has_load:
        # SHAPE solve uses the DIAGONAL SNUPI material (anisotropic rigidities, twist–stretch and other
        # off-diagonal couplings dropped). The couplings drive the equilibrium shape unphysically when
        # fed by the isotropic-stiffness eigenstrain FORCE — they over-rotate large twisted bundles
        # (VoltronCore 11.9→1.4 nm, matching mrDNA/oxDNA ~1.7). The FULL coupled 6×6 is retained below
        # for the RMSF/DCCM NMA — SNUPI's validated flexibility channel. cando is diagonal already (no-op).
        positions = solve_prestress_shape(
            design,
            mesh,
            n_steps=n_steps,
            fixed_nodes=fixed_nodes,
            field=field,
            material=material,
            mgcl2_M=mgcl2_M,
            corotational=corotational,
            diagonal_material=(material == "snupi"),
            use_prestress=use_prestress,
            rotations_out=u.reshape(-1, 6)[:, 3:] if mesh.posed is not None else None,
        )
        for i in range(len(mesh.nodes)):
            u[6 * i : 6 * i + 3] = positions[i] - mesh.nodes[i].position
    elif has_load:
        K, _ = assemble_global_stiffness(mesh, material=material)
        f = assemble_field_force(mesh, field)
        if use_prestress:
            f += assemble_prestress_force(mesh, design)
        K_free, f_free, free = apply_boundary_conditions(K, f, mesh, fixed_nodes)
        u = solve_equilibrium(K_free, f_free, K.shape[0], free)

    if progress_cb:
        progress_cb("solve", 0.9, "Transform solved FEM geometry")
    positions, axis = deformed_positions_with_axis(design, mesh, u)
    if progress_cb:
        progress_cb("solve", 1.0, "Elastic deformation solved")
    out: dict = {
        "solver": "nonlinear" if nonlinear else "linear",
        "use_prestress": use_prestress,
        "positions": positions,
        "axis": axis,  # per-bp helix-CENTRE nodes for the CanDo-style cylinder rep
        "anchor_keys": [[hid, bp] for (hid, bp) in anchor_keys],
    }
    if with_rmsf:
        if progress_cb:
            progress_cb("rmsf", 0.05, "Assemble normal-mode stiffness matrix")
        # G2: the RMSF NMA uses the bp-registered element frame (snupi only) — orients EIy≠EIz
        # per bp. The shape solve above keeps its co-rotational (reframed) frames.
        K, _ = assemble_global_stiffness(
            mesh, material=material, bp_registered_frame=True
        )
        M = None
        if material == "snupi":
            # SNUPI does the NMA at the equilibrated config WITH the electrostatic elements
            # (SI S10/S11): add the PD axial Debye–Hückel tangent, evaluated at the deformed
            # positions (the shape solve's equilibrated config), so inter-helix breathing modes
            # are stiffened. axial_only keeps the NMA operator PD (no spurious soft modes).
            defpos = [
                mesh.nodes[i].position + u[6 * i : 6 * i + 3]
                for i in range(len(mesh.nodes))
            ]
            K_es, _ = _snupi_electro_sparse(
                mesh, defpos, _snupi_es_params(mgcl2_M), scale=1.0, axial_only=True
            )
            K = K.tolil() + K_es
            # G6/S10: solve the GENERALIZED eigenproblem K·Φ = M·Φ·Λ → the 200 lowest-FREQUENCY
            # (mass-weighted) modes. cando keeps the K-only stiffness-ordered NMA (M=None).
            M = assemble_mass_matrix(mesh, design)
        # Drop 6 rigid-body modes PER connected component (a 2-body mesh has 12, not 6) —
        # otherwise a disconnected body's residual rigid modes blow its RMSF up to µm scale.
        n_rigid = 6 * max(1, n_components)
        if progress_cb:
            progress_cb("rmsf", 0.25, "Solve normal modes and RMSF")
        if with_thermal_fluctuations and material == "cando":
            rmsf, thermal_u = compute_thermal_nma(
                K, len(mesh.nodes), M=M, n_rigid=n_rigid
            )
        else:
            rmsf = compute_rmsf_nma(K, len(mesh.nodes), M=M, n_rigid=n_rigid)
            thermal_u = np.empty((0, 6 * len(mesh.nodes)), dtype=float)
        if progress_cb:
            progress_cb("rmsf", 1.0, "Normal modes and RMSF complete")
        if len(thermal_u):
            from backend.physics.fem_thermal_reconstruction import ThermalReconstruction, ensemble_statistics

            if progress_cb:
                progress_cb("thermal", 0.0, "Prepare shared thermal reference geometry")
            reconstruction = ThermalReconstruction(design, mesh, positions)
            keys = reconstruction.keys
            frames = np.empty((len(thermal_u), len(keys) * 3), dtype=float)
            if progress_cb:
                progress_cb("thermal", 0.05, f"Reconstruct thermal conformations · 0/{len(thermal_u)} frames")
            for frame_index, du in enumerate(thermal_u):
                frames[frame_index] = reconstruction.coordinates(u + du).reshape(-1)
                if progress_cb:
                    progress_cb(
                        "thermal", min(0.85, 0.05 + 0.8 * (frame_index + 1) / len(thermal_u)),
                        f"Reconstruct thermal conformations · {frame_index + 1}/{len(thermal_u)} frames",
                    )
            if progress_cb:
                progress_cb("thermal", 0.85, "Measure reconstructed thermal fluctuations")
            rmsf, representative_frame = ensemble_statistics(frames, keys, mesh.nodes, rmsf)
            del reconstruction
            if progress_cb:
                progress_cb("thermal", 0.9, "Reconstruct selected thermal conformation")
            representative_positions, representative_axis = (
                deformed_positions_with_axis(
                    design, mesh, u + thermal_u[representative_frame]
                )
            )
            out["thermal_trajectory"] = {
                "kind": "normal-mode-ensemble",
                "temperature_k": 298.0,
                "keys": keys or [],
                "frames": frames,
                "n_frames": len(frames),
                "representative_frame": representative_frame,
                # Full records are essential reconstruction data: nx/ny/nz and tx/ty/tz
                # orient each slab in the same wound frame that placed its backbone bead.
                # Flattened trajectory frames intentionally carry XYZ only and cannot
                # reconstruct slab placement/orientation on their own.
                "representative_positions": representative_positions,
                # Preserve the true FEM helix centerline. Reconstructing it as a
                # backbone midpoint precesses with the major/minor groove and makes
                # the CanDo cylinders wobble—the same actual-axis-vs-idealized-axis
                # distinction that fixed mrDNA reconstruction.
                "representative_axis": representative_axis,
            }
            if progress_cb:
                progress_cb("thermal", 1.0, "Thermal conformations complete")
        out["rmsf"] = [
            {
                "helix_id": node.helix_id,
                "bp_index": node.global_bp,
                "rmsf_nm": float(rmsf[i]),
            }
            for i, node in enumerate(mesh.nodes)
        ]
    return out


def normalize_rmsf(
    rmsf: np.ndarray,
    mesh: FEMMesh,
) -> dict:
    """
    Normalize per-node RMSF to [0, 1] and return a dict keyed by
    "{helix_id}:{bp_index}:{direction}" for both FORWARD and REVERSE.
    """
    rmsf_max = float(rmsf.max()) if rmsf.max() > 0 else 1.0
    result = {}
    for idx, node in enumerate(mesh.nodes):
        val = float(rmsf[idx]) / rmsf_max
        for direction in (Direction.FORWARD, Direction.REVERSE):
            key = f"{node.helix_id}:{node.global_bp}:{direction.value}"
            result[key] = val
    return result
