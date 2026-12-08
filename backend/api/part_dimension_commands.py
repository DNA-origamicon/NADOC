"""Replayable per-record measurement edits, without geometry changes."""
from pydantic import ConfigDict, Field, StrictInt
from backend.core.dimensions import DimensionChanges, merge_dimensions
from backend.core.part_dependencies import Dependencies, Resource


class Inputs(DimensionChanges):
    model_config = ConfigDict(extra='forbid')
    proof_version: StrictInt = Field(alias='_proof_version', ge=1, le=1)


def dependencies(params):
    try:
        Inputs.model_validate(params)
    except ValueError:
        return Dependencies(known=False)
    resource = Resource('part', 'dimensions')
    return Dependencies(frozenset({resource}), frozenset({resource}))


def build(design, params):
    changes = Inputs.model_validate(params)
    return design.model_copy(update={'dimensions': merge_dimensions(design.dimensions, changes)})
