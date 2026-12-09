import { describe, it, expect } from 'vitest'
import * as THREE from 'three'
import { initOverhangLocations } from './overhang_locations.js'

// Rendering DTOs only: no authored molecular structures or persisted designs.
function overlay(angle, { canonical = true, cluster = false } = {}) {
  const scene = new THREE.Scene()
  const locations = initOverhangLocations(scene)
  const rotation = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), angle)
  const pose = cluster
    ? new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), 0.6)
    : new THREE.Quaternion()
  const rotate = (v, bend = false) => {
    const p = new THREE.Vector3(...v)
    if (bend) p.applyQuaternion(rotation)
    return p.applyQuaternion(pose).toArray()
  }
  const straight = [0, 21].map(bp => ({
    helix_id: 'test', bp_index: bp, direction: 'FORWARD', strand_type: 'staple',
    is_five_prime: true, backbone_position: rotate([1, 0, bp * 0.334]),
    axis_tangent: rotate([0, 0, 1]), base_normal: rotate([1, 0, 0]),
  }))
  const bent = straight.map((n, i) => ({ ...n,
    backbone_position: rotate([1, 0, n.bp_index * 0.334], !!i),
    axis_tangent: rotate([0, 0, 1], !!i), base_normal: rotate([1, 0, 0], !!i),
  }))
  locations.rebuild({ helices: [{ id: 'test', grid_pos: [0, 0], length_bp: 42,
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 14 } }],
  cluster_transforms: cluster ? [{ helix_ids: ['test'], rotation: pose.toArray(),
    pivot: [0, 0, 0], translation: [0, 0, 0] }] : [],
  }, bent, canonical ? { candidateGeometry: straight } : {})
  return { locations, straight, bent, arrows: scene.getObjectByName('overhang-locations').children }
}
const direction = arrow => new THREE.Vector3(0, 1, 0).applyQuaternion(arrow.quaternion)

describe('overhang location directions', () => {
  for (const cluster of [false, true]) {
    it(`follows the local bend and committed cluster pose (cluster=${cluster})`, () => {
      const { arrows, bent } = overlay(1.2, { cluster })
      expect(arrows).toHaveLength(2)
      arrows.forEach((arrow, i) => {
        expect(direction(arrow).dot(new THREE.Vector3(...bent[i].axis_tangent))).toBeCloseTo(0, 10)
      })
      expect(direction(arrows[0]).distanceTo(direction(arrows[1]))).toBeGreaterThan(0.5)
    })
  }
  it('stays normal during deformation interpolation and restores both endpoints', () => {
    const { locations, arrows, straight, bent } = overlay(1.2)
    const positions = new Map(straight.map(n => [`test:${n.bp_index}:FORWARD`, new THREE.Vector3(...n.backbone_position)]))
    const end = direction(arrows[1])
    for (const t of [0, 0.25, 0.5, 0.75, 1, 0, 1]) {
      locations.applyDeformLerp(positions, new Map(), t)
      const tangent = new THREE.Vector3(...straight[1].axis_tangent).lerp(new THREE.Vector3(...bent[1].axis_tangent), t).normalize()
      expect(direction(arrows[1]).dot(tangent)).toBeCloseTo(0, 10)
      expect(direction(arrows[1]).length()).toBeCloseTo(1, 10)
      if (t === 1) expect(direction(arrows[1]).distanceTo(end)).toBeCloseTo(0, 10)
    }
  })
  it('uses local tangents without a separate straight geometry response', () => {
    const { arrows, bent } = overlay(0.6, { canonical: false })
    expect(arrows).toHaveLength(2)
    expect(direction(arrows[1]).dot(new THREE.Vector3(...bent[1].axis_tangent))).toBeCloseTo(0, 10)
  })
})


it('highlights only the nearest arrow and clears it when disabled or rebuilt', () => {
  const { locations, arrows } = overlay(0)
  const camera = new THREE.OrthographicCamera(-10, 10, 10, -10, 0.1, 100)
  camera.position.z = 50
  const canvas = { getBoundingClientRect: () => ({ left: 0, top: 0, width: 200, height: 200 }) }
  expect(locations.nearestAt(110, 100, camera, canvas)).toBeNull()
  locations.setVisible(true)
  const entry = locations.nearestAt(110, 100, camera, canvas)
  expect(entry).not.toBeNull()
  locations.setHovered(entry)
  expect(entry.arrow.cone.material.color.getHex()).toBe(0xffe066)
  expect(arrows.filter(a => a.cone.material.color.getHex() === 0xffe066)).toHaveLength(1)
  locations.setVisible(false)
  expect(entry.arrow.cone.material.color.getHex()).toBe(0x00e5ff)
  locations.setVisible(true)
  locations.setHovered(entry)
  locations.rebuild(null, null)
  expect(entry.arrow.cone.material.color.getHex()).toBe(0x00e5ff)
  expect(locations.nearestAt(110, 100, camera, canvas)).toBeNull()
})
