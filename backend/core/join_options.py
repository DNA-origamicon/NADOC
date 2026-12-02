"""Shared Join parameters and contour-length bounds for flexible bridges."""

import math
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.core.constants import SSDNA_RISE_PER_BASE_NM


class JoinBevelFace(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    cluster_id: str
    position_bp: int
    angle_deg: float = Field(ge=0, lt=90)
    direction_deg: float
    trim_end: Literal['start', 'end']


class JoinBridgeOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    method: Literal['flexible', 'end_to_end', 'corner'] = 'flexible'
    max_trim_bp: int = Field(default=8, ge=0, le=32, strict=True)
    max_extend_bp: int = Field(default=8, ge=0, le=32, strict=True)
    min_bridge_nt: int = Field(default=3, ge=0, le=64, strict=True)
    max_bridge_nt: int = Field(default=64, ge=0, le=64, strict=True)
    bevel_faces: list[JoinBevelFace] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def method_defaults(cls, values):
        if isinstance(values, dict) and values.get('method') == 'corner':
            return {'min_bridge_nt': 0, 'max_bridge_nt': 8, **values}
        return values

    @model_validator(mode="after")
    def ordered_bounds(self):
        if self.min_bridge_nt > self.max_bridge_nt:
            raise ValueError("Minimum bridge length must not exceed maximum bridge length.")
        return self


def flexible_bridge_length(span_nm, *, minimum=3, maximum=64, extra=0):
    """Preserve Join's existing slack rule; never shorten below required reach."""
    required = max(3, math.ceil(span_nm * 1.15 / SSDNA_RISE_PER_BASE_NM))
    length = max(minimum, required + extra)
    if length > maximum:
        raise ValueError(f"Connector needs {length} nucleotides; maximum bridge length is {maximum}.")
    return length
