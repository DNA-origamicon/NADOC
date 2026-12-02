"""Expose open scaffold termini on recorded Bevel faces without rerouting them."""

import hashlib
import json
import math

import numpy as np

from backend.core.corner_routing import occupied_duplex_spans


def recorded_bevel_faces(design):
    """Selection inputs copied into Join so replay does not depend on UI history."""
    from backend.core.join_options import JoinBevelFace
    cuts = {}
    for index, entry in enumerate(design.feature_log):
        if design.feature_log_cursor >= 0 and index > design.feature_log_cursor:
            break
        if entry.suppressed:
            continue
        for child in getattr(entry, 'children', [entry]):
            if not child.suppressed and getattr(child, 'op_kind', None) == 'bevel':
                params = child.params
                cuts[params['cluster_id'], params['trim_end']] = JoinBevelFace.model_validate(
                    {k: params[k] for k in JoinBevelFace.model_fields})
    return list(cuts.values())


def with_bevel_faces(design, body):
    return body if body.bevel_faces else body.model_copy(update={'bevel_faces': recorded_bevel_faces(design)})


def bevel_faces(design, cluster, selections=None):
    """Recover each cut's normal in the current rigid/deformed material frame."""
    from backend.api.corner_guide import _material_frame
    selections = recorded_bevel_faces(design) if selections is None else selections
    faces = {}
    for selection in selections:
        if selection.cluster_id != cluster.id:
            continue
        params = selection.model_dump()
        side = params['trim_end']
        helix = next((design.find_helix(h) for h in cluster.helix_ids
                      if design.find_helix(h) is not None), None)
        if helix is None:
            continue
        tangent, right, up = _material_frame(design, helix, params['position_bp'])
        angle, direction = map(math.radians, (params['angle_deg'], params['direction_deg']))
        normal = math.cos(angle) * tangent + math.sin(angle) * (
            math.cos(direction) * right + math.sin(direction) * up)
        faces[side] = normal * (1 if side == 'end' else -1)
    return faces


def open_bevel_ports(design, cluster, geo, selections=None):
    """Pair an exposed 3′ terminus with a neighbouring exposed 5′ terminus.

    This is a prospective end attachment, not an implicit within-bundle bond.
    Join exchanges the two bundles' directed endpoints through its normal
    recorded bridge operation. Existing scaffold edges are not synthesized.
    """
    faces = bevel_faces(design, cluster, selections)
    if not faces:
        return []
    ids = set(cluster.helix_ids)
    spans = occupied_duplex_spans(design.strands)
    hidden = set(design.visibility_state.hidden_base_keys)
    ends = {side: {'from': [], 'to': []} for side in faces}
    for strand in design.scaffolds():
        if strand.is_reference or not strand.domains:
            continue
        for role, dm, bp in [('from', strand.domains[-1], strand.domains[-1].end_bp),
                             ('to', strand.domains[0], strand.domains[0].start_bp)]:
            key = (dm.helix_id, bp, dm.direction.value)
            if dm.helix_id not in ids or key not in geo or dm.overhang_id or dm.binds_overhang_id:
                continue
            if f'{key[0]}:{bp}:{key[2]}' in hidden:
                continue
            helix = design.find_helix(dm.helix_id)
            if any(abs(mark.bp_index - bp) <= 2 for mark in helix.loop_skips):
                continue
            for side in faces:
                if bp == spans[dm.helix_id][int(side == 'end')]:
                    ends[side][role].append((strand, key))
    ports = []
    for side, roles in ends.items():
        for strand, a in roles['from']:
            for _, b in roles['to']:
                if a[0] == b[0] or a[2] == b[2]:
                    continue
                axis = geo[a][2]
                # Compare transverse spacing; bevels deliberately stagger bp.
                delta = geo[b][1] - geo[a][1]
                transverse = delta - np.dot(delta, axis) * axis
                if not .5 <= np.linalg.norm(transverse) <= 3.5:
                    continue
                digest = hashlib.sha256(json.dumps([cluster.id, strand.id, a, b]).encode()).hexdigest()[:20]
                def site(key):
                    return dict(helix_id=key[0], bp_index=key[1], direction=key[2])
                ports.append(dict(id='join-port-' + digest, cluster_id=cluster.id,
                    strand_id=strand.id, kind='end', position=((geo[a][0] + geo[b][0]) / 2).tolist(),
                    normal=faces[side].tolist(), axis=axis.tolist(),
                    **{'from': site(a), 'to': site(b)},
                    _open_end=True, _bevel_side=side))
    return ports
