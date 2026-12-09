"""Pattern request schemas, creation, and transactional feature editing."""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError

from backend.api import state
from backend.core.circular_pattern import create_circular_pattern
from backend.core.linear_pattern import create_linear_pattern
from backend.core.models import Design


_report_capture = ContextVar("pattern_report_capture", default=None)


@contextmanager
def collect_pattern_report(history_seed):
    """Retain only the latest native report for one explicitly evaluated row.

    Source proof and edited suffix may execute the same row. Overwriting this
    one slot yields its final report without retaining designs or rerunning copy.
    """
    if type(history_seed) is not str or not history_seed:
        raise ValueError("Pattern report collection requires a stable history seed")
    holder = {}
    token = _report_capture.set((history_seed, holder))
    try:
        yield holder
    finally:
        _report_capture.reset(token)


class CircularPatternBody(BaseModel):
    cluster_id: str
    instances: int = Field(ge=1, le=128, strict=True)
    total_angle: float = Field(gt=0, le=360, allow_inf_nan=False)
    axis_point: list[float] = Field(min_length=3, max_length=3)
    axis_direction: list[float] = Field(min_length=3, max_length=3)
    expected_revision: int | None = Field(default=None, ge=0, strict=True)
    expected_design_id: str | None = None
    organization_copy: dict | None = Field(default=None, alias="_organization_copy")


PART_SELECTION_FIELDS = frozenset({
    "strand_ids", "domains", "protein_ids", "nanoparticle_ids", "overhang_ids", "dna_placement", "next_helical_period",
})


class PatternDomain(BaseModel):
    strand_id: str
    domain_index: int = Field(ge=0, strict=True)


class LinearPatternBody(BaseModel):
    cluster_ids: list[str] = Field(default_factory=list)
    strand_ids: list[str] = Field(default_factory=list)
    domains: list[PatternDomain] = Field(default_factory=list)
    protein_ids: list[str] = Field(default_factory=list)
    nanoparticle_ids: list[str] = Field(default_factory=list)
    overhang_ids: list[str] = Field(default_factory=list)
    next_helical_period: bool = False
    dna_placement: Literal["independent", "existing"] = "independent"
    instances: int = Field(ge=1, le=128, strict=True)
    spacing: float = Field(allow_inf_nan=False)
    direction: Literal["X", "Y", "Z", "Custom"] = "X"
    vector: list[float] = Field(
        default_factory=lambda: [1, 0, 0], min_length=3, max_length=3
    )
    two_dimensional: bool = False
    instances2: int = Field(default=2, ge=1, le=128, strict=True)
    spacing2: float = Field(default=10, allow_inf_nan=False)
    direction2: Literal["X", "Y", "Z", "Custom"] = "Y"
    vector2: list[float] = Field(
        default_factory=lambda: [0, 1, 0], min_length=3, max_length=3
    )
    expected_revision: int | None = Field(default=None, ge=0, strict=True)
    expected_design_id: str | None = None
    organization_copy: dict | None = Field(default=None, alias="_organization_copy")


def pattern_inputs(body):
    """Recorded inputs exclude transport guards and absent legacy metadata."""
    return body.model_dump(by_alias=True, exclude={"expected_revision", "expected_design_id"},
                           exclude_none=True)


def build_pattern(kind, design, params, *, id_seed=None):
    schema, builder = (
        (CircularPatternBody, create_circular_pattern)
        if kind == "circular-pattern"
        else (LinearPatternBody, create_linear_pattern)
    )
    body = schema.model_validate(params)
    from backend.core.part_pattern_organization import parse_organization_copy
    organization_copy = parse_organization_copy(body.organization_copy)
    if design.group_organization is not None and organization_copy is None:
        from backend.core.part_command_errors import CommandContractError
        raise CommandContractError("Organized patterns require an explicit group-copy selection.",
                                   code="organization_copy_required")
    if design.group_organization is None and organization_copy is not None:
        from backend.core.part_command_errors import CommandContractError
        raise CommandContractError("Group-copy metadata requires an organized source.",
                                   code="organization_copy_source_required")
    arguments = body.model_dump(exclude={"expected_revision", "expected_design_id", "organization_copy"})
    if organization_copy is not None:
        arguments["organization_copy"] = organization_copy
    result = builder(
        design, **arguments, id_seed=id_seed
    )
    if (capture := _report_capture.get()) is not None and capture[0] == id_seed:
        report = result[2]
        capture[1]["report"] = ([vars(item) for item in report]
                                if isinstance(report, list) else vars(report))
    return result


def pattern_mutation_report(ids, reports):
    from backend.core.cluster_reconcile import MutationReport
    origins = {hid: None for hid in ids}
    for report in reports if isinstance(reports, list) else [reports]:
        origins.update(getattr(report, "new_helix_origins", {}))
    return MutationReport(new_helix_origins=origins)


def pattern_label(kind, params):
    if kind == "circular-pattern":
        return f"Circular pattern: {params['instances']} instances · {params['total_angle']:g}°"

    def direction_label(suffix=""):
        direction = params[f"direction{suffix}"]
        if direction == "Custom":
            direction += (
                " (" + ", ".join(f"{v:g}" for v in params[f"vector{suffix}"]) + ")"
            )
        return direction

    counts = f"{params['instances']}"
    axes = (f"{direction_label()} next helical period" if params.get("next_helical_period")
            else f"{direction_label()} {params['spacing']:g} nm")
    if params.get("two_dimensional"):
        counts += f" × {params['instances2']}"
        axes += f", {direction_label('2')} {params['spacing2']:g} nm"
    return f"Linear pattern: {counts} instances · {axes}"


