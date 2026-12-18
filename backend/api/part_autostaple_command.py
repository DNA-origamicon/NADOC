"""Native full-autostaple pipeline shared by authoring and recipe replay."""


def build_full_autostaple(design, body, *, avoid_single_base_staples=True, corner_links=None,
                          join_staple_routing=0, experimental_nicks=0, junction_routing=0):
    from backend.core.routing_identity import identity_scope

    if type(junction_routing) is not int or junction_routing not in (0, 1):
        raise ValueError("Unsupported staple junction routing version.")
    if type(join_staple_routing) is not int or join_staple_routing not in (0, 1, 2, 3):
        raise ValueError("Unsupported Join staple routing version.")
    if type(experimental_nicks) is not int or experimental_nicks not in (0, 1, 2, 3, 4) or (
            experimental_nicks in (1, 2, 4) and body.experimental is None):
        raise ValueError("Unsupported staple nick routing version.")
    with identity_scope(body.history_seed):
        return _build(design, body, avoid_single_base_staples=avoid_single_base_staples,
                      corner_links=corner_links, join_staple_routing=join_staple_routing,
                      experimental_nicks=experimental_nicks, junction_routing=junction_routing)


MAX_REGION_INTERVALS = 10_000


def region_staple_ids(design, region):
    """Staples with any base inside the region (helix, inclusive bp interval)."""
    from backend.core.models import StrandType

    if len(region) > MAX_REGION_INTERVALS:
        raise ValueError(f"Region exceeds {MAX_REGION_INTERVALS} intervals.")
    helices = {h.id for h in design.helices}
    spans = {}
    for item in region:
        if item.helix_id not in helices:
            raise ValueError(f"Region helix {item.helix_id!r} not found.")
        lo, hi = sorted((item.lo_bp, item.hi_bp))
        spans.setdefault(item.helix_id, []).append((lo, hi))
    touching = set()
    for strand in design.strands:
        if strand.strand_type != StrandType.STAPLE or strand.is_reference:
            continue
        for d in strand.domains:
            lo, hi = sorted((d.start_bp, d.end_bp))
            if any(lo <= b and a <= hi for a, b in spans.get(d.helix_id, ())):
                touching.add(strand.id)
                break
    return touching


