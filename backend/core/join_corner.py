"""Whole-face terminal continuity with Corner's explicit inline seam topology.

Correspondence is geometric and polarity constrained; existing internal routes
are retained. Native insert placement is reused without changing its provider.
"""
import hashlib
import heapq
import itertools
import math

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from backend.core.cluster_join import _geometry, _ports, _site, _slot_counter, _collision_beads, _connector_clearance, join_preview_token, _scope_reason
from backend.core.cluster_join_constraints import realize_join_constraints
from backend.core.corner_routing import occupied_duplex_spans
from backend.core.corner_junction_geometry import native_seam_candidate
from backend.core.constants import SSDNA_CONTOUR_PER_NT_NM
from backend.core.topology_integrity import forced_edge, half_slot
from backend.core.join_end_to_end import _choices, _edit, _posed_beads, _terminal, _complement


def face_termini(design, cluster, port, geo):
    if port['kind'] != 'end':
        raise ValueError('Corner-style Join needs two end faces; use Flexible bridges for end-to-side.')
    spans = occupied_duplex_spans(design.strands)
    side = port.get('_bevel_side')
    if side is None:
        key = port['from']
        span = spans[key['helix_id']]
        side = 'start' if key['bp_index'] == span[0] else 'end' if key['bp_index'] == span[1] else None
    if side is None:
        raise ValueError('Select an exposed terminal face.')
    ends = []
    for hid in cluster.helix_ids:
        if hid not in spans:
            continue
        bp = spans[hid][int(side == 'end')]
        hits = []
        for s in design.scaffolds():
            if s.is_reference or not s.domains:
                continue
            for role, dm, tip in [('from', s.domains[-1], s.domains[-1].end_bp),
                                  ('to', s.domains[0], s.domains[0].start_bp)]:
                if dm.helix_id == hid and tip == bp and not dm.overhang_id and not dm.binds_overhang_id:
                    hits.append(((hid, bp, dm.direction.value), role))
        if len(hits) != 1 or hits[0][0] not in geo:
            raise ValueError('Every duplex on the selected face needs one open scaffold terminus. Join before routing.')
        ends.append(hits[0])
    return sorted(ends)


def match_face(first, second, geo, normal, reach):
    """Unique bijection of exposed duplexes, never a partial best-effort join."""
    if not first or len(first) != len(second):
        raise ValueError('Corner-style Join requires equally populated end faces.')
    normal = np.asarray(normal)
    costs = np.full((len(first), len(second)), np.inf)
    for i, (a, role_a) in enumerate(first):
        for j, (b, role_b) in enumerate(second):
            delta = geo[b][1] - geo[a][1]
            if role_a == role_b or np.linalg.norm(delta) > reach:
                continue
            transverse = delta - np.dot(delta, normal) * normal
            costs[i, j] = float(np.dot(transverse, transverse))
    try:
        rows, cols = linear_sum_assignment(costs)
    except ValueError as exc:
        raise ValueError('The faces have no complete polarity-compatible correspondence within reach.') from exc
    best = float(costs[rows, cols].sum())
    # Equal-cost alternatives mean the pose does not determine correspondence.
    for i, j in zip(rows, cols):
        alternative = costs.copy()
        alternative[i, j] = np.inf
        try:
            r, c = linear_sum_assignment(alternative)
        except ValueError:
            continue
        if abs(float(alternative[r, c].sum()) - best) < 1e-8:
            raise ValueError('Face correspondence is ambiguous; adjust the roll or select another face.')
    return [(first[i][0], second[j][0]) if first[i][1] == 'from'
            else (second[j][0], first[i][0]) for i, j in zip(rows, cols)]


