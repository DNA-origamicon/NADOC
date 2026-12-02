"""Bounded terminal edits and directed scaffold/staple end-to-end splices.

Topology changes only: native molecular placement and requested rigid poses are
unchanged. The discrete geometric objective is not a mechanical energy model.
"""

import copy
import heapq
import hashlib
import itertools

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

from backend.core.cluster_join import (
    _collision_beads, _connector_clearance, _geometry, _key, _ports,
    _slot_counter, join_preview_token,
)
from backend.core.cluster_join_free import _bridge, _endpoint
from backend.core.cluster_join_constraints import realize_join_constraints
from backend.core.topology_integrity import (
    domain_order_errors, occupancy_errors, junction_errors, half_slot, forced_edge,
)


def _complement(key):
    return key[0], key[1], 'REVERSE' if key[2] == 'FORWARD' else 'FORWARD'


def _terminal(design, key, role, scaffold):
    matches = []
    for strand in design.strands:
        if strand.is_reference or strand.is_scaffold != scaffold or not strand.domains:
            continue
        index = len(strand.domains) - 1 if role == 'from' else 0
        dm = strand.domains[index]
        bp = dm.end_bp if role == 'from' else dm.start_bp
        if _key(dm, bp) == key and not dm.overhang_id and not dm.binds_overhang_id:
            matches.append((strand.id, index, 'end_bp' if role == 'from' else 'start_bp'))
    if len(matches) != 1:
        raise ValueError('End-to-end requires open scaffold and complementary staple termini at the selected ends.')
    return matches[0]


def _choices(design, key, role, body, geo, slots):
    """Only edit two terminal domains; stop before nicks, junctions or annotations."""
    scaf = _terminal(design, key, role, True)
    comp = _complement(key)
    staple = _terminal(design, comp, 'to' if role == 'from' else 'from', False)
    owners = {s.id: s for s in design.strands}
    refs = [scaf, staple]
    outward = (1 if key[2] == 'FORWARD' else -1) * (1 if role == 'from' else -1)
    hid, old, _ = key
    helix = design.find_helix(hid)
    if any(e.strand_id in {scaf[0], staple[0]} for e in design.extensions):
        raise ValueError('Remove terminal extensions before end-to-end joining.')
    if any(o.helix_id == hid for o in design.overhangs):
        raise ValueError('End-to-end terminal edits do not support overhang-bearing helices.')
    protected = {k[1] for x in design.crossovers for k in (half_slot(x.half_a), half_slot(x.half_b)) if k[0] == hid}
    protected.update(k[1] for x in design.forced_ligations for k in forced_edge(x) if k[0] == hid)
    protected.update(mark.bp_index for mark in helix.loop_skips)
    for mark in design.flexible_segment_marks:
        strand = owners.get(mark.strand_id)
        if strand and strand.domains[mark.domain_index].helix_id == hid:
            protected.add(mark.bp_index)
    hidden = set(design.visibility_state.hidden_base_keys)
    choices = []
    for delta in range(-body.max_trim_bp, body.max_extend_bp + 1):
        new = old + outward * delta
        changed = set(range(min(old, new), max(old, new) + 1))
        if changed & protected or any(f'{hid}:{bp}:{direction}' in hidden for bp in changed for direction in ('FORWARD', 'REVERSE')):
            continue
        keys = [(hid, new, key[2]), (hid, new, comp[2])]
        if any(k not in geo for k in keys):
            continue
        valid = True
        for sid, index, field in refs:
            dm = owners[sid].domains[index]
            other = dm.start_bp if field == 'end_bp' else dm.end_bp
            # Keep at least two bases; never cross an internal domain boundary.
            if (new - other) * outward < 1:
                valid = False
            if delta > 0 and any((hid, bp, dm.direction.value) in slots for bp in changed - {old}):
                valid = False
        if valid:
            choices.append(dict(helix_id=hid, old_bp=old, new_bp=new, delta_bp=delta,
                                refs=refs, key=keys[0], complement=keys[1]))
    if not choices:
        raise ValueError('No terminal adjustment fits the bounds without crossing protected topology.')
    return choices


def _edit(design, changes):
    result = design.model_copy(deep=True)
    strands = {s.id: s for s in result.strands}
    for change in changes:
        for sid, index, field in change['refs']:
            if change['delta_bp']:
                strand = strands[sid]
                setattr(strand.domains[index], field, change['new_bp'])
                strand.sequence = None
                strand.custom_scaffold_length = None
                strand.routing_seed = []
    return result


def _posed_beads(result, base_beads, geo):
    slots = _slot_counter(result)
    beads = [(key, point) for key, point in base_beads if key[:3] in slots]
    existing = {key[:3] for key, _ in beads}
    beads.extend((key + (0,), geo[key][0]) for key in slots.keys() - existing)
    return beads


def _clearance(beads, moving_ids):
    fixed = [v for key, v in beads if key[0] not in moving_ids]
    moved = [v for key, v in beads if key[0] in moving_ids]
    value = float(cKDTree(fixed).query(moved)[0].min()) if fixed and moved else None
    if value is not None and value < .65:
        raise ValueError('Adjusted terminal duplexes clash; change the pose or terminal bounds.')
    return value


