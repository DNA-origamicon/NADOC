"""Native reflected-ray emission on original tetrahedra; no document authoring.

Linked unit tetrahedra share geometry and a shader per field. Object-space
coordinates are barycentrics; four instance attributes store source values.
Blender 3.3 compatibility uses per-object RGBA instead.
No contour extraction, voxel resampling, absorption, or scattering is involved.
"""
import math
import numpy as np
try:
    from .optix_emitters import array
    from .optix_volume_updates import volume_keys, update_attributes, update_material
except ImportError:  # Standalone Blender worker.
    from optix_emitters import array
    from optix_volume_updates import volume_keys, update_attributes, update_material


def decode_volume(spec):
    points = [array(p).reshape(-1, 3) for p in spec["positions"]]
    values = array(spec["values"]).reshape(-1, 4)
    palette = array(spec["palette"]).reshape(256, 4)
    if len(points) != 4 or any(len(p) != len(values) for p in points):
        raise ValueError("Invalid adaptive EM volume dimensions")
    scalars = [float(spec[k]) for k in ("minimum", "colorLow", "colorHigh", "weight")]
    if not all(math.isfinite(v) for v in scalars) or not 0 < scalars[1] < scalars[2] or not 0 <= scalars[3] <= 1 or np.any(values < 0):
        raise ValueError("Invalid adaptive EM volume transfer")
    return points, values, palette


