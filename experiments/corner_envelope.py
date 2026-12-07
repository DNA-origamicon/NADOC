"""Diagnostic box-envelope continuation; no production fitter changes."""
import numpy as np

from backend.core import corner_closure_math as compiled
from backend.core.corner_seam_closure import ComponentClosure


def envelope(xyz, radii):
    """Fixed-frame box enclosing every atom sphere, in nm and nm^3."""
    xyz, radii = np.asarray(xyz), np.asarray(radii)
    lower = np.min(xyz-radii[:, None], axis=0)
    upper = np.max(xyz+radii[:, None], axis=0)
    return dict(lower=lower.tolist(), upper=upper.tolist(),
                volume_nm3=float(np.prod(upper-lower)))


def box_penalty(xyz, radii, lower, upper, weight):
    below = np.minimum(xyz-radii[:, None]-lower, 0.)
    above = np.maximum(xyz+radii[:, None]-upper, 0.)
    return (float(weight*np.sum(below*below+above*above)),
            2*weight*(below+above))


class EnvelopeClosure(ComponentClosure):
    def __init__(self, model, *, environment, lower, upper, radii, weight):
        super().__init__(model, environment=environment)
        self.lower, self.upper = np.asarray(lower), np.asarray(upper)
        self.radii = np.asarray(radii)
        self.weight = weight

    def objective(self, x):
        cost, derivative = super().objective(x)
        if not self.weight:
            return cost, derivative
        xyz, rotations = self.coordinates(x)
        extra, gradient = box_penalty(xyz, self.radii, self.lower, self.upper, self.weight)
        args = self.pose_args[0]
        # Use x as its own reference: project only the added Cartesian gradient,
        # without counting the native pose regularizer twice.
        _, projected = compiled.pose_gradient(x, x, *args[1:4], rotations,
                                              *args[4:], gradient, 2.)
        return cost+extra, derivative+projected
