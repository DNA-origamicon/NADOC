// @vitest-environment node
import { expect, it } from 'vitest'
import * as THREE from 'three'
import { buildHelixObjects } from './helix_renderer.js'

it('shows a curved cylinder override in Full mode and restores Full when cleared', () => {
  const scene = new THREE.Scene()
  const helix = { id: 'h', bp_start: 0, length_bp: 8,
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 2.672 } }
  const samples = Array.from({ length: 8 }, (_, bp) => [bp * bp * .02, 0, bp * .334])
  const design = { helices: [helix], strands: [{ id: 's', strand_type: 'staple',
    domains: [{ helix_id: 'h', start_bp: 0, end_bp: 7, direction: 'FORWARD' }] }] }
  const axes = { h: { start: samples[0], end: samples.at(-1), samples } }
  const geometry = samples.map((p, bp) => ({ helix_id: 'h', bp_index: bp, direction: 'FORWARD',
    strand_id: 's', strand_type: 'staple', domain_index: 0, copy_k: 0,
    placement_source: 'native-full-o5-v1', backbone_position: p, base_position: p,
    slab_position: p, slab_quaternion: [0, 0, 0, 1], base_normal: [1, 0, 0], axis_tangent: [0, 0, 1] }))
  const ctrl = buildHelixObjects(geometry, design, scene, {}, [], axes)
  const tubes = scene.getObjectByName('curvedCylGroup')
  expect(tubes.children.length).toBeGreaterThan(0)
  expect(tubes.visible).toBe(false)
  ctrl.applyRepOverrides(new Map(samples.map((_, bp) => [`h:${bp}`, 'cylinders'])))
  expect(tubes.visible).toBe(true)
  expect(tubes.children.some(mesh => mesh.material.opacity > 0)).toBe(true)
  ctrl.setDetailLevel(2)
  ctrl.setDetailLevel(0)
  expect(tubes.visible).toBe(true)
  ctrl.applyRepOverrides(new Map())
  expect(tubes.visible).toBe(false)
  scene.traverse(object => {
    if (!object.geometry?.userData?.shared) object.geometry?.dispose()
    for (const material of Array.isArray(object.material) ? object.material : object.material ? [object.material] : []) material.dispose()
  })
})
