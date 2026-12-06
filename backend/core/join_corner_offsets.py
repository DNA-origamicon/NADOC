"""Library-first T corner cuts. Fitted atom coordinates are never imported.

Local continuous intersections select candidates from solved 1HB constructions.
Fractional intersections retain their value; integer retained sites are chosen
outward, then checked against native rigid atoms. Whole-join validation is still
required. The immutable versioned table makes native command replay portable.
"""
from collections import defaultdict
from functools import lru_cache
import gzip
import hashlib
import json
import math
from pathlib import Path

import numpy as np


@lru_cache(maxsize=1)
def table():
    root = Path(__file__).resolve().parents[1] / 'library/corner_tables/join-offsets-v1'
    manifest = json.loads((root / 'manifest.json').read_text())
    raw = (root / 'entries.json.gz').read_bytes()
    if manifest['version'] != 1 or hashlib.sha256(raw).hexdigest() != manifest['entries_sha256']:
        raise ValueError('Join canonical construction table is missing or changed.')
    groups = defaultdict(list)
    for row in json.loads(gzip.decompress(raw)):
        keys = tuple(map(tuple, row['anchor_keys']))
        groups[tuple(row['offsets']), tuple(row['insert_counts']), keys].append(row)
    result = []
    for (offsets, counts, keys), rows in groups.items():
        xyz = np.array([r['anchor'] for r in rows])
        xyz -= xyz.mean(axis=1, keepdims=True)
        xyz.flags.writeable = False
        result.append((offsets, counts, keys, rows, xyz))
    return tuple(result), manifest['entries_sha256']


def intersection(geo, hid, span, center, normal):
    lo, hi = span
    a, b = (geo[hid, bp, 'FORWARD'][1] for bp in (lo, hi))
    denominator = float((b - a) @ normal)
    if abs(denominator) < 1e-10:
        raise ValueError('A Join helix lies parallel to its local corner plane.')
    station = lo + (hi - lo) * float((center - a) @ normal) / denominator
    if not lo < station < hi:
        raise ValueError('The local corner intersection needs material on both sides.')
    return station