def shortest_seam(a, b, geo, minimum, maximum):
    def endpoint(key):
        return dict(backbone_position=geo[key][0].tolist(), axis_tangent=geo[key][2].tolist(), direction=key[2])
    span = float(np.linalg.norm(geo[b][0] - geo[a][0]))
    # n inserted residues give n+1 backbone intervals; no automatic slack.
    lower = max(minimum, math.ceil(span / SSDNA_CONTOUR_PER_NT_NM) - 1, 0)
    for n in range(lower, maximum + 1):
        candidate = native_seam_candidate(endpoint(a), endpoint(b), 'N' * n)
        if candidate.max_backbone_length_nm <= SSDNA_CONTOUR_PER_NT_NM:
            return dict(seam=True, **{'from': _site(a), 'to': _site(b)},
                        points=[geo[a][0].tolist(), *candidate.insert_backbone_positions, geo[b][0].tolist()],
                        span_nm=span, extra_bases=n)
    raise ValueError('No native seam insert fits the nucleotide bounds.')


def check_terminal_routes(design, pairs):
    """Do not nick a closed contour merely to make a face join succeed."""
    for scaffold in (True, False):
        edges = {}
        for a, b in pairs:
            if not scaffold:
                a, b = _complement(b), _complement(a)
            source = _terminal(design, a, 'from', scaffold)[0]
            target = _terminal(design, b, 'to', scaffold)[0]
            if source in edges or target in edges.values():
                raise ValueError('Face correspondence reuses a terminal strand endpoint.')
            edges[source] = target
        for root in edges:
            seen = set()
            while root in edges:
                if root in seen:
                    raise ValueError('Terminal Join would create a closed strand cycle; choose other termini.')
                seen.add(root)
                root = edges[root]


def _options(posed, a, b, body, geo, slots):
    options = []
    for left, right in itertools.product(_choices(posed, a, 'from', body, geo, slots),
                                         _choices(posed, b, 'to', body, geo, slots)):
        try:
            scaf = shortest_seam(left['key'], right['key'], geo, body.min_bridge_nt, body.max_bridge_nt)
            staple = shortest_seam(right['complement'], left['complement'], geo, body.min_bridge_nt, body.max_bridge_nt)
        except ValueError:
            continue
        score = (scaf['extra_bases'] + staple['extra_bases'],
                 abs(left['delta_bp']) + abs(right['delta_bp']),
                 scaf['span_nm'] ** 2 + staple['span_nm'] ** 2)
        options.append((score, left, right, scaf, staple))
    if not options:
        raise ValueError('No terminal adjustment spans every scaffold/staple seam within the nucleotide bounds.')
    return sorted(options, key=lambda x: (*x[0], x[1]['new_bp'], x[2]['new_bp']))


def _face_clearance(beads, moving_ids, bridges):
    """Exclude intended direct covalent neighbors from inter-bundle clashes."""
    fixed = [(key, point) for key, point in beads if key[0] not in moving_ids]
    moving = [(key, point) for key, point in beads if key[0] in moving_ids]
    if not fixed or not moving:
        return None
    bonded = set()
    for bridge in bridges:
        if bridge['extra_bases'] == 0:
            endpoints = [tuple(bridge[side][k] for k in ('helix_id', 'bp_index', 'direction')) + (0,)
                         for side in ('from', 'to')]
            bonded.add(frozenset(endpoints))
    distances, indices = cKDTree([p for _, p in fixed]).query([p for _, p in moving], k=min(2, len(fixed)))
    minimum = float('inf')
    for (key, _), ds, js in zip(moving, distances, indices):
        for distance, j in zip(np.atleast_1d(ds), np.atleast_1d(js)):
            if frozenset((key, fixed[int(j)][0])) not in bonded:
                minimum = min(minimum, float(distance))
    if minimum < .65:
        raise ValueError('Adjusted terminal duplexes clash; change the pose or terminal bounds.')
    return minimum if math.isfinite(minimum) else None


