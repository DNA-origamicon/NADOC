"""Read-only paired-tip search against solved native Corner endpoint classes.

Outputs are numeric proposals, never Designs or molecular overrides. A matching
anchor cloud is a seed candidate, not approval to splice it into a structure.
"""
from dataclasses import dataclass
from itertools import product

import numpy as np

from experiments.square_corner_units import align_points


@dataclass(frozen=True)
class EndpointCloud:
    keys: tuple
    xyz: np.ndarray
    offsets: tuple[int, int] = (0, 0)
    retreat: tuple[int, int] = (0, 0)

    def __post_init__(self):
        if (len(self.offsets) != 2 or len(self.retreat) != 2
                or any(type(v) is not int for v in (*self.offsets,*self.retreat))
                or any(v < 0 for v in self.retreat)):
            raise ValueError('Tip offsets and nonnegative retreats require two integers.')
        xyz = np.array(self.xyz, dtype=float, copy=True)
        if xyz.shape != (len(self.keys), 3) or not np.isfinite(xyz).all():
            raise ValueError('Endpoint anchors must be finite and match their identities.')
        if len(self.keys) != len(set(self.keys)) or len(self.keys) < 3:
            raise ValueError('Endpoint anchor identities must be unique.')
        lookup = {key:i for i,key in enumerate(self.keys)}
        for group in {key[:3] for key in self.keys}:
            try:
                a,b,c = xyz[[lookup[(*group,name)] for name in ("C1'","C3'","C4'")]]
            except KeyError as error:
                raise ValueError('Each endpoint requires a complete fixed sugar triad.') from error
            if np.linalg.norm(np.cross(b-a,c-a)) < 1e-10:
                raise ValueError('Endpoint sugar triad is degenerate.')
        xyz.flags.writeable = False
        object.__setattr__(self, 'xyz', xyz)


def compare_endpoints(source, target):
    """Proper rigid match; identities preserve side, polarity, residue and role."""
    if source.keys != target.keys:
        return None
    rotation, offset = align_points(source.xyz, target.xyz)
    delta = source.xyz @ rotation + offset - target.xyz
    distances = np.linalg.norm(delta, axis=1)
    # Independently measure the orientation of each fixed sugar triad. Position
    # agreement alone must not turn a loose endpoint into a phase match.
    phases = []
    groups = sorted({key[:3] for key in source.keys})
    lookup = {key:i for i,key in enumerate(source.keys)}
    for group in groups:
        ids = [lookup[(*group, atom)] for atom in ("C1'", "C3'", "C4'")]
        a, b = source.xyz[ids] @ rotation, target.xyz[ids]
        relative, _ = align_points(a, b)
        phases.append(float(np.rad2deg(np.arccos(np.clip((np.trace(relative)-1)/2, -1, 1)))))
    return {'rmsd_nm':float(np.sqrt(np.mean(distances**2))),
            'max_nm':float(distances.max()), 'phase_error_deg':max(phases),
            'rotation':rotation, 'translation':offset}


def search_templates(candidates, templates, *, exact_nm=1e-6, seed_nm=.05, phase_deg=5.):
    """Prefer exact matches, then bounded seeds, then minimum total tip retreat.

    With no admissible match, return no selection and expose the closest result
    as a diagnostic only. No phase rounding or snapping to a neighboring angle.
    """
    if not (0 < exact_nm <= seed_nm and np.isfinite(seed_nm)
            and 0 <= phase_deg <= 180):
        raise ValueError('Invalid endpoint matching tolerances.')
    rows = []
    for name, template in sorted(templates.items()):
        compatible = [c for c in candidates if c.keys == template.keys]
        if not compatible:
            continue
        rmsd, maximum = endpoint_distances(template, compatible)
        for candidate, rms, distance in zip(compatible, rmsd, maximum):
            category = 'miss'
            if distance <= exact_nm:
                category = 'exact'
            elif distance <= seed_nm:
                if compare_endpoints(template,candidate)['phase_error_deg'] <= phase_deg:
                    category = 'seed'
            rows.append({'rmsd_nm':float(rms), 'max_nm':float(distance),
                'template':name, 'offsets_bp':candidate.offsets,
                'retreat_bp':candidate.retreat, 'classification':category,
                '_candidate':candidate, '_template':template})
    def accepted_rank(row):
        return (row['classification'] != 'exact', sum(row['retreat_bp']),
                row['max_nm'], row['template'], row['offsets_bp'])
    def finish(row):
        if row is None:
            return None
        result = {k:v for k,v in row.items() if not k.startswith('_')}
        result['phase_error_deg'] = compare_endpoints(row['_template'],row['_candidate'])['phase_error_deg']
        return result
    accepted = [row for row in rows if row['classification'] != 'miss']
    zero = [row for row in rows if row['retreat_bp'] == (0,0)]
    closest = lambda group: min(group, key=lambda r:(r['max_nm'], sum(r['retreat_bp']), r['template'])) if group else None
    return {'selected':finish(min(accepted,key=accepted_rank)) if accepted else None,
            'unadjusted':finish(closest(zero)), 'closest':finish(closest(rows)),
            'candidate_count':len(candidates), 'comparisons':len(rows),
            'exact_matches':sum(r['classification']=='exact' for r in rows),
            'seed_matches':sum(r['classification']=='seed' for r in rows)}