class SolvedCornerOffsets:
    def __init__(self, model):
        self.residues = defaultdict(list)
        for atom in model.atoms:
            if not atom.crossover_id and not atom.extension_id and not atom.copy_k:
                self.residues[atom.helix_id, atom.bp_index, atom.direction].append(atom)
        self.groups, self.digest = table()

    def anchors(self, h, hb, hs, s, sb, ss):
        rows = []
        for side, hid, bp, sign in ((0, h, hb, hs), (1, s, sb, ss)):
            for direction in ('FORWARD', 'REVERSE'):
                actual = direction if sign > 0 else ('REVERSE' if direction == 'FORWARD' else 'FORWARD')
                three_prime = (side == 0) == (direction == 'FORWARD')
                movable = {"O3'"} if three_prime else {'P', 'OP1', 'OP2', "O5'"}
                for atom in self.residues[hid, bp, actual]:
                    if atom.name not in movable:
                        rows.append(((side, direction, atom.residue, atom.name), (atom.x, atom.y, atom.z)))
        rows.sort()
        return tuple(k for k, _ in rows), np.array([v for _, v in rows])

    def select(self, pair, plan, geo, support, maximum):
        h, s, side, center = (pair[k] for k in ('host', 'stem', 'side', 'center'))
        normal = (-side * plan['u'] - plan['v']) / np.sqrt(2)
        hi = intersection(geo, h, plan['spans'][h], center, normal)
        si = intersection(geo, s, plan['spans'][s], center, normal)
        hs = -side
        ss = -1 if geo[s, plan['spans'][s][0], 'FORWARD'][2] @ plan['v'] > 0 else 1
        # Conservative adjacent whole-base reference stations, not rounded
        # exact lookup keys. Preserve continuous intersections in the receipt.
        href = math.floor(hs * hi + 1e-9)
        sref = math.ceil(ss * si - 1e-9)
        hsupport, ssupport = support(h, center, normal, 1), support(s, center, normal, -1)
        best = None
        clouds = {}
        contour = {}
        rejected = defaultdict(int)
        examples = {}
        def reject(reason, offsets, counts, **details):
            rejected[reason] += 1
            if 'maximum_violation_nm' in details and not np.isfinite(details['maximum_violation_nm']):
                details.update(maximum_violation_nm=None, missing_support=True)
            examples.setdefault(reason, dict(offsets=list(offsets), insert_counts=list(counts), **details))
        for offsets, counts, keys, rows, source in self.groups:
            if max(counts) > maximum:
                reject('insertion-limit', offsets, counts)
                continue
            hb, sb = hs * (href + offsets[0]), ss * (sref + offsets[1])
            hlo, hhi = plan['spans'][h]; slo, shi = plan['spans'][s]
            hr = (hlo, hb) if hs > 0 else (hb, hhi)
            sr = (sb, shi) if ss > 0 else (slo, sb)
            if not (hlo <= hb <= hhi and slo <= sb <= shi and
                    hr[1] - hr[0] >= 3 and sr[1] - sr[0] >= 3):
                reject('insufficient-retained-material', offsets, counts, tips_bp=[hb, sb])
                continue
            # Reject unsafe table proposals; never retreat their tips ourselves.
            if any(hsupport.get(bp, np.inf) > 1e-9 for bp in range(hr[0], hr[1] + 1)):
                reject('host-plane-clearance', offsets, counts, tips_bp=[hb, sb],
                       maximum_violation_nm=max(hsupport.get(bp, np.inf) for bp in range(hr[0], hr[1] + 1)))
                continue
            if any(ssupport.get(bp, -np.inf) < -1e-9 for bp in range(sr[0], sr[1] + 1)):
                reject('stem-plane-clearance', offsets, counts, tips_bp=[hb, sb],
                       maximum_violation_nm=-min(ssupport.get(bp, -np.inf) for bp in range(sr[0], sr[1] + 1)))
                continue
            contour_key = (hb, sb, counts)
            if contour_key not in contour:
                from backend.core.join_t_matcher import corner_rails
                from backend.core.join_corner import shortest_seam
                try:
                    for dr, stem_dr, host_from in corner_rails(side, ss < 0):
                        a, b = (h, hb, dr), (s, sb, stem_dr)
                        if not host_from:
                            a, b = b, a
                        count = counts[0 if host_from else 1]
                        shortest_seam(a, b, geo, count, count)
                    contour[contour_key] = True
                except ValueError:
                    contour[contour_key] = False
            if not contour[contour_key]:
                reject('connector-contour', offsets, counts, tips_bp=[hb, sb])
                continue
            if (hb, sb) not in clouds:
                clouds[hb, sb] = self.anchors(h, hb, hs, s, sb, ss)
            target_keys, target = clouds[hb, sb]
            if target_keys != keys:
                reject('endpoint-atom-layout', offsets, counts, tips_bp=[hb, sb])
                continue
            target = target - target.mean(axis=0)
            u, _, vt = np.linalg.svd(np.einsum('bni,nj->bij', source, target))
            parity = np.broadcast_to(np.eye(3), u.shape).copy()
            parity[:, -1, -1] = np.linalg.det(u @ vt)
            rotation = u @ parity @ vt
            residual = np.linalg.norm(source @ rotation - target, axis=2).max(axis=1)
            index = int(np.argmin(residual))
            rank = (float(residual[index]), sum(counts), rows[index]['id'])
            if best is None or rank < best[0]:
                exact = rank[0] <= 1e-6
                receipt = dict(template=rows[index]['id'], table_sha256=self.digest,
                    intersections_bp=[hi, si], reference_stations_bp=[hs * href, ss * sref],
                    oriented_offsets_bp=list(offsets), insert_counts=list(counts),
                    anchor_residual_nm=rank[0], exact_endpoint_match=exact,
                    selection='exact-endpoints' if exact else 'solved-offset-candidate')
                best = rank, (hr, hb, sr, sb, counts, receipt)
        if best is None:
            from backend.core.join_failures import JoinConstructionFailure
            raise JoinConstructionFailure(
                'No canonical corner offsets fit the local Join intersection and retained material.',
                code='canonical-offset-candidates-exhausted',
                details=dict(host_helix_id=h, stem_helix_id=s, side=side,
                    intersections_bp=[hi, si], reference_stations_bp=[hs * href, ss * sref],
                    spans_bp=[list(plan['spans'][h]), list(plan['spans'][s])],
                    maximum_insert_nt=maximum, candidate_groups=len(self.groups),
                    rejected_groups=dict(rejected), examples=examples,
                    table_sha256=self.digest, proves_geometric_impossibility=False))
        return best[1]
