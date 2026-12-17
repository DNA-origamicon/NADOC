"""Read-only inputs to the print rasterizer, all coordinates in world nm."""

from dataclasses import dataclass, field

import numpy as np

from backend.core.atomistic import DEFAULT_VDW_RADIUS, VDW_RADIUS, build_atomistic_model
from backend.core.protein import (
    compose_protein_world_transform,
    resolve_overhang_anchor,
)


@dataclass
class PrintScene:
    name: str
    positions: list[np.ndarray] = field(default_factory=list)
    radii: list[np.ndarray] = field(default_factory=list)
    owners: list[str] = field(default_factory=list)
    strands: dict[str, bool] = field(default_factory=dict)
    cores: list[tuple[np.ndarray, float]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    classify: bool = False
    categories: list[str] = field(default_factory=list)
    core_categories: list[str] = field(default_factory=list)
    conjugations: list[np.ndarray] = field(default_factory=list)

    def add_atoms(self, atoms, transform, prefix=None, *, category="protein"):
        if not atoms:
            return
        xyz = np.array([(a.x, a.y, a.z) for a in atoms])
        self.positions.append(xyz @ transform[:3, :3].T + transform[:3, 3])
        self.radii.append(
            np.array([VDW_RADIUS.get(a.element, DEFAULT_VDW_RADIUS) for a in atoms])
        )
        if prefix is None:
            self.owners.extend([""] * len(atoms))
            if self.classify:
                self.categories.extend([category] * len(atoms))
        else:
            ids = {a.strand_id: prefix + (a.strand_id or "") for a in atoms}
            self.owners.extend(ids[a.strand_id] for a in atoms)

    def add_part(self, design, transform, prefix="", *, model=None):
        assets = {a.id for a in design.protein_assets if a.atoms}
        if any(
            a.visible and a.asset_id not in assets for a in design.protein_attachments
        ):
            raise ValueError(
                "A visible protein has no embedded atoms. Restore the protein asset before printing."
            )
        model = model or build_atomistic_model(
            design, include_proteins=True, strand_loop_display=True
        )
        self.warnings.extend(model.warnings)
        self.strands.update((prefix + s.id, s.is_scaffold) for s in design.strands)
        self.add_atoms(model.atoms, transform, prefix)
        if model.atoms and (
            getattr(design, "nanoparticle_conjugations", None)
            or any(getattr(p, "biotin_dna", None) for p in design.nanoparticles)
        ):
            from backend.core.print_particles import conjugation_paths

            paths = conjugation_paths(design, model, self.positions[-1], transform)
            if paths is not None:
                self.conjugations.append(paths)
        if self.classify:
            from backend.core.print_colors import atom_categories

            self.categories.extend(atom_categories(design, model.atoms))
        for particle in design.nanoparticles:
            if not particle.visible:
                continue
            world = transform @ particle.pose.to_array()
            self.cores.append((world[:3, 3], particle.diameter_nm / 2))
            self.core_categories.append(
                "dot" if particle.kind == "quantum_dot" else "gold"
            )
            coating = particle.coating
            if coating:
                if not coating.poses or not coating.protein.atoms:
                    raise ValueError(
                        "A visible coating has no protein atoms or placement."
                    )
                for pose in coating.poses:
                    self.add_atoms(
                        coating.protein.atoms,
                        world @ pose.to_array(),
                        category="coating",
                    )


def _assembly_proteins(scene, assembly, instances):
    from backend.core.design_geometry import _geometry_for_design

    assets = {a.id: a for a in assembly.protein_assets}
    for att in assembly.protein_attachments:
        if not att.visible:
            continue
        target = att.target
        tip = outward = None
        world = np.eye(4)
        if target.kind == "assembly":
            if target.instance_id not in instances:
                if any(i.id == target.instance_id for i in assembly.instances):
                    continue  # hidden parent
                raise ValueError("An assembly protein has no parent instance.")
            inst, design = instances[target.instance_id]
            world = inst.transform.to_array()
            if target.overhang_id:
                tip, outward = resolve_overhang_anchor(
                    _geometry_for_design(design), target.overhang_id, target.attach_end
                )
            elif target.interface_label:
                point = next(
                    (
                        p
                        for p in inst.interface_points
                        if p.label == target.interface_label
                    ),
                    None,
                )
                if point:
                    tip, outward = (
                        np.array([p.x, p.y, p.z])
                        for p in (point.position, point.normal)
                    )
            if (target.overhang_id or target.interface_label) and tip is None:
                raise ValueError("Could not locate an assembly protein anchor.")
        elif target.kind != "free":
            raise ValueError("Assembly protein needs a free or instance anchor.")
        asset = assets.get(att.asset_id)
        if not asset or not asset.atoms:
            raise ValueError("Missing visible assembly protein asset.")
        scene.add_atoms(
            asset.atoms,
            world @ compose_protein_world_transform(asset, att, tip, outward),
        )


def assembly_print_scene(assembly, resolve, *, classify=False):
    """Apply placement after local atom construction, preserving solved inserts and coatings."""
    from backend.core.assembly_source_identity import source_key

    scene = PrintScene(assembly.metadata.name or "assembly", classify=classify)
    instances = {}
    # Keep reuse local to this download. Repeated sources with different
    # cluster poses must be built independently.
    sources = {}
    identities = {}
    for inst in assembly.instances:
        if not inst.visible:
            continue
        if id(inst.source) not in identities:
            identities[id(inst.source)] = source_key(inst.source)
        key = (
            identities[id(inst.source)],
            tuple(c.model_dump_json() for c in inst.cluster_transform_overrides),
        )
        if key not in sources:
            design = resolve(inst)
            local = PrintScene(scene.name, classify=classify)
            local.add_part(design, np.eye(4))
            sources[key] = design, local
        design, local = sources[key]
        instances[inst.id] = inst, design
        prefix = f"inst-{inst.id}::"
        m = inst.transform.to_array()
        scene.positions.extend(xyz @ m[:3, :3].T + m[:3, 3] for xyz in local.positions)
        scene.radii.extend(local.radii)
        scene.conjugations.extend(
            paths @ m[:3, :3].T + m[:3, 3] for paths in local.conjugations
        )
        scene.categories.extend(local.categories)
        scene.core_categories.extend(local.core_categories)
        scene.cores.extend((m[:3, :3] @ c + m[:3, 3], r) for c, r in local.cores)
        ids = {sid: prefix + sid for sid in local.strands}
        scene.strands.update(
            (ids[sid], scaffold) for sid, scaffold in local.strands.items()
        )
        scene.owners.extend(ids.get(sid, "") for sid in local.owners)
        scene.warnings.extend(local.warnings)
    _assembly_proteins(scene, assembly, instances)
    _assembly_linkers(scene, assembly, instances)
    return scene


def _assembly_linkers(scene, assembly, instances):
    """Project just physical linker domains into the assembly frame for atom lookup.

    This transient export view carries only linker strands. Never flatten the
    parts through simulation's periodic-strand materialization.
    """
    from backend.core.assembly_flatten import _prefix_assembly_strand, _prefix_helix
    from backend.core.assembly_linker import parse_namespaced_helix_id
    from backend.core.models import Design

    strands = []
    for strand in assembly.assembly_strands:
        if strand.is_reference or strand.id.startswith("__vsc__") or not strand.domains:
            continue
        refs = [parse_namespaced_helix_id(d.helix_id) for d in strand.domains]
        if any(ref and ref[0] not in instances for ref in refs):
            continue
        strands.append(_prefix_assembly_strand(strand, set(instances)))
    if not strands:
        return
    needed = {d.helix_id for s in strands for d in s.domains}
    helices = [_prefix_helix(h, "asm::", np.eye(4)) for h in assembly.assembly_helices]
    for inst, design in instances.values():
        prefix = f"inst-{inst.id}::"
        helices.extend(
            _prefix_helix(h, prefix, inst.transform.to_array())
            for h in design.helices
            if prefix + h.id in needed
        )
    if needed.difference(h.id for h in helices):
        raise ValueError("An assembly linker references a missing helix.")
    scene.add_part(Design(helices=helices, strands=strands), np.eye(4))
