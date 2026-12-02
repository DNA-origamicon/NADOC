"""Materialize the temporary generator through NADOC's ordinary DNA operations.

All work is isolated; callers commit recorded commands only after placement succeeds.
"""

from __future__ import annotations

import uuid

import numpy as np
from scipy.spatial.transform import Rotation

from backend.api import state
from backend.api.generation_progress import report as progress
from backend.api.headless_build import scratch_session, full_autostaple
from backend.api.crud import (
    _build_nick,
    NickRequest,
    _build_overhang_extrude,
    OverhangExtrudeRequest,
)
from backend.api.overhang_patch import _build_overhang_patch, OverhangPatchRequest
from backend.api.routes_nanoparticles import _set_np_version_applied
from backend.core.models import (
    Design,
    Direction,
    StrandType,
    OverhangSpec,
    ClusterRigidTransform,
    NanoparticleConnectionVersion,
    _backfill_dropped_junctions,
)
from backend.core.nanoparticle import build_thiol_conjugation, replace_gold_nanosphere
from backend.core.conjugate_strands import assign_conjugate_group
from backend.core.crossover_positions import crossover_neighbor
from backend.core.design_geometry import fitting_geometry
from backend.core.duplex_cluster import (
    materialize_duplex_cluster,
    dematerialize_duplex_cluster,
)
from backend.core.protein import resolve_overhang_anchor, _rotation_between
from backend.core.sequences import assign_staple_sequences
from backend.core.constants import BDNA_RISE_PER_BP
from backend.core.two_np_generator import (
    gold_particles,
    pair_frame,
    GeneratorSettings,
    RodCandidate,
)


def _params(history, key, defaults, editable=()):
    return history.params(key, defaults, editable) if history else defaults


def _record(history, before, after, kind, label, params, key, editable=()):
    if history:
        history.record(before, after, kind, label, params, key, editable)


def _handles(source, rod, particles, settings, history=None):
    """Copy particle-owned handles after detaching old connections in this copy."""
    ids = {p.id for p in particles}
    detached = source.model_copy(deep=True)
    for v in list(detached.nanoparticle_connection_versions):
        if v.applied and v.nanoparticle_id in ids:
            detached = _set_np_version_applied(detached, v.id, False)
    conjugations = [
        c for c in detached.nanoparticle_conjugations if c.nanoparticle_id in ids
    ]
    strand_ids = {r.strand_id for c in conjugations for r in c.surface_strands}
    helix_ids = {r.helix_id for c in conjugations for r in c.surface_strands}
    before = rod
    # These handles already precede newly generated DNA in the destination.
    # Keep that same local order so subsequent native commands compose exactly.
    rod = rod.copy_with(
        nanoparticles=particles,
        nanoparticle_conjugations=conjugations,
        strands=[*(s for s in detached.strands if s.id in strand_ids), *rod.strands],
        helices=[*(h for h in detached.helices if h.id in helix_ids), *rod.helices],
        overhangs=[
            *(o for o in detached.overhangs if o.strand_id in strand_ids),
            *rod.overhangs,
        ],
        staple_groups=[
            *(
                g.model_copy(
                    update={
                        "strand_ids": [sid for sid in g.strand_ids if sid in strand_ids]
                    }
                )
                for g in detached.staple_groups
                if strand_ids.intersection(g.strand_ids)
            ),
            *rod.staple_groups,
        ],
    )
    if history and history.native_assets:
        # Retained handles already exist in the destination. Their inclusion in
        # the local construction view is not an authored addition.
        from backend.api.part_proof_commands import execute
        for particle in particles:
            owners = [c.id for c in rod.nanoparticle_conjugations if c.nanoparticle_id == particle.id]
            if not owners:
                continue
            params = {'_proof_version': 1, 'nanoparticle_version': 1, 'thiol_version': 1,
                'nanoparticle_id': particle.id, 'conjugation_ids': owners,
                'pending_connection_version_ids': []}
            before = rod
            rod = execute('nanoparticle-patch', rod, params)
            _record(history, before, rod, 'nanoparticle-patch', 'Refresh existing nanoparticle handles',
                params, f'prepare-handle:{particle.id}')
    else:
        # An applied handle's saved unbound helix can predate a particle move.
        # Rebuild its free radial carrier at the current body pose before rebinding.
        for particle in particles:
            refreshed = replace_gold_nanosphere(rod, particle.id, pose=particle.pose.values)
            old_helices = {h.id: h for h in rod.helices}
            # Rebuilding an already-current radial carrier can differ by floating
            # point roundoff alone. Keep the exact original in that case.
            refreshed = refreshed.copy_with(helices=[
                old_helices[h.id] if h.id in old_helices
                and h.model_dump(exclude={"axis_start", "axis_end"}) == old_helices[h.id].model_dump(exclude={"axis_start", "axis_end"})
                and np.allclose(h.axis_start.to_array(), old_helices[h.id].axis_start.to_array(), atol=1e-12, rtol=0)
                and np.allclose(h.axis_end.to_array(), old_helices[h.id].axis_end.to_array(), atol=1e-12, rtol=0)
                else h for h in refreshed.helices])
            rod = refreshed
        if rod != before:
            _record(
                history,
                before,
                rod,
                "nanoparticle-strand-bind",
                "Prepare existing nanoparticle handles",
                {},
                "prepare-handles",
            )
    selected = []
    used_handles = set()
    for index in range(len(particles) * settings.connections_per_particle):
        particle_index = index % len(particles)
        particle = particles[particle_index]
        from backend.core.two_np_generator import compatible_particle_handle
        compatible = compatible_particle_handle(rod, particle.id, exclude=used_handles)
        if compatible:
            c, record, s = compatible
            used_handles.add(record.strand_id)
            selected.append((c, record, s.sequence, True))
            continue
        # Deterministic, mixed-base prototype sequence; not a thermodynamic
        # sequence optimizer. Different particles get different handles.
        motif = (
            "ACGTGACTCAGTACGATC",
            "GTCAGATCGTACAGTCGA",
            "TCGATGACCTAGTCAGAC",
            "CATGTCAGGATCTACGTC",
        )[particle_index]
        length = _params(
            history,
            f"overhang:{index}",
            {"length_bp": settings.duplex_bp},
            ("length_bp",),
        )["length_bp"]
        if not isinstance(length, int) or not 12 <= length <= 60:
            raise ValueError(
                "Generated duplex length must be an integer from 12 to 60 bp."
            )
        hp = _params(
            history,
            f"handle:{index}",
            {"sequence": (motif * 4)[:length], "spacer_nm": 0.7},
            ("sequence", "spacer_nm"),
        )
        seq = hp["sequence"]
        if (
            not isinstance(seq, str)
            or not 12 <= len(seq) <= 60
            or set(seq.upper()) - set("ACGT")
        ):
            raise ValueError("A generated handle needs 12–60 defined A/C/G/T bases.")
        if history and history.native_assets:
            from backend.api.part_proof_commands import execute
            hp = {**hp, '_proof_version': 1, 'thiol_version': 2,
                'nanoparticle_id': particle.id, 'history_seed': str(uuid.uuid4()),
                'conjugation_id': str(uuid.uuid4()), 'replace_conjugation_ids': [],
                'retained_conjugation_ids': [c.id for c in rod.nanoparticle_conjugations
                                            if c.nanoparticle_id == particle.id],
                'scheme': 'direct_thiol', 'count': 1, 'attach_end': '5p', 'seed': 1}
            before = rod
            rod = execute('nanoparticle-conjugate', rod, hp)
            c = next(c for c in rod.nanoparticle_conjugations if c.id == hp['conjugation_id'])
            record = c.surface_strands[0]
        else:
            c, hs, ss = build_thiol_conjugation(
                particle,
                scheme="direct_thiol",
                sequence=seq,
                count=1,
                spacer_nm=hp["spacer_nm"],
            )
            ss, group = assign_conjugate_group(rod, ss, prefix="NP", fallback="NP")
            record = c.surface_strands[0]
            spec = OverhangSpec(
                id=record.overhang_id,
                helix_id=record.helix_id,
                strand_id=record.strand_id,
                sequence=seq,
                label=ss[0].name,
                auxiliary_endpoint=True,
            )
            before = rod
            rod = rod.copy_with(
                helices=[*rod.helices, *hs],
                strands=[*rod.strands, *ss],
                overhangs=[*rod.overhangs, spec],
                nanoparticle_conjugations=[*rod.nanoparticle_conjugations, c],
                staple_groups=[*rod.staple_groups, group],
            )
        _record(
            history,
            before,
            rod,
            "nanoparticle-conjugate",
            f"Create thiol handle for nanoparticle {particle_index + 1}",
            hp,
            f"handle:{index}",
            ("sequence", "spacer_nm"),
        )
        used_handles.add(record.strand_id)
        selected.append((c, record, seq, False))
    return rod, selected