def _leg_options(design, a, b, body, geo, slots):
    options = []
    bounds = dict(minimum=body.min_bridge_nt, maximum=body.max_bridge_nt)
    for left, right in itertools.product(_choices(design, a, 'from', body, geo, slots),
                                         _choices(design, b, 'to', body, geo, slots)):
        try:
            scaf = _bridge(left['key'], right['key'], geo, **bounds)
            staple = _bridge(right['complement'], left['complement'], geo, **bounds)
        except ValueError:
            continue
        # Both backbone separations matter. Penalize edits only as a tie-break;
        # the helix phase is evaluated at each integer candidate, never changed.
        score = sum(x['span_nm'] ** 2 for x in (scaf, staple))
        edits = abs(left['delta_bp']) + abs(right['delta_bp'])
        options.append((score, edits, left, right, scaf, staple))
    return sorted(options, key=lambda x: (x[0], x[1], x[2]['new_bp'], x[3]['new_bp']))


def _solve_pair(posed, p, q, body, geo, slots, beads, moving_ids, seed):
    if p['kind'] != 'end' or q['kind'] != 'end':
        raise ValueError('End-to-end accepts end faces; use Flexible bridges for end-to-side joins.')
    legs = [_leg_options(posed, _endpoint(p, 'from'), _endpoint(q, 'to'), body, geo, slots),
            _leg_options(posed, _endpoint(q, 'from'), _endpoint(p, 'to'), body, geo, slots)]
    if not all(legs):
        raise ValueError('No terminal lengths meet the per-bridge nucleotide bounds.')
    # Best-first product search avoids allocating the potentially huge Cartesian
    # product. A finite work bound is reported as exhaustion, not infeasibility.
    queue, seen = [], {(0, 0)}
    def push(i, j):
        x, y = legs[0][i], legs[1][j]
        heapq.heappush(queue, (x[0] + y[0], x[1] + y[1], i, j))
    push(0, 0)
    for _ in range(256):
        if not queue:
            break
        score, _, i, j = heapq.heappop(queue)
        x, y = legs[0][i], legs[1][j]
        changes = [x[2], x[3], y[2], y[3]]
        if len({c['helix_id'] for c in changes}) != 4:
            raise ValueError('End-to-end requires four distinct terminal helices per connection pair.')
        candidate = _edit(posed, changes)
        candidate_beads = _posed_beads(candidate, beads, geo)
        pair_id = hashlib.sha256((p['id'] + q['id']).encode()).hexdigest()[:12]
        bridges = [{**b, 'helix_id': f'join_end_{seed}_{pair_id}_{leg}',
                    'strand_kind': 'scaffold' if leg < 2 else 'staple'}
                   for leg, b in enumerate([x[4], y[4], x[5], y[5]])]
        try:
            _clearance(candidate_beads, moving_ids)
            _connector_clearance(bridges, candidate_beads)
            # Native flexible placement can differ from its seed polyline.
            # Check the real scaffold splice before admitting staple bridges.
            routed = realize_join_constraints(candidate, constraint_ids=set(), bridges=bridges[:2])
            realize_join_constraints(routed, constraint_ids=set(), bridges=bridges[2:], is_scaffold=False)
            return changes, bridges, score
        except ValueError:
            pass
        for index in ((i + 1, j), (i, j + 1)):
            if index not in seen and index[0] < len(legs[0]) and index[1] < len(legs[1]):
                seen.add(index)
                push(*index)
    if queue:
        raise ValueError('Terminal search exhausted 256 joint candidates; narrow the bounds or change the pose.')
    raise ValueError('No clash-free terminal adjustment fits these bounds and pose.')


