"""Author and replay a phase-aware miter with versioned backbone continuity."""

import math
import uuid
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, field_validator, model_validator

from backend.core import phase_miter_honeycomb as hc
from backend.core.constants import HONEYCOMB_ROW_PITCH
from backend.core.phase_miter_ports import check_marks, station_sequence, strand_slice
from backend.core.lattice import helix_canonical_axis, reconcile_all_inline_overhangs
from backend.core.models import ClusterRigidTransform, LatticeType, MiterDirection, MiterTransfer, PhaseMiterFit, PhaseMiterLane
from backend.core.phase_miter_depth import DEPTH_DIGEST, check_coverage, correction, deep_chain
from backend.core.phase_miter import (
    ASSIGNMENTS,
    BASES,
    DIGEST,
    PITCH,
    RISE,
    codes,
    grid_index,
    reconstruct,
    reference_bp,
    reference_lane,
    table,
    tail_sites,
)


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cluster_id: str = Field(min_length=1, max_length=256)


class Parameters(Selection):
    position_bp: StrictInt = Field(ge=1)
    angle_deg: StrictInt | StrictFloat = Field(ge=5, lt=180)
    direction_deg: MiterDirection

    @field_validator("angle_deg", "direction_deg")
    @classmethod
    def canonical_angle(cls, value):
        return int(value) if value == int(value) else value

    @property
    def continuous(self):
        return self.direction_deg != 0 or self.angle_deg > 150 or self.angle_deg % 5 != 0


Assignment = Literal["TT", "AT", "TA", "CG", "GC", "mixed", "adaptive"]


class Command(Parameters):
    proof_version: Literal[1, 2, 3, 4, 5] = Field(alias="_proof_version")
    operation_id: str = Field(pattern="^[a-f0-9]{32}$")
    assignment: Assignment
    table_sha256: Literal[DIGEST, hc.DIGEST]
    corrections: dict[str, tuple[PhaseMiterFit, PhaseMiterFit]] | None = None
    depth_sha256: Literal[DEPTH_DIGEST] | None = None
    transfers: dict[str, MiterTransfer] | None = None

    @model_validator(mode="after")
    def validate_transfer(self):
        if bool(self.direction_deg) != (self.proof_version == 5):
            raise ValueError("Directed miters require a version 5 command.")
        if self.continuous != (self.proof_version >= 4) or self.continuous != (self.transfers is not None):
            raise ValueError("Continuous miter requires a versioned transfer record.")
        if self.continuous and (self.assignment != "TT" or self.corrections is not None):
            raise ValueError("Continuous miter requires unassigned or TT strands.")
        return self


def dependencies(params):
    from backend.core.part_dependencies import Dependencies, Resource

    try:
        command = Command.model_validate(params)
    except (ValueError, TypeError):
        return Dependencies(known=False)
    topology = Resource("part", "topology")
    return Dependencies(
        frozenset({topology, Resource("cluster", command.cluster_id)}), frozenset({topology}), barrier=True
    )


