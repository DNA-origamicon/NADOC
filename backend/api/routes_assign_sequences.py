"""
API layer — scaffold/staple *sequence-assignment* endpoints (extracted from crud.py).

This module hosts the one-click sequence-assignment commands:

  POST /design/assign-scaffold-sequence  — assign a reference, random or custom sequence to a scaffold strand
  POST /design/assign-staple-sequences   — Watson-Crick complement every staple base
  POST /design/assign-unpaired-t         — assign thymine to single-stranded DNA
  POST /design/full-autostaple           — assign + place crossovers + break/merge + re-derive seqs

One reason to change: how NADOC assigns nucleotide sequences to strands. These
sat under crud.py's ``# ── Sequence assignment endpoints`` banner; the
auto-*routing* variants that shared the banner by adjacency (they place
crossovers/seams, NOT sequences) already left for ``routes_scaffold_routing.py``.

The shared response helpers ``_design_response`` / ``_design_response_with_geometry``
stay in crud.py (used by 100+ routes) and are imported back here — same
shared-kernel convention as routes_scaffold_routing.py / routes_clusters.py.
``_place_auto_crossovers`` ALSO stays in crud.py: it lives in the crossover
region, is called by a crossover route there, and is imported by
``tests/test_simple_router.py`` — i.e. shared cross-region (L13 leave-and-import-back).
The two region-only helpers (`_linearize_staple_precursors`,
`_assert_no_circular_staples`) moved IN here with the full-autostaple route.

URLs are unchanged from their previous home in crud.py. Mounting is done in
``backend/api/main.py`` via ``app.include_router(...)``.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator

from backend.api import state as design_state
from backend.api.sequence_selection import SequenceSelection, selection_context
from backend.core.experimental_autostaple import ExperimentalAutostaple

# Shared response helpers (100+ crud.py callers) + the cross-region crossover
# placer stay in crud.py and are imported back here (L13 / shared-kernel convention).
from backend.api.crud import (
    _design_response,
    _design_response_with_geometry,
)
from backend.core.models import (
    Design,
    Direction,
    Domain,
    HalfCrossover,
    Strand,
    StrandType,
)

router = APIRouter()


class _ScaffoldSeqBody(BaseModel):
    scaffold_name: str = "M13mp18"
    custom_sequence: Optional[str] = None  # if set, overrides scaffold_name
    strand_id: Optional[str] = None  # target strand (multi-scaffold support)
    cluster_id: Optional[str] = None  # whole scaffolds contained in this cluster

    # Validate new submissions here; historical replay and N padding keep their
    # existing internal sequence contracts.
    @field_validator("custom_sequence")
    @classmethod
    def validate_custom_bases(cls, value):
        if value is None:
            return None
        cleaned = "".join(value.split()).upper()
        if not cleaned:
            raise ValueError("Custom scaffold sequence is empty. Paste A, T, G, C bases.")
        bad = sorted(set(cleaned) - set("ATGC"))
        if bad:
            raise ValueError(f"Only A, T, G, C bases are allowed in a custom scaffold sequence. Invalid characters: {bad[:12]!r}")
        return cleaned

    @model_validator(mode="after")
    def require_custom_sequence(self):
        if self.scaffold_name == "custom" and self.custom_sequence is None:
            raise ValueError("Paste a custom scaffold sequence before applying.")
        return self


class _RegionInterval(BaseModel):
    """Inclusive bp interval on one helix (both directions)."""

    helix_id: str
    lo_bp: int
    hi_bp: int


class _FullAutostapleBody(BaseModel):
    revolute_seam: bool = False
    max_staple_length: int | None = Field(default=None, ge=21, le=300, strict=True)
    experimental: ExperimentalAutostaple | None = None
    # Recorded routing semantics; missing historical params replay as False.
    frame_scoped_crossovers: bool = True
    history_seed: str | None = None
    scaffold_name: str = "M13mp18"
    custom_sequence: Optional[str] = None
    strand_id: Optional[str] = None
    # Region autostaple: restaple only staples touching these intervals (the
    # region grows to every touching staple); all other staples, their
    # crossovers and sequences are kept exactly. ``None`` = the whole structure.
    region: list[_RegionInterval] | None = None


def autostaple_params(body: "_FullAutostapleBody") -> dict:
    """Record routing semantics; omit the region for whole-structure runs."""
    params = body.model_dump()
    if not body.revolute_seam:
        params.pop("revolute_seam")
    # Older commands replay the routing policy they originally executed.
    params["avoid_single_base_staples"] = True
    if body.max_staple_length is None:
        params.pop("max_staple_length")
    if body.experimental is None:
        params.pop("experimental")
    if body.region is None:
        params.pop("region")
    return params


@router.post("/design/assign-scaffold-sequence", status_code=200)
def assign_scaffold_sequence_endpoint(
    body: _ScaffoldSeqBody = _ScaffoldSeqBody(),
) -> dict:
    """Assign a scaffold sequence to a scaffold strand.

    Body fields:
    - ``scaffold_name``: one of "M13mp18", "p7560", "p8064", "random", "custom" (default: M13mp18).
    - ``custom_sequence``: ATGC bases (case-insensitive, whitespace ignored); overrides scaffold_name.
    - ``strand_id``: target a specific scaffold strand (for multi-scaffold designs).
    - ``cluster_id``: assign independently to whole scaffolds contained in a cluster; exclusive with strand_id.

    The response includes ``total_nt``, ``scaffold_len``, and ``padded_nt``.
    """
    from backend.core.scaffold_sequence_scope import assign_scoped_sequence
    from fastapi import HTTPException

    params = body.model_dump()
    if body.scaffold_name == "random" and not body.custom_sequence:
        # Only a new assignment draws entropy. Replay consumes the recorded seed.
        from secrets import token_hex
        params["random_seed"] = token_hex(16)

    def _run(design):
        _run.before = design
        updated, _run.info = assign_scoped_sequence(design, params)
        return updated

    try:
        updated, report, _entry = design_state.mutate_with_feature_log(
            op_kind="assign-scaffold-sequence",
            label="Assign random scaffold sequence" if "random_seed" in params else "Assign scaffold sequence",
            params=params,
            fn=_run,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    resp = _design_response(updated, report)
    resp.update(_run.info)
    from backend.core.feature_sequence_effects import only_strand_sequences_changed
    if only_strand_sequences_changed(_run.before, updated):
        resp.update(geometry_unchanged=True, sequence_changed=True)
    return resp


@router.post("/design/sequence-selection")
def sequence_selection_context(body: SequenceSelection):
    try:
        return selection_context(design_state.get_or_404(), body)
    except ValueError as exc:
        return {"disabled": True, "reason": str(exc)}


@router.get("/design/strand/{strand_id}/sequence-context", status_code=200)
def strand_sequence_context(strand_id: str) -> dict:
    """Everything a sequence editor needs to show one strand, 5'→3'.

    Response fields (all sequence strings are index-aligned and have length
    ``length``):

    * ``sequence`` — the strand's current ``sequence``, or null if unassigned.
    * ``derived``  — what "Assign staple sequences" WOULD produce right now, or
      null when the scaffold has no sequence yet.  Powers the editor's
      "Reset to derived" button.
    * ``partner``  — the base each position PAIRS WITH: the scaffold base at the
      antiparallel (helix, bp) for a duplex domain, the overhang base for a
      binder domain, and ``'-'`` where there is no partner (an overhang tip is
      single-stranded, and the scaffold does not cover every staple position).
      Note this reads **3'→5'** left-to-right, because it is laid out in the
      edited strand's 5'→3' index order and pairs antiparallel to it.
    * ``segments`` — per-domain spans ``{start,length,kind,overhang_id,editable}``
      so the editor can shade overhang regions and lock the ones whose bases are
      owned by sub-domain ``sequence_override``s.

    Read-only; never mutates the design.
    """
    from backend.core.sequences import (
        assign_staple_sequences,
        strand_partner_bases,
        strand_sequence_length,
        strand_sequence_segments,
    )

    design = design_state.get_or_404()
    strand = design.find_strand(strand_id)
    if strand is None:
        raise HTTPException(404, detail=f"Strand {strand_id!r} not found.")

    partners = strand_partner_bases(design, strand)
    try:
        derived = next(
            (
                s.sequence
                for s in assign_staple_sequences(design).strands
                if s.id == strand_id
            ),
            None,
        )
    except ValueError:
        derived = None  # scaffold not sequenced yet — nothing to derive from

    return {
        "strand_id": strand.id,
        "strand_type": strand.strand_type.value,
        "is_scaffold": strand.is_scaffold,
        "length": strand_sequence_length(design, strand),
        "sequence": strand.sequence,
        "derived": derived,
        "partner": "".join(p if p else "-" for p in partners),
        "segments": strand_sequence_segments(design, strand),
    }


def _manual_connection_positions(design: Design) -> set[tuple[str, int, Direction]]:
    """Endpoints of user-issued connections that LOCK the staple carrying them.

    Both ends of every forced ligation — a join autostaple cannot re-derive, so the
    strand it fuses must survive the rebuild intact.

    A ``process_id == "manual"`` crossover is deliberately **not** here.  A manual
    crossover is an ordinary crossover the user happened to place by hand; it changes
    only how staples are CONNECTED, never where they sit, so it is no reason to
    exclude that staple's 32 bp of body from being woven.  Autostaple must not *undo*
    or *duplicate* it — and it doesn't: ``nick_all_major_ticks`` skips every recorded
    crossover bp, ``_place_auto_crossovers`` seeds ``occupied`` from every existing
    crossover half, and its closing ``ligate_crossover_chains`` rebuilds the junction
    from the surviving record.  Locking the whole strand on top of that only starved
    its neighbours of crossovers (workspace/teeth.nadoc: the hand-routed
    ``stpl_XY_2_2`` blanked bp 0–31 on two helices).
    """
    positions: set[tuple[str, int, Direction]] = set()
    for fl in getattr(design, "forced_ligations", None) or []:
        positions.add(
            (fl.three_prime_helix_id, fl.three_prime_bp, fl.three_prime_direction)
        )
        positions.add(
            (fl.five_prime_helix_id, fl.five_prime_bp, fl.five_prime_direction)
        )
    return positions


def _locked_and_overhang_staple_ids(design: Design) -> tuple[set[str], set[str]]:
    """Classify staples full-autostaple must leave intact.

    Returns ``(locked_ids, overhang_ids)``:
      * **locked** — staples touching a forced ligation.  Autostaple cannot re-derive
        that join, so these are never linearized, nicked, or merged, and auto-crossovers
        route around them.  A manual *crossover* does NOT lock its staple — see
        ``_manual_connection_positions``.
      * **overhang** — staples carrying an overhang domain.  Never split or nicked,
        but may still grow by absorbing a free co-linear neighbour (the merge is
        capped at 48 + overhang nt — see ``_merge_cap`` in lattice.py).

    A strand can be in both sets; the two are used for different stages.
    """
    manual_pos = _manual_connection_positions(design)
    locked: set[str] = set()
    overhang: set[str] = set()
    for s in design.strands:
        if s.strand_type != StrandType.STAPLE or s.is_reference:
            continue
        if any(
            d.overhang_id is not None or d.binds_overhang_id is not None
            for d in s.domains
        ):
            overhang.add(s.id)
        for d in s.domains:
            if (d.helix_id, d.start_bp, d.direction) in manual_pos or (
                d.helix_id,
                d.end_bp,
                d.direction,
            ) in manual_pos:
                locked.add(s.id)
                break
    return locked, overhang


def _linearize_staple_precursors(
    design: Design, keep_strand_ids: frozenset[str] = frozenset(), *, release=frozenset(), ports=None
) -> tuple[Design, dict]:
    """Drop *auto* staple crossovers and split free staples into single-domain
    precursors, leaving user-issued connections intact.

    Manual crossovers are kept. Forced ligation carriers stay intact unless
    explicitly released with their directed port boundaries for reconnection.
    Overhang strands are preserved whole.

    ``keep_strand_ids`` (region autostaple) are preserved whole as well, together
    with every crossover that belongs to one of them.
    """
    helix_map = {h.id: h for h in design.helices if h.grid_pos is not None}
    kept_ends = {
        (d.helix_id, bp, d.direction)
        for s in design.strands if s.id in keep_strand_ids
        for d in s.domains for bp in (d.start_bp, d.end_bp)
    }

    def _kept_half(half: HalfCrossover) -> bool:
        return (half.helix_id, half.index, half.strand) in kept_ends

    def _is_scaffold_half(half: HalfCrossover) -> bool:
        h = helix_map.get(half.helix_id)
        if h is None:
            return False
        row, col = h.grid_pos
        expected = Direction.FORWARD if (row + col) % 2 == 0 else Direction.REVERSE
        return half.strand == expected

    kept_crossovers = [
        xo
        for xo in design.crossovers
        if xo.process_id == "manual"
        or _is_scaffold_half(xo.half_a)
        or _is_scaffold_half(xo.half_b)
        or _kept_half(xo.half_a)
        or _kept_half(xo.half_b)
    ]

    locked_ids, overhang_ids = _locked_and_overhang_staple_ids(design)
    preserve_ids = (locked_ids - release) | overhang_ids | set(keep_strand_ids)

    preserved_strands: list[Strand] = []
    staple_domains: dict[tuple[str, Direction], list[Domain]] = {}
    for strand in design.strands:
        if (
            strand.strand_type != StrandType.STAPLE
            or strand.is_reference
            or strand.id in preserve_ids
        ):
            preserved_strands.append(strand)
            continue
        for domain in strand.domains:
            staple_domains.setdefault((domain.helix_id, domain.direction), []).append(
                domain
            )

    rebuilt_staples: list[Strand] = []
    taken = {s.id for s in preserved_strands}
    for (helix_id, direction), domains in sorted(
        staple_domains.items(),
        key=lambda item: (item[0][0], item[0][1].value),
    ):
        intervals = sorted(
            (min(d.start_bp, d.end_bp), max(d.start_bp, d.end_bp)) for d in domains
        )
        merged: list[tuple[int, int]] = []
        for lo, hi in intervals:
            if not merged or lo > merged[-1][1] + 1:
                merged.append((lo, hi))
            else:
                merged[-1] = (merged[-1][0], max(merged[-1][1], hi))
        if ports:
            cuts = sorted(ports.get((helix_id, direction.value), ()))
            spans = []
            for lo, hi in merged:
                for cut in cuts:
                    if lo <= cut < hi:
                        spans.append((lo, cut))
                        lo = cut + 1
                spans.append((lo, hi))
            merged = spans
        for idx, (lo, hi) in enumerate(merged):
            start_bp, end_bp = (lo, hi) if direction == Direction.FORWARD else (hi, lo)
            identity = f"full_auto_{helix_id}_{direction.value.lower()}_{idx}"
            while identity in taken:  # a preserved staple can carry an earlier run's id
                identity += "_r"
            taken.add(identity)
            rebuilt_staples.append(
                Strand(
                    id=identity,
                    strand_type=StrandType.STAPLE,
                    domains=[
                        Domain(
                            helix_id=helix_id,
                            start_bp=start_bp,
                            end_bp=end_bp,
                            direction=direction,
                        )
                    ],
                )
            )

    updated = design.model_copy(
        update={
            "strands": preserved_strands + rebuilt_staples,
            "crossovers": kept_crossovers,
        }
    )
    return updated, {
        "removed_staple_crossover_count": len(design.crossovers) - len(kept_crossovers),
        "rebuilt_precursor_count": len(rebuilt_staples),
        "locked_strand_count": len(locked_ids),
        "overhang_strand_count": len(overhang_ids),
    }


def _assert_no_circular_staples(design: Design) -> None:
    from backend.core.validator import validate_design

    circular_messages = [
        result.message
        for result in validate_design(design).results
        if not result.ok and "Circular staple strand" in result.message
    ]
    if circular_messages:
        raise ValueError("; ".join(circular_messages))


@router.post("/design/assign-staple-sequences", status_code=200)
def assign_staple_sequences_endpoint() -> dict:
    """Assign complementary sequences to all staple strands.

    Each staple base is derived as the Watson-Crick complement of the scaffold
    base at the antiparallel position on the same helix.  Unmatched positions
    (no scaffold coverage) receive 'N'.

    Requires the scaffold to have a sequence assigned first
    (via ``POST /design/assign-scaffold-sequence``).

    Returns 422 if no scaffold or scaffold has no sequence.
    """
    from backend.core.sequences import assign_staple_sequences
    from fastapi import HTTPException

    # Logged (op_kind='assign-staple-sequences') so the sequenced state is captured
    # in the feature log and survives a seek / job roll.
    #
    # User-assigned overhang sequences are PRESERVED here — assign_staple_sequences
    # reads each overhang's stored sequence (via _assemble_overhang_5to3) and threads
    # it into the containing staple, so re-running this must not clear or reassign
    # them. (An earlier version wiped overhang sequences to None first; that was
    # removed deliberately.)
    def _run(design):
        _run.before = design
        return assign_staple_sequences(design)

    try:
        updated, report, _entry = design_state.mutate_with_feature_log(
            op_kind="assign-staple-sequences",
            label="Assign staple sequences",
            params={},
            fn=_run,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    response = _design_response(updated, report)
    from backend.core.feature_sequence_effects import only_strand_sequences_changed
    if only_strand_sequences_changed(_run.before, updated):
        response.update(geometry_unchanged=True, sequence_changed=True)
    return response


@router.post("/design/assign-unpaired-t")
def assign_unpaired_t_endpoint():
    from backend.core.feature_sequence_effects import only_strand_sequences_changed
    from backend.core.unpaired_sequence import assign_unpaired_t

    def apply(design):
        apply.before = design
        updated, apply.changed = assign_unpaired_t(design)
        return updated

    try:
        updated, report, _ = design_state.mutate_with_feature_log(
            op_kind="assign-unpaired-t", label="Assign T to all unpaired DNA",
            params={}, fn=apply,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    response = _design_response(updated, report)
    response["changed_nt"] = apply.changed
    if only_strand_sequences_changed(apply.before, updated):
        response.update(geometry_unchanged=True, sequence_changed=True)
    return response


@router.post("/design/full-autostaple", status_code=200)
def full_autostaple_endpoint(
    body: _FullAutostapleBody = _FullAutostapleBody(), wire_format: str = "json",
):
    """Assign sequences, place compliant crossovers, and break staples.

    This is the one-click routing command.  It assigns the scaffold sequence
    first, places all crossovers (skipping a margin around scaffold seams),
    breaks staples at every major tick and merges them up to 56 nt, re-derives
    staple sequences, then prunes any unligated crossover records that would
    circularize a staple if kept.
    """
    from backend.api.part_autostaple_command import build_full_autostaple
    from uuid import uuid4
    body = body.model_copy(update={"history_seed": body.history_seed or str(uuid4())})
    from backend.core.corner_scaffold_policy import native_corner_links
    source = design_state.get_or_404()
    experimental = body.experimental
    links = [link.id for link in native_corner_links(source, include_joins=True)]
    shaped = bool(links) or any(h.phase_miter for h in source.helices)
    if (experimental is not None and (shaped or source.lattice_type.value == "SQUARE")
            and "crossover_repeat_bp" not in experimental.model_fields_set):
        period = 32 if source.lattice_type.value == "SQUARE" else 21
        body = body.model_copy(update={"experimental": experimental.model_copy(update={"crossover_repeat_bp": period})})
    params = autostaple_params(body)
    params["junction_routing"] = 1
    params["experimental_nicks"] = 4 if experimental is not None else 3
    if shaped:
        params["preserve_corner_bridges"] = links
    from backend.core.join_staple_routing import is_face_seam
    if any(is_face_seam(link) for link in source.forced_ligations):
        params["join_staple_routing"] = 3
    elif any(h.phase_miter and h.phase_miter.paired for h in source.helices) or any(
        link.phase_join_steps for link in source.forced_ligations
    ):
        params["join_staple_routing"] = 2
    full_report = {}

    def _run(design):
        nonlocal full_report
        updated, full_report = build_full_autostaple(
            design, body, corner_links=params.get("preserve_corner_bridges"),
            junction_routing=params["junction_routing"],
            join_staple_routing=params.get("join_staple_routing", 0),
            experimental_nicks=params.get("experimental_nicks", 0))
        return updated

    try:
        updated, report, _entry = design_state.mutate_with_feature_log(
            op_kind="full-autostaple",
            label="Full autostaple" if body.region is None else "Region autostaple",
            params=params,
            fn=_run,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    from backend.api.doc_context import should_skip_geometry
    from backend.api.geometry_transfer import requested
    if not should_skip_geometry() and (requested.get() is not None or (
            wire_format == "ndgb1" and any(h.phase_miter for h in updated.helices))):
        from backend.api.crud import _has_effective_display_pose
        from backend.api.native_geometry_response import native_geometry_response
        from backend.api.part_geometry_response import miter_payload
        geometry = miter_payload(updated, _has_effective_display_pose(updated))
        if geometry is not None:
            return native_geometry_response({
                **_design_response(updated, report), **geometry, "full_autostaple": full_report,
            }, "ndgb1")

    resp = _design_response_with_geometry(updated, report)
    resp["full_autostaple"] = full_report
    return resp
