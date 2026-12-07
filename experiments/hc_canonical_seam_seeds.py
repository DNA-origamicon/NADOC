"""Isolated 1HB-library initial guesses for sequenced Corner components.

No production imports or coordinate writes. Fixed endpoint sugar atoms align a
canonical donor; each target insert retains its own chemical rigid-body model.
The native objective, fixed atoms and whole-context acceptance remain separate.
This draft provider requires the campaign's scoped A/B grant and qualification.
"""
from collections import OrderedDict
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from experiments.corner_warm_start import align


SUGAR = ("C1'", "C2'", "C3'", "C4'", "O4'", "C5'")
ANCHORS = tuple((role, -1, name) for role in ('three', 'five') for name in SUGAR)


def direction(value):
    return getattr(value, 'value', str(value).replace('Direction.', ''))


def atom_key(atom, link):
    if atom.crossover_id == link.id:
        return 'insert', atom.extra_base_k, atom.name
    site = atom.helix_id, atom.bp_index, direction(atom.direction)
    for role, prefix in (('three', 'three_prime'), ('five', 'five_prime')):
        endpoint = (getattr(link, prefix + '_helix_id'), getattr(link, prefix + '_bp'),
                    direction(getattr(link, prefix + '_direction')))
        if site == endpoint:
            return role, -1, atom.name
    raise ValueError('Component contains an atom outside the selected directed seam')


def recorded_angles(design):
    from backend.core.part_history_proof import command_rows
    values = set()
    for _, kind, params in command_rows(design, 100000):
        if kind == 'corner':
            values.add(float(params['angle_deg']))
        elif kind == 'cluster-join' and params.get('method') == 'end_to_side':
            angle = float(params.get('intersection_angle_deg', 90))
            values.update((angle, 180-angle))
    return tuple(sorted(round(a) for a in values if abs(a-round(a)) < 1e-6
                        and 30 <= a <= 150 and round(a) % 5 == 0))


class CanonicalSeamSeeds:
    def __init__(self, root, *, maximum=3):
        self.root = Path(root)
        raw = (self.root / 'manifest.json').read_bytes()
        self.manifest = json.loads(raw)
        self.manifest_sha256 = hashlib.sha256(raw).hexdigest()
        self.maximum = maximum
        self.cache = OrderedDict()

    def load(self, angle):
        if angle in self.cache:
            self.cache.move_to_end(angle)
            return self.cache[angle]
        name = f'hc-a{angle}'
        spec = self.manifest['shards'].get(name)
        if spec is None:
            return {}
        for filename, digest in spec.items():
            if hashlib.sha256((self.root / filename).read_bytes()).hexdigest() != digest:
                raise ValueError('Canonical seam donor changed: ' + filename)
        meta = json.loads(gzip.decompress((self.root / (name + '.json.gz')).read_bytes()))
        groups = {}
        with np.load(self.root / (name + '.npz'), allow_pickle=False) as arrays:
            for cls in meta['classes']:
                anchor_keys, fit_keys = meta['layouts'][cls['layout']]
                for variant in cls['variants']:
                    for side, strand in ((0, 'FORWARD'), (1, 'REVERSE')):
                        points = {}
                        for key, xyz in zip(anchor_keys, arrays[cls['anchor']]):
                            end, dr, residue, atom_name = key
                            if dr == strand:
                                points['three' if end == side else 'five', -1, atom_name] = xyz.copy()
                        for key, xyz in zip(fit_keys, arrays[variant['array']]):
                            kind, end, dr, index, residue, atom_name = key
                            if dr != strand:
                                continue
                            if kind == 0:
                                points['three' if end == side else 'five', -1, atom_name] = xyz.copy()
                            elif kind == 1 and end == side:
                                points['insert', index, atom_name] = xyz.copy()
                        count = len({key[1] for key in points if key[0] == 'insert'})
                        if not count or not all(key in points for key in ANCHORS):
                            continue
                        groups.setdefault(count, []).append(dict(
                            template=variant['id'], rail=strand, points=points,
                            anchor=np.asarray([points[key] for key in ANCHORS]),
                            source_receipt=cls['sources'][0]['receipt_sha256']))
        self.cache[angle] = groups
        while len(self.cache) > 2:
            self.cache.popitem(last=False)
        return groups

    def guesses(self, design, link, local, problem):
        """Return ranked starting vectors, never replacement target coordinates.

        Sugar-based alignment only chooses a starting point. It is not a relaxed
        endpoint identity check or permission to transplant mismatched chemistry.
        Target endpoint bases remain fixed, and target insert bases rotate with
        their own rigid sugar/base body. The ordinary native fit must re-evaluate
        the current chemistry and neighboring atoms before accepting a result.
        """
        keys = [atom_key(atom, link) for atom in local.atoms]
        lookup = {key: i for i, key in enumerate(keys)}
        if len(lookup) != len(keys) or not all(key in lookup for key in ANCHORS):
            return []
        target = problem.original[[lookup[key] for key in ANCHORS]]
        count = len(link.extra_bases)
        ranked = []
        for angle in recorded_angles(design):
            rows = self.load(angle).get(count, [])
            if not rows:
                continue
            source = np.asarray([r['anchor'] for r in rows])
            centers = source.mean(axis=1, keepdims=True)
            centered = source-centers
            u, _, vt = np.linalg.svd(np.einsum('bni,nj->bij', centered, target-target.mean(axis=0)))
            parity = np.broadcast_to(np.eye(3), u.shape).copy()
            parity[:, -1, -1] = np.linalg.det(u @ vt)
            rotations = u @ parity @ vt
            offsets = target.mean(axis=0)-np.einsum('bni,bij->bnj', centers, rotations)[:, 0]
            residual = np.linalg.norm(source @ rotations + offsets[:, None] - target, axis=2).max(axis=1)
            for i in np.argsort(residual, kind='stable')[:self.maximum]:
                ranked.append((float(residual[i]), rows[i]['template'], rows[i]['rail'],
                               rows[i], rotations[i], offsets[i]))
        output = []
        for residual, template, rail, donor, rotation, offset in sorted(ranked, key=lambda row: row[:3]):
            desired = {key: xyz @ rotation + offset for key, xyz in donor['points'].items()}
            initial = problem.x0.copy()
            poses = initial[:problem.variable_start].reshape(-1, 6)
            try:
                for body, ids in enumerate(problem.rigid):
                    sugar = [i for i in ids if local.atoms[i].name in SUGAR]
                    if len(sugar) < 3:
                        raise KeyError('Target insert lacks a rigid sugar triad')
                    r, t = align(problem.original[sugar], np.asarray([desired[keys[i]] for i in sugar]))
                    pivot = problem.pivots[body]
                    poses[body, :3] = pivot @ r + t - pivot
                    poses[body, 3:] = Rotation.from_matrix(r.T).as_rotvec()
                initial[problem.variable_start:] = np.asarray([desired[keys[i]] for i in problem.free]).ravel()
            except KeyError:
                continue
            output.append((initial, dict(template=template, rail=rail,
                anchor_max_residual_nm=residual, manifest_sha256=self.manifest_sha256,
                source_receipt=donor['source_receipt'], use='initial guess only; native fixed atoms and chemistry retained')))
            if len(output) >= self.maximum:
                break
        return output