def inspect_source(design, cluster_id, position_bp=256):
    """Check the native topology and prefer an exact precomputed assignment."""
    honeycomb = design.lattice_type == LatticeType.HONEYCOMB
    if (
        not design.helices
        or len(design.cluster_transforms) != 1
        or len(design.strands) != 2 * len(design.helices)
        or design.group_organization is not None
        or design.atomistic_reference is not None
        or design.dimensions
        or design.cluster_joints
        or design.cluster_join_constraints
        or design.nucleotide_transforms
        or design.overhangs
        or design.overhang_connections
        or design.overhang_bindings
        or design.duplexes
        or design.flexible_connections
        or design.flexible_segment_marks
        or design.protein_attachments
        or design.nanoparticles
        or design.extensions
        or design.staple_groups
        or design.photoproduct_junctions
        or design.crossovers
        or design.crossover_constraints
        or design.forced_ligations
    ):
        raise ValueError("Apply requires one unrouted native square or honeycomb bundle with no other geometry.")
    if design.deformations:
        from backend.core.phase_miter_transport import check_source
        check_source(design)
    cluster = design.cluster_transforms[0]
    axes = {h.id: h for h in design.helices}
    if (
        cluster.id != cluster_id
        or cluster.domain_ids
        or cluster.base_ids
        or cluster.parent_cluster_id
        or any(cluster.translation)
        or cluster.rotation != [0, 0, 0, 1]
        or len(axes) != len(design.helices)
        or set(cluster.helix_ids) != set(axes)
        or len(cluster.helix_ids) != len(axes)
    ):
        raise ValueError("Select the entire cluster without a separate rigid transform.")
    if any(h.grid_pos is None for h in axes.values()) or len(
        {tuple(h.grid_pos) for h in axes.values()}
    ) != len(axes):
        raise ValueError("Each helix must occupy a distinct lattice cell.")
    outside = min(h.grid_pos[0] for h in axes.values())
    span = max(h.grid_pos[0] for h in axes.values()) - outside
    if honeycomb and span >= 8:
        raise ValueError("Honeycomb Phase-Aware Miter supports up to eight row positions.")
    if span >= 16:
        raise ValueError("The reviewed square placements span up to 16 row positions.")
    for h in axes.values():
        r, c = h.grid_pos
        if any(not 0 <= m.bp_index < h.length_bp for m in h.loop_skips) or (
            len({m.bp_index for m in h.loop_skips}) != len(h.loop_skips)
        ):
            raise ValueError("Each loop/skip needs a unique, in-range bp.")
        odd = (r + c) % 2
        x, y, phase, twist = helix_canonical_axis(h, design.lattice_type)
        if (
            h.direction is None
            or h.direction.value != ("REVERSE" if odd else "FORWARD")
            or h.bp_start
            or h.native_residues
            or h.native_source
            or h.phase_miter
            or h.axis_start.z != 0
            or h.axis_start.x != x
            or h.axis_start.y != y
            or h.axis_end.x != h.axis_start.x
            or h.axis_end.y != h.axis_start.y
            or abs(h.axis_end.z - h.length_bp * RISE) > 1e-8
            or abs(h.phase_offset - phase) > 1e-10
            or abs(h.twist_per_bp_rad - twist) > 1e-12
        ):
            raise ValueError("Apply requires straight native lattice axes and phases starting at bp 0.")
    assigned = {
        role: {bool(s.sequence) for s in design.strands if s.is_scaffold == role} for role in (False, True)
    }
    if any(len(group) != 1 for group in assigned.values()) or (
        assigned[True] == {False} and assigned[False] == {True}
    ):
        raise ValueError(
            "Assign all scaffolds, with or without complementary staples, or leave the bundle unassigned."
        )
    sequences = {}
    options = {"TT"} if span >= 8 else set(ASSIGNMENTS)
    seen = set()
    letters = np.array(list(BASES))
    for s in design.strands:
        if (
            len(s.domains) != 1
            or s.loops
            or s.is_reference
            or s.strand_type.value not in ("scaffold", "staple")
        ):
            raise ValueError("Apply requires one uninterrupted scaffold and staple per helix.")
        dom = s.domains[0]
        role = int(s.strand_type.value == "staple")
        h = axes.get(dom.helix_id)
        reverse = dom.direction.value == "REVERSE"
        length = h.length_bp if h else 0
        if (
            not h
            or (h.id, role) in seen
            or (h.direction == dom.direction) == bool(role)
            or dom.overhang_id
            or dom.binds_overhang_id
            or (dom.start_bp, dom.end_bp) != ((length - 1, 0) if reverse else (0, length - 1))
        ):
            raise ValueError("Apply requires full-length, antiparallel, unrouted strands.")
        seen.add((h.id, role))
        nt = length + sum(mark.delta for mark in h.loop_skips)
        seq = (s.sequence or "T" * nt).upper()
        if reverse:
            seq = seq[::-1]
        if len(seq) != nt or set(seq) - set(BASES):
            raise ValueError("Each assigned strand needs a complete A/C/G/T sequence.")
        sequences[h.id, role] = seq
        seq = station_sequence(seq, h)
        for assignment in tuple(options):
            if assignment == "mixed":
                lane = reference_lane(*h.grid_pos, outside)
                indices = np.arange(length) + reference_bp(position_bp, honeycomb=honeycomb) - position_bp
                expected = "".join(letters[codes(assignment, role, indices, *lane)])
            else:
                expected = assignment[role] * length
            if seq != expected and ("-" not in seq or any(
                actual not in ("-", want) for actual, want in zip(seq, expected, strict=True)
            )):
                options.remove(assignment)
    if options:
        return options.pop()
    if honeycomb:
        raise ValueError("Honeycomb Phase-Aware Miter requires unassigned strands or a matching "
                         "TT, AT, TA, CG, GC or mixed template. Use Routed Corner for other sequences.")
    if span >= 8:
        raise ValueError("Deeper placements require unassigned strands or TT templates.")
    if assigned[False] == {True}:
        complement = str.maketrans("ACGT", "TGCA")
        if any(sequences[hid, 0].translate(complement) != sequences[hid, 1] for hid in axes):
            raise ValueError("Sequence correction requires complementary staples or unassigned staples.")
    return "adaptive"


