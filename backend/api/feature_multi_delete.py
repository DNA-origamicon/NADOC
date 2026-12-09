"""Atomic native multi-feature deletion through the ordinary recorded replay path."""
from time import perf_counter

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from backend.api import state
from backend.api.part_recipe_edit import change_recipe, supports_recipe_edit, is_versioned


class FeatureTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    index: StrictInt = Field(ge=0)
    sub_index: StrictInt | None = Field(default=None, ge=0)


class DeleteFeaturesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    targets: list[FeatureTarget] = Field(min_length=1)
    cascade: bool = False
    expected_design_id: str | None = None
    expected_revision: StrictInt | None = Field(default=None, ge=0)
    history_body_digests: dict[str, str] = Field(default_factory=dict)


def delete_features(body: DeleteFeaturesRequest):
    started = perf_counter()
    source = state.get_or_404()
    targets = list(dict.fromkeys((t.index, t.sub_index) for t in body.targets))
    for index, _ in targets:
        if index >= len(source.feature_log):
            raise HTTPException(400, detail="Feature index out of range")
        if not is_versioned(source.feature_log[index]):
            raise HTTPException(409, detail="Multi-delete requires replayable native feature history")
    if not supports_recipe_edit(source, source.feature_log[targets[0][0]]):
        raise HTTPException(409, detail="Return to editable current native feature history before deleting")
    response = change_recipe(min(i for i, _ in targets), targets=targets, cascade=body.cascade,
                             expected_design_id=body.expected_design_id, expected_revision=body.expected_revision)
    from backend.api.history_response_cache import reuse_history_bodies
    reuse_history_bodies(response, body.history_body_digests)
    response["feature_deletion_timing"] = {"server_ms": (perf_counter() - started) * 1000,
                                            "selected_count": len(targets)}
    return response


def delete_assembly_features(body: DeleteFeaturesRequest):
    from backend.api import assembly_state
    from backend.api.assembly import _assembly_response
    from backend.api.assembly_history_transaction import apply_history_change
    from backend.api.assembly_history_regeneration import regenerate
    from backend.api.assembly_history_verification import verify
    from backend.core.assembly_history_contract import create_empty_assembly, FIELD_ROLES

    started = perf_counter()
    def evaluate():
        source = assembly_state.get_or_404()
        if source.feature_log_cursor != -1:
            raise HTTPException(409, detail="Return to latest assembly history before deleting")
        indices = {target.index for target in body.targets}
        if any(t.sub_index is not None or t.index >= len(source.feature_log) for t in body.targets):
            raise HTTPException(400, detail="Invalid assembly feature selection")
        if verify(source)['status'] not in {'verified', 'reproduced_import'}:
            raise HTTPException(409, detail="Multi-delete requires replayable assembly history")
        root = create_empty_assembly(source.recipe_root.initial_name).model_copy(update={'id': source.id})
        candidate = regenerate(root, [row for i, row in enumerate(source.feature_log) if i not in indices])
        if verify(candidate)['status'] not in {'verified', 'reproduced_import'}:
            raise HTTPException(409, detail="Remaining assembly history did not independently replay")
        candidate = candidate.model_copy(update={name: getattr(source, name) for name, role in FIELD_ROLES.items() if role == 'presentation'})
        before = {instance.id: instance for instance in source.instances}
        candidate.instances = [instance.model_copy(update={name: getattr(before[instance.id], name) for name in ('visible', 'representation')})
                               if instance.id in before else instance for instance in candidate.instances]
        assembly_state.set_assembly_silent(candidate)
    response = _assembly_response(apply_history_change(evaluate))
    response['feature_deletion_timing'] = {'server_ms': (perf_counter() - started) * 1000,
                                          'selected_count': len(body.targets)}
    return response
