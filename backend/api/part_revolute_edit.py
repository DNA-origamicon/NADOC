"""Source-bound Revolute parameter editing through complete native recipe replay."""
from fastapi import HTTPException
from pydantic import ValidationError

from backend.core.revolute import RevoluteRequest

EDIT_FIELDS = frozenset({'cells', 'plane', 'radius_nm', 'degrees', 'strand_filter'})


def edit_response(design, entry, index, body, *, sub_index=None):
    from backend.api.part_recipe_edit import supports_recipe_edit, change_recipe

    if sub_index is not None or not supports_recipe_edit(design, entry):
        raise HTTPException(409, detail='Return to the latest complete native history before editing Revolute.')
    patch = validate_patch(entry, body.params)
    def bind(kind, values, prefix):
        # The proved pre-feature design owns occupancy and feasibility. Legacy
        # replay stays permissive; a newly authored edit must pass creation rules.
        from backend.core.revolute import prepare_revolute
        try:
            prepare_revolute(prefix, RevoluteRequest.model_validate(values))
        except ValueError as exc:
            raise HTTPException(422, detail=str(exc)) from exc
        return values

    def capture_source():
        # Use the existing CAD capture profile (also used by Bend/Twist/Sweep),
        # not the legacy small-audit profile that rejects routed origami inputs.
        from backend.api import state
        from backend.api.part_deformation_preview_sessions import capture
        with state._lock:
            session = state._session()
            source = session.design
            if source is None:
                raise HTTPException(404, detail="No active design")
            state._mutable_design(source)
            return source, capture(source), session.revision

    return change_recipe(index, params=patch, expected_design_id=body.expected_design_id,
                         expected_revision=body.expected_revision, expected_feature_id=body.expected_feature_id,
                         complete_geometry=True, input_binder=bind, capture_source=capture_source)


def validate_patch(entry, params):
    if entry.params.get('routing', 'none') != 'none':
        raise HTTPException(409, detail='This legacy Revolute combines routing; edit a separate-operation Revolute instead.')
    for key, value in params.items():
        if key not in EDIT_FIELDS and (key not in entry.params or value != entry.params[key] or type(value) is not type(entry.params[key])):
            raise HTTPException(422, detail='Revolute identities and recorded construction metadata cannot be edited.')
    patch = {key: value for key, value in params.items() if key in EDIT_FIELDS}
    try:
        RevoluteRequest.model_validate({**entry.params, **patch})
    except ValidationError as exc:
        raise HTTPException(422, detail=str(exc)) from exc
    return patch
