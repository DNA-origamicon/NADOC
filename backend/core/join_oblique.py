"""Coplanar Join frames and intersections, independent of molecular fitting."""
import numpy as np


def transverse_frame(u, v):
    cosine = float(u @ v)
    sine = np.linalg.norm(np.cross(u, v))
    if sine < 1e-6:
        raise ValueError('End to side requires intersecting, nonparallel beam axes.')
    return (v - cosine * u) / sine, (u - cosine * v) / sine, np.cross(u, v) / sine


def center(plan, host, stem_origin):
    origin, u, v = plan['origins'][host], plan['u'], plan['v']
    delta = stem_origin - origin
    if not plan.get('oblique'):
        return origin + u * (delta @ u)
    cosine = float(u @ v)
    if abs(delta @ plan['w']) > .05:
        raise ValueError('Corresponding Join helices must share an intersection plane.')
    station = (delta @ u - cosine * (delta @ v)) / (1 - cosine * cosine)
    return origin + u * station


def pair_center(plan, host, stem):
    return center(plan, host, plan['origins'][stem])


def corner_plane(plan, side):
    value = -side * plan['u'] - plan['v']
    return value / (np.linalg.norm(value) if plan.get('oblique') else np.sqrt(2))


def turn_angle(plan, side):
    # Incoming host tangent -> outgoing stem tangent. This is the canonical
    # donor's turn, which is supplementary to one of the two arm openings.
    return float(np.degrees(np.arccos(np.clip((-side * plan['u']) @ (-plan['v']), -1, 1))))


def candidate_key(pair):
    return f"{pair['host']}|{pair['stem']}|{pair['side']}"