def _build(design, body, *, avoid_single_base_staples, corner_links, join_staple_routing,
           experimental_nicks, junction_routing):
    from backend.api.routes_assign_sequences import (
        _locked_and_overhang_staple_ids,
        _linearize_staple_precursors,
        _assert_no_circular_staples,
    )
    from backend.api.crud import _place_auto_crossovers
    from backend.core.models import StrandType, _backfill_dropped_junctions
    from backend.core.lattice import grow_staples, nick_all_major_ticks
    from backend.core.sequences import (
        SCAFFOLD_LIBRARY,
        assign_custom_scaffold_sequence,
        assign_scaffold_sequence,
        assign_staple_sequences,
    )

    from backend.api.generation_progress import report as progress

    experimental = body.experimental
    if experimental is not None:
        period = 21 if design.lattice_type.value == "HONEYCOMB" else 32
        if experimental.crossover_repeat_bp not in (period, period * 2):
            raise ValueError(f"Use a {period} or {2 * period} bp repeat for this lattice.")
    routing_policy = experimental
    if experimental is not None and experimental.folding_order:
        from backend.core.folding_order_routing import ClusterCrossoverPolicy
        routing_policy = ClusterCrossoverPolicy(design, experimental, regional=body.region is not None)

    progress("Assign scaffold sequence", body.scaffold_name, 0.30)
    use_custom = bool(body.custom_sequence and body.custom_sequence.strip())
    if use_custom:
        sequenced, total_nt, padded_nt = assign_custom_scaffold_sequence(
            design,
            body.custom_sequence or "",
            strand_id=body.strand_id,
        )
        scaffold_len = len(
            (body.custom_sequence or "")
            .strip()
            .upper()
            .replace(" ", "")
            .replace("\n", "")
            .replace("\r", "")
        )
    elif body.scaffold_name == "assigned" and experimental_nicks >= 3:
        from backend.core.sequences import _resolve_scaffold_strand, strand_sequence_length
        target = _resolve_scaffold_strand(design, body.strand_id)
        if not target.sequence:
            raise ValueError("The selected scaffold has no assigned sequence.")
        sequenced = design
        total_nt = strand_sequence_length(design, target)
        scaffold_len = len(target.sequence)
        padded_nt = max(0, total_nt - scaffold_len)
    else:
        sequenced, total_nt, padded_nt = assign_scaffold_sequence(
            design,
            body.scaffold_name,
            strand_id=body.strand_id,
        )
        scaffold_len = next(
            (ln for name, ln, _ in SCAFFOLD_LIBRARY if name == body.scaffold_name),
            0,
        )

    # Preserve forced links during initial precursor preparation. Once all
    # seams are known, the junction pass releases their ordinary arms.
    # Manual crossovers keep their slots. Overhang staples are kept
    # whole through linearization + tick-nicking (preserving their overhang_id),
    # but their duplex BODY is still woven in by crossovers — only the overhang
    # tip/binder domains are protected from crossover placement (an overhang is
    # embedded in the structure, not a standalone strand).
    locked_ids, overhang_ids = _locked_and_overhang_staple_ids(sequenced)
    # Region autostaple (the region grows to every staple touching it): every
    # other staple is kept exactly — never linearized, nicked, merged or
    # crossed, and its crossovers and sequence survive unchanged.
    if body.region is not None:
        if not body.region:
            raise ValueError("Select a region to autostaple, or autostaple the entire structure.")
        inside = region_staple_ids(sequenced, body.region)
        if not inside:
            raise ValueError("No staples touch the selected region.")
        outside = frozenset(
            s.id for s in sequenced.strands
            if s.strand_type == StrandType.STAPLE and not s.is_reference and s.id not in inside)
    else:
        outside = frozenset()
    bridges = set()
    if join_staple_routing or (junction_routing and sequenced.forced_ligations):
        from backend.core.join_staple_routing import prepare_join_bridges
        sequenced, bridges = prepare_join_bridges(
            sequenced, outside | overhang_ids, body.max_staple_length,
            chains=join_staple_routing >= 2 or bool(junction_routing), face_seams=join_staple_routing >= 3,
            all_connections=bool(junction_routing))
    if corner_links is not None:
        from backend.core.corner_staple_routing import prepare_bridges
        sequenced, corners = prepare_bridges(
            sequenced, set(corner_links), outside | overhang_ids | bridges, body.max_staple_length)
        bridges.update(corners)
    if junction_routing or join_staple_routing or corner_links is not None:
        locked_ids, overhang_ids = _locked_and_overhang_staple_ids(sequenced)
    # With a hard ordering cap, keep terminal additions / inserted junction bases
    # attached to their original strands through every routing stage.
    special = set()
    if body.max_staple_length is not None or experimental_nicks >= 3:
        from backend.core.staple_length_limit import staple_lengths
        lengths, special = staple_lengths(sequenced)
        if not junction_routing and body.max_staple_length is not None and any(lengths[sid] > body.max_staple_length for sid in bridges):
            raise ValueError("A protected corner staple exceeds the requested maximum. Increase the maximum.")
    preserved = outside | special | bridges
    locked_ids = locked_ids | special | bridges
    protected_ids = locked_ids | overhang_ids | outside

    # Order matters: nick the staples on the tick grid FIRST, then place
    # crossovers onto the fragmented substrate, then grow fragments back into
    # ≤56-nt staples.  Placing crossovers after nicking assembles them into
    # open chains (no staple cycles), so every crossover stays traversed and
    # none has to be pruned — which is also why full density is preserved.
    progress("Break staple precursors", "Nick at major ticks", 0.34)
    precursors, precursor_report = _linearize_staple_precursors(sequenced, preserved)
    seam_count = 0
    if body.revolute_seam and body.region is None:
        from backend.core.polymer_router import bridge_covered_revolutes
        precursors, seam_ids, seam_count = bridge_covered_revolutes(
            precursors, protected_ids, body.max_staple_length)
        preserved |= seam_ids
        locked_ids |= seam_ids
        protected_ids |= seam_ids
    junctions = None
    release = excluded = frozenset()
    if junction_routing:
        from backend.core.staple_junctions import StapleJunctions
        junctions = StapleJunctions(precursors)
        # Terminal modifications, loops and inserted crossover bases need
        # strand-level ownership. Forced inserts follow their two slots.
        excluded = outside | overhang_ids | {e.strand_id for e in precursors.extensions}
        excluded |= {s.id for s in precursors.staples() if s.loops or s.circular}
        from backend.core.topology_integrity import half_slot, slot
        insert_slots = {half_slot(x.half_a) for x in precursors.crossovers if x.extra_bases}
        if insert_slots:
            excluded |= {s.id for s in precursors.staples() if any(
                slot(d.helix_id, bp, d.direction) in insert_slots
                for d in s.domains for bp in (d.start_bp, d.end_bp))}
        # Rebuild both fresh and previously routed arms from the same
        # coverage. Otherwise prior auto bows on a carrier become permanent.
        release = junctions.carriers(precursors) - excluded
        if release:
            preserved -= release
            protected_ids -= release
            locked_ids -= release
            special -= release
            precursors, _ = _linearize_staple_precursors(
                precursors, preserved | excluded, release=release, ports=junctions.ports())
    nicked = nick_all_major_ticks(
        precursors, skip_strand_ids=protected_ids, experimental=routing_policy,
        avoid_single_base_staples=avoid_single_base_staples,
        blocked_boundaries=junctions.blocked_boundaries() if junctions else (),
    )
    if junctions and release:
        nicked = junctions.reconnect(nicked)
    # Iterate crossover placement to a FIXPOINT. A single pass is order-dependent
    # (it nicks staples + recomputes coverage every step but only re-ligates at the
    # end, so progressive fragmentation falsely starves later bow sites — see the
    # WARNING in _place_auto_crossovers).  Each re-run starts from the placed +
    # re-ligated state and fills the gaps; locked/overhang are RE-DETECTED per pass
    # (detection is content-based — overhang_id domains + manual-connection touches —
    # so protection follows the staple even after ligation renames it).
    crossed = nicked
    total_placed = 0
    for _ in range(12):  # safety bound; placement is monotonic so it converges fast
        progress(
            "Route staple crossovers",
            f"Pass {_ + 1}; {total_placed} crossovers placed",
            0.37,
        )
        locked_i, overhang_i = _locked_and_overhang_staple_ids(crossed)
        free = junctions.carriers(crossed) - excluded if junctions else set()
        crossed, crossover_report = _place_auto_crossovers(
            crossed, protected_strand_ids=(locked_i | special) - preserved - free, tip_only_strand_ids=overhang_i,
            kept_strand_ids=preserved - free, junctions=junctions, frame_scoped=body.frame_scoped_crossovers,
            experimental=routing_policy, avoid_loop_skips=corner_links is not None,
            separate_join_clusters=bool(join_staple_routing),
        )
        total_placed += crossover_report["placed"]
        if crossover_report["placed"] == 0:
            break
    crossover_report = {**crossover_report, "placed": total_placed}
    merge_limit = experimental.max_merged_length if experimental else 56
    progress("Grow staples", f"Merge staple fragments up to {merge_limit} nucleotides", 0.42)
    growth_minimum = experimental.min_length if experimental else (21 if experimental_nicks >= 3 else None)
    if junctions:
        crossed, dropped = junctions.trim_connections(crossed, nicked, merge_limit, body.max_staple_length, excluded)
        crossover_report["placed"] -= dropped
        bridges = junctions.carriers(crossed)
        locked_ids |= bridges
    clean = grow_staples(crossed, max_merged_length=merge_limit,
                         min_length=growth_minimum,
                         locked_ids=locked_ids | outside)
    movable = bridges - excluded if junctions else set()
    nick_report = None
    if experimental_nicks:
        from backend.core.experimental_nicks import balance_nicks
        from backend.core.experimental_autostaple import ExperimentalAutostaple
        keep = outside
        if experimental_nicks >= 3 and experimental is not None and experimental.folding_order:
            from backend.core.folding_order_routing import _members
            # Rejoining a connector to a neighboring staple can empty an
            # entire stage. Keep each cluster's optimization scope separate.
            members = _members(clean, routing_policy.coverage, design.cluster_transforms)
            keep = keep | (set(staple_lengths(clean)[0]) - set().union(*members.values()))
        progress("Balance staple lengths", "Preserve fitted bridges and crossovers", 0.44)
        clean, nick_report = balance_nicks(
            clean, experimental or ExperimentalAutostaple(), body.max_staple_length,
            keep, bridges, set(corner_links or ()), version=experimental_nicks,
            junctions=junctions, movable=movable,
            thermodynamic=experimental_nicks >= 3 and experimental is not None)
    if junctions:
        bridges = junctions.carriers(clean)
    length_limit_report = None
    if body.max_staple_length is not None:
        from backend.core.staple_length_limit import enforce_staple_maximum
        clean, length_limit_report = enforce_staple_maximum(
            clean, body.max_staple_length, kept_ids=outside | bridges,
            minimum=experimental.min_length if experimental else 21)
    progress("Assign staple sequences", "Complement the scaffold", 0.46)
    clean = assign_staple_sequences(clean)
    # Record a Crossover for any bare same-bp lattice-neighbour junction left in the
    # strand graph — chiefly an overhang's body→tip attachment, which crossover
    # placement deliberately skips (the tip is protected) but which IS a real,
    # valid crossover and must be recorded (else the cadnano editor keeps offering
    # "add crossover" there).  Mismatched-bp attachments stay forced ligations.
    _backfill_dropped_junctions(clean)
    _assert_no_circular_staples(clean)
    original = {s.id: s for s in design.strands if s.id in outside}

    def _kept(strand):
        # Topology and any assigned (possibly hand-typed) sequence stay exactly;
        # a cleared sequence (e.g. after a hand resize) is re-derived from the
        # scaffold, as the whole-structure run would.
        kept = original[strand.id]
        if kept.sequence is None:
            return kept.model_copy(update={"sequence": strand.sequence})
        return kept

    clean = clean.copy_with(
        strands=[
            _kept(strand) if strand.id in original
            else strand.model_copy(update={"routing_seed": []})
            if strand.strand_type == StrandType.STAPLE and not strand.is_reference
            else strand
            for strand in clean.strands
        ]
    )
    folding_report = None
    if experimental is not None and experimental.folding_order:
        from backend.core.folding_order_routing import route_folding_order
        clean, folding_report = route_folding_order(
            design, clean, experimental, regional=body.region is not None,
            protected_ids=bridges if experimental_nicks else frozenset(),
            preserve_minimum=experimental_nicks >= 3)
        if length_limit_report is not None:
            from backend.core.staple_length_limit import staple_lengths
            length_limit_report['longest_nt'] = max(staple_lengths(clean)[0].values(), default=0)
            length_limit_report['added_nicks'] += sum(s['added_nicks'] for s in folding_report['stages'])
    if avoid_single_base_staples:
        from backend.core.staple_length_limit import staple_lengths

        lengths, _ = staple_lengths(clean)
        singletons = sum(length == 1 for sid, length in lengths.items() if sid not in outside)
        if singletons:
            raise ValueError(
                f"Full Autostaple could not connect {singletons} one-nucleotide "
                "staple(s). Adjust the staple coverage or neighboring crossovers and try again."
            )
    full_report = {
        "scaffold": {
            "total_nt": total_nt,
            "scaffold_len": scaffold_len,
            "padded_nt": padded_nt,
        },
        "precursors": precursor_report,
        "auto_crossover": crossover_report,
        **({"region": {"restapled": len(inside), "kept": len(outside)}} if body.region is not None else {}),
    }
    if seam_count:
        full_report["revolute_seams"] = seam_count
    if length_limit_report is not None:
        full_report["length_limit"] = length_limit_report
    if experimental is None and nick_report is not None:
        full_report["nick_report"] = nick_report
    if experimental is not None:
        from backend.core.experimental_autostaple import length_report
        full_report["experimental"] = {**experimental.model_dump(), **length_report(clean, outside)}
        if nick_report is not None:
            full_report["experimental"]["nick_report"] = nick_report
        if folding_report is not None:
            full_report["experimental"]["folding_result"] = folding_report
    if junctions:
        junctions.carriers(clean)
    return clean, full_report
