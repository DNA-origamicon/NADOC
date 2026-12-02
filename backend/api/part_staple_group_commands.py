"""Recorded sidebar group edits; membership is authored, never display state."""
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from backend.core.models import StapleGroup
from backend.core.part_dependencies import Dependencies, Resource

KIND = 'staple-groups-set'


class Inputs(BaseModel):
    model_config = ConfigDict(extra='forbid')
    proof_version: StrictInt = Field(alias='_proof_version', ge=1, le=1)
    groups: list[StapleGroup]


def parse(params):
    command = Inputs.model_validate(params)
    if len({group.id for group in command.groups}) != len(command.groups):
        raise ValueError('Staple group identities must be unique')
    return command


def dependencies(params):
    try:
        command = parse(params)
    except ValueError:
        return Dependencies(known=False)
    topology = Resource('part', 'topology')
    return Dependencies(frozenset({topology} | {
        Resource('strand', sid) for group in command.groups for sid in group.strand_ids}),
        frozenset({topology} | {Resource('staple_group', group.id) for group in command.groups}),
        barrier=True)


def build(design, params):
    command = parse(params)
    valid = {strand.id for strand in design.strands}
    missing = {sid for group in command.groups for sid in group.strand_ids} - valid
    if missing:
        raise ValueError(f'Strand {sorted(missing)[0]!r} not found')
    return design.copy_with(staple_groups=command.groups)
