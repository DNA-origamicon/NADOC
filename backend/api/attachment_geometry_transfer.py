"""Lossless column packing for native records on the private worker pipe.

Every field and record order is retained. Floating-point coordinates stay at
native precision. This is not the display wire format and has no HTTP decoder.
"""
import numpy as np

_ARRAY_FIELDS = frozenset({
    'backbone_position', 'base_position', 'base_normal', 'axis_tangent',
    'slab_position', 'slab_quaternion', 'axis_point', 'radial_hat', 'azimuth_rad',
    'groove_offset_rad', 'phase_roll_rad', 'bp_index', 'copy_k', 'domain_index',
})


def pack(records):
    schemas = {}
    for index, row in enumerate(records):
        schemas.setdefault(tuple(row), []).append(index)
    if len(schemas) > 1:
        return 'groups', len(records), [
            (indices, pack([records[i] for i in indices])) for indices in schemas.values()]
    keys = next(iter(schemas), ())
    columns = {}
    for key in keys:
        values = [row[key] for row in records]
        if key == 'helical_site' and all(type(value) is dict for value in values):
            columns[key] = ('nested', pack(values))
            continue
        if key in _ARRAY_FIELDS and all(value is not None for value in values):
            try:
                array = np.asarray(values)
                if array.dtype.kind in 'biuf':
                    columns[key] = ('array', array)
                    continue
            except (ValueError, TypeError, OverflowError):
                pass
        columns[key] = ('list', values)
    return 'columns', len(records), columns


def unpack(packet):
    kind, count, data = packet
    if type(count) is not int or count < 0:
        raise ValueError('Invalid private geometry row count')
    if kind == 'groups':
        rows = [None] * count
        for indices, group in data:
            for index, row in zip(indices, unpack(group), strict=True):
                if type(index) is not int or not 0 <= index < count or rows[index] is not None:
                    raise ValueError('Invalid private geometry row index')
                rows[index] = row
        if any(row is None for row in rows):
            raise ValueError('Incomplete private geometry groups')
        return rows
    if kind != 'columns' or type(data) is not dict:
        raise ValueError('Unknown private geometry format')
    columns = []
    for encoding, values in data.values():
        if encoding == 'nested':
            values = unpack(values)
        elif encoding == 'array':
            values = values.tolist()
        elif encoding != 'list':
            raise ValueError('Unknown private geometry column')
        if len(values) != count:
            raise ValueError('Incomplete private geometry column')
        columns.append(values)
    return ([dict(zip(data, values, strict=True)) for values in zip(*columns, strict=True)]
            if columns else [{} for _ in range(count)])