def _join_faces(design, posed, body, p, q, seed):
    clusters = {c.id: c for c in design.cluster_transforms}
    rotation = Rotation.from_quat(body.world_rotation).as_matrix()
    if np.dot(p['normal'], rotation @ np.asarray(q['normal'])) > -.25:
        raise ValueError('Selected end faces must face one another.')
    geo = _geometry(posed)
    first = face_termini(posed, clusters[p['cluster_id']], p, geo)
    second = face_termini(posed, clusters[q['cluster_id']], q, geo)
    pairs = match_face(first, second, geo, p['normal'], body.reach_nm)
    check_terminal_routes(posed, pairs)
    slots, beads = _slot_counter(posed), _collision_beads(posed)
    moving_ids = set(clusters[q['cluster_id']].helix_ids)
    options = [_options(posed, a, b, body, geo, slots) for a, b in pairs]
    queue, seen, proposals, seam_cache = [], set(), {}, {}
    # With a stationary, unedited pair, pre-existing joints to third
    # clusters are unchanged. Check the two faces against each other and
    # still screen every new connector against the entire design below.
    face_ids = moving_ids | set(clusters[p['cluster_id']].helix_ids)
    stationary = posed is design and body.max_trim_bp == body.max_extend_bp == 0
    face_beads = [b for b in beads if b[0][0] in face_ids] if stationary else None

    def push(indices):
        chosen, canonical = [], []
        for i, (j, scaf_min, staple_min) in enumerate(indices):
            row = options[i][j]
            bridges = []
            try:
                for bridge, minimum in zip(row[3:], (scaf_min, staple_min)):
                    if minimum <= bridge['extra_bases']:
                        candidate = bridge
                    else:
                        a = tuple(bridge['from'][k] for k in ('helix_id', 'bp_index', 'direction'))
                        b = tuple(bridge['to'][k] for k in ('helix_id', 'bp_index', 'direction'))
                        key = (a, b, minimum)
                        if key not in seam_cache:
                            seam_cache[key] = shortest_seam(a, b, geo, minimum, body.max_bridge_nt)
                        candidate = seam_cache[key]
                    bridges.append(candidate)
            except ValueError:
                return
            canonical.append((j, bridges[0]['extra_bases'], bridges[1]['extra_bases']))
            chosen.append((row[0], row[1], row[2], *bridges))
        key = tuple(canonical)
        if key in seen:
            return
        seen.add(key)
        score = (sum(b['extra_bases'] for row in chosen for b in row[3:]),
                 sum(row[0][1] for row in chosen), sum(row[0][2] for row in chosen))
        proposals[key] = chosen
        heapq.heappush(queue, (score, key))
    push(((0, 0, 0),) * len(options))
    solved = False
    last_error = None
    for _ in range(256):
        if not queue:
            break
        _, indices = heapq.heappop(queue)
        chosen = proposals.pop(indices)
        changes = [c for row in chosen for c in row[1:3]]
        result = _edit(posed, changes)
        bridges = []
        for row in chosen:
            for kind, bridge in zip(('scaffold', 'staple'), row[3:]):
                digest = hashlib.sha256(repr((bridge['from'], bridge['to'])).encode()).hexdigest()[:24]
                bridges.append({**bridge, 'helix_id': f'join_{seed}:face-seam:{digest}', 'strand_kind': kind})
        try:
            adjusted = _posed_beads(result, beads, geo)
            clearance = _face_clearance(face_beads if stationary else adjusted, moving_ids, bridges)
            connector_clearance = _connector_clearance(bridges, adjusted)
            for scaffold in (True, False):
                result = realize_join_constraints(result, constraint_ids=set(),
                    bridges=[b for b in bridges if (b['strand_kind'] == 'scaffold') == scaffold], is_scaffold=scaffold)
            solved = True
            break
        except ValueError as exc:
            last_error = str(exc)
            for i, (j, ns, nt) in enumerate(indices):
                variants = [(j, ns + 1, nt), (j, ns, nt + 1)]
                if j + 1 < len(options[i]):
                    variants.append((j + 1, 0, 0))
                for variant in variants:
                    nxt = list(indices)
                    nxt[i] = variant
                    push(tuple(nxt))
    else:
        raise ValueError(f'Face search exhausted 256 candidates; narrow terminal bounds or adjust the pose. {last_error}')
    if not solved:
        raise ValueError(f'No clear whole-face join fits the requested pose and bounds. {last_error}')
    before, after = _slot_counter(design), _slot_counter(result)
    edited = _slot_counter(_edit(posed, changes))
    if after != edited:
        raise ValueError('Face rerouting changed retained nucleotide occupancy.')
    added, removed = sum((edited - before).values()), sum((before - edited).values())
    inserted = sum(b['extra_bases'] for b in bridges)
    before_nt, after_nt = sum(before.values()) + _inline_count(design), sum(after.values()) + _inline_count(result)
    if after_nt != before_nt + added - removed + inserted:
        raise ValueError('Whole-face Join nucleotide accounting failed.')
    delta = np.eye(4)
    delta[:3, :3] = Rotation.from_quat(body.world_rotation).as_matrix()
    delta[:3, 3] = body.world_translation
    moved = next(c for c in result.cluster_transforms if c.id == body.moving_cluster_id)
    token = join_preview_token(design, body)
    return result, dict(valid=True, errors=[], method='corner', mode='free', token=token, preview_token=token,
        design_id=design.id, revision=body.expected_revision, bridges=bridges,
        donor_world_delta=delta.flatten(order='F').tolist(), donor_helix_ids=moved.helix_ids,
        donor_transform=moved.model_dump(mode='json'), connection_count=len(pairs), candidate_count=1,
        staple_bridge_count=len(pairs), added_terminal_nt=added, removed_terminal_nt=removed,
        added_connector_nt=inserted, site_count_before=before_nt, site_count_after=after_nt,
        scaffold_count_before=len(design.scaffolds()), scaffold_count_after=len(result.scaffolds()),
        minimum_backbone_clearance_nm=clearance, minimum_connector_clearance_nm=connector_clearance if math.isfinite(connector_clearance) else None,
        terminal_adjustments=[dict(helix_id=c['helix_id'], old_bp=c['old_bp'], new_bp=c['new_bp'], delta_bp=c['delta_bp'],
            points=[geo[(c['helix_id'], bp, c['key'][2])][1].tolist()
                    for bp in range(min(c['old_bp'], c['new_bp']), max(c['old_bp'], c['new_bp']) + 1)]) for c in changes],
        warnings=['Whole-face scaffold continuity and compatible terminal staples fused. Affected sequences cleared.',
                  'Native seam screening is not mechanical or all-atom validation.'],
        matching_method='Whole-face polarity correspondence; minimum inserted nt, then minimum terminal edits.')


