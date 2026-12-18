"""First-class revolute authoring using canonical extrusion and analytic Bend.

The centerline radius is rounded to an integral number of B-DNA rise steps.
A full revolution reserves its final step for the seam, as count-one Bend does.
New authoring creates geometry only. Older combined histories retain their
versioned replay builder; molecular placement is unchanged.
"""
import math
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from backend.core.constants import BDNA_RISE_PER_BP as RISE
from backend.core.models import BendParams, DeformationOp


class RevoluteRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    history_seed: uuid.UUID = Field(default_factory=uuid.uuid4)
    cells: list[tuple[StrictInt, StrictInt]] = Field(min_length=1, max_length=16641)
    plane: Literal['XY', 'XZ', 'YZ'] = 'XY'
    radius_nm: float = Field(default=30, gt=0, le=10000, allow_inf_nan=False)
    degrees: float = Field(default=360, gt=0, le=360, allow_inf_nan=False)
    strand_filter: Literal['both', 'scaffold', 'staples'] = 'both'
    routing: Literal['none', 'existing-periodic-v1'] = 'none'
    expected_design_id: str | None = None
    expected_revision: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode='before')
    @classmethod
    def history_version(cls, value):
        if isinstance(value, dict) and '_proof_version' in value:
            if type(value['_proof_version']) is not int or value['_proof_version'] != 1:
                raise ValueError('Unsupported Revolute history version')
            return {k: v for k, v in value.items() if k != '_proof_version'}
        return value

    @model_validator(mode='after')
    def bounded(self):
        if len(set(self.cells)) != len(self.cells) or any(abs(v) > 10000 for c in self.cells for v in c):
            raise ValueError('Select unique lattice cells within ±10000')
        if self.expected_revision is not None and self.expected_design_id is None:
            raise ValueError('A revision guard requires a design ID')
        revolute_dimensions(self)
        return self


def revolute_dimensions(body):
    steps = round(body.radius_nm * math.radians(body.degrees) / RISE)
    if steps < 2:
        raise ValueError('Increase the radius or angle to span at least two base-pair steps')
    count = steps if body.degrees == 360 else steps + 1
    if count * len(body.cells) > 200_000:
        raise ValueError('Revolute exceeds 200000 base-pair cells')
    return dict(length_bp=count, steps=steps, realized_radius_nm=steps * RISE / math.radians(body.degrees))


def prepare_revolute(design, body, *, assess=False):
    from backend.api.crud import BundleSegmentRequest, _build_extrude_segment
    from backend.core.cluster_reconcile import reconcile_cluster_membership
    from backend.core.lattice_occupancy import require_vacant_lattice_cells
    require_vacant_lattice_cells(design, body.cells, body.plane)
    dimensions = revolute_dimensions(body)
    def extrude(length):
        return _build_extrude_segment(design, BundleSegmentRequest(
            cells=[list(c) for c in body.cells], plane=body.plane,
            length_bp=length, strand_filter=body.strand_filter,
            ligate_adjacent=False, history_seed=body.history_seed))
    length = dimensions['length_bp']
    from backend.core.revolute_routing import nearest_repeat_length, MAX_ROUTING_CELLS
    if (body.routing != 'none' and body.degrees == 360 and body.strand_filter == 'both'
            and length * len(body.cells) <= MAX_ROUTING_CELLS):
        length = nearest_repeat_length(design, body, length, extrude)
    updated, report = extrude(length)
    old_ids = {h.id for h in design.helices}
    ids = [h.id for h in updated.helices if h.id not in old_ids]
    # Freeze legacy unscoped overlays so an additive tool cannot alter old DNA
    # or accidentally apply an old bend to the new feature.
    ops = [op if op.affected_helix_ids else op.model_copy(update={'affected_helix_ids': sorted(old_ids)})
           for op in design.deformations]
    op = DeformationOp(id='revolute_' + str(body.history_seed), type='bend',
        plane_a_bp=0, plane_b_bp=length - 1,
        affected_helix_ids=ids, params=BendParams(
            curvature_deg_per_bp=body.degrees / dimensions['steps'],
            direction_deg=90 if body.plane == 'YZ' else 0,
            polymer_circle_count=1 if body.degrees == 360 else None))
    from backend.core.revolute_routing import scoped_new_bundle, route_bundle, routing_report
    bundle = scoped_new_bundle(design, updated, op)
    details = dict(realized_radius_nm=dimensions['realized_radius_nm'])
    feasibility = routing_report(bundle, details['realized_radius_nm'], body.degrees)
    if body.routing != 'none' and not feasibility['errors']:
        try:
            bundle, details = route_bundle(bundle, body)
            feasibility = routing_report(bundle, details['realized_radius_nm'], body.degrees, routed=True)
            feasibility['warnings'].extend(details['warnings'])
            updated = updated.copy_with(
                helices=[h for h in updated.helices if h.id in old_ids] + bundle.helices,
                strands=[s for s in design.strands] + bundle.strands,
                crossovers=[*design.crossovers, *bundle.crossovers],
                forced_ligations=[*design.forced_ligations, *bundle.forced_ligations])
            op = bundle.deformations[0]
        except ValueError as exc:
            message = str(exc)
            for helix in sorted(bundle.helices, key=lambda h: -len(h.id)):
                message = message.replace(helix.id, f'Helix {helix.label}')
            feasibility['errors'].append(message)
            feasibility['status'] = 'blocked'
    if feasibility['errors'] and not assess:
        raise ValueError('; '.join(feasibility['errors']))
    updated = updated.copy_with(deformations=[*ops, op])
    updated = reconcile_cluster_membership(design, updated, report)
    return updated, {**dimensions, 'length_bp': length, **details, 'feasibility': feasibility}


def revolute_mutation_report(design, result):
    """An independent ring must not inherit the source frame's placement."""
    from backend.core.cluster_reconcile import MutationReport
    old = {h.id for h in design.helices}
    return MutationReport(new_helix_origins={h.id: None for h in result.helices if h.id not in old})


def build_revolute(design, body):
    # Historical, geometry-only commands predate feasibility enforcement.
    # Replaying them must reproduce their original construction unchanged.
    return prepare_revolute(design, body, assess=body.routing == 'none')[0]


def revolute_preview(design, body):
    from backend.core.deformation import deformed_helix_axes
    result, details = prepare_revolute(design, body, assess=True)
    old_ids = {h.id for h in design.helices}
    axes = deformed_helix_axes(result)
    return {**details, 'helix_paths_nm':
            [a['samples'] for a in axes if a['helix_id'] not in old_ids]}
