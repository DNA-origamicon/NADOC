"""Brace is one source-bound feature. Both registrations replay without a search."""

from fastapi import HTTPException
from backend.api import state, part_join_preview, part_phase_join
from backend.api.routes_cluster_join import _guard
from backend.core.brace import (
    BraceLocationError,
    BraceRequest,
    registrations,
    rotation_report,
)
from backend.core.brace_tracks import compose
from backend.core.cluster_join import join_preview_token
from backend.core.cluster_reconcile import MutationReport
from backend.core.phase_join_search import search
from backend.core.phase_join_sections import HostArmTooShort
from backend.core.models import MiterTransfer, LatticeType
from backend.core.phase_miter import DIGEST
from backend.core.phase_miter_honeycomb import DIGEST as HC_DIGEST


def _solve(
    design,
    body,
    seed,
    choices=None,
    recorded_ends=None,
    *,
    legacy=False,
    screen=None,
    close_scaffolds=True,
):
    if screen is None:
        screen = []
    failure = None
    for candidate in registrations(
        design, body, seed, recorded_ends, legacy=legacy, screen=screen
    ):
        try:
            return _fit_pair(
                design, body, seed, choices, legacy, screen, close_scaffolds, candidate
            )
        except ValueError as exc:
            # A polarity-compatible section can still fail the phase lookup at
            # the final arc length. Replay has only the two recorded choices.
            if not body.keep_clusters_fixed or recorded_ends is not None:
                raise
            if failure is None or getattr(exc, "sweep_frame", None):
                failure = exc
    raise failure or ValueError("No pair of Brace registrations closed.")


def _fit_pair(design, body, seed, choices, legacy, screen, close_scaffolds, candidate):
    kind, gap, stock, ends = candidate
    results = []
    transfers = []
    reports = []
    for i, (local, request, plan) in enumerate(ends):
        key = f"{seed}-{i}"
        try:
            if choices is None:
                # Each fitted port must retain its registered section frame.
                selected, records, result, report = search(
                    local, request, key, plan, allow_lateral=False
                )
                if selected.pivot != plan.pivot:
                    raise ValueError(
                        "Residual registration would change the shared brace phase."
                    )
                transfers.append(
                    part_phase_join.recorded_choices(plan, selected, records, result)
                )
            else:
                choice = choices[i]
                if {
                    "stem_offset",
                    "lateral_offset_nm",
                    "station_offset_nm",
                }.intersection(choice):
                    raise ValueError("Unexpected independent brace offset.")
                records = [MiterTransfer.model_validate(r) for r in choice["transfers"]]
                result, report = part_phase_join.replay_registration(
                    local,
                    request,
                    dict(choice, bridge_identity_seed=key),
                    plan,
                    records,
                    5,
                )
        except HostArmTooShort as exc:
            raise BraceLocationError(f"Join {i + 1} · {exc}", i) from exc
        except ValueError as exc:
            raise ValueError(f"Join {i + 1} · {exc}") from exc
        reports.append(report)
        results.append(result)
    from backend.core.brace_hosts import curved_bonds

    result, nicks = compose(
        design,
        stock,
        results,
        seed,
        connected=kind != "H",
        stations=[s.attachment_bp for s in body.sites],
        close_scaffolds=close_scaffolds,
    )
    from backend.core.brace_sweep import finish

    result, sweep_frame = finish(result, stock, ends)
    curved = (
        curved_bonds(result, {h.id for h in stock.helices})
        if design.deformations
        else None
    )
    return (
        result,
        dict(
            valid=True,
            sweep_frame=sweep_frame,
            method="brace",
            case=kind,
            gap_nm=gap,
            stock_bp=stock.helices[0].length_bp,
            moving_transform=ends[1][2].host.model_dump(mode="json")
            if kind == "H" and not legacy
            else None,
            nicks=nicks,
            circular_scaffolds=[
                s.id for s in result.scaffolds() if s.circular and not s.is_reference
            ],
            ends=reports,
            rotations=rotation_report(ends, screen),
            bridges=[b for r in reports for b in r["bridges"]],
            errors=[],
            curved_bonds=curved,
            warnings=(
                [
                    "Revolute uses the local tangent. Check O3′–P distances at curved joins."
                ]
                if curved
                else []
            ),
            arm_origins={h.id: None for h in stock.helices},
        ),
        transfers,
    )


def _digest(design):
    return HC_DIGEST if design.lattice_type == LatticeType.HONEYCOMB else DIGEST