def _sequences(design, bp):
    shift = reference_bp(bp) - bp
    axes = {h.id: h for h in design.helices}
    result = {}
    for strand in design.strands:
        dom = strand.domains[0]
        h = axes[dom.helix_id]
        seq = (strand.sequence or "T" * (h.length_bp + sum(m.delta for m in h.loop_skips))).upper()
        if dom.direction.value == "REVERSE":
            seq = seq[::-1]
        result[dom.helix_id, int(not strand.is_scaffold)] = {
            i: base for i, base in enumerate(station_sequence(seq, h), shift) if base != "-"
        }
    return result


def fit_sequences(design, body):
    """Fit once, outside the mutation lock. Replay only reads recorded rotations."""
    from backend.core.phase_miter_fit import fit_window

    if inspect_source(design, body.cluster_id, body.position_bp) != "adaptive":
        raise ValueError("The sequence assignment has changed.")
    outside = min(h.grid_pos[0] for h in design.helices)
    ref = reference_bp(body.position_bp)
    cuts = table().cuts[grid_index(body.angle_deg, ref)]
    blocks = {}
    for h in design.helices:
        row, col = h.grid_pos
        fixed, moving, *counts = map(int, cuts[row - outside, (row + col) % 2])
        check_marks(h, body.position_bp, fixed, moving, counts)
        if body.position_bp < fixed or body.position_bp + moving >= h.length_bp:
            raise ValueError("Insufficient length for the exact cuts. Move the plane or reduce the turn.")
        block, lane = divmod(col + outside, 8)
        blocks.setdefault(block, []).append((row - outside, lane, h.id))
    sequences = _sequences(design, body.position_bp)
    corrections = {}
    totals = [0, 0]
    for cells in blocks.values():
        fits, contacts = fit_window(body.angle_deg, ref, sorted(cells), sequences)
        corrections.update(fits)
        totals = [a + b for a, b in zip(totals, contacts)]
    return corrections, totals