def _add_root(
    design,
    rod_ids,
    target_z,
    length,
    five_prime,
    history=None,
    index=0,
    target_x=None,
    independent_carriers=False,
    excluded_sites=(),
    particle_number=None,
    attachment_side=(0.0, 1.0),
    exterior_weight=0.6,
):
    """Choose a legal outward crossover phase near the target axial position."""
    particle_number = particle_number or index + 1
    pinned = _params(history, f"nick:{index}", {}, ("bp_index",)).get("bp_index")
    hs = [h for h in design.helices if h.id in rod_ids]
    occupied = {tuple(h.grid_pos) for h in hs}
    # Each connection needs an independently posed carrier. Reusing a carrier
    # at another Z site would couple the two duplex cluster transforms.
    overhang_carriers = {o.helix_id for o in design.overhangs}
    if not independent_carriers:
        occupied.update(
            tuple(h.grid_pos)
            for h in design.helices
            if h.id in overhang_carriers and h.grid_pos is not None
        )
    candidates = []
    for h in hs:
        row, col = h.grid_pos
        center = h.axis_start.to_array()
        desired = h.bp_start + int(round((target_z - center[2]) / BDNA_RISE_PER_BP))
        for bp in range(max(h.bp_start + 5, desired - 32), min(h.bp_start + h.length_bp - 5, desired + 33)):
            if any(h.id == hid and abs(bp - prior_bp) < 7 for hid, prior_bp in excluded_sites):
                continue
            if pinned is not None and bp != pinned:
                continue
            neighbor = crossover_neighbor(design.lattice_type, row, col, bp)
            if neighbor is None or neighbor in occupied:
                continue
            # Select the exterior face toward this particle in the local cross-section.
            from backend.core.lattice import honeycomb_position, square_position

            pos = (
                honeycomb_position
                if design.lattice_type.value == "HONEYCOMB"
                else square_position
            )
            delta = np.asarray(pos(*neighbor)) - np.asarray(pos(row, col))
            side = np.asarray(attachment_side)
            if np.dot(delta, side) <= 0:
                continue
            cost = abs(bp - desired) * BDNA_RISE_PER_BP + exterior_weight * (
                max(np.dot(x.axis_start.to_array()[:2], side) for x in hs)
                - np.dot(center[:2], side)
            )
            if target_x is not None:
                cost += abs(center[0] - target_x)
            candidates.append((cost, h.id, bp, neighbor))
    for _, hid, bp, neighbor in sorted(candidates):
        covered = [
            (s, d)
            for s in design.strands
            if s.strand_type == StrandType.STAPLE
            for d in s.domains
            if d.helix_id == hid
            and min(d.start_bp, d.end_bp) <= bp <= max(d.start_bp, d.end_bp)
        ]
        for s, d in covered:
            step = 1 if d.direction == Direction.FORWARD else -1
            cut = bp - step if five_prime else bp
            endpoint = (
                (s.domains[0].start_bp == bp and s.domains[0].helix_id == hid)
                if five_prime
                else (s.domains[-1].end_bp == bp and s.domains[-1].helix_id == hid)
            )
            try:
                trial = (
                    design
                    if endpoint
                    else _build_nick(
                        design,
                        NickRequest(helix_id=hid, bp_index=cut, direction=d.direction),
                    )
                )
                if history and history.standard and not endpoint:
                    from backend.api.part_proof_commands import execute
                    trial = execute("nick", design, {"helix_id": hid, "bp_index": cut,
                        "direction": d.direction.value, "_proof_version": 1})
                nicked = trial
                overhang_request = OverhangExtrudeRequest(
                    helix_id=hid, bp_index=bp, direction=d.direction,
                    is_five_prime=five_prime, neighbor_row=neighbor[0],
                    neighbor_col=neighbor[1], length_bp=length,
                    reuse_existing_helix=not independent_carriers,
                    history_seed=str(uuid.uuid4()),
                )
                if history and history.standard:
                    from backend.api.part_proof_commands import execute
                    trial = execute("overhang-extrude", trial,
                        {**overhang_request.model_dump(mode="json"), "_proof_version": 1})
                else:
                    trial, _ = _build_overhang_extrude(trial, overhang_request)
            except ValueError:
                continue
            added = next(
                o
                for o in trial.overhangs
                if o.id not in {v.id for v in design.overhangs}
            )
            carrier = trial.find_strand(added.strand_id)
            embedded = [domain for domain in carrier.domains if not domain.overhang_id]
            adjacent = embedded[0] if five_prime else embedded[-1]
            # Seven bases is one HC crossover interval; square candidates may
            # use longer intervals. Never leave a one-base anchoring stub.
            if abs(adjacent.end_bp - adjacent.start_bp) + 1 < 7:
                continue
            # A legal crossover phase alone does not guarantee a legal nick:
            # reject candidate splits that expose a crossover at a terminus.
            from backend.core.validator import validate_design

            if not validate_design(trial).passed:
                continue
            if not endpoint:
                _record(
                    history,
                    design,
                    nicked,
                    "nick",
                    f"Nick staple for nanoparticle {particle_number}",
                    {
                        **({"_proof_version": 1} if history and history.standard else {}),
                        "bp_index": cut,
                        "cut_bp_index": cut,
                        "helix_id": hid,
                        "direction": d.direction.value,
                    },
                    f"nick:{index}",
                    ("bp_index",),
                )
            _record(
                history,
                nicked,
                trial,
                "overhang-extrude",
                f"Extrude nanoparticle {particle_number} overhang",
                {**overhang_request.model_dump(mode="json"),
                 **({"_proof_version": 1} if history and history.standard else {})},
                f"overhang:{index}",
                ("length_bp",),
            )
            if history and history.standard and independent_carriers:
                # The manual extrusion reconciler inherits the parent's pose.
                # This planner transports an independent carrier explicitly in
                # the next step. Record releasing that inherited membership,
                # rather than silently skipping the native reconciler.
                carrier_ids = {h.id for h in trial.helices} - {h.id for h in nicked.helices}
                grouped = trial.copy_with(cluster_transforms=[c.model_copy(update={
                    "helix_ids": [hid for hid in c.helix_ids if hid not in carrier_ids]})
                    for c in trial.cluster_transforms])
                if grouped.cluster_transforms != trial.cluster_transforms:
                    _record(history, trial, grouped, "cluster-pose", "Release independent attachment carrier",
                            {}, f"carrier-membership:{index}")
                    trial = grouped
            return trial, added.id
    raise ValueError(
        "No legal same-side staple attachment site was available near a particle. Try another duplex length or particle separation."
    )


