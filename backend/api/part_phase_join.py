"""Source-bound Full preview and deterministic replay for the paired Join."""

from dataclasses import replace

from fastapi import HTTPException
from backend.api import part_join_preview, state
from backend.core.constants import HC_CROSSOVER_PERIOD
from backend.core.cluster_join import join_preview_token
from backend.core.cluster_reconcile import MutationReport
from backend.core.models import MiterTransfer
from backend.core.phase_join import (
    PhaseJoinRequest,
    registration,
    construct,
)
from backend.core.phase_miter import DIGEST
from backend.core.phase_miter_honeycomb import DIGEST as HC_DIGEST
from backend.core.phase_join_search import search
from backend.core.phase_join_azimuth import translated
from backend.core.phase_join_sections import DirectionConflict


def _version(angle, residual, retry=False):
    if retry and angle != 90:
        return 4
    # Keep existing right-angle feature records replayable.
    if angle != 90:
        return 3
    return 2 if residual else 1


def _params(body, token, choices):
    return dict(
        body.model_dump(mode="json", exclude={"preview_token"}),
        bridge_identity_seed=token[:14],
        flexible_choices={},
        _proof_version=1,
        table_sha256=HC_DIGEST if body.side_face.startswith("hc-") else DIGEST,
        # Versions 5–8 use the original crossbar IDs with two fixed ports.
        # Versions 13–20 store one transfer per pair at nonzero azimuth.
        # Versions 21–28 also replay an explicit lateral translation in nm.
        phase_join_version=(8 if "lateral_offset_nm" in choices else 0)
        + (8 if body.azimuth_deg else 0)
        + (8 if "residual_recovery" in choices else 4)
        + _version(
            body.intersection_angle_deg,
            "staple_rotations" in choices,
            choices.get("retry", False),
        ),
        **choices,
    )


def replay(design, params):
    retry = params.get("retry", False)
    if type(retry) is not bool or (
        retry
        and params.get("intersection_angle_deg") == 90
        and design.lattice_type.value != "HONEYCOMB"
    ):
        raise ValueError("Invalid Phase-Aware Join recovery mode.")
    digest = HC_DIGEST if design.lattice_type.value == "HONEYCOMB" else DIGEST
    version = params.get("phase_join_version")
    expected = _version(
        params.get("intersection_angle_deg"), "staple_rotations" in params, retry
    )
    offset = 8 if "residual_recovery" in params else 4
    if params.get("azimuth_deg"):
        offset += 8
    if "lateral_offset_nm" in params:
        offset += 8
    accepted = {expected + offset}
    if offset == 4:
        accepted.add(expected)  # Original split-crossbar histories.
    if (
        params.get("table_sha256") != digest
        or type(version) is not int
        or version not in accepted
    ):
        raise ValueError("Missing or unsupported Phase-Aware Join library.")
    values = {
        key: params[key] for key in PhaseJoinRequest.model_fields if key in params
    }
    body = PhaseJoinRequest.model_validate(values)
    if not isinstance(params.get("transfers"), list) or not params.get(
        "bridge_identity_seed"
    ):
        raise ValueError("Incomplete Phase-Aware Join history.")
    records = [MiterTransfer.model_validate(v) for v in params["transfers"]]
    return replay_registration(
        design, body, params, registration(design, body), records, version
    )


def replay_registration(design, body, params, initial, records, version):
    plan = replace(initial, retry=params.get("retry", False))
    if "lateral_offset_nm" in params:
        plan = translated(plan, params["lateral_offset_nm"])
    if "stem_offset" in params:
        offset = params["stem_offset"]
        if (
            not plan.hex_section
            or not plan.core
            or type(offset) is not int
            or not 1 <= offset < HC_CROSSOVER_PERIOD
        ):
            raise ValueError("Invalid honeycomb stem registration.")
        plan = replace(plan, pivot=plan.pivot + offset)
    if "residual_recovery" in params:
        recovery = params["residual_recovery"]
        if not plan.hex_section or not plan.core:
            raise ValueError("Unexpected residual recovery.")
        if recovery == "minimax":
            plan = replace(plan, minimax=True)
        elif (
            isinstance(recovery, list)
            and recovery
            and all(
                isinstance(pair, list)
                and len(pair) == 2
                and all(type(v) is int for v in pair)
                for pair in recovery
            )
        ):
            plan = replace(plan, return_sites=tuple(map(tuple, recovery)))
        else:
            raise ValueError("Invalid residual recovery.")
    if plan.roll != params.get("roll_deg") or plan.shift != params.get(
        "lateral_shift", 0
    ):
        raise ValueError("The stem registration has changed.")
    if not plan.core and "staple_rotations" in params:
        raise ValueError("Unexpected residual staple rotations.")
    rotations = params.get("staple_rotations")
    if plan.core and not isinstance(rotations, list):
        raise ValueError("Missing residual staple rotations.")
    return construct(
        design,
        body,
        params["bridge_identity_seed"],
        records,
        plan,
        rotations=rotations,
        split_crossbar=version <= 4,
    )