def endpoint_distances(template, candidates):
    """Batch the proper rigid alignments; keep reflected solutions excluded."""
    if any(c.keys != template.keys for c in candidates):
        raise ValueError('Batch requires identical endpoint atom identities.')
    if not candidates:
        return np.empty(0), np.empty(0)
    targets = np.stack([c.xyz for c in candidates])
    source = template.xyz-template.xyz.mean(0)
    centered = targets-targets.mean(1)[:,None,:]
    u, _, vt = np.linalg.svd(np.einsum('ni,bnj->bij',source,centered))
    parity = np.broadcast_to(np.eye(3),(len(candidates),3,3)).copy()
    parity[:,-1,-1] = np.linalg.det(u @ vt)
    rotations = u @ parity @ vt
    residual = np.einsum('ni,bij->bnj',source,rotations)-centered
    distances = np.linalg.norm(residual,axis=2)
    return np.sqrt(np.mean(distances**2,axis=1)), distances.max(1)



class NativeEndpointIndex:
    """Index an existing native model; enumerate only paired, retained tip sites.

    Retreat stays inside each connected domain and leaves at least two stations.
    Existing connections, loop/skip sites and overhang domains block removal.
    Extension into the removed wedge is deliberately unsupported: that requires
    rerunning whole-duplex tip support on the pre-Corner source.
    """
    def __init__(self, design, model):
        from backend.core.corner_seam_placement import corner_insert_links
        self.design = design
        self.links = corner_insert_links(design)
        self.labels = {h.id:h.label if h.label is not None else i for i,h in enumerate(design.helices)}
        self.helices = {h.id:h for h in design.helices}
        order = {h.id:i for i,h in enumerate(design.helices)}
        self.residues = {}
        for atom in model.atoms:
            if atom.crossover_id or atom.extension_id or atom.copy_k:
                continue
            key = atom.helix_id, atom.bp_index, atom.direction
            self.residues.setdefault(key, []).append(atom)
        pairs = {}
        for link in self.links:
            key = tuple(sorted((link.three_prime_helix_id,link.five_prime_helix_id),key=order.get))
            pairs.setdefault(key, []).append(link)
        self.pairs = pairs

    def candidates(self, pair, *, max_retreat=8):
        if type(max_retreat) is not int or not 0 <= max_retreat <= 32:
            raise ValueError('Endpoint retreat must be bounded to 0–32 bp.')
        links = self.pairs[pair]
        if len(links) != 2:
            raise ValueError('Search requires exactly two reciprocal strand seams.')
        endpoints = {}
        for link in links:
            for role in ('three_prime','five_prime'):
                hid, bp, direction = (getattr(link, role+s) for s in ('_helix_id','_bp','_direction'))
                key = hid, direction.value
                if key in endpoints:
                    raise ValueError('Paired tips have ambiguous strand ownership.')
                boundary = 'end_bp' if role == 'three_prime' else 'start_bp'
                domains = [d for s in self.design.strands for d in s.domains
                           if d.helix_id == hid and d.direction == direction and getattr(d,boundary) == bp]
                if len(domains) != 1 or domains[0].overhang_id or domains[0].binds_overhang_id:
                    raise ValueError('Search requires unique ordinary terminal domains.')
                sign = (1 if direction.value == 'FORWARD' else -1) * (-1 if role == 'three_prime' else 1)
                domain = domains[0]
                endpoints[key] = (bp, role, sign, min(domain.start_bp,domain.end_bp),max(domain.start_bp,domain.end_bp))
        for hid in pair:
            sides = [endpoints.get((hid,d)) for d in ('FORWARD','REVERSE')]
            if any(s is None for s in sides) or sides[0][0] != sides[1][0] or sides[0][2] != sides[1][2]:
                raise ValueError('Search requires aligned complementary duplex termini.')
        protected = {hid:set() for hid in pair}
        for link in self.design.forced_ligations:
            if link.id in {item.id for item in links}:
                continue
            for role in ('three_prime','five_prime'):
                hid = getattr(link,role+'_helix_id')
                if hid in protected:
                    protected[hid].add(getattr(link,role+'_bp'))
        for crossover in self.design.crossovers:
            for half in (crossover.half_a,crossover.half_b):
                if half.helix_id in protected:
                    protected[half.helix_id].add(half.index)
        for hid in pair:
            protected[hid].update(mark.bp_index for mark in self.helices[hid].loop_skips)
        candidates = []
        for retreats in product(range(max_retreat+1), repeat=2):
            keys, points, offsets = [], [], []
            valid = True
            for side, (hid, retreat) in enumerate(zip(pair, retreats)):
                offset = endpoints[hid,'FORWARD'][2]*retreat
                offsets.append(offset)
                for direction in ('FORWARD','REVERSE'):
                    old, role, sign, lo, hi = endpoints[hid,direction]
                    bp = old+offset
                    if not lo <= bp <= hi or (bp-lo+1 if sign < 0 else hi-bp+1) < 2:
                        valid = False; break
                    if any(min(old,bp) <= p <= max(old,bp) for p in protected[hid]):
                        valid = False; break
                    atoms = self.residues.get((hid,bp,direction))
                    if not atoms:
                        valid = False; break
                    movable = {"O3'"} if role == 'three_prime' else {'P','OP1','OP2',"O5'"}
                    for atom in sorted(atoms,key=lambda a:(a.residue,a.name)):
                        if atom.name not in movable:
                            keys.append((side,direction,atom.residue,atom.name))
                            points.append((atom.x,atom.y,atom.z))
                if not valid:
                    break
            if valid:
                candidates.append(EndpointCloud(tuple(keys), np.array(points),tuple(offsets),retreats))
        return candidates
