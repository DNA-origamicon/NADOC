import { createDisplayGeometry } from './display_geometry.js'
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

// Native straight responses strip the cluster transform. A frame delta
// computed from this pair must apply the committed rotation exactly once.
function transformedOverlay({ angle = -69.6, twist = 0, bend = 0, normals = true, deformT = 1 } = {}) {
  const scene = new THREE.Scene()
  const locations = initOverhangLocations(scene)
  const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), angle * Math.PI / 180)
  const straight = [39, 40].map((bp, i) => ({
    helix_id: 'stem', strand_type: 'staple', strand_id: 's', domain_index: i, bp_index: bp,
    direction: 'REVERSE', is_five_prime: !i, is_three_prime: !!i,
    backbone_position: [0, 1, bp * 0.334], axis_tangent: [0, 0, 1],
    base_normal: normals ? [1, 0, 0.1] : undefined,
  }))
  const rotations = [q, q.clone().multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(bend, 0, twist)))]
  const posed = straight.map((n, i) => {
    const rotate = v => new THREE.Vector3(...v).applyQuaternion(rotations[i]).toArray()
    return { ...n, axis_tangent: rotate(n.axis_tangent), backbone_position: rotate(n.backbone_position),
      base_normal: normals ? rotate(n.base_normal) : undefined }
  })
  const design = { lattice_type: 'SQUARE', helices: [{ id: 'stem', grid_pos: [0, 0], length_bp: 64,
    twist_per_bp_rad: Math.PI * 3 / 16, axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 21.376 } }],
    cluster_transforms: [{ helix_ids: ['stem'], rotation: q.toArray(), pivot: [0, 0, 0], translation: [0, 0, 0] }] }
  locations.rebuild(design, posed, { candidateGeometry: straight, deformT })
  const arrows = scene.getObjectByName('overhang-locations').children
  expect(arrows).toHaveLength(2)
  return { locations, straight, posed, arrows, rotations }
}

it.each([
  { angle: -69.6 }, { angle: -90 }, { angle: 0.1 }, { angle: 180 },
  { angle: 52, normals: false }, { angle: 35, bend: -1.75, twist: 1.3 },
])('transports each local lattice direction once through the displayed frame %j', opts => {
  const { arrows, rotations, posed } = transformedOverlay(opts)
  arrows.forEach((arrow, i) => {
    const actual = direction(arrow)
    expect(actual.dot(new THREE.Vector3(...posed[i].axis_tangent))).toBeCloseTo(0, 10)
    expect(actual.distanceTo(new THREE.Vector3(0, -1, 0).applyQuaternion(rotations[i]))).toBeCloseTo(0, 10)
  })
})

it('toggles on in the straight frame and follows a scoped cluster drag without moving the other domain', () => {
  const { arrows, locations, straight, rotations } = transformedOverlay({ deformT: 0 })
  const y = new THREE.Vector3(0, -1, 0)
  expect(direction(arrows[0]).distanceTo(y)).toBeCloseTo(0, 10)
  expect(arrows[0].position.toArray()).toEqual(straight[0].backbone_position)
  locations.applyDeformLerp(null, null, 1)
  const stationary = arrows[0].position.clone()
  const scope = [{ strand_id: 's', domain_index: 1 }]
  const drag = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, 0, 0.7))
  locations.captureClusterBase(['stem'], false, scope)
  locations.applyClusterTransform(['stem'], new THREE.Vector3(), new THREE.Vector3(), drag, scope)
  expect(arrows[0].position.equals(stationary)).toBe(true)
  expect(direction(arrows[0]).distanceTo(y.clone().applyQuaternion(rotations[0]))).toBeCloseTo(0, 10)
  expect(direction(arrows[1]).distanceTo(y.applyQuaternion(rotations[1]).applyQuaternion(drag))).toBeCloseTo(0, 10)
})

it('tracks a live displacement frame and returns to the committed direction on reset', () => {
  const scene = new THREE.Scene()
  const display = createDisplayGeometry(scene)
  const locations = initOverhangLocations(scene, display)
  const n = { helix_id: 'h', bp_index: 0, direction: 'FORWARD', strand_type: 'staple',
    is_five_prime: true, axis_tangent: [0, 0, 1], base_normal: [1, 0, 0], backbone_position: [1, 0, 0] }
  display.beginGeneration([n])
  locations.setVisible(true)
  locations.rebuild({ helices: [{ id: 'h', grid_pos: [0, 0], length_bp: 21,
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 7 } }] }, [n])
  const arrow = scene.getObjectByName('overhang-locations').children[0]
  const original = direction(arrow)
  display.setSimulation([{ ...n, axis_tangent: [1, 0, 0], base_normal: [0, 0, -1], backbone_position: [2, 3, 4] }])
  expect(arrow.position.toArray()).toEqual([2, 3, 4])
  expect(direction(arrow).x).toBeCloseTo(0, 10)
  display.setSimulation(null)
  expect(arrow.position.toArray()).toEqual(n.backbone_position)
  expect(direction(arrow).distanceTo(original)).toBeCloseTo(0, 10)
  locations.dispose()
})
