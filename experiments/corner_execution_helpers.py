"""Copy immutable scalar atom records without recursive scalar copying."""

from copy import deepcopy
from dataclasses import fields
from backend.core.atomistic import Atom, AtomisticModel

_NAMES = tuple(field.name for field in fields(Atom))


def copy_model(model):
    if not isinstance(model, AtomisticModel):
        return deepcopy(model)
    atoms = []
    for atom in model.atoms:
        record = {name: getattr(atom, name) for name in _NAMES}
        if not all(
            v is None or isinstance(v, (str, int, float, bool)) for v in record.values()
        ):
            return deepcopy(model)
        atoms.append(Atom(**record))
    return AtomisticModel(atoms, list(model.bonds), deepcopy(model.warnings))


# The archived worker writes context coordinates exclusively through setxyz.
# Local validator models are unregistered and always read their actual atoms.
import weakref
from collections import OrderedDict
import numpy as np

_COORDINATES = OrderedDict()


def setxyz(model, xyz):
    xyz = np.array(xyz, dtype=float, copy=True)
    previous = _COORDINATES.get(id(model))
    if previous is not None and previous[0]() is model:
        indices = np.flatnonzero(
            np.any(xyz.view(np.uint64) != previous[1].view(np.uint64), axis=1)
        )
    else:
        indices = range(len(model.atoms))
    for i in indices:
        model.atoms[i].x, model.atoms[i].y, model.atoms[i].z = map(float, xyz[i])
    _COORDINATES[id(model)] = (weakref.ref(model), xyz)
    while len(_COORDINATES) > 16:
        _COORDINATES.popitem(last=False)


def coordinates(model):
    cached = _COORDINATES.get(id(model))
    if cached is not None and cached[0]() is model:
        return cached[1].copy()
    return np.array([(a.x, a.y, a.z) for a in model.atoms])


def load_metadata(name, original):
    import gzip, json, hashlib
    from pathlib import Path

    folder = Path(__file__).parent
    manifest = json.loads((folder / "metadata-manifest.json").read_text())
    assert (
        hashlib.sha256(original.read_bytes()).hexdigest() == manifest["library_sha256"]
    )
    path = folder / "metadata" / (name + ".json.gz")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest["files"][path.name]
    with gzip.open(path, "rt") as f:
        metadata = json.load(f)
    assert metadata["configuration"] == name
    metadata["classes"] = {int(k): v for k, v in metadata["classes"].items()}
    return metadata
