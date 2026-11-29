"""Shared read-only NAMD submodel identity contract; never rebuild molecular geometry."""
import json
from pathlib import Path


class ResidueMappingError(ValueError):
    """The saved package cannot be mapped exactly to its frozen design."""


def package_chain_map(topology, chain_map, segments):
    """Restrict identities using the frozen preparation receipt, never the UI box."""
    receipt = Path(topology).parent / 'submodel.json'
    if not receipt.exists():
        return chain_map
    try:
        data = json.loads(receipt.read_text())
        source = [(segments[seg], int(res)) for seg, res in data['source_residues']]
        retained = [(segments[seg], int(res)) for seg, res in data['retained_residues']]
        if (len(set(source)) != len(source) or set(source) != set(chain_map)
                or not retained or len(set(retained)) != len(retained)
                or not set(retained) <= set(source)):
            raise ValueError('receipt residue coverage mismatch')
    except (KeyError, TypeError, ValueError) as exc:
        raise ResidueMappingError('Submodel residue receipt does not match the saved design') from exc
    return {key: chain_map[key] for key in retained}


def validate_residues(chain_map, segments, residues):
    actual = {(segments.get(seg), int(res)) for seg, res in residues}
    if actual != set(chain_map):
        raise ResidueMappingError('DNA topology does not exactly cover the design residue map')


def universe_chain_map(universe, chain_map, package, segments):
    """Apply strict receipt coverage to submodels in legacy/live Universe callers."""
    if not (Path(package) / 'submodel.json').exists():
        return chain_map
    from backend.core.atomistic_to_nadoc import _GRO_DNA_RESNAMES
    selected = package_chain_map(Path(package) / 'topology.psf', chain_map, segments)
    atoms = universe.select_atoms('resname ' + ' '.join(_GRO_DNA_RESNAMES))
    validate_residues(selected, segments, {(a.segid, a.resid) for a in atoms})
    return selected