class NativeVolumes:
    def __init__(self):
        self.objects, self.meshes, self.materials = [], [], []
        self.roots, self.retired, self.collections = [], [], []
        self.generation = 0
        self.node_groups = []
        self.cell_count = 0
        self.fields = []
        self.volume_data, self.files = [], []
        self.voxel = None

    def clear(self):
        import bpy
        if self.objects or self.roots or self.collections:
            bpy.data.batch_remove(self.objects + self.roots + self.collections)
        self.collections.clear()
        if self.node_groups:
            bpy.data.batch_remove(self.node_groups)
        self.node_groups.clear()
        for data, collection in [(self.meshes, bpy.data.meshes), (self.materials, bpy.data.materials)]:
            for item in data:
                collection.remove(item)
            data.clear()
        self.objects.clear()
        self.fields.clear()
        self.roots.clear()
        for volume in self.volume_data:
            bpy.data.volumes.remove(volume)
        self.volume_data.clear()
        import shutil
        for folder in self.files:
            shutil.rmtree(folder, ignore_errors=True)
        self.files.clear()
        self.voxel = None
        self.cell_count = 0
        self.release_retired()

    def release_retired(self):
        for previous in self.retired:
            previous.clear()
        self.retired.clear()

    def update(self, specs, report=lambda *args: None):
        import bpy
        keys = [volume_keys(spec) for spec in specs]
        if len(keys) == len(self.fields) and all(key == field['keys'] for key, field in zip(keys, self.fields)):
            return {'unchanged': len(keys), 'attributes': 0, 'transforms': 0, 'builds': 0}
        decoded = [decode_volume(spec) for spec in specs]
        if len(specs) == len(self.fields) and all(field['seeds'] is not None and len(values) == field['count'] for field, (_, values, _) in zip(self.fields, decoded)):
            stats = {'unchanged': 0, 'attributes': 0, 'transforms': 0, 'builds': 0}
            for spec, key, field, (points, values, palette) in zip(specs, keys, self.fields, decoded):
                if key == field['keys']:
                    stats['unchanged'] += 1
                    continue
                geometry, intensities = key[0] != field['keys'][0], key[1] != field['keys'][1]
                maximum = max(1, float(values.max()))
                update_attributes(field['seeds'], points, values, maximum, geometry=geometry, intensities=intensities)
                if intensities or key[2] != field['keys'][2]:
                    update_material(field['material'], spec, palette, maximum, intensities=intensities,
                                    palette_changed=key[2][0] != field['keys'][2][0])
                    stats['attributes'] += 1
                stats['transforms'] += int(geometry)
                field['keys'] = key
            return stats
        # Allocate the replacement while prior datablocks are still alive.
        # Cycles' persistent ID maps must not see recycled object/material
        # pointers as unchanged resources on a warm frame.
        collection = bpy.context.scene.collection
        previous = NativeVolumes()
        previous.node_groups, self.node_groups = self.node_groups, []
        previous.cell_count, self.cell_count = self.cell_count, 0
        previous.fields, self.fields = self.fields, []
        previous.objects, previous.meshes, previous.materials = self.objects, self.meshes, self.materials
        previous.volume_data, self.volume_data = self.volume_data, []
        previous.files, self.files = self.files, []
        previous.voxel, self.voxel = self.voxel, None
        previous.roots, self.roots = self.roots, []
        previous.collections, self.collections = self.collections, []
        self.objects, self.meshes, self.materials = [], [], []
        self.generation += 1
        try:
            for field, spec in enumerate(specs):
                points, values, palette = decode_volume(spec)
                if not len(values):
                    continue
                maximum = max(1, float(values.max()))
                if spec.get('representation') == 'voxel':
                    mat = self.material(spec, palette, maximum, voxel=True)
                    self.voxel_object(spec, points, values, mat, self.generation * 1000 + field, report)
                    self.fields.append({'keys': keys[field], 'count': len(values), 'seeds': None, 'material': mat})
                    self.cell_count += len(values)
                    continue
                mat = self.material(spec, palette, maximum)
                mesh = bpy.data.meshes.new(f"em-unit-tetra-{self.generation}-{field}")
                self.meshes.append(mesh)
                vertices = np.array([(1, 0, 0), (0, 1, 0), (0, 0, 1), (0, 0, 0)], dtype=float)
                # Separate coincident boundaries; shader membership below keeps
                # emission inside the unexpanded cell (no energy overlap).
                vertices = (vertices - .25) * 1.001 + .25
                mesh.from_pydata(vertices.tolist(), [], [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)])
                mesh.materials.append(mat)
                try:
                    if bpy.app.version >= (3, 4, 0):
                        from .optix_volume_nodes import instances
                    else:
                        from .optix_volume_instances import instances
                except ImportError:
                    if bpy.app.version >= (3, 4, 0):
                        from optix_volume_nodes import instances
                    else:
                        from optix_volume_instances import instances
                seeds = instances(self, mesh, points, values, maximum, self.generation * 1000 + field, report)
                self.fields.append({'keys': keys[field], 'count': len(values), 'seeds': seeds, 'material': mat})
                # Shadow paths cannot receive this reflection-only emission.
                # Keep other visibility: Cycles needs their volume stack when a
                # subsequent reflection starts inside an emitting cell.
                for group in self.collections:
                    group.objects.foreach_set('visible_shadow', np.zeros(len(group.objects), dtype=bool))
                self.cell_count += len(values)
        except Exception:
            self.clear()
            self.objects, self.meshes, self.materials = previous.objects, previous.meshes, previous.materials
            self.volume_data, self.files, self.voxel = previous.volume_data, previous.files, previous.voxel
            self.roots = previous.roots
            self.collections = previous.collections
            self.node_groups = previous.node_groups
            self.cell_count = previous.cell_count
            self.fields = previous.fields
            raise
        # Keep retired IDs alive until Cycles has synchronized their removal.
        # Releasing them before render can alias cached Cycles resource IDs.
        for group in previous.collections:
            if group.name in collection.children:
                collection.children.unlink(group)
        self.retired.append(previous)
        return {'unchanged': 0, 'attributes': 0, 'transforms': 0, 'builds': len(specs),
                **({'voxel': self.voxel} if self.voxel else {})}

    def voxel_object(self, spec, points, values, mat, generation, report):
        """Experimental: one Volume object sampling the tetrahedral field on a
        voxel grid (see ``em_voxelize``) instead of one instance per cell."""
        import bpy
        import os
        import tempfile
        import time
        import openvdb
        try:
            from .em_voxelize import voxelize, voxel_dim
        except ImportError:
            from em_voxelize import voxelize, voxel_dim
        started = time.perf_counter()
        report("geometry", f"Voxelizing {len(values)} EM cells (experimental)", 0)
        grid, origin, h = voxelize(points, values, voxel_dim(spec))
        vdb = openvdb.FloatGrid()
        vdb.copyFromArray(grid)
        vdb.name = "intensity"
        matrix = np.eye(4)
        matrix[:3, :3] *= h
        matrix[3, :3] = origin + h / 2          # index (i,j,k) -> voxel centre
        vdb.transform = openvdb.createLinearTransform(matrix.tolist())
        folder = tempfile.mkdtemp(prefix="nadoc-em-voxel-")
        self.files.append(folder)
        path = os.path.join(folder, "field.vdb")
        openvdb.write(path, grids=[vdb])
        volume = bpy.data.volumes.new(f"em-voxel-{generation}")
        self.volume_data.append(volume)
        volume.filepath = path
        volume.materials.append(mat)
        group = bpy.data.collections.new(f"em-voxel-{generation}")
        self.collections.append(group)
        bpy.context.scene.collection.children.link(group)
        obj = bpy.data.objects.new(f"em-voxel-{generation}", volume)
        group.objects.link(obj)
        self.objects.append(obj)
        self.voxel = {"shape": list(grid.shape), "voxel_nm": float(h), "active": int((grid > 0).sum()),
                      "voxelize_ms": (time.perf_counter() - started) * 1000}

    def material(self, spec, palette, maximum, voxel=False):
        """Shared EM transfer. ``voxel=True`` reads intensity from a voxel
        grid named ``intensity`` (experimental); the palette, cutoff, weight
        and reflection-only gating are identical to the tetrahedral path."""
        import bpy
        mat = bpy.data.materials.new(f"EM reflected volume {self.generation}")
        self.materials.append(mat)
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        nodes.clear()

        def node(kind):
            return nodes.new("ShaderNode" + kind)

        def connect(value, socket):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                links.new(value, socket)

        def math_node(operation, a, b=0, name=None):
            n = node("Math"); n.operation = operation
            if name:
                n.name = name
            connect(a, n.inputs[0]); connect(b, n.inputs[1])
            return n.outputs[0]

        def separate(vector):
            n = node("SeparateXYZ"); links.new(vector, n.inputs[0])
            return list(n.outputs)

        coords = node("TexCoord")
        if voxel:
            grid = node("Attribute")
            grid.attribute_type = "GEOMETRY"
            grid.attribute_name = "intensity"
            intensity = grid.outputs["Fac"]
        elif bpy.app.version >= (3, 4, 0):
            source = []
            for i in range(4):
                attr = node("Attribute")
                attr.attribute_type = "INSTANCER"
                attr.attribute_name = f"em_i{i}"
                source.append(attr.outputs["Fac"])
        else:
            info = node("ObjectInfo")
            source = separate(info.outputs["Color"]) + [info.outputs["Alpha"]]
        if not voxel:
            source = [math_node("MULTIPLY", v, maximum, f"em_max_{i}") for i, v in enumerate(source)]
            xyz = separate(coords.outputs["Object"])
            # I = I3 + x*(I0-I3) + y*(I1-I3) + z*(I2-I3).
            intensity = source[3]
            for j in range(3):
                intensity = math_node("ADD", intensity, math_node("MULTIPLY", xyz[j], math_node("SUBTRACT", source[j], source[3])))
            low = math_node("MINIMUM", math_node("MINIMUM", source[0], source[1]), math_node("MINIMUM", source[2], source[3]))
            high = math_node("MAXIMUM", math_node("MAXIMUM", source[0], source[1]), math_node("MAXIMUM", source[2], source[3]))
            intensity = math_node("MINIMUM", high, math_node("MAXIMUM", low, intensity))
        fraction = math_node("LOGARITHM", math_node("MAXIMUM", 1e-30, math_node("DIVIDE", intensity, spec["colorLow"], "em_low")), spec["colorHigh"] / spec["colorLow"], "em_range")
        fraction = math_node("MINIMUM", 1, math_node("MAXIMUM", 0, fraction))
        # Nine bounded ramps reproduce all 256 LUT entries exactly. Native
        # shader constants avoid stale generated-image caches on warm updates.
        color = None
        for start in range(0, 255, 31):
            end = min(255, start + 31)
            ramp = node("ValToRGB"); ramp.name = f"em_palette_{start}"
            ramp.color_ramp.interpolation = "LINEAR"
            elements = ramp.color_ramp.elements
            elements[0].position = start / 255
            elements[0].color = tuple(palette[start])
            elements[1].position = end / 255
            elements[1].color = tuple(palette[end])
            for index in range(start + 1, end):
                elements.new(index / 255).color = tuple(palette[index])
            links.new(fraction, ramp.inputs["Fac"])
            if color is None:
                color = ramp.outputs["Color"]
            else:
                mix = node("MixRGB")
                links.new(math_node("GREATER_THAN", fraction, start / 255), mix.inputs[0])
                links.new(color, mix.inputs[1])
                links.new(ramp.outputs["Color"], mix.inputs[2])
                color = mix.outputs[0]
        path = node("LightPath")
        reflected = math_node("MULTIPLY", path.outputs["Is Reflection Ray"], math_node("MAXIMUM", path.outputs["Is Glossy Ray"], path.outputs["Is Singular Ray"]))
        strength = math_node("MULTIPLY", math_node("MAXIMUM", 0, math_node("SUBTRACT", intensity, 1)), .2 / 99 * spec["weight"], "em_weight")
        strength = math_node("MULTIPLY", strength, math_node("GREATER_THAN", intensity, max(1, spec["minimum"]), "em_cutoff"))
        if not voxel:
            membership = math_node("LESS_THAN", math_node("ADD", math_node("ADD", xyz[0], xyz[1]), xyz[2]), 1)
            for coordinate in xyz:
                membership = math_node("MULTIPLY", membership, math_node("GREATER_THAN", coordinate, 0))
            strength = math_node("MULTIPLY", strength, membership)
        emission, output = node("Emission"), node("OutputMaterial")
        links.new(color, emission.inputs["Color"])
        links.new(strength, emission.inputs["Strength"])
        # A zero closure branch lets Cycles skip the full interpolation/palette
        # shader. Multiplying strength by zero evaluates that work anyway.
        gate = node("MixShader")
        links.new(reflected, gate.inputs[0])
        links.new(emission.outputs[0], gate.inputs[2])
        links.new(gate.outputs[0], output.inputs["Volume"])
        mat.cycles.homogeneous_volume = False
        mat.cycles.volume_step_rate = 1.0
        # Reflection-only emission cannot be sampled as a regular light: its
        # shadow-ray value is deliberately zero. MIS would otherwise downweight
        # BSDF hits without a matching light-sampled contribution (biased dark).
        if hasattr(mat.cycles, "emission_sampling"):
            mat.cycles.emission_sampling = "NONE"
        else:
            mat.cycles.use_multiple_importance_sampling = False
        return mat
