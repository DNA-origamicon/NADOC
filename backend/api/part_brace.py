"""Brace is one source-bound feature. Both registrations replay without a search."""

from fastapi import HTTPException
from backend.api import state, part_join_preview, part_phase_join
from backend.api.routes_cluster_join import _guard
from backend.core.brace import (
    BraceLocationError,
    BraceRequest,
    registration,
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
    design, body, seed, choices=None, recorded_ends=None, *, legacy=False, screen=None, close_scaffolds=True
):
    if screen is None:
        screen = []
    kind, gap, stock, ends = registration(
        design, body, seed, recorded_ends, legacy=legacy, screen=screen
    )
    results = []
    transfers = []
    reports = []
    for i, (local, request, plan) in enumerate(ends):
        key = f"{seed}-{i}"
        try:
            if choices is None:
                selected, records, result, report = search(local, request, key, plan)
                if selected.pivot != plan.pivot:
                    raise ValueError(
                        "Residual registration would change the shared brace phase."
                    )
                transfers.append(
                    part_phase_join.recorded_choices(plan, selected, records, result)
                )
            else:
                choice = choices[i]
                if "stem_offset" in choice:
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
    result, nicks = compose(design, stock, results, seed, connected=kind == "A",
                            close_scaffolds=close_scaffolds)
    return (
        result,
        dict(
            valid=True,
            method="brace",
            case=kind,
            gap_nm=gap,
            stock_bp=stock.helices[0].length_bp,
            moving_transform=ends[1][2].host.model_dump(mode="json")
            if kind == "H" and not legacy
            else None,
            nicks=nicks,
            circular_scaffolds=[s.id for s in result.scaffolds() if s.circular and not s.is_reference],
            ends=reports,
            rotations=rotation_report(ends, screen),
            bridges=[b for r in reports for b in r["bridges"]],
            errors=[],
            warnings=[],
            arm_origins={h.id: None for h in stock.helices},
        ),
        transfers,
    )


def _digest(design):
    return HC_DIGEST if design.lattice_type == LatticeType.HONEYCOMB else DIGEST


def replay(design, params):
    if params.get("brace_version") not in (1, 2, 3, 4) or params.get(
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
    if not params.get("bridge_identity_seed") or any(
        not isinstance(group, list)
        or len(group) != 2
        or not all(isinstance(v, dict) for v in group)
        for group in (params.get("transfers"), ends)
    ):
        raise ValueError("Incomplete Brace history.")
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
        **({"circular_scaffolds": report["circular_scaffolds"]} if report["circular_scaffolds"] else {}),
        case=report["case"],
        stock_bp=report["stock_bp"],
        transform=result.cluster_transforms[-1].model_dump(mode="json"),
        ends=[
            {
                k: r[k]
                for k in ("intersection_angle_deg", "corner_depth", "roll_deg", "cuts")
            }
            for r in report["ends"]
        ],
    )


def fit(design, body, seed, screen):
    result, report, transfers = _solve(design, body, seed, screen=screen)
    params = dict(
        body.model_dump(mode="json", exclude={"preview_token"}),
        _proof_version=1,
        brace_version=4,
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


def preview(body):
    from backend.api.part_corner_join_commands import recorded_candidate
    from backend.api.phase_miter_preview import _component

    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, "No active part.")
    _guard(design, revision, body)
    screen = []
    try:
        if body.drag_preview:
            from backend.core.brace import motion

            return dict(
                motion(design, body, screen), design_id=design.id, revision=revision
            )
        token = join_preview_token(design, body)
        result, report, params = fit(design, body, token[:14], screen)
        candidate = recorded_candidate(design, result, params)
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
            invalid_locations=getattr(e, "invalid_locations", []),
            errors=[str(e)],
            warnings=[],
            design_id=design.id,
            revision=revision,
        )


def apply(body):
    from backend.api.crud import _design_response_with_geometry

    token = body.preview_token
    if body.drag_preview or not token:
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
