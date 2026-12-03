"""Display-only atom interpolation for remeshed NAMD movie samples."""
import numpy as np
from pydantic import BaseModel, ConfigDict, Field


class SurfaceSample(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    to: int = Field(ge=0)
    t: float = Field(ge=0, le=1)
    before: int | None = Field(default=None, ge=0)
    after: int | None = Field(default=None, ge=0)


def sample_atoms(extract, index, sample):
    """Same Catmull–Rom coordinates as atomistic playback; inputs stay immutable."""
    first = extract(index)
    if sample is None:
        return first
    spec = SurfaceSample.model_validate(sample)
    frames = {index: first}
    for i in (spec.to, spec.before, spec.after):
        if i is not None and i not in frames:
            frames[i] = extract(i)
    identities = [a["serial"] for a in first]
    if any([a["serial"] for a in frame] != identities for frame in frames.values()):
        raise ValueError("Surface interpolation requires matching atom identities")
    xyz = {i: np.array([[a[k] for k in ("x", "y", "z")] for a in atoms]) for i, atoms in frames.items()}
    start, end = xyz[index], xyz[spec.to]
    delta = end - start
    m0 = (end - xyz[spec.before]) * .5 if spec.before is not None else delta
    m1 = (xyz[spec.after] - start) * .5 if spec.after is not None else delta
    t = spec.t
    positions = ((2*t**3-3*t*t+1)*start + (t**3-2*t*t+t)*m0
                 + (-2*t**3+3*t*t)*end + (t**3-t*t)*m1).astype(np.float32)
    return [{**a, **dict(zip(("x", "y", "z"), map(float, pos)))} for a, pos in zip(first, positions)]
