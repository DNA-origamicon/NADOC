"""Rank canonical construction alternatives without changing molecular fitting."""
from collections import defaultdict
from copy import deepcopy
import math

import numpy as np
from scipy.spatial import cKDTree

from backend.core.join_corner_offsets import SolvedCornerOffsets, intersection
from backend.core.join_failures import JoinConstructionFailure
from backend.core.join_oblique import candidate_key, corner_plane, turn_angle
from backend.library.join_angle_tables import manifest, table


class AngleCornerOffsets(SolvedCornerOffsets):
    def __init__(self, model, choices, *, rank_cache=None, family='square'):
        from backend.core.corner_tip_support import FLEXIBLE_PHOSPHATE_ATOMS
        self.residues, self.rigid = defaultdict(list), defaultdict(list)
        for atom in model.atoms:
            if not atom.crossover_id and not atom.extension_id and not atom.copy_k:
                self.residues[atom.helix_id, atom.bp_index, atom.direction].append(atom)
                if atom.name not in FLEXIBLE_PHOSPHATE_ATOMS:
                    self.rigid[atom.helix_id].append(atom)
        self.table = table
        library_manifest = manifest
        if family == 'hc':
            from backend.library import join_honeycomb_tables
            self.table, library_manifest = join_honeycomb_tables.table, join_honeycomb_tables.manifest
        self.choices, self.digest = choices, library_manifest()[1]
        self.clouds = {}
        self.rank_cache = rank_cache

    def cloud(self, hid, span):
        key = hid, span
        if key not in self.clouds:
            xyz = np.array([(a.x, a.y, a.z) for a in self.rigid[hid] if span[0] <= a.bp_index <= span[1]])
            self.clouds[key] = xyz, cKDTree(xyz)
        return self.clouds[key]

    def select(self, pair, plan, geo, support, maximum):
        # The cache belongs to the exact uncut model for this request. Bind the
        # remaining planner inputs bit for bit; alternatives remain individually
        # selected, routed, replayed and checked on every attempt.
        key = candidate_key(pair)
        h, s = pair['host'], pair['stem']
        identity = (self.digest, key, pair['center'].tobytes(), plan['u'].tobytes(), plan['v'].tobytes(),
                    plan['spans'][h], plan['spans'][s], bool(plan.get('oblique')), maximum)
        cached = self.rank_cache.get(identity) if self.rank_cache is not None else None
        if cached is None:
            cached = self._rank(pair, plan, geo, support, maximum)
            if self.rank_cache is not None and len(self.rank_cache) < 128:
                self.rank_cache[identity] = cached
        ranked, rejected, angle = cached
        selected = self.choices.get(key, 0)
        if selected >= len(ranked):
            raise JoinConstructionFailure('No remaining canonical construction fits this corner.',
                code='canonical-angle-candidates-exhausted', details=dict(candidate_key=key,
                    host_helix_id=h, stem_helix_id=s, turn_angle_deg=angle, candidate_count=len(ranked),
                    requested_index=selected, rejected_groups=dict(rejected), proves_geometric_impossibility=False))
        result = deepcopy(ranked[selected][1])
        result[-1].update(candidate_index=selected, candidate_count=len(ranked))
        return result

    def _rank(self, pair, plan, geo, support, maximum, *, _native_contour=False):
        from backend.core.atomistic_validation import CLASH_NM
        from backend.core.join_t_matcher import corner_rails
        from backend.core.join_corner import shortest_seam
        h, s, side, center = (pair[k] for k in ('host', 'stem', 'side', 'center'))
        key = candidate_key(pair)
        normal, angle = corner_plane(plan, side), turn_angle(plan, side)
        hi = intersection(geo, h, plan['spans'][h], center, normal)
        si = intersection(geo, s, plan['spans'][s], center, normal)
        hs = -side
        ss = -1 if geo[s, plan['spans'][s][0], 'FORWARD'][2] @ plan['v'] > 0 else 1
        href, sref = math.floor(hs * hi + 1e-9), math.ceil(ss * si - 1e-9)
        hsupport, ssupport = support(h, center, normal, 1), support(s, center, normal, -1)
        rejected, candidates, contours, clouds, clearances = defaultdict(int), {}, {}, {}, {}
        native_minima = {}
        groups = self.table(angle)
        for offsets, counts, keys, rows, source in groups:
            donor_counts = counts
            if max(counts) > maximum:
                rejected['insertion-limit'] += 1
                continue
            hb, sb = hs * (href + offsets[0]), ss * (sref + offsets[1])
            hlo, hhi = plan['spans'][h]; slo, shi = plan['spans'][s]
            hr = (hlo, hb) if hs > 0 else (hb, hhi)
            sr = (sb, shi) if ss > 0 else (slo, sb)
            if not (hlo <= hb <= hhi and slo <= sb <= shi and hr[1] - hr[0] >= 3 and sr[1] - sr[0] >= 3):
                rejected['insufficient-retained-material'] += 1
                continue
            if (hb, sb) not in clearances:
                excess = max(max(hsupport.get(bp, np.inf) for bp in range(hr[0], hr[1] + 1)),
                             -min(ssupport.get(bp, -np.inf) for bp in range(sr[0], sr[1] + 1)), 0.)
                distance = None
                if excess > 1e-9:
                    _, tree = self.cloud(h, hr)
                    xyz, _ = self.cloud(s, sr)
                    distance = float(tree.query(xyz)[0].min())
                clearances[hb, sb] = excess, distance
            excess, distance = clearances[hb, sb]
            if not np.isfinite(excess) or (distance is not None and distance < CLASH_NM):
                rejected['rigid-pair-clearance'] += 1
                continue
            construction = hb, sb, counts
            if construction not in contours:
                try:
                    for dr, stem_dr, host_from in corner_rails(side, ss < 0):
                        a, b = (h, hb, dr), (s, sb, stem_dr)
                        if not host_from:
                            a, b = b, a
                        count = counts[0 if host_from else 1]
                        shortest_seam(a, b, geo, count, count)
                    contours[construction] = True
                except ValueError:
                    contours[construction] = False
            if not contours[construction]:
                rejected['connector-contour'] += 1
                if not _native_contour:
                    continue
                # Preserve the library cuts. Only when its complete ordinary
                # pool is empty, fit native seam lengths within the same user
                # bound. Existing canonical choices and indices stay unchanged.
                if (hb, sb) not in native_minima:
                    lengths = [None, None]
                    try:
                        for dr, stem_dr, host_from in corner_rails(side, ss < 0):
                            a, b = (h, hb, dr), (s, sb, stem_dr)
                            if not host_from:
                                a, b = b, a
                            lengths[0 if host_from else 1] = shortest_seam(a, b, geo, 1, maximum)['extra_bases']
                        native_minima[hb, sb] = tuple(lengths)
                    except ValueError:
                        native_minima[hb, sb] = None
                counts = native_minima[hb, sb]
                if counts is None:
                    continue
                construction = hb, sb, counts
            if (hb, sb) not in clouds:
                clouds[hb, sb] = self.anchors(h, hb, hs, s, sb, ss)
            target_keys, target = clouds[hb, sb]
            if keys != target_keys:
                rejected['endpoint-atom-layout'] += 1
                continue
            target = target - target.mean(axis=0)
            u, _, vt = np.linalg.svd(np.einsum('bni,nj->bij', source, target))
            parity = np.broadcast_to(np.eye(3), u.shape).copy()
            parity[:, -1, -1] = np.linalg.det(u @ vt)
            rotation = u @ parity @ vt
            residual = np.linalg.norm(source @ rotation - target, axis=2).max(axis=1)
            index = int(np.argmin(residual))
            rank = (excess > 1e-9, float(residual[index]), sum(counts), rows[index]['id'])
            receipt = dict(template=rows[index]['id'], table_sha256=self.digest, turn_angle_deg=angle,
                intersections_bp=[hi, si], reference_stations_bp=[hs * href, ss * sref],
                oriented_offsets_bp=list(offsets), insert_counts=list(counts), anchor_residual_nm=rank[1],
                exact_endpoint_match=rank[1] <= 1e-6, selection='solved-offset-candidate',
                clearance='retained-pair-contact' if rank[0] else 'rigid-plane',
                plane_excess_nm=excess, minimum_pair_distance_nm=distance, candidate_key=key)
            if counts != donor_counts:
                receipt.update(selection='canonical-offset-native-contour', table_insert_counts=list(donor_counts))
            current = candidates.get(construction)
            if current is None or rank < current[0]:
                candidates[construction] = rank, (hr, hb, sr, sb, counts, receipt)
        ranked = sorted(candidates.values(), key=lambda c: c[0])
        if not ranked and not _native_contour and rejected.get('connector-contour'):
            return self._rank(pair, plan, geo, support, maximum, _native_contour=True)
        return ranked, dict(rejected), angle