def _inline_count(design):
    edges = {frozenset(((a.helix_id, a.end_bp, a.direction.value),
                       (b.helix_id, b.start_bp, b.direction.value)))
             for strand in design.strands if not strand.is_reference
             for a, b in zip(strand.domains, strand.domains[1:])}
    return sum(len(link.extra_bases or '') for link in design.forced_ligations
               if frozenset(forced_edge(link)) in edges) + sum(
        len(link.extra_bases or '') for link in design.crossovers
        if frozenset((half_slot(link.half_a), half_slot(link.half_b))) in edges)


def propose_corner_join(design, posed, body, *, selected_ports=None, identity_seed=None):
    seed = identity_seed or join_preview_token(design, body)[:14]
    if selected_ports:
        return _join_faces(design, posed, body, *selected_ports, seed)
    # Free movement still selects complete faces. Multiple feasible faces need
    # explicit selection; never silently choose a partially connected interface.
    clusters = {c.id: c for c in design.cluster_transforms}
    geo = _geometry(design)
    moving = _ports(design, clusters[body.moving_cluster_id], geo, bevel_faces=body.bevel_faces)
    found, failures, seen = [], [], set()
    for cluster in design.cluster_transforms:
        if cluster.id == body.moving_cluster_id or (body.fixed_cluster_id and cluster.id != body.fixed_cluster_id) or _scope_reason(design, cluster):
            continue
        for p, q in itertools.product(_ports(design, cluster, geo, bevel_faces=body.bevel_faces), moving):
            face = (cluster.id, p.get('_bevel_side') or np.dot(p['normal'], p['axis']) > 0,
                    q.get('_bevel_side') or np.dot(q['normal'], q['axis']) > 0)
            if face in seen or p['kind'] != 'end' or q['kind'] != 'end':
                continue
            seen.add(face)
            try:
                found.append(_join_faces(design, posed, body, p, q, seed))
            except ValueError as exc:
                failures.append(str(exc))
    if len(found) != 1:
        raise ValueError('Multiple compatible faces; select a fixed end face.' if found else
                         (failures[0] if failures else 'No complete open end faces within reach.'))
    return found[0]
