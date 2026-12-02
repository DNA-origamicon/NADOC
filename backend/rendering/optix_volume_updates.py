"""Field content revisions and in-place procedural attribute updates."""
import hashlib
import json
import numpy as np


def volume_keys(spec):
    def digest(value):
        data = value.encode() if isinstance(value, str) else memoryview(np.ascontiguousarray(value)).cast('B')
        return hashlib.sha256(data).hexdigest()
    # Representation (exact tetrahedra or experimental voxel grid) is part of the
    # geometry key: switching it always rebuilds the native field.
    return (tuple(digest(p) for p in spec['positions']) + (spec.get('representation', 'tetra'), spec.get('voxel_dim')),
            digest(spec['values']),
            (digest(spec['palette']), json.dumps([spec[k] for k in ('minimum', 'colorLow', 'colorHigh', 'weight')])))


def update_attributes(seeds, points, values, maximum, *, geometry, intensities):
    if geometry:
        try:
            from .optix_volume_nodes import instance_transforms
        except ImportError:
            from optix_volume_nodes import instance_transforms
        before, scales, after, offsets = instance_transforms(points)
        for name, data in [('em_before', before), ('em_scale', scales), ('em_after', after), ('em_offset', offsets)]:
            seeds.attributes[name].data.foreach_set('vector', np.asarray(data, dtype=np.float32).ravel())
    if intensities:
        for i in range(4):
            seeds.attributes[f'em_i{i}'].data.foreach_set('value', np.asarray(values[:, i] / maximum, dtype=np.float32))
    if geometry or intensities:
        seeds.update()


def update_material(mat, spec, palette, maximum, *, intensities=True, palette_changed=True):
    nodes = mat.node_tree.nodes
    if intensities:
        for i in range(4):
            nodes[f'em_max_{i}'].inputs[1].default_value = maximum
    nodes['em_low'].inputs[1].default_value = spec['colorLow']
    nodes['em_range'].inputs[1].default_value = spec['colorHigh'] / spec['colorLow']
    nodes['em_weight'].inputs[1].default_value = .2 / 99 * spec['weight']
    nodes['em_cutoff'].inputs[1].default_value = max(1, spec['minimum'])
    if palette_changed:
        for start in range(0, 255, 31):
            for index, element in enumerate(nodes[f'em_palette_{start}'].color_ramp.elements, start):
                element.color = tuple(palette[index])
