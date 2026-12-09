"""Recorded source updates shared by the context editor and source-update API."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

router = APIRouter()


class ReplaceSourcesRequest(BaseModel):
    instance_ids: list[str] = Field(min_length=1)
    content: str
    expected_content: str | None = None
    expected_assembly_id: str | None = None


def update_instance_source(instance_id, body):
    from backend.api.assembly import _patch_instance_design
    from backend.api.assembly_recorded_mutation import apply_recorded_change
    from backend.api.assembly_command_replay import command_params
    return apply_recorded_change(lambda: _patch_instance_design(instance_id, body),
        op_kind='assembly-replace-instance-source', label='Update part source revision',
        params=command_params(body, instance_id=instance_id))


def update_instance_sources(instance_ids, body, *, source=None, expected_revision=None):
    from backend.api import assembly_state
    from backend.api.assembly_feature_entry import record_result
    from backend.api.assembly_command_replay import command_params
    if source is None and expected_revision is None:
        source, expected_revision = assembly_state.copy_for_persist()
    elif source is None or expected_revision is None:
        raise ValueError('Provide both a captured assembly and its revision')
    if source is None:
        assembly_state.get_or_404()
    from backend.api import assembly as api
    from backend.core.models import Design
    if getattr(body, 'expected_assembly_id', None) is not None and source.id != body.expected_assembly_id:
        raise HTTPException(409, detail='The assembly changed. The part draft is retained.')
    if getattr(body, 'expected_content', None) is not None:
        expected = Design.from_json(body.expected_content)
        replacement = Design.from_json(body.content)
        current = [api._load_design_from_source(i.source, api._assembly_source_path(source))
                   for i in source.instances if i.id in instance_ids]
        if len(current) != len(instance_ids):
            raise HTTPException(409, detail='An edited part was removed. The draft is retained.')
        if all(part == replacement for part in current):
            return source
        if any(part != expected for part in current):
            raise HTTPException(409, detail='The part source changed elsewhere. The draft is retained.')
    request = ReplaceSourcesRequest(instance_ids=instance_ids, content=body.content)
    candidate = replace_sources(source, request)
    candidate = record_result(source, candidate, op_kind='assembly-replace-sources',
        label='Update shared part source', params=command_params(request))
    return assembly_state.publish_candidate(candidate, source=source, expected_revision=expected_revision)


def replace_sources(assembly, body):
    """Replace the selected occurrences atomically, resolving mates once at the end."""
    from backend.api import assembly as api, assembly_state
    from backend.core.models import Design
    from backend.core.assembly_source_versions import pin_source
    try:
        design = Design.from_json(body.content)
    except Exception as exc:
        raise HTTPException(400, detail=f'Invalid design JSON: {exc}') from exc
    selected = set(body.instance_ids)
    if len(selected) != len(body.instance_ids) or not selected.issubset({i.id for i in assembly.instances}):
        raise HTTPException(422, detail='Source update requires distinct existing instances.')
    post_signature = api._part_geometry_signature(design)
    sources, signatures, instances, invalidated = {}, [], [], set()
    changed_geometry = False
    for instance in assembly.instances:
        if instance.id not in selected:
            instances.append(instance)
            continue
        old = instance.source
        # The replacement is identical for each file path (or inline source).
        key = (old.type, getattr(old, 'path', None), getattr(old, 'sha256', None))
        if key not in sources:
            sources[key] = pin_source(old, design)
        match = next((index for index, (prior, _) in enumerate(signatures) if old is prior or old == prior), None)
        if match is None:
            prior = api._load_design_from_source(old, api._assembly_source_path(assembly))
            match = len(signatures)
            signatures.append((old, api._part_geometry_signature(prior)))
        changed_geometry |= signatures[match][1] != post_signature
        instances.append(instance.model_copy(update={'source': sources[key]}))
        import json
        invalidation_key = (match, json.dumps([item.model_dump() for item in instance.cluster_transform_overrides]))
        if invalidation_key not in invalidated:
            api._ageo.invalidate_geo_cache_source(instance, api._WORKSPACE_DIR)
            invalidated.add(invalidation_key)
    candidate = assembly.model_copy(update={'instances': instances})
    if changed_geometry and candidate.joints:
        # Only the new candidate is disposable; the captured pre-state and its
        # instances remain untouched, including when solving fails.
        with assembly_state.isolated_evaluation(candidate):
            candidate, _ = api._resolve_assembly()
    return candidate


@router.patch('/assembly/source-updates')
def replace_shared_sources(body: ReplaceSourcesRequest):
    """The source-update operation used by Save & Return; replay has no file writes."""
    from backend.api.assembly import _assembly_response
    return _assembly_response(update_instance_sources(body.instance_ids, body))
