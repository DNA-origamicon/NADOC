import { expect, it } from 'vitest'
import * as THREE from 'three'
import { buildHelixObjects } from './helix_renderer.js'
import { createHelixControllerRegistry } from './helix_controller_registry.js'

const helix = (id, x) => ({ id, bp_start: 0, length_bp: 4,
  axis_start: { x, y: 0, z: 0 }, axis_end: { x, y: 0, z: 1.336 } })
const domain = helix_id => ({ helix_id, start_bp: 0, end_bp: 3, direction: 'FORWARD' })
const design = { helices: [helix('a', 0), helix('b', 4), helix('c', 8)], strands: [
  { id: 's', strand_type: 'staple', domains: [domain('a'), domain('b'), domain('c')] },
], deformations: [] }

it('keeps domain ordinals, sparse instance IDs and mesh-specific cylinder ownership', () => {
  const scene = new THREE.Scene()
  const base = buildHelixObjects([], design, scene)
  const registry = createHelixControllerRegistry(base)
  expect(registry.then).toBeUndefined()
  const patch = buildHelixObjects([], design, new THREE.Group(), {}, [], null, 'full', { helixIds: new Set(['b']) })
  expect(patch.getCylinderDomainData().map(d => d.domainIndex)).toEqual([1])
  registry.replaceHelices(new Set(['b']), patch, () => {})
  const rows = registry.getCylinderDomainData()
  expect(rows.map(d => d.domainIndex)).toEqual([0, 2, 1])
  expect(base.getCylinderDomainAt(1)).toBeNull() // deleted slot is never renumbered
  expect(base.getCylinderDomainAt(2).helixId).toBe('c')
  registry.setDetailLevel(2)
  const targets = registry.cylinderPickTargets().filter(t => t.mesh.name === 'helixCylinders')
  expect(targets).toHaveLength(2)
  expect(targets[0].domainAt(0).helixId).toBe('a')
  expect(targets[1].domainAt(0).helixId).toBe('b') // same instance ID, different mesh
  expect(rows.find(d => d.helixId === 'b').instMesh).toBe(patch.getCylinderMesh())
  // Neither visibility, coloring nor pose writers may revive the retired slot.
  for (const update of [() => registry.setMode('normal'), () => registry.setHiddenNucs(new Set()),
    () => registry.applyDeformLerp(new Map(), new Map(), new Map(), new Map(), 1)]) {
    update()
    const m = new THREE.Matrix4(); base.getCylinderMesh().getMatrixAt(1, m)
    expect(new THREE.Vector3().setFromMatrixScale(m).length()).toBe(0)
    expect(base.getAxisArrows().some(a => a.helixId === 'b')).toBe(false)
  }
  scene.traverse(o => { if (!o.geometry?.userData?.shared) o.geometry?.dispose(); o.material?.dispose() })
})