def recorded_choices(initial, plan, records, result):
    choices = dict(
        roll_deg=plan.roll,
        lateral_shift=plan.shift,
        transfers=[fit.model_dump(mode="json") for fit in records],
    )
    if plan.lateral_offset_nm:
        choices["lateral_offset_nm"] = plan.lateral_offset_nm
    if plan.pivot != initial.pivot:
        choices["stem_offset"] = plan.pivot - initial.pivot
    if plan.retry:
        choices["retry"] = True
    if plan.core:
        choices["staple_rotations"] = [
            k.phase_join_steps for k in result.forced_ligations
        ]
    if plan.minimax:
        choices["residual_recovery"] = "minimax"
    elif plan.return_sites:
        choices["residual_recovery"] = [list(pair) for pair in plan.return_sites]
    return choices


def label(params):
    return (
        f"Phase-Aware Join · {params['intersection_angle_deg']:g}° T at {params['attachment_bp']} bp"
        f" · Depth {params['corner_depth']} · Roll {params['roll_deg']}°"
        + (f" · Azimuth {params['azimuth_deg']}°" if params.get("azimuth_deg") else "")
        + (
            f" · Lateral {params['lateral_offset_nm']:+.3f} nm"
            if params.get("lateral_offset_nm")
            else ""
        )
    )


def regions(packet, candidate, stem):
    packet["miter_regions"].update(
        {h.id: [h.id in stem] for h in candidate.helices if not h.phase_miter}
    )
    packet["seam_inserts"] = [
        {"connection_id": k.id} for k in candidate.forced_ligations
    ]


def preview(body):
    from backend.api.routes_cluster_join import _guard
    from backend.api.part_corner_join_commands import recorded_candidate
    from backend.api.phase_miter_preview import _component

    design, revision = state.copy_for_persist()
    if design is None:
        raise HTTPException(404, detail="No active design.")
    _guard(design, revision, body)
    try:
        initial = registration(design, body)
        if body.drag_preview:
            _, _, _, paths = search(design, body, None, initial)

            return dict(
                valid=True,
                design_id=design.id,
                revision=revision,
                preview_token=None,
                provisional=True,
                **paths,
            )
        token = join_preview_token(design, body)
        plan, records, result, report = search(design, body, token[:14], initial)
        choices = recorded_choices(initial, plan, records, result)
        candidate = recorded_candidate(design, result, _params(body, token, choices))
        packet = _component(candidate)
        stem = set(plan.stem.helix_ids)
        regions(packet, candidate, stem)
        part_join_preview.remember(token, design.id, revision, choices)
        return dict(
            report,
            native_preview=packet,
            design_id=design.id,
            revision=revision,
            token=token,
            preview_token=token,
        )
    except ValueError as exc:
        return dict(
            compatibility=exc.compatibility
            if isinstance(exc, DirectionConflict)
            else None,
            valid=False,
            errors=[str(exc)],
            warnings=[],
            design_id=design.id,
            revision=revision,
        )


def apply(body):
    from backend.api.routes_cluster_join import _guard
    from backend.api.crud import _design_response_with_geometry

    token = body.preview_token
    if body.drag_preview or not token:
        raise HTTPException(409, detail="Preview the T-bar before applying.")
    choices = part_join_preview.resolve(
        token, body.expected_design_id, body.expected_revision
    )
    params = _params(body, token, choices)
    report = None

    def build(design):
        nonlocal report
        _guard(design, body.expected_revision, body)
        if token != join_preview_token(design, body):
            raise HTTPException(
                409, detail="The join changed. Preview both corners again."
            )
        try:
            result, report = replay(design, params)
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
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
