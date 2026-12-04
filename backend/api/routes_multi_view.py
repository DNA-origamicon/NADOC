"""Read-only multi-view projections. Never install, save or author a branch."""
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from backend.api import state, assembly_state
from backend.api.crud import _seek_feature_log
from backend.core.design_loadouts import decode_snapshot

router = APIRouter()


class ViewSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assembly: bool = False
    instance_id: str | None = Field(default=None, min_length=1)
    loadout_id: str | None = Field(default=None, min_length=1)
    position: int | None = Field(default=None, ge=-2)


class ViewPreview(ViewSelection):
    include_comparison: bool = False
    representation: Literal['hull-prism', 'cylinders', 'beads', 'full', 'surface',
                            'vdw', 'ballstick', 'stick', 'mrdna-coarse', 'mrdna-fine', 'oxdna'] = 'full'


def _source(body):
    from backend.api.assembly import _find_instance, _load_design_from_source, _assembly_source_path
    if body.assembly:
        assembly = assembly_state.get_or_404()
        if body.instance_id:
            inst = _find_instance(assembly, body.instance_id)
            return _load_design_from_source(inst.source, _assembly_source_path(assembly))
        if body.loadout_id:
            raise HTTPException(400, 'Choose a part instance to compare loadouts.')
        return assembly
    if body.instance_id:
        raise HTTPException(400, 'Instance selection requires assembly mode.')
    return state.get_or_404()


def _branch(source, loadout_id):
    if not loadout_id or loadout_id == source.active_loadout_id:
        return source
    selected = next((item for item in source.loadouts if item.id == loadout_id), None)
    if selected is None:
        raise HTTPException(404, 'Comparison loadout no longer exists.')
    try:
        return decode_snapshot(selected.design_snapshot_gz_b64)
    except Exception as exc:
        raise HTTPException(409, 'The selected loadout snapshot could not be restored.') from exc


def _selected(body, source=None):
    source = _source(body) if source is None else source
    is_part = not body.assembly or body.instance_id is not None
    return _branch(source, body.loadout_id) if is_part else source


@router.post('/multi-view/options')
def options(body: ViewSelection):
    source = _source(body)
    selected = _selected(body, source)
    return {
        'loadouts': [{'id': item.id, 'name': item.name} for item in getattr(source, 'loadouts', [])],
        'features': [{'position': i, 'label': getattr(item, 'label', None) or getattr(item, 'op_kind', None)
                      or getattr(item, 'kind', None) or f'Feature {i + 1}'}
                     for i, item in enumerate(selected.feature_log)],
    }


def _target(body, source=None):
    source = _selected(body, source)
    if body.position is None:
        return source
    if body.position >= len(source.feature_log):
        raise HTTPException(400, 'Comparison feature no longer exists.')
    if not body.assembly or body.instance_id:
        return _seek_feature_log(source.model_copy(deep=True), body.position)
    from backend.api.assembly import _materialize_pre_state, _materialize_post_state
    if not source.feature_log:
        return source
    result = (_materialize_pre_state(source.feature_log, 0, source) if body.position == -2
              else _materialize_post_state(source.feature_log,
                                          len(source.feature_log) - 1 if body.position == -1 else body.position, source))
    if result is None:
        raise HTTPException(409, 'This assembly feature has no recoverable historical state.')
    return result


def _geometry(design, representation, include_comparison=False):
    from backend.api.crud import _geometry_for_design, _inject_joint_world_axes
    from backend.core.deformation import deformed_helix_axes, _apply_ovhg_rotations_to_axes
    from backend.core.cpd_representation import inject_cpd_representation
    nucleotides = _geometry_for_design(design, measured_positioning=True, junction_balance=True)
    axes = deformed_helix_axes(design)
    _apply_ovhg_rotations_to_axes(design, axes, nucleotides)
    serialized = design.to_dict()
    inject_cpd_representation(serialized)
    _inject_joint_world_axes(serialized)
    result = {'design': serialized, 'nucleotides': nucleotides, 'helix_axes': axes}
    if include_comparison or representation in {'vdw', 'ballstick', 'stick'}:
        from backend.core.atomistic import atomistic_to_json, build_atomistic_model
        result['atoms'] = atomistic_to_json(build_atomistic_model(design, include_proteins=True, strand_loop_display=True))
    if representation in {'full', 'cylinders'}:
        from backend.core.atomistic import AtomisticModel, atomistic_to_json
        from backend.core.protein import build_protein_attachment_atoms
        atoms, bonds, _ = build_protein_attachment_atoms(design)
        result['proteins'] = atomistic_to_json(AtomisticModel(atoms=atoms, bonds=bonds))
    if representation == 'surface':
        from backend.api.routes_display_geometry import _build_design_surface_mesh
        from backend.core.surface import surface_to_json
        result['surface'] = surface_to_json(_build_design_surface_mesh(design, .20, .06, 1.30, 15, 'coarse'), design, color_mode='strand', t_ms=0)
    return result


@router.post('/multi-view/preview')
def preview(body: ViewPreview):
    from backend.api.assembly import (_assembly_source_path, _design_with_instance_overrides,
                                      _display_design, _linker_geometry_for_assembly)
    from backend.core.models import PartSourceInline
    original = _source(body)
    original_assembly = assembly_state.get_or_404() if body.assembly else None
    target = _target(body, original)
    if not body.assembly:
        result = {'part': _geometry(target, body.representation, body.include_comparison)}
    else:
        assembly = assembly_state.get_or_404()
        if body.instance_id:
            # A private display projection; never publish this as an authored assembly.
            assembly = assembly.model_copy(update={'instances': [
                inst.model_copy(update={'source': PartSourceInline(design=target)})
                if inst.id == body.instance_id else inst for inst in assembly.instances]})
        else:
            assembly = target
        records = {}
        # The shared renderer prepares hidden instance sources too; visibility is
        # applied by its instance table. Never leave its private API incomplete.
        for inst in assembly.instances:
            design = _display_design(_design_with_instance_overrides(inst, _assembly_source_path(assembly)))
            records[inst.id] = _geometry(design, body.representation, body.include_comparison)
        result = {'assembly': assembly.model_dump(mode='json'), 'instances': records,
                  'linkers': _linker_geometry_for_assembly(assembly)}
    # Fail rather than pair a stale projection with newly edited selector labels.
    if _source(body) != original or (body.assembly and assembly_state.get_or_404() is not original_assembly):
        raise HTTPException(409, 'Design changed while preparing comparison. Try again.')
    return result
