"""Connect residual T components with native local lattice crossovers.

Uses the same nick/ligate/record operation as clicking a crossover in Pathview;
ordinary lattice connections never become forced ligations.
"""

import uuid
from backend.core.sequences import domain_bp_range


def components(design, ids):
    adjacency = {}
    for strand in design.strands:
        if strand.is_reference:
            continue
        path = [
            (d.helix_id, bp, d.direction.value)
            for d in strand.domains
            for bp in domain_bp_range(d)
            if d.helix_id in ids
        ]
        for key in path:
            adjacency.setdefault(key, set())
        for a, b in zip(path, path[1:]):
            adjacency[a].add(b)
            adjacency[b].add(a)
    for key in adjacency:
        complement = (key[0], key[1], "REVERSE" if key[2] == "FORWARD" else "FORWARD")
        if complement in adjacency:
            adjacency[key].add(complement)
    membership = {}
    count = 0
    for root in sorted(adjacency):
        if root in membership:
            continue
        pending = [root]
        while pending:
            key = pending.pop()
            if key not in membership:
                membership[key] = count
                # Each nucleotide has only a few neighbours. Subtracting a
                # dict_keys view builds a set of the entire visited graph at
                # every step; test the neighbours directly instead.
                pending.extend(neighbor for neighbor in adjacency[key]
                               if neighbor not in membership)
        count += 1
    return count, membership


def reinforce_t(design, plan, bridges, seed):
    from fastapi import HTTPException
    from backend.api.part_proof_commands import execute
    from backend.core.crossover_positions import (
        all_valid_crossover_sites,
        _SQ_BOW_RIGHT,
        _HC_BOW_RIGHT,
    )
    from backend.core.models import Direction
    from backend.core.seamed_router import _nick_bp
    from backend.core.cluster_join import _geometry

    period = 21 if plan.get('honeycomb') else 32
    bow = _HC_BOW_RIGHT if plan.get('honeycomb') else _SQ_BOW_RIGHT
    ids = set(plan["host"].helix_ids) | set(plan["stem"].helix_ids)
    owner = {h: c.id for c in (plan["host"], plan["stem"]) for h in c.helix_ids}
    geo = _geometry(design, ids)
    anchors = {h: [] for h in ids}
    protected = set()
    for bridge in bridges:
        for side in ("from", "to"):
            e = bridge[side]
            anchors[e["helix_id"]].append(e["bp_index"])
            protected.update(
                (e["helix_id"], bp)
                for bp in range(e["bp_index"] - 3, e["bp_index"] + 4)
            )
    # Continuous upper crossbar layers also need reinforcement near the stem.
    stem_mid = sum(
        float(plan["origins"][h] @ plan["u"]) for h in plan["stem"].helix_ids
    ) / len(plan["stem"].helix_ids)
    for h in plan["host"].helix_ids:
        if not anchors[h]:
            keys = [k for k in geo if k[0] == h and k[2] == "FORWARD"]
            station = stem_mid
            if plan.get('oblique'):
                import numpy as np
                from backend.core.join_oblique import center
                stem_origin = np.mean([plan['origins'][s] for s in plan['stem'].helix_ids], axis=0)
                stem_origin += plan['w'] * ((plan['origins'][h] - stem_origin) @ plan['w'])
                station = float(center(plan, h, stem_origin) @ plan['u'])
            anchors[h] = [
                min(keys, key=lambda k: abs(geo[k][1] @ plan["u"] - station))[1]
            ]
    candidates = []
    helices = {h.id: h for h in design.helices}
    for site in all_valid_crossover_sites(design):
        a, b, bp = site["helix_a_id"], site["helix_b_id"], site["index"]
        if a not in ids or b not in ids or a >= b or owner[a] != owner[b]:
            continue
        if (a, bp) in protected or (b, bp) in protected:
            continue
        distance = max(min(abs(bp - x) for x in anchors[h]) for h in (a, b))
        # Oblique cuts can separate legal sites by more than one square repeat.
        # Exhaust nearby sites first, then allow one additional repeat. The
        # distance ordering preserves every already-connected construction.
        if distance > (2 * period if plan.get('oblique') else period):
            continue
        da = "REVERSE" if sum(helices[a].grid_pos) % 2 == 0 else "FORWARD"
        db = "REVERSE" if sum(helices[b].grid_pos) % 2 == 0 else "FORWARD"
        candidates.append((distance, a, b, bp, da, db))
    current, steps = design, []
    count, membership = components(current, ids)
    for _, a, b, bp, da, db in sorted(candidates):
        if count == 1:
            break
        ka, kb = (a, bp, da), (b, bp, db)
        if (
            ka not in membership
            or kb not in membership
            or membership[ka] == membership[kb]
        ):
            continue
        params = dict(
            crossover_id=str(uuid.uuid5(uuid.NAMESPACE_URL, repr((seed, a, b, bp)))),
            half_a=dict(helix_id=a, index=bp, strand=da),
            half_b=dict(helix_id=b, index=bp, strand=db),
            nick_bp_a=_nick_bp(bp, Direction(da), period, bow),
            nick_bp_b=_nick_bp(bp, Direction(db), period, bow),
            process_id="corner_t_local",
            _proof_version=1,
        )
        try:
            candidate = execute("crossover-place", current, params)
        except (ValueError, HTTPException):
            continue
        new_count, new_membership = components(candidate, ids)
        if new_count >= count:
            continue
        current, count, membership = candidate, new_count, new_membership
        steps.append(dict(kind="crossover-place", params=params))
    if count != 1:
        raise ValueError(
            "No complete local T route fits the available lattice crossover sites. Move the junction or reduce corner depth."
        )
    return current, steps
