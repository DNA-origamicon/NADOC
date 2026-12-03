import { expect, it } from 'vitest'
import { atomOffset, createGeometryState } from './atomistic_renderer/geometry_builder.js'
import * as THREE from 'three'
import { addRevoluteExpansion, circleFrame, displayHelixOffset, expandRevoluteTube } from './revolute_expansion.js'

const points = (radius, angle = 360, z = 0, center = new THREE.Vector3()) => Array.from({ length: 60 }, (_, i) =>
  new THREE.Vector3(radius * Math.cos(i / 60 * angle * Math.PI / 180), radius * Math.sin(i / 60 * angle * Math.PI / 180), z).add(center))
function fixture(angle = 360, transform = p => p) {
  const curves = [points(20, angle, -1), points(22.25, angle, 1)].map(ps => ps.map(transform))
  const design = { helices: ['a', 'b'].map(id => ({ id, axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 20 } })),
    deformations: [{ id: 'revolute_test', type: 'bend', affected_helix_ids: ['a','b'], plane_a_bp: 0, plane_b_bp: 59 }] }
  const geometry = curves.flatMap((ps, h) => ps.map((p, bp_index) => ({ helix_id: ['a','b'][h], bp_index, helical_site: { axis_point: p.toArray() } })))
  return { design, geometry, curves }
}
it.each([360, 120, 20])('expands %s° rings and arcs about their actual center in a posed plane', angle => {
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(.3, .6, .9)), center = new THREE.Vector3(50, -12, 7)
  const f = fixture(angle, p => p.applyQuaternion(q).add(center))
  const before = JSON.stringify(f)
  const offsets = addRevoluteExpansion(new Map(), f.design, f.geometry, {}, 4.5)
  expect(offsets.radial.size).toBe(2)
  expect(offsets.centers.get('a').distanceTo(center)).toBeLessThan(1e-7)
  for (const [h, ps] of f.curves.entries()) for (const [bp, axis] of ps.entries()) {
    const off = offsets.at(['a','b'][h], axis, bp)
    expect(axis.clone().add(off).distanceTo(center)).toBeCloseTo(2 * axis.distanceTo(center), 8)
    // Both sides of a base pair/each atom receive exactly the axis displacement.
    expect(offsets.at(['a','b'][h], axis.clone().addScalar(1), bp).distanceTo(off)).toBe(0)
  }
  expect(JSON.stringify(f)).toBe(before)
})
it('preserves straight offsets and rejects noncircular axes', () => {
  expect(circleFrame([[0,0,0],[1,0,0],[2,0,0]])).toBeNull()
  const offsets = new Map([['straight', new THREE.Vector3(1,2,3)]])
  expect(displayHelixOffset(offsets, 'straight', [99,99,99], 1)).toEqual(new THREE.Vector3(1,2,3))
})
it('keeps tube thickness and restores native vertices exactly on collapse', () => {
  const f = fixture(), offsets = addRevoluteExpansion(new Map(), f.design, f.geometry, {}, 4.5)
  const mesh = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(f.curves[0], true), 120, .5, 8, true))
  const attr = mesh.geometry.attributes.position, before = attr.array.slice()
  expandRevoluteTube(mesh, 'a', offsets, 1)
  for (let i = 0; i < attr.count; i++) {
    const original = new THREE.Vector3().fromArray(before, i * 3)
    expect(Math.hypot(attr.getX(i), attr.getY(i)) - 40).toBeCloseTo(Math.hypot(original.x, original.y) - 20, 4)
  }
  expandRevoluteTube(mesh, 'a', offsets, 0)
  expect(attr.array).toEqual(before)
  mesh.geometry.dispose(); mesh.material.dispose()
})
it('uses a separate center for each Revolute feature', () => {
  const a = fixture(), b = fixture(180, p => p.add(new THREE.Vector3(100, 0, 0)))
  b.design.helices.forEach(h => { h.id += '2' })
  b.geometry.forEach(n => { n.helix_id += '2' })
  b.design.deformations[0].affected_helix_ids = ['a2','b2']
  const offsets = addRevoluteExpansion(new Map(), { helices: [...a.design.helices,...b.design.helices], deformations: [...a.design.deformations,...b.design.deformations] }, [...a.geometry,...b.geometry], {}, 5)
  expect(offsets.centers.get('a').length()).toBeLessThan(1e-8)
  expect(offsets.centers.get('a2').distanceTo(new THREE.Vector3(100,0,0))).toBeLessThan(1e-8)
})

it('moves atoms at the same base together and blends interhelix bridge offsets', () => {
  const f = fixture(), offsets = addRevoluteExpansion(new Map(), f.design, f.geometry, {}, 4.5)
  const state = createGeometryState()
  const atom = { helix_id: 'a', bp_index: 5, x: 18, y: 8, z: 2 }
  const expected = offsets.at('a', atom, 5)
  expect(atomOffset(state, atom, offsets, 1)).toEqual(expected)
  expect(atomOffset(state, { ...atom, x: 19, z: 3 }, offsets, 1)).toEqual(expected)
  const bridge = { ...atom, aux_helix_id: 'b', aux_t: .4 }
  expect(atomOffset(state, bridge, offsets, .5)).toEqual(expected.clone().lerp(offsets.at('b', atom), .4).multiplyScalar(.5))
})
it('restores tube buffers when switching to a nonradial display layout', () => {
  const f = fixture(), offsets = addRevoluteExpansion(new Map(), f.design, f.geometry, {}, 4.5)
  const mesh = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(f.curves[0], true), 32, .5, 6, true))
  const original = mesh.geometry.attributes.position.array.slice()
  expandRevoluteTube(mesh, 'a', offsets, 1)
  expandRevoluteTube(mesh, 'a', new Map(), 1)
  expect(mesh.geometry.attributes.position.array).toEqual(original)
  mesh.geometry.dispose(); mesh.material.dispose()
})