def replay(design, params):
    if params.get("brace_version") not in (1, 2, 3, 4, 5, 6, 7, 8, 9) or params.get(
        "table_sha256"
    ) != _digest(design):
        raise ValueError(
            "The recorded Brace corner library or algorithm is unavailable."
        )
    body = BraceRequest.model_validate(
        {k: v for k, v in params.items() if k in BraceRequest.model_fields}
    )
    solution = params.get("solution")
    ends = solution.get("ends") if isinstance(solution, dict) else None
    if params["brace_version"] < 6 and (
        any(site.azimuth_deg for site in body.sites)
        or isinstance(ends, list)
        and any(isinstance(e, dict) and e.get("azimuth_deg") for e in ends)
    ):
        raise ValueError("Azimuth requires Brace version 6.")
    if not params.get("bridge_identity_seed") or any(
        not isinstance(group, list)
        or len(group) != 2
        or not all(isinstance(v, dict) for v in group)
        for group in (params.get("transfers"), ends)
    ):
        raise ValueError("Incomplete Brace history.")
    if body.keep_clusters_fixed != (params["brace_version"] == 9):
        raise ValueError("Fixed-cluster Sweep requires Brace version 9.")
    if not body.keep_clusters_fixed and bool(body.sweep_path) != (
        params["brace_version"] == 8
    ):
        raise ValueError("Sweep path requires Brace version 8.")
    if not body.sweep_path and any(e.get("station_offset_nm") for e in ends) != (
        params["brace_version"] == 7
    ):
        raise ValueError("Station adjustment requires Brace version 7.")
    if any(not isinstance(end.get("transfers"), list) for end in params["transfers"]):
        raise ValueError("Missing recorded Brace transfers.")
    result, report, _ = _solve(
        design,
        body,
        params["bridge_identity_seed"],
        params["transfers"],
        ends,
        legacy=params["brace_version"] == 1,
        close_scaffolds=params["brace_version"] >= 4,
    )
    # Earlier histories recorded the literal name in the solved transform.
    if params["brace_version"] < 3:
        result.cluster_transforms[-1] = result.cluster_transforms[-1].model_copy(
            update={"name": "Brace"}
        )
    if _solution(result, report) != params.get("solution"):
        raise ValueError("The recorded brace pose or register has changed.")
    return result, report


def _solution(result, report):
    return dict(
        **(
            {"moving_transform": report["moving_transform"]}
            if report["moving_transform"]
            else {}
        ),
        nicks=report["nicks"],
        **(
            {"circular_scaffolds": report["circular_scaffolds"]}
            if report["circular_scaffolds"]
            else {}
        ),
        **(
            {"sweep": result.deformations[-1].model_dump(mode="json")}
            if "arc_nm" in report["sweep_frame"]
            else {}
        ),
        case=report["case"],
        stock_bp=report["stock_bp"],
        transform=result.cluster_transforms[-1].model_dump(mode="json"),
        ends=[
            {
                k: r[k]
                for k in (
                    "intersection_angle_deg",
                    "corner_depth",
                    "roll_deg",
                    "cuts",
                    "azimuth_deg",
                    "station_offset_nm",
                )
                if k not in ("azimuth_deg", "station_offset_nm") or r.get(k)
            }
            for r in report["ends"]
        ],
    )


def fit(design, body, seed, screen):
    result, report, transfers = _solve(design, body, seed, screen=screen)
    params = dict(
        body.model_dump(mode="json", exclude={"preview_token"}),
        _proof_version=1,
        brace_version=9
        if body.keep_clusters_fixed
        else 8
        if body.sweep_path
        else 7
        if any(r.get("station_offset_nm") for r in report["ends"])
        else 6
        if any(r["azimuth_deg"] for r in report["ends"])
        else 5,
        flexible_choices={},
        bridge_identity_seed=seed,
        table_sha256=_digest(design),
        transfers=transfers,
        solution=_solution(result, report),
    )
    return result, report, params


def label(params):
    return f"Brace · {params['solution']['case']} · {len(params['cells'])} sites"


def regions(packet, candidate, report):
    part_phase_join.regions(packet, candidate, set(report["arm_origins"]))
    for hid, region in packet["miter_regions"].items():
        # Both original arms are hosts, including the moving half of an apex.
        region[0] = hid in report["arm_origins"]


def preview(body, *, include_display=True):
    from backend.api.part_corner_join_commands import recorded_candidate
    from backend.api.phase_miter_preview import _component

    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, "No active part.")
    _guard(design, revision, body)
    screen = []
    try:
        if body.placement_end is not None:
            from backend.core.brace_placement import placement

            return dict(placement(design, body), design_id=design.id, revision=revision)
        if body.drag_preview:
            from backend.core.brace import motion

            return dict(
                motion(design, body, screen), design_id=design.id, revision=revision
            )
        token = join_preview_token(design, body)
        result, report, params = fit(design, body, token[:14], screen)
        candidate = recorded_candidate(design, result, params)
        packet = None
        if include_display:
            packet = _component(candidate)
            regions(packet, candidate, report)
        part_join_preview.remember(token, design.id, revision, params)
        return dict(
            report,
            native_preview=packet,
            preview_token=token,
            design_id=design.id,
            revision=revision,
        )
    except ValueError as e:
        return dict(
            valid=False,
            rotations=screen,
            sweep_frame=getattr(e, "sweep_frame", None),
            invalid_locations=getattr(e, "invalid_locations", []),
            errors=[str(e)],
            warnings=[],
            design_id=design.id,
            revision=revision,
        )


def apply(body):
    from backend.api.crud import _design_response_with_geometry

    token = body.preview_token
    if body.drag_preview or body.placement_end is not None or not token:
        raise HTTPException(409, "Preview both brace ends before applying.")
    params = part_join_preview.resolve(
        token, body.expected_design_id, body.expected_revision
    )
    report = None

    def build(design):
        nonlocal report
        _guard(design, body.expected_revision, body)
        if token != join_preview_token(design, body):
            raise HTTPException(409, "Brace changed. Preview again.")
        try:
            result, report = replay(design, params)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return result, MutationReport(new_helix_origins=report["arm_origins"])

    updated, validation, entry = state.mutate_with_feature_log(
        op_kind="cluster-join",
        label=label(params),
        params=params,
        fn=build,
        expected_revision=body.expected_revision,
    )
    payload = _design_response_with_geometry(
        updated, validation, compact_deformed=True, preserve_feature_log_id=entry.id
    )
    payload["join"] = report
    return payload