from backend.core.nanoparticle_attachment_fit import attachment_joint as _joint, fit_swing as _fit_swing


def materialize(
    source: Design, candidate: RodCandidate, settings: GeneratorSettings, history=None
):
    if candidate.summary.get("branch_geometry") == "connectivity":
        from backend.api.connectivity_build import materialize_connectivity
        return materialize_connectivity(source, candidate, settings, history)
    from backend.core.lattice import make_bundle_design
    from backend.core.seamed_router import auto_scaffold_seamed
    from backend.core.two_np_generator import scaffold_nt

    from backend.core.platform_generator import platform_frame, rotate_platform_frame

    particles, centers, distance = gold_particles(source)
    curved = candidate.summary.get("shape") == "curved-rod"
    branched = candidate.summary.get("shape") == "branched"
    joined = branched and candidate.summary.get("branch_geometry") == "join"
    join_curved = joined and candidate.summary.get("join_curved", False)
    forked = branched and candidate.summary.get("branch_geometry") == "curved"
    lateral = curved and settings.pathing != "colocalized"
    platform = len(particles) > 2 and not curved
    shape = "branched origami" if branched else "curved rod" if curved else "platform" if platform else "rod"
    pose_params = _params(
        history,
        "rod-pose",
        {"roll_deg": settings.roll_deg},
        () if curved or joined else ("roll_deg",),
    )
    roll = GeneratorSettings(roll_deg=pose_params["roll_deg"]).roll_deg
    frame = (
        np.asarray(candidate.summary["path"]["frame"])
        if curved
        else platform_frame(centers, roll)
        if platform
        else pair_frame(centers, roll)
    )
    if platform and "base_frame" in candidate.summary:
        frame = rotate_platform_frame(np.asarray(candidate.summary["base_frame"]), roll)
    origin = centers.mean(0)
    if curved:
        origin = np.asarray(candidate.summary["path"]["origin"])
    if platform:
        projected = (centers - origin) @ frame
        origin = origin + frame @ np.array(
            [
                (projected[:, 0].min() + projected[:, 0].max()) / 2,
                0,
                (projected[:, 2].min() + projected[:, 2].max()) / 2,
            ]
        )
    targets = (centers - origin) @ frame
    bp = _params(
        history,
        "bundle",
        {"length_bp": candidate.summary["nominal_length_bp"]},
        ("length_bp",),
    )
    if not isinstance(bp["length_bp"], int) or not 21 <= bp["length_bp"] <= 2016:
        raise ValueError("Bundle length must be an integer from 21 to 2016 bp.")
    progress("Create bundle", f"{len(candidate.summary['cells'])} helices × {bp['length_bp']} bp", .10)
    before = Design(lattice_type=source.lattice_type, nanoparticles=particles)
    standard = history is not None and history.standard
    native_branches = standard and branched and not joined
    native_joined = standard and joined
    swept = curved and candidate.summary.get("path_feature") == "sweep" and (history is None or standard)
    if native_joined:
        from backend.api.generated_joined_steps import build_joined_sections
        rod, summary = build_joined_sections(before, candidate.summary, history)
        candidate = RodCandidate(candidate.design, summary)
    elif native_branches:
        from backend.api.part_branch_commands import compile_sparse_seed_params
        from backend.api.part_proof_commands import execute
        seed_params = compile_sparse_seed_params(candidate.summary, uuid.uuid4())
        rod = execute("branch-seed", before, seed_params)
    elif branched:
        from backend.core.branched_generator import branch_seed
        rod = branch_seed(source.lattice_type, candidate.summary)
    elif swept:
        from backend.core.sweep import SweepRequest, build_sweep
        request = SweepRequest.model_validate({**candidate.summary["sweep_request"], "sweep_id": uuid.uuid4()})
        rod = build_sweep(before, request)
    elif standard:
        from backend.api.crud import BundleSegmentRequest
        # The slice-plane extrude adds DNA to the current part. Create Bundle
        # is a fresh-document command and would discard the nanoparticles.
        from backend.api.part_proof_commands import execute
        request = BundleSegmentRequest(cells=candidate.summary["cells"],
            length_bp=bp["length_bp"], ligate_adjacent=False, history_seed=uuid.uuid4())
        rod = execute("extrude-segment", before, {**request.model_dump(mode="json"), "_proof_version": 1})
    else:
        rod = make_bundle_design(
            candidate.summary["cells"], bp["length_bp"],
            name=f"Generated {len(particles)}-NP {shape}", lattice_type=source.lattice_type)
    rod = rod.copy_with(nanoparticles=particles)
    if joined and not native_joined:
        # Native move entries must own the initial poses as well as later global
        # placement, so seeking a Join cannot reset the fixed stem to identity.
        initial_join_poses = rod.cluster_transforms
        rod = rod.copy_with(cluster_transforms=[
            c.model_copy(update={"rotation": [0, 0, 0, 1], "translation": [0, 0, 0]})
            for c in initial_join_poses
        ])
    if native_branches:
        construction_params = seed_params
    elif swept or (standard and not branched):
        construction_params = request.model_dump(mode="json")
        if standard:
            construction_params["_proof_version"] = 1
    else:
        construction_params = {**bp, "cells": candidate.summary["cells"],
                               "lattice_type": source.lattice_type.value}
    if not native_joined:
        _record(
            history,
            before,
            rod,
            "branch-seed" if native_branches else "generate-design" if branched else "sweep" if swept else "extrude-segment" if standard else "bundle-create",
            "Create independent Join branches" if joined else "Create sparse fork tracks" if native_branches and forked else "Create curved branched sections" if forked else "Create branched lattice sections" if branched else "Sweep nanoparticle path" if swept else "Extrude segment" if standard else f"Create {shape} bundle",
            construction_params,
            "branched-sections" if branched else "sweep" if swept else "bundle",
            () if swept or branched else ("length_bp",),
        )
    if native_branches and forked:
        from backend.api.generated_branch_steps import apply_fork_steps
        rod = apply_fork_steps(rod, candidate.summary, history)
    if joined and not native_joined:
        before = rod
        rod = rod.copy_with(cluster_transforms=initial_join_poses)
        _record(history, before, rod, "cluster-pose", "Position independent branch bundles",
                {}, "branch-initial-poses")
    before = rod
    if candidate.summary.get("section_profile"):
        from backend.core.generator_reinforcement import resize_profile
        rod, entries = resize_profile(rod, candidate.summary["section_profile"])
        _record(history, before, rod, "generate-design", "Size reinforcement spans",
                {"entries": entries}, "section-profile", ())
        before = rod
    progress("Route scaffold", "Seamed scaffold routing", .15)
    if native_joined:
        from backend.api.generated_joined_steps import route_joined_sections
        rod, routing = route_joined_sections(rod, candidate.summary, history)
        before = rod
    elif joined:
        from backend.core.joined_branches import route_joined_branches
        rod, routing = route_joined_branches(rod, candidate.summary,
            record=lambda *args: _record(history, *args))
        before = rod  # Routing and each Join already have separate history entries.
    elif native_branches:
        from backend.api.part_branch_commands import compile_partition_params, route
        from backend.core.cluster_reconcile import reconcile_cluster_membership
        from backend.core.lattice import retry_pending_ligations
        routing_params = compile_partition_params(rod, candidate.summary, uuid.uuid4())
        rod, routing = route(rod, routing_params)
        rod = retry_pending_ligations(before, reconcile_cluster_membership(before, rod))
    elif branched:
        from backend.core.branched_generator import route_branches
        rod, routing = route_branches(rod, candidate.summary)
    elif standard:
        from backend.api.part_auto_commands import scaffold
        from backend.core.cluster_reconcile import reconcile_cluster_membership
        from backend.core.lattice import retry_pending_ligations
        routing_params = {"history_seed": str(uuid.uuid4()), "_proof_version": 1}
        rod, routing = scaffold("auto-scaffold-seamed", rod, history_seed=routing_params["history_seed"])
        rod = retry_pending_ligations(before, reconcile_cluster_membership(before, rod))
    else:
        rod, routing = auto_scaffold_seamed(rod)
    if not routing.valid:
        raise ValueError("The edited bundle could not be routed as one scaffold.")
    _record(
        history,
        before,
        rod,
        "auto-scaffold-sections" if native_branches else "auto-scaffold-seamed",
        f"Route {shape} scaffold",
        routing_params if standard and (not branched or native_branches) else {},
        "scaffold",
    )
    if swept:
        curve_start_bp = candidate.summary["path_start_bp"]
    if curved and not swept:
        progress("Apply bends", "Resolve the path into ordinary bend windows", .22)
        from backend.core.curved_rod_generator import (
            bend_operations,
            check_path_geometry,
        )

        path_params = _params(
            history,
            "curve-path",
            {
                "bend_scale": 1.0,
                "pathing": settings.pathing,
                "path_order": ", ".join(
                    str(i + 1) for i in candidate.summary["path"]["order"]
                ),
            },
            ("bend_scale", "path_order", "pathing"),
        )
        if not 0.5 <= path_params["bend_scale"] <= 1.5:
            raise ValueError("Curvature scale must be between 0.5 and 1.5.")
        radius = candidate.summary["radius_nm"]
        if (
            candidate.summary["path"]["max_curvature"]
            * path_params["bend_scale"]
            * candidate.summary.get("bend_extent_nm", radius)
            > 0.35
        ):
            raise ValueError(
                "The edited curve exceeds the supported bend limit for this cross-section."
            )
        if (
            bp["length_bp"]
            < candidate.summary["path"]["length_nm"] / BDNA_RISE_PER_BP + 14
        ):
            raise ValueError("The edited bundle is too short for this particle path.")
        curve_start_bp = int(
            (
                bp["length_bp"]
                - candidate.summary["path"]["length_nm"] / BDNA_RISE_PER_BP
            )
            / 2
            // 7
            * 7
        )
        before = rod
        rod = rod.copy_with(
            deformations=bend_operations(
                candidate.summary["path"],
                curve_start_bp,
                [h.id for h in rod.helices],
                path_params["bend_scale"],
            )
        )
        check_path_geometry(
            rod,
            {h.id for h in rod.helices},
            radius,
        )
        _record(
            history,
            before,
            rod,
            "curve-path",
            "Curve rod through nanoparticle path",
            path_params,
            "curve-path",
            ("bend_scale", "path_order", "pathing"),
        )
    sequence_params = _params(
        history,
        "autostaple",
        {"scaffold_name": candidate.summary["scaffold_name"]},
        ("scaffold_name",),
    )
    budget = {"M13mp18": 7249, "p8064": 8064}.get(sequence_params["scaffold_name"])
    if budget is None:
        raise ValueError("Choose M13mp18 or p8064 for generation.")
    if standard and ((forked and settings.branch_sizing == "optimized") or join_curved):
        from backend.api.generated_branch_steps import fit_fork_budget
        rod = fit_fork_budget(rod, candidate.summary, budget, history)
    elif (forked and settings.branch_sizing == "optimized") or join_curved:
        from backend.core.generated_sweep import encode_sweep
        from backend.core.branch_optimizer import trim_to_budget
        before = rod
        rod = encode_sweep(rod)
        if candidate.summary.get("budget_trim_nt"):
            rod = trim_to_budget(rod, candidate.summary.get("budget_pre_staple_nt", budget))
        _record(history, before, rod, "generate-design", "Fit scaffold ends to selected budget",
                {"trim_nt": candidate.summary.get("budget_trim_nt", 0), "scaffold_size": budget}, "branch-budget", ())
    from backend.core.curved_rod_generator import physical_scaffold_nt
    pre_staple_budget = candidate.summary.get("budget_pre_staple_nt", budget) if join_curved else budget
    if (physical_scaffold_nt(rod) if forked or join_curved else scaffold_nt(rod)) > pre_staple_budget:
        raise ValueError(
            "The routed bundle exceeds the selected 7249/8064 scaffold budget."
        )
    progress("Full autostaple", "Assign scaffold sequence, route crossovers and break staples", .28)
    before = rod
    if standard:
        from backend.api.part_proof_commands import execute
        sequence_params = {**sequence_params, "history_seed": str(uuid.uuid4()), "_proof_version": 1}
        rod = execute("full-autostaple", rod, sequence_params)
    else:
        with scratch_session(source.lattice_type):
            state.set_design(rod)
            rod = full_autostaple(sequence_params["scaffold_name"]).model_copy(deep=True)
    rod = rod.copy_with(feature_log=[], cluster_transforms=rod.cluster_transforms if standard or swept or joined else [])
    _record(
        history,
        before,
        rod,
        "full-autostaple",
        f"Route and sequence {shape} staples",
        sequence_params,
        "autostaple",
        ("scaffold_name",),
    )
    if curved or forked or join_curved:
        from backend.core.curved_rod_generator import (
            encode_curvature,
            physical_scaffold_nt,
        )
        from backend.api.headless_build import full_sequence

        before = rod
        progress("Insert loops/skips", "Apply the selected manual insertion/deletion positions", .50)
        if standard and (forked or join_curved):
            from backend.api.generated_branch_steps import encode_fork_curvature
            rod = encode_fork_curvature(rod, history)
        elif swept or forked or join_curved:
            from backend.core.generated_sweep import encode_sweep
            rod = encode_sweep(rod)
        else:
            rod = encode_curvature(rod, rod.deformations)
        if physical_scaffold_nt(rod) > budget:
            raise ValueError(
                "The curved rod's insertions exceed the scaffold budget. Shorten the bundle."
            )
        if not (standard and (forked or join_curved)):
            _record(
                history,
                before,
                rod,
                "apply-loop-skips",
                "Encode rod curvature with insertions/deletions",
                {},
                "curve-marks",
            )
        before = rod
        if standard:
            from backend.api.part_proof_commands import execute
            steps = [("assign-scaffold-sequence", {"scaffold_name": sequence_params["scaffold_name"], "strand_id": s.id})
                     for s in rod.scaffolds() if not s.is_reference]
            steps.append(("assign-staple-sequences", {}))
            for j, (kind, arguments) in enumerate(steps):
                arguments = {**arguments, "_proof_version": 1}
                prior = rod
                rod = execute(kind, rod, arguments)
                _record(history, prior, rod, kind, "Resequence curved rod", arguments, f"curve-sequences:{j}")
        else:
            with scratch_session(source.lattice_type):
                state.set_design(rod)
                rod = full_sequence(sequence_params["scaffold_name"]).model_copy(deep=True)
            rod = rod.copy_with(feature_log=[], cluster_transforms=rod.cluster_transforms if swept or joined else [])
            _record(history, before, rod, "assign-staple-sequences", "Resequence curved rod", {}, "curve-sequences")
    if (join_curved or (forked and candidate.summary.get("budget_trim_nt"))) and physical_scaffold_nt(rod) != budget:
        raise ValueError("Staple routing changed the full-budget scaffold count; this candidate needs replanning.")
    if forked:
        from backend.core.curved_branches import validate_fork_junctions
        validate_fork_junctions(rod)
    rod_ids = {h.id for h in rod.helices if not joined or h.grid_pos is not None}
    starts = np.array([h.axis_start.to_array() for h in rod.helices])
    ends = np.array([h.axis_end.to_array() for h in rod.helices])
    core_top_y = float(np.max(starts[:, 1]))
    if joined:
        from backend.core.deformation import deformed_helix_axes

        # Join sections can center their cross-sections through their poses.
        # Clearance must use those placed axes, not their canonical lattice Y.
        core_top_y = max(
            axis[endpoint][1]
            for axis in deformed_helix_axes(rod)
            if axis["helix_id"] in rod_ids
            for endpoint in ("start", "end")
        )
    center_local = (
        np.minimum(starts.min(0), ends.min(0)) + np.maximum(starts.max(0), ends.max(0))
    ) / 2
    if branched:
        # Keep attachment stations registered to the planned sparse footprint;
        # scaffold end turns can extend its bounding box asymmetrically.
        center_local = np.asarray(candidate.summary["center_local"])
    if curved:
        center_local = np.array(
            [
                starts[:, 0].mean(),
                starts[:, 1].mean(),
                curve_start_bp * BDNA_RISE_PER_BP,
            ]
        )
    progress("Prepare nanoparticle handles", "Reuse compatible handles or create direct-thiol strands", .55)
    rod, handles = _handles(source, rod, particles, settings, history)
    connections = []
    root_sites = []
    particle_indices = {p.id: i for i, p in enumerate(particles)}
    for index, (owner, record, sequence, reused) in enumerate(handles):
        progress(f"Build attachment {index + 1}/{len(handles)}", "Nick, extrude, orient and sequence the overhang", .58 + .16 * index / len(handles))
        particle_index = particle_indices[owner.nanoparticle_id]
        target_z = center_local[2] + (
            candidate.summary["path"]["station_s"][particle_index]
            if curved
            else targets[particle_index, 2]
        )
        attachment_ids = rod_ids
        target_x = (
            center_local[0] + (targets[particle_index, 0] if platform else 0.0)
            if platform or ((standard or settings.connections_per_particle > 1) and not lateral)
            else None
        )
        if forked:
            station = candidate.summary["fork_stations"][particle_index]
            cells = set(map(tuple, candidate.summary["fork_faces"][station["face"]]))
            attachment_ids = {h.id for h in rod.helices if h.id in rod_ids and h.grid_pos in cells}
            target_z = station["bp"] * BDNA_RISE_PER_BP
            target_x = station.get("target_x")
        if joined:
            station = candidate.summary["join_attachments"][particle_index]
            attachment_cluster = next(
                c for c in rod.cluster_transforms if c.id == station["cluster_id"]
            )
            attachment_ids = rod_ids.intersection(attachment_cluster.helix_ids)
            if join_curved:
                from backend.core.deformation import _bundle_centroid_and_tangent

                arm = [h for h in rod.helices if h.id in attachment_ids]
                centroid, tangent = _bundle_centroid_and_tangent(arm)
                local_bp = station["bp"] - min(h.bp_start for h in arm)
                target_z = (centroid + tangent * local_bp * BDNA_RISE_PER_BP)[2]
                target_x = station["target_x"]
            else:
                # Straight joined arms keep canonical Z axes; select the root
                # before carrying the new overhang into the arm's rigid pose.
                rotation = Rotation.from_quat(attachment_cluster.rotation).as_matrix()
                pivot = np.asarray(attachment_cluster.pivot)
                local_particle = rotation.T @ (
                    center_local + targets[particle_index]
                    - pivot - np.asarray(attachment_cluster.translation)
                ) + pivot
                target_z, target_x = local_particle[2], local_particle[0]
        length = _params(
            history, f"overhang:{index}", {"length_bp": len(sequence)}, ("length_bp",)
        )["length_bp"]
        if length != len(sequence):
            raise ValueError(
                "Overhang length must match the retained handle sequence. Edit its conjugation sequence first."
            )
        attachment_side = np.array([0.0, 1.0])
        if lateral:
            from backend.core.deformation import _frame_at_bp

            arm = [h for h in rod.helices if h.id in rod_ids]
            spine, rotation, _ = _frame_at_bp(rod, target_z / BDNA_RISE_PER_BP, arm)
            local_particle = center_local + frame.T @ (centers[particle_index] - origin)
            side = (rotation.T @ (local_particle - spine))[:2]
            attachment_side = side / max(np.linalg.norm(side), 1e-12)
        rod, oid = _add_root(
            rod,
            attachment_ids,
            target_z,
            length,
            owner.attach_end == "3p",
            history,
            index,
            # Keep every native root near the particle's transverse station.
            # Axial proximity alone can select an outer corner whose duplex
            # must cross the host bundle to reach the fixed particle center.
            target_x=target_x,
            independent_carriers=curved or forked or joined or settings.connections_per_particle > 1,
            excluded_sites=root_sites,
            particle_number=particle_index + 1,
            attachment_side=attachment_side,
            exterior_weight=4.0 if forked and settings.branch_sizing == "optimized" else 0.6,
        )
        added_spec = next(o for o in rod.overhangs if o.id == oid)
        carrier_strand = rod.find_strand(added_spec.strand_id)
        embedded = [d for d in carrier_strand.domains if not d.overhang_id]
        adjacent = embedded[0] if owner.attach_end == "3p" else embedded[-1]
        root_sites.append((adjacent.helix_id, adjacent.start_bp if owner.attach_end == "3p" else adjacent.end_bp))
        if joined:
            before = rod
            carrier_rotation = Rotation.from_quat(attachment_cluster.rotation).as_matrix()
            carrier_translation = np.asarray(attachment_cluster.translation)
            carrier_pivot = np.asarray(attachment_cluster.pivot)
            if join_curved:
                from backend.core.deformation import _frame_at_bp, _bundle_centroid_and_tangent

                arm = [h for h in rod.helices if h.id in attachment_ids]
                centroid, tangent = _bundle_centroid_and_tangent(arm)
                local_bp = root_sites[-1][1] - min(h.bp_start for h in arm)
                spine, rotation, _ = _frame_at_bp(rod, local_bp, arm)
                anchor = centroid + tangent * local_bp * BDNA_RISE_PER_BP
                # Compose the sweep frame inside its rigid section pose. The
                # carrier remains a separate parent for duplex attachment fits.
                carrier_translation = carrier_rotation @ (
                    spine - rotation @ anchor - carrier_pivot
                ) + carrier_pivot + carrier_translation
                carrier_rotation = carrier_rotation @ rotation
                carrier_pivot = np.zeros(3)
            carrier = ClusterRigidTransform(
                name=f"Join attachment {index + 1}",
                helix_ids=[added_spec.helix_id],
                rotation=Rotation.from_matrix(carrier_rotation).as_quat().tolist(),
                translation=carrier_translation.tolist(),
                pivot=carrier_pivot.tolist(),
            )
            rod = rod.copy_with(cluster_transforms=[*rod.cluster_transforms, carrier])
            _record(
                history,
                before,
                rod,
                "cluster-pose",
                f"Orient nanoparticle {particle_index + 1} overhang with its joined branch",
                {},
                f"path-root:{index}",
            )
        elif curved or forked:
            progress(f"Orient attachment {index + 1}/{len(handles)}", "Transport the overhang carrier along the curved rod", .58 + .16 * index / len(handles))
            from backend.core.deformation import (
                _frame_at_bp,
                _bundle_centroid_and_tangent,
            )

            before = rod
            canonical = fitting_geometry(rod.copy_with(deformations=[]), overhang_ids={oid})
            root, _ = resolve_overhang_anchor(canonical, oid, "root")
            arm = [h for h in rod.helices if h.id in attachment_ids]
            centroid, tangent = _bundle_centroid_and_tangent(arm)
            local_bp = (root[2] - centroid[2]) / BDNA_RISE_PER_BP
            spine, rotation, _ = _frame_at_bp(rod, local_bp, arm)
            anchor = centroid + tangent * local_bp * BDNA_RISE_PER_BP
            spec = next(o for o in rod.overhangs if o.id == oid)
            carrier = ClusterRigidTransform(
                name=f"Path attachment {index + 1}",
                helix_ids=[spec.helix_id],
                rotation=Rotation.from_matrix(rotation).as_quat().tolist(),
                translation=(spine - rotation @ anchor).tolist(),
            )
            rod = rod.copy_with(cluster_transforms=[*rod.cluster_transforms, carrier])
            _record(
                history,
                before,
                rod,
                "cluster-pose",
                f"Transport nanoparticle {particle_index + 1} overhang along curve",
                {},
                f"path-root:{index}",
            )
        progress(f"Sequence attachment {index + 1}/{len(handles)}", "Assign the complementary overhang sequence", .58 + .16 * index / len(handles))
        rc = sequence.upper().translate(str.maketrans("ACGT", "TGCA"))[::-1]
        before = rod
        sp = _params(history, f"sequence:{index}", {"sequence": rc}, ("sequence",))
        patch_params = {**sp, "overhang_id": oid, "label": f"NP {particle_index + 1} anchor"}
        if standard:
            from backend.api.part_proof_commands import execute
            patch_params["_proof_version"] = 1
            rod = execute("overhang-sequence", rod, patch_params)
        else:
            rod, _, _ = _build_overhang_patch(rod, oid, OverhangPatchRequest(
                sequence=sp["sequence"], label=patch_params["label"]))
        _record(history, before, rod, "overhang-sequence",
            f"Sequence nanoparticle {particle_index + 1} overhang", patch_params,
            f"sequence:{index}", ("sequence",))
        connections.append(
            dict(
                particle_id=owner.nanoparticle_id,
                strand_id=record.strand_id,
                overhang_id=oid,
                reused=reused,
                duplex_bp=len(sequence),
            )
        )
    before = rod
    rod = assign_staple_sequences(rod)
    _backfill_dropped_junctions(rod)
    _record(
        history,
        before,
        rod,
        "assign-staple-sequences",
        "Assign attachment staple sequences",
        {},
        "attachment-sequences",
    )
    np_hids = {
        r.helix_id for c in rod.nanoparticle_conjugations for r in c.surface_strands
    }
    # Each transported carrier has one complete world-frame parent. Overlapping
    # local/world helix clusters would make duplex-child pose conjugation ambiguous.
    carrier_ids = {hid for c in rod.cluster_transforms for hid in c.helix_ids}
    placed_carriers = [
        c.model_copy(
            update={
                "rotation": Rotation.from_matrix(
                    frame @ Rotation.from_quat(c.rotation).as_matrix()
                )
                .as_quat()
                .tolist(),
                "translation": (
                    origin - frame @ center_local + frame @ np.asarray(c.translation)
                ).tolist(),
            }
        )
        for c in rod.cluster_transforms
    ]
    cluster = ClusterRigidTransform(
        name=f"Generated {shape}",
        helix_ids=[h.id for h in rod.helices if h.id not in np_hids | carrier_ids],
        rotation=Rotation.from_matrix(frame).as_quat().tolist(),
        translation=(origin - frame @ center_local).tolist(),
    )
    before = rod
    rod = rod.copy_with(cluster_transforms=[*placed_carriers, *([cluster] if cluster.helix_ids else [])])
    _record(
        history,
        before,
        rod,
        "cluster-pose",
        f"Align {shape} with nanoparticle centers",
        pose_params,
        "rod-pose",
        () if curved or joined else ("roll_deg",),
    )
    progress("Align and connect", "Apply cluster poses and pair complementary handles", .76)
    unpaired = rod
    for index, item in enumerate(connections):
        if standard and lateral:
            # Interior/exterior paths already fix the rod offset. No temporary
            # applied duplexes are needed to calculate a common-side offset.
            break
        progress(f"Pair attachment {index + 1}/{len(connections)}", "Resolve the deformed strand ends and materialize the complementary duplex", .76 + .02 * index / len(connections))
        before = rod
        v = NanoparticleConnectionVersion(
            name="Generated attachment",
            nanoparticle_id=item["particle_id"],
            strand_id=item["strand_id"],
            overhang_id=item["overhang_id"],
            direct_variant="end-to-root",
        )
        rod = rod.copy_with(
            nanoparticle_connection_versions=[*rod.nanoparticle_connection_versions, v]
        )
        rod = _set_np_version_applied(rod, v.id, True, fit=False)
        if not standard:
            _record(
                history,
                before,
                rod,
                "nanoparticle-connection-version-create",
                f"Pair nanoparticle {particle_indices[item['particle_id']] + 1} handle and overhang",
                item,
                f"connect:{index}",
            )
    # One common offset must be reachable by every actual duplex, including
    # unequal core sizes and particle centers displaced from the fitted plane.
    progress("Calculate attachment reach", "Evaluate deformed geometry and the common reachable rod offset", .78)
    def attachment_geometry(current):
        return fitting_geometry(current,
            strand_ids={v.strand_id for v in current.nanoparticle_connection_versions},
            overhang_ids={v.overhang_id for v in current.nanoparticle_connection_versions})

    geometry = attachment_geometry(rod)
    upper = float("inf")
    lower = (
        float(core_top_y - center_local[1])
        + max(p.diameter_nm / 2 - targets[i, 1] for i, p in enumerate(particles))
        + 1.2
    )
    for i, v in enumerate(rod.nanoparticle_connection_versions):
        particle_index = particle_indices[v.nanoparticle_id]
        if lateral:
            break
        root, _ = resolve_overhang_anchor(geometry, v.overhang_id, "root")
        if standard or settings.connections_per_particle > 1:
            from backend.core.overhang_root_constraints import overhang_root_bond

            # Plan the same rigid sphere used by attach_nanoparticle. Its
            # stationary atom is the host O3'/P, not the overhang O5' marker.
            # Read the pre-bind root, as the attachment operation does.
            bond = overhang_root_bond(unpaired, v.overhang_id)
            if bond is not None:
                root = bond.fixed
        joint, local = _joint(rod, v, geometry)
        reach = np.linalg.norm(joint - root) + np.linalg.norm(local)
        relative = frame.T @ (root - centers[particle_index])
        radial_sq = reach**2 - relative[0] ** 2 - relative[2] ** 2
        if radial_sq <= 0:
            raise ValueError(
                "An attachment cannot reach its fixed particle center at a legal crossover phase. Increase duplex length."
            )
        upper = min(upper, relative[1] + np.sqrt(radial_sq))
    # Multiple duplexes need angular room to clear each other. Retain at least
    # a small body clearance while backing off the fully extended reach limit.
    reach_margin = min(1.0, max(0.03, (upper - lower) / 2)) if settings.connections_per_particle > 1 else 0.03
    offset_params = _params(
        history,
        "rod-offset",
        {"offset_nm": 0.0 if lateral else float(upper - reach_margin)},
        ("offset_nm",),
    )
    offset = float(offset_params["offset_nm"])
    if not np.isfinite(offset):
        raise ValueError("Rod offset must be finite.")
    if not lateral and offset < lower:
        raise ValueError(
            "The fixed centers cannot all be reached on the same side with these handle lengths and core radii. Increase duplex length or adjust the particle arrangement."
        )
    cluster = cluster.model_copy(
        update={
            "translation": (
                np.asarray(cluster.translation) - frame[:, 1] * offset
            ).tolist()
        }
    )
    before = rod
    rod = rod.copy_with(
        cluster_transforms=[
            cluster
            if c.id == cluster.id
            else c.model_copy(
                update={
                    "translation": (
                        np.asarray(c.translation) - frame[:, 1] * offset
                    ).tolist()
                }
            )
            if c.id in {p.id for p in placed_carriers}
            else c
            for c in rod.cluster_transforms
        ]
    )
    _record(
        history,
        before,
        rod,
        "cluster-pose",
        f"Offset {shape} beside the nanoparticles",
        offset_params,
        "rod-offset",
        ("offset_nm",),
    )
    progress("Calculate placed attachment geometry", "Resolve the displaced rod and duplex anchors before fixed-center fitting", .79)
    geometry = attachment_geometry(rod)
    if standard or settings.connections_per_particle > 1:
        from backend.api.nanoparticle_attachment import attach_nanoparticle
        # Reach planning used temporary duplexes. Commit only complete fitted
        # attachments, starting from the already-created, world-placed overhangs.
        poses = {c.id: c for c in rod.cluster_transforms}
        rod = unpaired.copy_with(cluster_transforms=[poses[c.id] for c in unpaired.cluster_transforms])
        for i, item in enumerate(connections):
            progress(f"Attach connection {i + 1}/{len(connections)}", "Fit and bind at fixed center", .80 + .10 * i / len(connections))
            before = rod
            try:
                if history and history.native_assets:
                    from backend.api.part_generated_np_fitting import prepare
                    from backend.api.part_proof_commands import execute_long
                    fit_params = prepare(rod, item, alignment_rotation=Rotation.from_matrix(frame).as_quat().tolist(),
                        place_new_graft=settings.connections_per_particle > 1 and not item['reused'],
                        pending_connections=connections[i + 1:] if settings.connections_per_particle > 1 else ())
                    rod = execute_long('nanoparticle-attach-overhang', rod, fit_params)
                else:
                    rod, diagnostics = attach_nanoparticle(rod, item["particle_id"], item["overhang_id"],
                        strand_id=item["strand_id"], fixed_center=True, frame=frame,
                        place_new_graft=settings.connections_per_particle > 1 and not item["reused"],
                        pending_connections=connections[i + 1:] if settings.connections_per_particle > 1 else ())
                    fit_params = {**item, 'nanoparticle_id': item['particle_id'], **diagnostics}
            except ValueError as exc:
                raise ValueError(
                    f"Connection {i // len(particles) + 1}/{settings.connections_per_particle} "
                    f"for nanoparticle {particle_indices[item['particle_id']] + 1}: {exc}"
                ) from exc
            _record(history, before, rod, "nanoparticle-attach-overhang", "Attach nanoparticle to overhang",
                fit_params, f"attach:{i}")
    else:
        for i, v in enumerate(rod.nanoparticle_connection_versions):
            particle_index = particle_indices[v.nanoparticle_id]
            progress(f"Fit attachment {i + 1}/{len(connections)}", "Find overhang and nanoparticle rotations while holding the center fixed", .80 + .10 * i / len(connections))
            root, _ = resolve_overhang_anchor(geometry, v.overhang_id, "root")
            joint, local = _joint(rod, v, geometry)
            before = rod
            angles = _params(history, f"fit:{i}", {}, ("phase_deg", "duplex_roll_deg"))
            target, rotation, fit_params = _fit_swing(
                root,
                joint,
                centers[particle_index],
                np.linalg.norm(local),
                frame,
                geometry,
                v,
                particles,
                centers,
                angles,
            )
            rod = dematerialize_duplex_cluster(rod, v.overhang_id)
            rod, _, _ = _build_overhang_patch(
                rod,
                v.overhang_id,
                OverhangPatchRequest(
                    rotation=Rotation.from_matrix(rotation).as_quat().tolist()
                ),
            )
            if history and history.standard:
                rod, _ = materialize_duplex_cluster(rod, v.overhang_id)
                _record(history, before, rod, "overhang-sequence", "Rotate overhang",
                    {"overhang_id": v.overhang_id, "rotation": Rotation.from_matrix(rotation).as_quat().tolist()}, f"fit-overhang:{i}")
                before = rod
            pose = particles[particle_index].pose.to_array().copy()
            pose[:3, :3] = (
                _rotation_between(pose[:3, :3] @ local, target - centers[particle_index]) @ pose[:3, :3]
            )
            rod = replace_gold_nanosphere(
                rod, particles[particle_index].id, pose=pose.flatten().tolist()
            )
            rod, _ = materialize_duplex_cluster(rod, v.overhang_id)
            _record(
                history,
                before,
                rod,
                "nanoparticle-patch" if history and history.standard else "nanoparticle-connection-relax",
                f"Fit nanoparticle {i + 1} duplex at fixed center",
                {"nanoparticle_id": particles[particle_index].id, "pose": pose.flatten().tolist()} if history and history.standard else fit_params,
                f"fit:{i}",
                ("phase_deg", "duplex_roll_deg"),
            )
            geometry = attachment_geometry(rod)
    progress("Check reach and clearance", "Measure attachment residuals and check DNA against every gold core", .91)
    # The final check must include all DNA, not just the attachment helices.
    geometry = fitting_geometry(rod)
    # Verify actual emitted coordinates, never just the nominal helix axes.
    residuals = []
    for i, v in enumerate(rod.nanoparticle_connection_versions):
        particle_index = particle_indices[v.nanoparticle_id]
        joint, local = _joint(rod, v, geometry)
        particle = next(p for p in rod.nanoparticles if p.id == v.nanoparticle_id)
        predicted = (particle.pose.to_array() @ np.r_[local, 1])[:3]
        residual = float(np.linalg.norm(joint - predicted))
        if residual > 0.02 or not np.allclose(
            particle.pose.to_array()[:3, 3], centers[particle_index], atol=1e-9
        ):
            raise ValueError(
                "Generated attachment failed its fixed-center geometry check."
            )
        root, _ = resolve_overhang_anchor(geometry, v.overhang_id, "root")
        side_direction = (
            np.asarray(candidate.summary["path"]["attachment_directions"][particle_index])
            if lateral
            else frame[:, 1]
        )
        if np.dot(centers[particle_index] - root, side_direction) <= 0:
            raise ValueError(
                "Generated attachment is not on the requested common side."
            )
        residuals.append(residual)
    positions = np.array(
        [n[key] for n in geometry for key in ("backbone_position", "base_position")]
    )
    warnings = []
    for p, center in zip(particles, centers):
        if np.min(np.linalg.norm(positions - center, axis=1)) < p.diameter_nm / 2:
            warnings.append(
                f"DNA overlaps nanoparticle {p.id}; adjust its placement before simulation."
            )
    before = rod
    rod = rod.copy_with(
        nanoparticle_connection_versions=[
            v.model_copy(
                update={
                    "relaxed": True,
                    "residual_nm": residuals[i],
                    "constraint_root_nm": v.constraint_root_nm or tuple(
                        resolve_overhang_anchor(geometry, v.overhang_id, "root")[0]
                    ),
                }
            )
            for i, v in enumerate(rod.nanoparticle_connection_versions)
        ]
    )
    # Pose patches invalidate cached staple sequences; rederive the final
    # sequenced topology, including all complementary attachment domains.
    rod = assign_staple_sequences(rod)
    if join_curved and physical_scaffold_nt(rod) != budget:
        raise ValueError("The generated Join design must use the entire selected scaffold.")
    _record(
        history,
        before,
        rod,
        "assign-staple-sequences",
        "Finalize sequences and measured attachment constraints",
        {},
        "final-sequences",
    )
    placement = {
        "connections": connections,
        "warnings": warnings,
        "generated_helix_ids": sorted(rod_ids),
        "attachment_residuals_nm": residuals,
        "rod_offset_nm": offset,
        "platform_offset_nm": offset if platform else None,
    }
    if native_joined:
        placement["join_section_cluster_ids"] = dict(candidate.summary["join_section_cluster_ids"])
    return rod, placement
