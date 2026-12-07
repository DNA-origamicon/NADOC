"""Lossless columnar encoding for bounded disposable Corner model storage.

Avoid repeating atom field names and long ownership identifiers per atom. The
96MiB cache payload limit remains unchanged; geometry and atom order are exact.
"""
from dataclasses import fields

FORMAT = 'corner-model-columns-v1'
MAX_ATOMS = 1_000_000


def encode(model):
    from backend.core.atomistic import Atom

    names = [field.name for field in fields(Atom)]
    count = len(model.atoms)
    if count > MAX_ATOMS:
        raise ValueError('Corner model exceeds its atom budget')
    columns = []
    for name in names:
        values = [getattr(atom, name) for atom in model.atoms]
        # Keep float columns explicit, including signed zero. No quantization.
        if values and not isinstance(values[0], float) and all(type(v) is type(values[0]) and v == values[0] for v in values):
            columns.append({'constant': values[0]})
        elif values and all(v is None or isinstance(v, str) for v in values):
            vocabulary = list(dict.fromkeys(values))
            index = {v:i for i,v in enumerate(vocabulary)}
            columns.append({'dictionary': vocabulary, 'indices': [index[v] for v in values]})
        else:
            columns.append({'values': values})
    return {'format': FORMAT, 'count': count, 'fields': names, 'columns': columns,
            'bonds': model.bonds, 'warnings': model.warnings}


def decode(payload):
    from backend.core.atomistic import Atom, AtomisticModel

    # Existing disposable entries remain readable until their provider key ages out.
    if 'format' not in payload:
        return AtomisticModel([Atom(**a) for a in payload['atoms']],
                              [tuple(edge) for edge in payload['bonds']], payload['warnings'])
    count = payload.get('count')
    names = [field.name for field in fields(Atom)]
    if (payload.get('format') != FORMAT or type(count) is not int or not 0 <= count <= MAX_ATOMS
            or payload.get('fields') != names or len(payload.get('columns', [])) != len(names)):
        raise ValueError('Invalid Corner model column schema')
    columns = []
    for spec in payload['columns']:
        if set(spec) == {'constant'}:
            values = [spec['constant']] * count
        elif set(spec) == {'values'}:
            values = spec['values']
        elif set(spec) == {'dictionary', 'indices'}:
            vocabulary, indices = spec['dictionary'], spec['indices']
            if len(indices) != count or any(type(i) is not int or not 0 <= i < len(vocabulary) for i in indices):
                raise ValueError('Invalid Corner model dictionary indices')
            values = [vocabulary[i] for i in indices]
        else:
            raise ValueError('Invalid Corner model column')
        if not isinstance(values, list) or len(values) != count:
            raise ValueError('Invalid Corner model column length')
        columns.append(values)
    atoms = [Atom(*row) for row in zip(*columns)]
    return AtomisticModel(atoms, [tuple(edge) for edge in payload['bonds']], payload['warnings'])
