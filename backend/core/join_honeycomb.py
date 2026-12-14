"""Honeycomb face frames and half-layer contracts, using native helix axes."""
import math

import numpy as np


def slice_count(depth):
    count = 2 * depth
    if isinstance(depth, bool) or not math.isfinite(count) or count != int(count) or count < 1:
        raise ValueError('Honeycomb corner depth advances in 0.5-layer increments.')
    return int(count)


def roll_degrees(body, lattice):
    degrees = body.rotation_deg if body.rotation_deg is not None else body.quarter_turns * 90
    step = 30 if lattice == 'HONEYCOMB' else 90
    if degrees % step or not 0 <= degrees < 360:
        raise ValueError(f'{lattice.title()} end rotation requires {step}° steps from 0° to {360-step}°.')
    return degrees


def matched_widths(hosts, stems, origins, width):
    a = sorted(float(origins[h] @ width) for h in hosts)
    b = sorted(float(origins[s] @ width) for s in stems)
    return len(a) == len(b) and np.allclose(a, b, atol=0.05, rtol=0)


def frame(design, cluster, *, include_footprints=False):
    from backend.core.cluster_join import _geometry, _scope_reason
    from backend.core.corner_routing import occupied_duplex_spans
    from backend.core.lattice import honeycomb_position

    reason = _scope_reason(design, cluster)
    if reason:
        raise ValueError(reason)
    spans = occupied_duplex_spans(s for s in design.strands if not s.is_reference)
    ids = cluster.helix_ids
    if not ids or any(h not in spans for h in ids):
        raise ValueError('Select a cluster with occupied duplexes on every helix.')
    helices = [design.find_helix(h) for h in ids]
    if any(h.grid_pos is None or h.loop_skips or h.native_residues for h in helices):
        raise ValueError('Select straight, unmodified honeycomb lattice beams.')
    lo, hi = max(spans[h][0] for h in ids), min(spans[h][1] for h in ids)
    if hi <= lo:
        raise ValueError('The beam needs a common occupied bp interval.')
    geo = _geometry(design, set(ids))
    points = np.array([geo[h, lo, 'FORWARD'][1] for h in ids])
    ends = np.array([geo[h, hi, 'FORWARD'][1] for h in ids])
    axis = np.mean(ends-points, axis=0) / (hi-lo)
    rise = np.linalg.norm(axis)
    axis /= rise
    xy = np.array([honeycomb_position(*h.grid_pos) for h in helices])
    fit = np.column_stack([np.ones(len(ids)), xy])
    narrow = np.linalg.matrix_rank(fit) != 3
    if narrow:
        if not include_footprints:
            raise ValueError('Face selection needs a two-dimensional honeycomb cross-section.')
        from scipy.spatial.transform import Rotation
        # A line of axes has no unique row normal. Recover it from the
        # native lattice and verify the pose against every occupied site.
        rotation = Rotation.from_quat(cluster.rotation).as_matrix()
        col, row = rotation[:, 0], rotation[:, 1]
        coeff = np.array([points[0] - xy[0, 0]*col - xy[0, 1]*row, col, row])
    else:
        coeff = np.linalg.lstsq(fit, points, rcond=None)[0]
    col, row = coeff[1], coeff[2]
    if (not np.allclose(fit @ coeff, points, atol=.01)
            or not np.allclose([np.linalg.norm(row), np.linalg.norm(col)], 1, atol=.01)
            or abs(row @ col) > 1e-5 or abs(row @ axis) > 1e-5 or abs(col @ axis) > 1e-5
            or not np.allclose(ends-points, (hi-lo)*rise*axis, atol=.01)):
        raise ValueError('Face selection requires straight native honeycomb beams.')
    row, col = row/np.linalg.norm(row), col/np.linalg.norm(col)
    center = points.mean(axis=0)
    # A tight supporting prism includes both 30° families. Degenerate facets
    # are omitted. The picker consumes these same vertices and normals.
    normals = np.array([[-math.cos(i*math.pi/6), math.sin(i*math.pi/6)] for i in range(12)])
    projected = np.column_stack([(points-center) @ row, (points-center) @ col])
    bounds = np.max(projected @ normals.T, axis=0) + 1.125
    vertices = []
    for i in range(12):
        for j in range(i+1, 12):
            matrix = normals[[i,j]]
            if abs(np.linalg.det(matrix)) < 1e-8:
                continue
            point = np.linalg.solve(matrix, bounds[[i,j]])
            if np.all(normals @ point <= bounds+1e-8) and not any(np.linalg.norm(point-p) < 1e-7 for p in vertices):
                vertices.append(point)
    vertices.sort(key=lambda p: math.atan2(p[1], p[0]))
    base = [center + p[0]*row + p[1]*col for p in vertices]
    faces = []
    for i, (n, distance) in enumerate(zip(normals, bounds)):
        edge = [p for p in vertices if abs(p @ n-distance) < 1e-7]
        if len(edge) < 2:
            continue
        normal = n[0]*row+n[1]*col
        faces.append(dict(id=f'hc-{i}', label=f'Side {i+1} · {i*30}°', kind='side',
                          normal=normal.tolist(), center=(center+axis*rise*(hi-lo)/2+normal*distance).tolist()))
    for name, sign, bp in [('start', -1, lo), ('end', 1, hi)]:
        faces.append(dict(id=name, kind='end', normal=(sign*axis).tolist(),
                          center=(center+axis*rise*(bp-lo)).tolist()))
    return dict(cluster=cluster, phase_only=narrow, axis=axis, row=row, column=col, center=center,
                rise=rise, lo=lo, hi=hi, faces=faces,
                selection_hull=dict(start=[p.tolist() for p in base], end=[(p+axis*rise*(hi-lo)).tolist() for p in base]),
                display_axes=[dict(helix_id=h, start=geo[h, spans[h][0], 'FORWARD'][1].tolist(),
                                   end=geo[h, spans[h][1], 'FORWARD'][1].tolist()) for h in ids])
