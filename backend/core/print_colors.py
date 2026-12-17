"""Semantic filament assignments for 3MF print geometry."""

from collections import Counter
from dataclasses import replace
from typing import Annotated

import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from scipy import ndimage

from backend.core.flexible_segments import unpaired_bead_keys
from backend.core.nanoparticle_atomistic import LINKER_ATOM_NAMES
from backend.core.protein import PROTEIN_SENTINEL_PREFIX
from backend.core.sequences import domain_bp_range
from backend.core.threemf_export import color_print_strands

LABELS = {
    "scaffold": "Scaffold",
    "staple": "Staples",
    "ss_scaffold": "Unpaired scaffold",
    "ss_staple": "Unpaired staples",
    "overhang": "Overhangs",
    "extension": "Extensions",
    "loop": "Insertion loops",
    "insert": "Extra crossover bases",
    "linker": "Chemical linkers",
    "gold": "Gold nanoparticles",
    "dot": "Quantum dots",
    "protein": "Proteins",
    "coating": "Streptavidin coating",
    "set_a": "Staples A",
    "set_b": "Staples B",
    "set_c": "Staples C",
}
ATTACHMENTS = {"gold", "dot", "protein", "coating", "linker"}
SETS = ("set_a", "set_b", "set_c")


def atom_categories(design, atoms):
    """Preserve chemical identity independently of original strand ownership."""
    ss = unpaired_bead_keys(design)
    scaffold = {s.id for s in design.strands if s.is_scaffold}
    overhangs = {
        (s.id, d.helix_id, bp)
        for s in design.strands
        for d in s.domains
        if d.overhang_id
        for bp in domain_bp_range(d)
    }
    loops = {(s.id, l.helix_id, l.bp_index) for s in design.strands for l in s.loops}
    for a in atoms:
        key = a.strand_id, a.helix_id, a.bp_index
        if (a.strand_id or "").startswith(PROTEIN_SENTINEL_PREFIX):
            yield "protein"
        elif a.residue == "BTE" or (a.is_modified and a.name in LINKER_ATOM_NAMES):
            yield "linker"
        elif a.crossover_id is not None and a.extra_base_k is not None:
            yield "insert"
        elif a.extension_id is not None:
            yield "extension"
        elif a.copy_k and key in loops:
            yield "loop"
        elif key in overhangs:
            yield "overhang"
        else:
            role = "scaffold" if a.strand_id in scaffold else "staple"
            yield ("ss_" if (a.helix_id, a.bp_index, a.direction) in ss else "") + role


def inventory(scene):
    present = set(scene.categories) | set(scene.core_categories)
    return dict(
        categories=[k for k in LABELS if k in present],
        scaffold=any(scene.strands.values()),
        staples=sum(not scaffold for scaffold in scene.strands.values()),
    )


class ColorPlan(BaseModel):
    """The popup compiles each preset to explicit zero-based slot assignments."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    palette: list[Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]] = Field(
        min_length=1, max_length=len(LABELS)
    )
    slots: dict[str, Annotated[int, Field(strict=True, ge=0)]]
    staple_sets: int = Field(default=0, ge=0, le=3)
    island_mm3: float = Field(default=0, ge=0)

    def validate_scene(self, scene):
        info = inventory(scene)
        required = set(info["categories"])
        if self.staple_sets:
            required &= ATTACHMENTS
            if info["scaffold"]:
                required.add("scaffold")
            required.update(SETS[: self.staple_sets])
            if self.staple_sets > info["staples"]:
                raise ValueError("Staple count changed. Reopen the export dialog.")
        if set(self.slots) != required or any(
            i >= len(self.palette) for i in self.slots.values()
        ):
            raise ValueError(
                "Filament assignments do not match the model. Reopen the export dialog."
            )

    def label(self, slot):
        names = [
            LABELS.get(k, k.replace("_", " ").capitalize())
            for k, v in self.slots.items()
            if v == slot
        ]
        return f"Filament {slot + 1} - " + " / ".join(names)

    def assignments(self, scene, mesh):
        if not self.staple_sets:
            return np.fromiter((self.slots[k] for k in scene.categories), dtype=np.int8)
        groups, _, _, _ = color_print_strands(mesh, scene.strands, self.staple_sets)

        def slot(owner, kind):
            if kind in ATTACHMENTS:
                return self.slots[kind]
            g = groups.get(owner, 0)
            return self.slots[SETS[g - 1] if g else "scaffold"]

        return np.fromiter(
            (
                slot(owner, kind)
                for owner, kind in zip(scene.owners, scene.categories, strict=True)
            ),
            dtype=np.int8,
        )

    def spheres(self, scene, spacing, probe):
        from backend.core.print_particles import isolated_particles

        parts = []
        for slot in sorted(set(self.slots.values())):
            cores = [
                c
                for c, k in zip(scene.cores, scene.core_categories, strict=True)
                if self.slots[k] == slot
            ]
            if cores:
                parts.append(
                    (
                        isolated_particles(replace(scene, cores=cores), spacing, probe),
                        self.label(slot),
                        self.palette[slot],
                    )
                )
        return parts


def simplify_islands(labels, slots, max_voxels):
    """Reassign small face-connected islands by contact area. Air is never painted."""
    if max_voxels <= 1:
        return 0
    merged = 0
    for slot in slots:
        components, n = ndimage.label(labels == slot)
        if not n:
            continue
        sizes = np.bincount(components.ravel())
        small = np.flatnonzero(sizes[1:] < max_voxels) + 1
        if not len(small):
            continue
        boxes = ndimage.find_objects(components)
        for i in small:
            box = tuple(slice(max(0, s.start - 1), s.stop + 1) for s in boxes[i - 1])
            region = labels[box]
            island = components[box] == i
            contacts = Counter()
            for axis in range(3):
                right = tuple(
                    slice(1, None) if j == axis else slice(None) for j in range(3)
                )
                left = tuple(
                    slice(None, -1) if j == axis else slice(None) for j in range(3)
                )
                contacts.update(region[left][island[right] & ~island[left]])
                contacts.update(region[right][island[left] & ~island[right]])
            contacts.pop(-1, None)
            if contacts:
                region[island] = contacts.most_common(1)[0][0]
                merged += 1
    return merged