def propose_end_to_end(design, posed, body, *, selected_ports=None, identity_seed=None):
    from backend.core.cluster_join_matching import maximum_connections
    from backend.core.cluster_join import _scope_reason

    clusters = {c.id: c for c in design.cluster_transforms}
    moving_ids = set(clusters[body.moving_cluster_id].helix_ids)
    native_geo, geo = _geometry(design), _geometry(posed)
    slots, beads = _slot_counter(posed), _collision_beads(posed)
    moving_ports = [selected_ports[1]] if selected_ports else _ports(
        design, clusters[body.moving_cluster_id], native_geo, bevel_faces=body.bevel_faces)
    rot = Rotation.from_quat(body.world_rotation).as_matrix()
    translation = np.asarray(body.world_translation)
    token = join_preview_token(design, body)
    seed = identity_seed or token[:14]
    candidates, solutions, failures = [], [], []
    for cluster in design.cluster_transforms:
        if cluster.id == body.moving_cluster_id or (body.fixed_cluster_id and cluster.id != body.fixed_cluster_id) or _scope_reason(design, cluster):
            continue
        fixed_ports = [selected_ports[0]] if selected_ports else _ports(design, cluster, native_geo, bevel_faces=body.bevel_faces)
        for p, q in itertools.product(fixed_ports, moving_ports):
            if p['kind'] != 'end' or q['kind'] != 'end':
                continue
            delta = rot @ np.asarray(q['position']) + translation - p['position']
            distance = float(np.linalg.norm(delta))
            normal = rot @ q['normal']
            if distance > body.reach_nm or distance < .3 or np.dot(p['normal'], normal) > -.25:
                continue
            if np.dot(delta / distance, p['normal']) < .15 or np.dot(delta / distance, normal) > -.15:
                continue
            try:
                changes, bridges, score = _solve_pair(posed, p, q, body, geo, slots, beads, moving_ids, seed)
            except ValueError as exc:
                failures.append(str(exc))
                continue
            # Reserve original terminal helices across alternatives even when
            # proposed bp indices differ; no two edits may own the same helix.
            p, q = copy.deepcopy(p), copy.deepcopy(q)
            for port in (p, q):
                port['_exclusive_helix_ids'] = [port['from']['helix_id'], port['to']['helix_id']]
            candidates.append((p, q, score, bridges))
            solutions.append(changes)
    excluded_sets = []
    for _ in range(64):
        indices, _ = maximum_connections(candidates, excluded_sets=excluded_sets)
        if not indices:
            raise ValueError(failures[0] if failures else 'No facing open end pairs within reach; select cut ends or change the pose.')
        changes = [c for index in indices for c in solutions[index]]
        result = _edit(posed, changes)
        changed_beads = _posed_beads(result, beads, geo)
        bridges = [bridge for index in indices for bridge in candidates[index][3]]
        try:
            clearance = _clearance(changed_beads, moving_ids)
            connector_clearance = _connector_clearance(bridges, changed_beads)
            errors = domain_order_errors(result) + occupancy_errors(result) + junction_errors(result)
            if errors:
                raise ValueError('Terminal adjustment failed topology validation: ' + '; '.join(errors[:3]))
            edited_slots = _slot_counter(result)
            result = realize_join_constraints(result, constraint_ids=set(), bridges=[b for b in bridges if b['strand_kind'] == 'scaffold'])
            result = realize_join_constraints(result, constraint_ids=set(), bridges=[b for b in bridges if b['strand_kind'] == 'staple'], is_scaffold=False)
            break
        except ValueError as exc:
            # Individually clear seed curves need not remain clear when native
            # flexible placement resolves several simultaneous connections.
            # Exclude that combination and solve again, without weakening guards.
            failures.insert(0, str(exc))
            excluded_sets.append(indices)
    else:
        raise ValueError('End-to-end search exhausted 64 connection sets; narrow the selected faces.')
    after_slots = _slot_counter(result)
    if any(after_slots[k] != n for k, n in edited_slots.items()):
        raise ValueError('Local rerouting changed retained terminal occupancy.')
    before_slots = _slot_counter(design)
    added_terminal = sum((edited_slots - before_slots).values())
    removed_terminal = sum((before_slots - edited_slots).values())
    added_connector = sum(b['extra_bases'] for b in bridges)
    if sum(after_slots.values()) != sum(before_slots.values()) + added_terminal - removed_terminal + added_connector:
        raise ValueError('End-to-end nucleotide accounting failed.')
    delta = np.eye(4)
    delta[:3, :3], delta[:3, 3] = rot, translation
    moved = next(c for c in result.cluster_transforms if c.id == body.moving_cluster_id)
    return result, dict(valid=True, errors=[], mode='free', method='end_to_end',
        token=token, preview_token=token, design_id=design.id, revision=body.expected_revision,
        donor_world_delta=delta.flatten(order='F').tolist(), donor_helix_ids=moved.helix_ids,
        donor_transform=moved.model_dump(mode='json'), bridges=bridges,
        connection_count=len(indices), candidate_count=len(candidates),
        terminal_adjustments=[dict(helix_id=c['helix_id'], old_bp=c['old_bp'], new_bp=c['new_bp'],
            delta_bp=c['delta_bp'], points=[geo[(c['helix_id'], bp, c['key'][2])][1].tolist()
                for bp in range(min(c['old_bp'], c['new_bp']), max(c['old_bp'], c['new_bp']) + 1)]) for c in changes],
        added_terminal_nt=added_terminal, removed_terminal_nt=removed_terminal,
        added_connector_nt=added_connector, site_count_before=sum(before_slots.values()),
        site_count_after=sum(after_slots.values()), scaffold_count_before=len(design.scaffolds()),
        scaffold_count_after=len(result.scaffolds()), staple_bridge_count=len(indices) * 2,
        minimum_backbone_clearance_nm=clearance, minimum_connector_clearance_nm=connector_clearance,
        clearance_scope='Native backbone/connector bead checks (0.65/0.30 nm); not all-atom steric or mechanical validation.',
        warnings=['Terminal edits preserve the requested poses; the discrete distance search is not strain minimization.',
                  'Affected sequences are cleared. Assign sequences and validate the joined structure before folding.'],
        matching_method='Bounded integer terminal search, then maximum disjoint end connections.')
