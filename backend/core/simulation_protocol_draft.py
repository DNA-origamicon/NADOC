"""Validated shared protocols. Legacy drafts remain inactive until explicitly enabled."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Segment(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, serialize_by_alias=True)
    steps: int = Field(ge=1000, le=10_000_000_000, strict=True)


class Hold(Segment):
    kind: Literal["hold"]
    value: float


class Ramp(Segment):
    kind: Literal["ramp"]
    from_: float = Field(alias="from")
    to: float


class Sine(Segment):
    kind: Literal["sine"]
    offset: float
    amplitude: float = Field(ge=0)
    cycles: float = Field(gt=0, le=100)


class ProtocolDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, serialize_by_alias=True)
    enabled: bool = Field(default=False, exclude_if=lambda v: not v)
    update_steps: int = Field(default=100_000, ge=1, le=10_000_000_000, strict=True, exclude_if=lambda v: v == 100_000)
    version: Literal[1] = 1
    channel: Literal["torque", "rotation", "temperature"]
    segments: list[Annotated[Hold | Ramp | Sine, Field(discriminator="kind")]] = Field(min_length=1, max_length=101)

    @model_validator(mode="after")
    def temperature_bounds(self):
        if self.channel == "temperature":
            for row in self.segments:
                if isinstance(row, Sine):
                    raise ValueError("Temperature drafts support holds and linear ramps.")
                values = [row.value] if isinstance(row, Hold) else [row.from_, row.to]
                if any(v <= -273.15 or v > 200 for v in values):
                    raise ValueError("Temperatures must be above −273.15 °C and at most 200 °C.")
        from backend.core.oxdna_schedule import pieces
        pieces(self)
        return self


class LoadingProtocolDraft(ProtocolDraft):
    channel: Literal["torque", "rotation"]


def draft_only_update(recorded, updates):
    """Return a metadata-only replacement when no executable setting changes."""
    from copy import deepcopy
    if len(updates) != 1:
        return None
    key = next(iter(updates))
    if key not in {'torsion', 'thermal_ramp'}:
        return None
    before, after = recorded.get(key), updates[key]
    if not isinstance(before, dict) or not isinstance(after, dict) or 'protocol_draft' not in after:
        return None
    without_draft = lambda value: {k: v for k, v in value.items() if k != 'protocol_draft'}
    if without_draft(before) != without_draft(after):
        return None
    from backend.core.oxdna_schedule import active
    if active(before) or active(after):
        return None
    value = after['protocol_draft']
    if value is not None:
        model = LoadingProtocolDraft if key == 'torsion' else ProtocolDraft
        value = model.model_validate(value).model_dump()
        if key == 'thermal_ramp' and value['channel'] != 'temperature':
            raise ValueError('Thermal protocols require a temperature draft.')
    return {**deepcopy(recorded), key: {**deepcopy(before), 'protocol_draft': value}}
