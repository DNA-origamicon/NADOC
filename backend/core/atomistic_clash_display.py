"""Read-only severe atom-proximity markers for the Clash toggle.

This is the user's 25%-of-reference-bond-length fallback, not MolProbity and
not a prediction of NAMD/oxDNA instability. No synthetic straight model is used.
Premilat & Albiser (1983), NAR 11:1897–1908, Figure 1 p1902:
https://pmc.ncbi.nlm.nih.gov/articles/PMC325843/?page=6
The median below is computed from the published B-DNA backbone/glycosidic
bond lengths (one instance of each listed bond), not a published population
median and not a median measured from the possibly distorted input model.
"""
from statistics import median
import numpy as np
from scipy.spatial import cKDTree

from backend.core.corner_seam_clashes import nonbonded_candidates
from backend.core.piercing_display import _atom

REFERENCE_BONDS_ANGSTROM = {
    "C1'-N": 1.47, "C1'-O4'": 1.42, "O4'-C4'": 1.44,
    "C1'-C2'": 1.53, "C2'-C3'": 1.53, "C3'-C4'": 1.53,
    "C4'-C5'": 1.51, "C5'-O5'": 1.44, "C3'-O3'": 1.42,
    "O3'-P": 1.60, "P-O5'": 1.60, 'P-OP1': 1.48, 'P-OP2': 1.48,
}
REFERENCE_MEDIAN_NM = median(REFERENCE_BONDS_ANGSTROM.values()) / 10
DEFAULT_ATOM_CLASH_NM = .25 * REFERENCE_MEDIAN_NM


def atomistic_clash_report(model, *, threshold_nm=DEFAULT_ATOM_CLASH_NM, limit=2000):
    """Count actual nonbonded atom pairs; retain exact atom identities/positions.

    Exclude graph distances one and two, not whole residues, paired bases,
    helices, or arbitrary unposed proximity. Return the exact total even when
    only the nearest ``limit`` pairs can be sent to the renderer.
    """
    if not np.isfinite(threshold_nm) or threshold_nm <= 0:
        raise ValueError('Atom proximity threshold must be finite and positive')
    if limit < 1:
        raise ValueError('Atom proximity report limit must be positive')
    xyz = np.asarray([[a.x, a.y, a.z] for a in model.atoms], dtype=float).reshape(-1, 3)
    if not np.isfinite(xyz).all():
        raise ValueError('Atom proximity check requires finite coordinates')
    candidates = cKDTree(xyz).query_pairs(threshold_nm, output_type='ndarray')
    pairs = nonbonded_candidates(candidates, np.asarray(model.bonds, dtype=np.int64).reshape(-1, 2), len(xyz))
    distances = np.linalg.norm(xyz[pairs[:, 0]] - xyz[pairs[:, 1]], axis=1)
    order = np.flatnonzero(distances < threshold_nm)
    order = sorted(order, key=lambda k: (distances[k], *pairs[k]))
    clashes = []
    for k in order[:limit]:
        i, j = map(int, pairs[k])
        clashes.append({'a': {**_atom(model.atoms[i]), 'serial': i},
                        'b': {**_atom(model.atoms[j]), 'serial': j},
                        'distance_nm': float(distances[k])})
    return {'clashes': clashes, 'count': len(order), 'truncated': len(order) > limit,
            'limit': limit, 'threshold_nm': threshold_nm, 'method': 'atomistic-proximity-v1',
            'exclusions': 'bonded and one intervening bonded atom (1-2, 1-3)',
            'reference_median_bond_nm': REFERENCE_MEDIAN_NM, 'reference_fraction': .25,
            'reference_doi': '10.1093/nar/11.6.1897',
            'interpretation': 'Severe atom proximity; not a simulation-failure prediction'}