def build(design, params):
    cmd = Command.model_validate(params)
    if inspect_source(design, cmd.cluster_id, cmd.position_bp) != cmd.assignment:
        raise ValueError("The sequence assignment has changed.")
    bp = cmd.position_bp
    honeycomb = design.lattice_type == LatticeType.HONEYCOMB
    if honeycomb != (cmd.table_sha256 == hc.DIGEST):
        raise ValueError("The miter table does not match the source lattice.")
    if honeycomb and (cmd.proof_version < 3 or cmd.depth_sha256 is not None):
        raise ValueError("Honeycomb miter requires the connected command and its own table.")
    ref = reference_bp(bp, honeycomb=honeycomb)
    outside = min(h.grid_pos[0] for h in design.helices)
    cells = [h.grid_pos for h in design.helices]
    if not honeycomb and not cmd.continuous:
        check_coverage(cells, cmd.angle_deg, bp)
    if any(r - outside >= 8 for r, c in cells) and cmd.depth_sha256 != DEPTH_DIGEST:
        raise ValueError("Missing miter depth table identifier.")
    bank = hc.table() if honeycomb else table()
    frame = None
    if cmd.direction_deg:
        from backend.core.phase_miter_frame import register

        frame = register(cells, honeycomb, cmd.direction_deg)
        if set(cmd.transfers) != {h.id for h in design.helices}:
            raise ValueError("Missing directed miter placements.")
        for h, y in zip(design.helices, frame.depths, strict=True):
            rec = cmd.transfers[h.id]
            if rec.direction_deg != cmd.direction_deg or abs(rec.depth_nm - y) > 1e-9:
                raise ValueError("The recorded projection does not match the original axes.")
    elif cmd.continuous:
        if any(v.direction_deg for v in cmd.transfers.values()):
            raise ValueError("Unexpected direction on a zero-direction miter.")
        required = {str(2 * (r - outside) + (r + c) % 2) for r, c in cells}
        if set(cmd.transfers) != required or any(int(i) >= 16 for i in required):
            raise ValueError("The recorded miter does not cover the original cross-section.")
    else:
        cuts = bank.cuts[grid_index(cmd.angle_deg, ref, honeycomb=honeycomb)]
    if cmd.assignment == "adaptive":
        if cmd.proof_version < 2 or set(cmd.corrections or {}) != {h.id for h in design.helices}:
            raise ValueError("Missing or incomplete sequence correction.")
        sequences = _sequences(design, bp)
    elif cmd.corrections is not None:
        raise ValueError("Unexpected sequence correction for a calibrated assignment.")
    elif not cmd.continuous:
        reconstruct(cmd.angle_deg, ref, cmd.assignment, honeycomb=honeycomb)
    namespace = uuid.UUID(hex=cmd.operation_id)

    def identity(kind, source):
        return str(uuid.uuid5(namespace, f"{kind}/{source}"))

    helices, strands, moving_ids = [], [], []
    left = right = bp
    domains = {(s.domains[0].helix_id, int(s.strand_type.value == "staple")): s for s in design.strands}
    for h in design.helices:
        row, col = h.grid_pos
        depth = row - outside
        parity = (row + col) % 2
        transfer = None
        if cmd.continuous:
            _, donor_col = reference_lane(row, col, outside)
            transfer = cmd.transfers[h.id if frame else str(2 * depth + parity)]
            fixed, moving = transfer.fixed, transfer.moving
            counts = [len(transfer.scaffold), len(transfer.staple)]
        elif depth < 8:
            _, donor_col = reference_lane(row, col, outside)
            fixed, moving, *counts = map(int, cuts[depth, parity])
        else:
            donor_col = (col + outside) % 2
            fixed, moving, *counts = correction(cmd.angle_deg, bp, depth, parity)[:4]
            for di in (0, 1):
                deep_chain(cmd.angle_deg, ref, depth, donor_col, di)
        if bp - fixed < 0 or bp + moving >= h.length_bp:
            raise ValueError("Insufficient length for the exact cuts. Move the plane or reduce the turn.")
        check_marks(h, bp, fixed, moving, counts)
        left, right = min(left, bp - fixed), max(right, bp + moving)
        shift = (outside, col - donor_col, bp - ref)
        halves = ([], [])
        for mobile in (False, True):
            hid = identity("helix", h.id) if mobile else h.id
            if mobile:
                moving_ids.append(hid)
            lo, hi = h.length_bp, -1
            for role in (0, 1):
                s = domains[h.id, role]
                original = s.domains[0]
                reverse = original.direction.value == "REVERSE"
                # The 3′ tail inherits successive global indices, including the
                # terminal index on both halves when n equals the total setback.
                n = counts[role] if reverse == mobile else 0
                first, last = (bp + moving - n, h.length_bp - 1) if mobile else (0, bp - fixed + n)
                lo, hi = min(lo, first), max(hi, last)
                start, end = (last, first) if reverse else (first, last)
                dom = original.model_copy(update={"helix_id": hid, "start_bp": start, "end_bp": end})
                pieces = halves[role] if cmd.proof_version >= 3 - role else strands
                pieces.append(
                    s.model_copy(
                        update={
                            "id": identity("strand", s.id) if mobile else s.id,
                            "domains": [dom],
                            "routing_seed": [dom.model_copy()],
                            "sequence": strand_slice(s.sequence, h, reverse, first, last),
                        }
                    )
                )
            fit = cmd.corrections[h.id][int(mobile)] if cmd.corrections else None
            if fit:
                role = parity ^ int(mobile)
                start = ref + moving if mobile else ref - fixed
                end = ref - fixed if mobile else ref + moving
                seq = sequences[h.id, role]
                indices = [start + (-1 if mobile else 1) * k for k in range(counts[role] + 1)]
                if fit.sequence != "".join(seq[k] for k in [*indices, end]):
                    raise ValueError("Recorded miter sequence does not match the source.")
            lane = PhaseMiterLane(
                fit=fit,
                transfer=transfer,
                version=3 if honeycomb else (1 if depth < 8 else 2),
                angle_deg=cmd.angle_deg,
                position_bp=ref,
                assignment=cmd.assignment,
                lane=depth * 8 + donor_col,
                moving=mobile,
                grid_shift=shift if any(shift) else None,
            )
            helices.append(
                h.model_copy(
                    update={
                        "id": hid,
                        "phase_miter": lane,
                        "loop_skips": [m for m in h.loop_skips if lo <= m.bp_index <= hi],
                        "length_bp": hi - lo + 1,
                        "bp_start": lo,
                        "phase_offset": h.phase_offset + lo * h.twist_per_bp_rad,
                        "axis_start": h.axis_start.model_copy(update={"z": lo * RISE}),
                        "axis_end": h.axis_end.model_copy(update={"z": (hi + 1) * RISE}),
                    }
                )
            )
        for role, pieces in enumerate(halves):
            if not pieces:
                continue
            # Join only ports recorded by this command version, in 5′ to 3′ order.
            original = domains[h.id, role]
            if original.domains[0].direction.value == "REVERSE":
                pieces.reverse()
            joined = [piece.domains[0] for piece in pieces]
            strands.append(original.model_copy(update={
                "domains": joined,
                "routing_seed": [],
                "sequence": "".join(p.sequence for p in pieces) if original.sequence else original.sequence,
            }))
            ports = joined[0].end_bp, joined[1].start_bp
            for segment in helices[-2:]:
                if role:
                    segment.phase_miter.staple_join = ports
                else:
                    segment.phase_miter.scaffold_join = ports
    half = math.radians(cmd.angle_deg) / 2
    pivot = [0, outside * (HONEYCOMB_ROW_PITCH if honeycomb else PITCH), bp * RISE]
    rotation = [-math.sin(half), 0, 0, math.cos(half)]
    if frame:
        # Bend axis is forward × inward, the negative lateral basis vector.
        pivot[:2] = frame.matrix[:2, 1] * frame.support
        rotation[:2] = -frame.matrix[:2, 0] * math.sin(half)
    arm = ClusterRigidTransform(
        id=identity("moving", cmd.cluster_id),
        name="Moving arm",
        helix_ids=moving_ids,
        pivot=pivot,
        rotation=rotation,
    )
    operations = design.deformations
    if operations:
        from backend.core.phase_miter_transport import transport
        operations = transport(design, helices, arm, bp, (left, right))
    result = reconcile_all_inline_overhangs(
        design.model_copy(
            update={
                "helices": helices,
                "deformations": operations,
                "strands": strands,
                "cluster_transforms": [*design.cluster_transforms, arm],
            }
        )
    )
    if cmd.corrections or cmd.continuous:
        tail_sites(result)  # independently reconstruct and check both attachment endpoints
    return result
