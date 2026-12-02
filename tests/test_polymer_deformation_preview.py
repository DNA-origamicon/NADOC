"""A routed periodic part must retain its native process through Bend creation."""
from uuid import uuid4
import pytest

from backend.api import headless_build as parts, part_deformation_preview as preview, state
from backend.api.routes_scaffold_routing import route_for_polymerization_endpoint
from backend.core.models import LatticeType
from backend.core.part_overlay_commands import command_input
from scripts.agent_structure_guard import audit


@pytest.mark.parametrize("length", [42, pytest.param(1236, marks=pytest.mark.slow)])
def test_periodic_prefix_can_prepare_evaluate_and_append_a_bend(length):
    with parts.scratch_session(LatticeType.HONEYCOMB):
        parts.create_bundle([[0,1],[1,1],[1,2],[1,3],[0,3],[0,2]], length, lattice=LatticeType.HONEYCOMB)
        parts.auto_scaffold()
        parts.full_autostaple()
        route_for_polymerization_endpoint()
        source = state.get_or_404().model_copy(deep=True)
    original = source.model_dump()
    clusters = [c.id for c in source.cluster_transforms]
    prepared = preview.prepare_creation_from_capture(source, feature_id=str(uuid4()),
        deformation_id=str(uuid4()), kind="bend",
        targets=[{"kind": "cluster", "id": cid} for cid in clusters], cluster_ids=clusters)
    seams = [f for f in source.forced_ligations if f.is_periodic_seam]
    span = sum(abs(f.three_prime_bp-f.five_prime_bp) for f in seams)/len(seams)
    patch = {
        "plane_a_bp": min(h.bp_start for h in source.helices),
        "plane_b_bp": max(h.bp_start+h.length_bp-1 for h in source.helices),
        "params": {"kind": "bend", "curvature_deg_per_bp": 360/(6*span),
                   "direction_deg": 0, "polymer_circle_count": 6},
    }
    if length == 1236:
        patch["params"].pop("polymer_circle_count")
        patch["params"]["curvature_deg_per_bp"] = 60.3229 / (patch["plane_b_bp"]-patch["plane_a_bp"])
    candidate = preview.evaluate(prepared, patch).design
    assert candidate.forced_ligations == source.forced_ligations
    result, _ = preview.prepare_creation_append(source, prepared, patch, lambda: None)
    assert [e.id for e in result.feature_log[:-1]] == [e.id for e in source.feature_log]
    assert [command_input(e) for e in result.feature_log[:-1]] == [command_input(e) for e in source.feature_log]
    assert len(result.deformations) == 1
    assert audit(result)["status"] == "verified"
    assert source.model_dump() == original
    if length == 1236:
        from backend.core.periodic_polymer import closure_residual
        angle, translation = closure_residual(result, 6)
        assert angle < .5 and translation < .5, (angle, translation)


def test_count_one_circle_controls_and_display_cross_language():
    """Native routed prefix and circle packets must open in the JS editor."""
    import json
    import shutil
    import subprocess
    from pathlib import Path
    from backend.api import part_deformation_preview_dto as dto
    node = shutil.which('node')
    if node is None:
        pytest.skip('Node required for native preview wire contract')
    with parts.scratch_session(LatticeType.SQUARE):
        parts.create_bundle([[0, 0], [0, 1], [1, 0], [1, 1], [2, 0], [2, 1]], 64,
                            lattice=LatticeType.SQUARE)
        parts.auto_scaffold()
        parts.full_autostaple()
        route_for_polymerization_endpoint()
        source = state.get_or_404().model_copy(deep=True)
    prepared = preview.prepare_creation_from_capture(source, feature_id=str(uuid4()),
        deformation_id=str(uuid4()), kind='bend', targets=None, cluster_ids=[])
    prefix = prepared.copy_prefix()
    a = min(h.bp_start for h in source.helices)
    b = max(h.bp_start + h.length_bp - 1 for h in source.helices)
    seams = [s for s in source.forced_ligations if s.is_periodic_seam]
    span = sum(abs(s.three_prime_bp - s.five_prime_bp) for s in seams) / len(seams)
    patch = dict(plane_a_bp=a, plane_b_bp=b,
                 params=dict(kind='bend', curvature_deg_per_bp=360/(span+1),
                             direction_deg=0, polymer_circle_count=1))
    evaluated = preview.evaluate(prepared, patch)
    packets = [dto.prepare_creation_display(prefix, prepared),
               dto.evaluate_display(prefix, evaluated, creation=True)]
    result, _ = preview.prepare_creation_append(source, prepared, patch, lambda: None)
    assert result.strands == source.strands
    assert result.forced_ligations == source.forced_ligations
    assert audit(result)['status'] == 'verified'
    edit = preview.prepare_from_capture(result, result.feature_log[-1].id)
    packets.append(dto.prepare_display(edit.copy_prefix(), preview.evaluate(edit, {})))
    program = r'''
import fs from 'node:fs'
import assert from 'node:assert/strict'
import * as THREE from './frontend/node_modules/three/build/three.module.js'
import { validateDeformationPreviewDisplay } from './frontend/src/features/deformation_preview_display.js'
import { buildDeformationPreviewLayer } from './frontend/src/scene/part_dna_comparison_layer.js'
for (const [i, p] of JSON.parse(fs.readFileSync(0, 'utf8')).entries()) {
  validateDeformationPreviewDisplay(p, {prepare:i!==1})
  const scene = new THREE.Scene()
  for (const pane of [p.before, p.candidate].filter(Boolean)) {
    const layer = buildDeformationPreviewLayer(pane, scene)
    assert.ok(layer.root.children.length)
    layer.dispose()
  }
  assert.equal(scene.children.length, 0)
}
'''
    completed = subprocess.run([node, '--input-type=module', '-e', program],
        input=json.dumps(packets), text=True, capture_output=True, timeout=30,
        cwd=Path(__file__).resolve().parents[1])
    assert completed.returncode == 0, completed.stderr
