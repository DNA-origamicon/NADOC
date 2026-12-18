// @vitest-environment node
import { expect, it } from 'vitest'
import * as THREE from 'three'
import { buildHelixObjects } from './helix_renderer.js'
import { setNativePoseMap } from '../viewer/native_placement.js'

it('keeps stationary and moved straight-axis segments separate through history redraw and interpolation', () => {
  const design = { helices: [{ id: 'h', bp_start: 0, length_bp: 8,
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 2.672 } }], strands: [] }
  const segments = [
    { strand_id: 'a', domain_index: 0, bp_lo: 0, bp_hi: 3, start: [5, 0, 0], end: [5, 0, 1.336] },
    { strand_id: 'b', domain_index: 0, bp_lo: 4, bp_hi: 7, start: [0, 0, 1.336], end: [0, 0, 2.672] },
  ]
  const axes = { h: { start: [5, 0, 0], end: [5, 0, 2.672], segments } }
  const scene = new THREE.Scene()
  const ctrl = buildHelixObjects([], design, scene, {}, [], axes)
  const lines = []
  scene.traverse(o => { if (o.name === 'axisLine') lines.push(o) })
  const straight = new Map([['h', { start: new THREE.Vector3(0, 0, 0), end: new THREE.Vector3(0, 0, 2.672),
    segments: segments.map(s => ({ ...s, start: [0, 0, s.start[2]], end: [0, 0, s.end[2]] })) }]])
  expect(lines).toHaveLength(2)
  for (const t of [1, 0, .5, 1]) {
    ctrl.applyDeformLerp(new Map(), straight, new Map(), new Map(), t)
    expect(lines.map(o => o.position.x)).toEqual([5 * t, 0])
    expect(lines.map(o => o.position.z)).toEqual([.668, 2.004])
  }
  const posMap = new Map()
  for (let bp = 0; bp < 8; bp++) {
    const point = [0, 0, bp * .334]
    setNativePoseMap(posMap, new THREE.Vector3(...point), { helix_id: 'h', bp_index: bp, direction: 'FORWARD',
      placement_source: 'native-full-o5-v1', backbone_position: point, base_position: point,
      slab_position: point, slab_quaternion: [0, 0, 0, 1], base_normal: [1, 0, 0], axis_tangent: [0, 0, 1] })
  }
  const from = { posMap, axesMap: straight, bnMap: new Map() }
  const to = { posMap, axesMap: new Map([['h', { ...axes.h, start: new THREE.Vector3(...axes.h.start), end: new THREE.Vector3(...axes.h.end) }]]), bnMap: new Map() }
  for (const t of [0, .5, 1]) {
    ctrl.applyPositionLerp(from, to, t)
    expect(lines.map(o => o.position.x)).toEqual([5 * t, 0])
  }
  ctrl.revertToGeometry()
  expect(lines.map(o => o.position.x)).toEqual([5, 0])
  scene.traverse(o => { o.geometry?.dispose(); o.material?.dispose() })
})


it('clips a single curved Corner domain instead of extending its axis through empty stations', () => {
  const helix = { id: 'h', bp_start: 0, length_bp: 85,
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 84 } }
  // Incoming and outgoing wedges retain the original indexed path for frame
  // evaluation, but each has only one occupied domain after the cut.
  for (const [lo, hi] of [[0, 30], [49, 83]]) {
    const start = [lo * .1, 0, lo], end = [(hi + 1) * .1, 0, hi + 1]
    const samples = Array.from({ length: 13 }, (_, i) => [i * .7, 0, i * 7])
    const axes = { h: { start: samples[0], end: samples.at(-1), samples,
      segments: [{ strand_id: 's', domain_index: 0, bp_lo: lo, bp_hi: hi, start, end }] } }
    const scene = new THREE.Scene()
    const ctrl = buildHelixObjects([], { helices: [helix], strands: [] }, scene, {}, [], axes)
    const arrow = ctrl.getAxisArrows()[0]
    expect(arrow.shaft).toBeFalsy()
    expect(arrow.segments).toHaveLength(1)
    const curve = arrow.segments[0].tubeMesh.geometry.parameters.path
    expect(curve.points[0].toArray()).toEqual(start)
    expect(curve.points.at(-1).toArray()).toEqual(end)
    expect(curve.points.every(p => p.z >= lo && p.z <= hi + 1)).toBe(true)
    scene.traverse(o => { o.geometry?.dispose(); o.material?.dispose() })
  }
})

it('tracks a Revolute arc on first draw, view switches and position-only edits', () => {
  const helix = { id: 'rim', bp_start: 0, length_bp: 85,
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 28.39 } }
  function arc(radius) {
    const samples = Array.from({length: 13}, (_, i) => {
      const angle = i * 7 * .334 / radius
      return [radius * (1 - Math.cos(angle)), 0, radius * Math.sin(angle)]
    })
    const start = samples[0], end = samples.at(-1)
    return { helix_id: helix.id, start, end, samples, segments: [
      { strand_id: 's', domain_index: 0, bp_lo: 0, bp_hi: 84, start, end },
    ] }
  }
  const scene = new THREE.Scene()
  const first = arc(12), second = arc(19)
  const ctrl = buildHelixObjects([], { helices: [helix], strands: [] }, scene, {}, [], { rim: first })
  const [seg] = ctrl.getAxisArrows()[0].segments
  function check(axis) {
    expect(seg.mesh.visible).toBe(false)
    expect(seg.tubeMesh.visible).toBe(true)
    expect(seg.tubeMesh.geometry.parameters.path.points.map(p => p.toArray())).toEqual(axis.samples)
  }
  check(first)
  ctrl.setAxisShaftMode('straight')
  expect(seg.mesh.visible).toBe(true)
  expect(seg.tubeMesh.visible).toBe(false)
  const straight = new Map([['rim', {segments: [{start: [0, 0, 0], end: [0, 0, 28.39]}]}]])
  ctrl.applyDeformLerp(new Map(), straight, new Map(), new Map(), 0)
  expect(seg.mesh.scale.y * seg.adjLen).toBeCloseTo(28.39)
  let disposed = 0
  seg.tubeMesh.geometry.addEventListener('dispose', () => disposed++)
  ctrl.applyPositionsUpdate({}, [second])
  expect(disposed).toBe(1)
  expect(seg.tubeMesh.visible).toBe(false)
  ctrl.setAxisShaftMode('deformed')
  check(second)
  scene.traverse(o => { o.geometry?.dispose(); o.material?.dispose() })
})
