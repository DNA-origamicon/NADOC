"""Beam angle in the crossbar frame. Distances along duplexes are in nm."""

from dataclasses import dataclass
import math
from scipy.spatial.transform import Rotation
from backend.core.phase_miter import PITCH, RISE


@dataclass(frozen=True)
class Flank:
    angle: float
    host: int
    stem: int
    host_residual: float
    stem_residual: float


@dataclass(frozen=True)
class Beam:
    angle: float
    sine: float
    cosine: float
    inset: float
    radius: float
    transverse: tuple[float, ...] = ()
    # Signed distance from the ideal hinge to the shared integer stock station.
    axial_offset: float = 0.0

    @classmethod
    def at(cls, angle, span, depth):
        theta = math.radians(angle)
        return cls(
            angle,
            math.sin(theta),
            0.0 if angle == 90 else math.cos(theta),
            (depth - 0.5) * PITCH,
            ((span + 1) / 2 - depth) * PITCH,
        )

    def tilt(self, lateral):
        return Rotation.from_rotvec(math.radians(90 - self.angle) * lateral).as_matrix()

    def shift(self, transverse):
        # Travel along the stem until a particular slice meets the hinge plane.
        return transverse * self.cosine / self.sine

    def station(self, transverse):
        return (transverse - self.inset * self.cosine) / self.sine

    def flank(self, side):
        host = -side * self.station(-side * self.radius)
        stem = self.shift(-side * self.radius)
        h, s = round(host / RISE), round(stem / RISE)
        return Flank(
            self.angle if side == 1 else 180 - self.angle,
            h,
            s,
            host - h * RISE,
            s * RISE - stem + self.axial_offset,
        )