# Only these collections are created by the shared pattern copy engine.
PATTERN_FIELDS = (
    "helices",
    "strands",
    "crossovers",
    "forced_ligations",
    "lattice_frames",
    "cluster_transforms",
    "deformations",
    "overhangs", "extensions", "overhang_connections", "staple_groups",
    "protein_attachments", "nanoparticles", "nanoparticle_conjugations",
    "nucleotide_transforms", "protein_assets",
)


def _remap(value, aliases):
    if isinstance(value, str):
        return aliases.get(value, value)
    if isinstance(value, list):
        return [_remap(v, aliases) for v in value]
    if isinstance(value, dict):
        return {k: _remap(v, aliases) for k, v in value.items()}
    return value


def edit_pattern_feature(design, index, params):
    """Replace the pattern's contribution, retaining IDs and independent later work.

    Rebuild the old parameters with the same deterministic key space as the new
    parameters to recover IDs even for legacy circular patterns with random IDs.
    Later snapshots are rebased only when independent of the edited copies.
    """
    from backend.api.crud import _build_entry_info, _seek_feature_log

    entry = design.feature_log[index]
    if entry.evicted or not entry.design_snapshot_gz_b64 or not entry.post_state_gz_b64:
        raise HTTPException(
            410, detail="Pattern snapshots were evicted; cannot edit this feature"
        )
    before = state.decode_design_snapshot(entry.design_snapshot_gz_b64)
    old = state.decode_design_snapshot(entry.post_state_gz_b64)
    params = {**entry.params, **params}
    try:
        schema = (
            CircularPatternBody
            if entry.op_kind == "circular-pattern"
            else LinearPatternBody
        )
        params = pattern_inputs(schema.model_validate(params))
        replay, _, _ = build_pattern(
            entry.op_kind, before, entry.params, id_seed=entry.id
        )
        new, _, _ = build_pattern(entry.op_kind, before, params, id_seed=entry.id)
    except (ValidationError, ValueError) as exc:
        raise HTTPException(400, detail=str(exc)) from exc
    aliases, owned = {}, {}
    for field in PATTERN_FIELDS:
        prior = {item.id: item for item in getattr(before, field)}
        recorded = [item for item in getattr(old, field) if prior.get(item.id) != item]
        generated = [item for item in getattr(replay, field) if prior.get(item.id) != item]
        if len(recorded) != len(generated):
            raise HTTPException(
                409,
                detail="Pattern source cannot be reconstructed from its saved snapshot",
            )
        aliases.update({a.id: b.id for a, b in zip(generated, recorded, strict=True)})
        owned[field] = {item.id: item for item in recorded}
    new = Design.model_validate(_remap(new.model_dump(mode="json"), aliases))
    replacements = {}
    for field in PATTERN_FIELDS:
        prior = {item.id: item for item in getattr(before, field)}
        replacements[field] = {
            item.id: item for item in getattr(new, field)
            if prior.get(item.id) != item or item.id in owned[field]
        }
    owned_ids = set().union(*(set(items) for items in owned.values()))
    removed_ids = owned_ids - set().union(
        *(set(items) for items in replacements.values())
    )
    for later in design.feature_log[index + 1 :]:
        info = _build_entry_info(later, design)
        # Absolute cluster moves/deformations remain valid when their copies survive.
        affected = (
            owned_ids
            if later.feature_type in {"snapshot", "routing-cluster"}
            else removed_ids
        )
        if info.targets is None or info.targets & affected:
            raise HTTPException(
                409,
                detail="A later feature depends on these pattern copies. Revert that feature before editing this pattern.",
            )

    def rebase(target):
        changes = {}
        for field in PATTERN_FIELDS:
            items, seen = [], set()
            for item in getattr(target, field):
                if item.id not in owned[field]:
                    items.append(item)
                elif item.id in replacements[field]:
                    # Preserve later name/color/absolute pose edits on surviving copies.
                    original = owned[field][item.id]
                    override = {
                        key: getattr(item, key)
                        for key in type(item).model_fields
                        if getattr(item, key) != getattr(original, key)
                    }
                    items.append(
                        replacements[field][item.id].model_copy(update=override)
                    )
                seen.add(item.id)
            items.extend(
                item
                for iid, item in replacements[field].items()
                if iid not in owned[field] and iid not in seen
            )
            changes[field] = items
        return target.copy_with(**changes)

    post_b64, post_size = state.encode_design_snapshot(new)
    log = list(design.feature_log)
    log[index] = entry.model_copy(
        update={
            "params": params,
            "label": pattern_label(entry.op_kind, params),
            "post_state_gz_b64": post_b64,
            "post_state_size_bytes": post_size,
        }
    )
    for j in range(index + 1, len(log)):
        later = log[j]
        changes = {}
        for payload, size in (
            ("design_snapshot_gz_b64", "snapshot_size_bytes"),
            ("pre_state_gz_b64", "pre_state_size_bytes"),
            ("post_state_gz_b64", "post_state_size_bytes"),
        ):
            if getattr(later, payload, None):
                changes[payload], changes[size] = state.encode_design_snapshot(
                    rebase(state.decode_design_snapshot(getattr(later, payload)))
                )
        log[j] = later.model_copy(update=changes)
    # Start from the complete history even when the UI was scrubbed to an earlier step.
    full = _seek_feature_log(design, -1)
    return _seek_feature_log(rebase(full).copy_with(feature_log=log), -1)
