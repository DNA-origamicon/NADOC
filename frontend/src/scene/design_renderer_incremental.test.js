import { expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { initDesignRenderer } from './design_renderer.js'
import { createMockStore } from '../test-helpers/mock_store.js'
import { setNativePoseMap } from '../viewer/native_placement.js'

const nuc = (helix_id, strand_id, x, bp_index = 0, direction = 'FORWARD') => ({
  helix_id, strand_id, strand_type: 'staple', bp_index, direction, domain_index: 0,
  is_five_prime: bp_index === 0, is_three_prime: bp_index === 1,
  backbone_position: [x, 0, bp_index], base_position: [x - .5, 0, bp_index],
  slab_position: [x - .33, 0, bp_index], slab_quaternion: [0, Math.SQRT1_2, Math.SQRT1_2, 0],
  base_normal: [-1, 0, 0], axis_tangent: [0, 0, 1], placement_source: 'native-full-o5-v1',
})
const strand = (id, helix_id) => ({ id, strand_type: 'staple',
  domains: [{ helix_id, start_bp: 0, end_bp: 1, direction: 'FORWARD' }] })
const pair = (hid, sid, x) => [nuc(hid, sid, x), nuc(hid, sid, x, 1)]
const matrix = e => { const m = new THREE.Matrix4(); e.instMesh.getMatrixAt(e.id, m); return m }

it('retains live buffers across strand relocation, corona replacement, views and subsequent edits', () => {
  vi.useFakeTimers()
  const design = { id: 'incremental', helices: [], strands: [strand('keep', 'fixed'), strand('bound', '__np__a'),
    strand('corona', '__np__b')], crossovers: [], forced_ligations: [], extensions: [], overhangs: [],
    deformations: [], cluster_transforms: [] }
  const initial = [...pair('fixed', 'keep', 1), ...pair('__np__a', 'bound', 3), ...pair('__np__b', 'corona', 4)]
  const state = createMockStore({ currentDesign: design, currentGeometry: initial, currentHelixAxes: {},
    strandColors: {}, strandGroups: [], loopStrandIds: [] })
  const scene = new THREE.Scene(), renderer = initDesignRenderer(scene, state)
  try {
    const ctrl = renderer.getHelixCtrl(), retained = renderer.getBackboneEntries().filter(e => e.nuc.helix_id === 'fixed')
    const retired = renderer.getBackboneEntries().filter(e => e.nuc.helix_id !== 'fixed')
    const retainedMatrices = retained.map(e => matrix(e).toArray())
    const buffer = retained[0].instMesh.instanceMatrix.array
    const retiredBuffers = new Set(retired.map(e => e.instMesh.instanceMatrix))
    const first = [...pair('fixed', 'keep', 1), ...pair('target', 'bound', 9), ...pair('__np__b', 'corona', 10)]
    const nextDesign = { ...design, strands: [strand('keep', 'fixed'), strand('bound', 'target'), strand('corona', '__np__b')] }
    state.setState({ currentGeometry: first, currentDesign: nextDesign,
      lastPartialChangedHelixIds: ['__np__a', 'target', '__np__b'],
      nativeAttachmentUpdate: { geometry: first, design: nextDesign } })
    expect(renderer.getHelixCtrl()).toBe(ctrl)
    expect(ctrl.controllerCount()).toBe(2)
    expect(renderer.getBackboneEntries()).toHaveLength(6)
    expect(renderer.getBackboneEntries().filter(e => e.nuc.helix_id === 'fixed')).toEqual(retained)
    expect(retained[0].instMesh.instanceMatrix.array).toBe(buffer)
    expect(retained.map(e => matrix(e).toArray())).toEqual(retainedMatrices)
    expect(renderer.consumeNativePoseBatch(first, nextDesign)).toBe(true)
    const picked = renderer.getBackboneEntries().find(e => e.nuc.helix_id === 'target')
    const pick = () => {
      scene.updateMatrixWorld(true)
      return new THREE.Raycaster(picked.pos.clone().add(new THREE.Vector3(0, 5, 0)), new THREE.Vector3(0, -1, 0))
        .intersectObject(picked.instMesh).some(hit => hit.instanceId === picked.id)
    }
    expect(pick()).toBe(true) // cache bounds at the initial native pose
    const straight = new Map()
    for (const n of first) setNativePoseMap(straight, new THREE.Vector3(...n.backbone_position).addScalar(-2), {
      ...n, slab_position: n.slab_position.map(v => v - 2), backbone_position: n.backbone_position.map(v => v - 2),
    })
    for (const t of [0, .5, 1]) {
      renderer.applyDeformLerp(straight, new Map(), new Map(), new Map(), t)
      for (const e of renderer.getBackboneEntries())
        expect(new THREE.Vector3().setFromMatrixPosition(matrix(e)).x).toBeCloseTo(e.nuc.backbone_position[0] - 2 * (1 - t))
      expect(pick()).toBe(true)
    }
    renderer.setHiddenNucs(new Set(['h:target'])); renderer.setHiddenNucs(new Set())
    renderer.setMode('normal'); renderer.setDetailLevel(2); renderer.setDetailLevel(0)
    renderer.setBeadScale(retired[0], 2) // stale selection cannot resurrect retired GPU slots
    for (const e of retired) expect(new THREE.Vector3().setFromMatrixScale(matrix(e)).length()).toBe(0)
    const target = renderer.getBackboneEntries().find(e => e.nuc.helix_id === 'target')
    renderer.setEntryColor(target, 0xff0000)
    const color = new THREE.Color(); target.instMesh.getColorAt(target.id, color)
    expect(color.getHex()).toBe(0xff0000)
    scene.updateMatrixWorld(true)
    const ray = new THREE.Raycaster(target.pos.clone().add(new THREE.Vector3(0, 5, 0)), new THREE.Vector3(0, -1, 0))
    expect(ray.intersectObject(target.instMesh).some(hit => hit.instanceId === target.id)).toBe(true)
    const second = first.map(n => n.helix_id === '__np__b' ? { ...n, backbone_position: [12, 0, n.bp_index],
      slab_position: [11.67, 0, n.bp_index] } : n)
    const secondDesign = { ...nextDesign }
    // A changed axis forces structural replacement even though site count matches.
    state.setState({ currentGeometry: second, currentDesign: secondDesign, currentHelixAxes: { __np__b: {} },
      lastPartialChangedHelixIds: ['__np__b'], nativeAttachmentUpdate: { geometry: second, design: secondDesign } })
    expect(ctrl.controllerCount()).toBe(3)
    expect(renderer.getBackboneEntries()).toContain(target)
    expect(renderer.getBackboneEntries()).toHaveLength(6)
    expect(renderer.getBackboneEntries().filter(e => e.nuc.helix_id === '__np__b').every(e => e.pos.x === 12)).toBe(true)
    ctrl.applyRepOverrides(new Map([['__np__b:0', 'surface']]))
    expect(ctrl.columnRepAt('__np__b', 0)).toBe('surface') // synthetic carriers have no axis arrow
    const versions = [...retiredBuffers].map(a => a.version)
    vi.advanceTimersByTime(10000)
    expect(ctrl.controllerCount()).toBe(3)
    expect([...retiredBuffers].map(a => a.version)).toEqual(versions)
    expect(renderer.getBackboneEntries()).toContain(target)
  } finally { renderer.dispose(); vi.useRealTimers() }
})

it('keeps scaffold boundary arcs and never joins across domains omitted from a patch', () => {
  const domains = ['a', 'b', 'a'].map((helix_id, i) => ({ helix_id, direction: 'FORWARD', start_bp: i * 2, end_bp: i * 2 + 1 }))
  const design = { id: 'boundary', helices: [], strands: [{ id: 's', strand_type: 'staple', domains }],
    crossovers: [{ id: 'pending', half_a: { helix_id: 'a', index: 0, strand: 'FORWARD' },
      half_b: { helix_id: 'b', index: 2, strand: 'FORWARD' } }],
    forced_ligations: [], extensions: [], overhangs: [], deformations: [], cluster_transforms: [] }
  const geometry = domains.flatMap((d, domain_index) => [0, 1].map(i => ({
    ...nuc(d.helix_id, 's', domain_index * 5, d.start_bp + i), domain_index,
  })))
  const state = createMockStore({ currentDesign: design, currentGeometry: geometry, currentHelixAxes: {},
    strandColors: {}, strandGroups: [], loopStrandIds: [] })
  const renderer = initDesignRenderer(new THREE.Scene(), state)
  try {
    const retained = renderer.getBackboneEntries().filter(e => e.nuc.helix_id === 'b')
    const updated = geometry.map(n => n.helix_id === 'a' ? { ...n,
      backbone_position: n.backbone_position.map(v => v + 10), slab_position: n.slab_position.map(v => v + 10) } : n)
    state.setState({ currentGeometry: updated, currentHelixAxes: { a: {} }, lastPartialChangedHelixIds: ['a'] })
    expect(renderer.getHelixCtrl().controllerCount()).toBe(2)
    expect(renderer.getBackboneEntries().filter(e => e.nuc.helix_id === 'b')).toEqual(retained)
    const connections = renderer.getCrossHelixConnections()
    expect(connections).toHaveLength(3)
    expect(connections.filter(c => c.isBackboneBond).map(c => [c.fromNuc.bp_index, c.toNuc.bp_index])).toEqual([[1, 2], [3, 4]])
    expect(connections[0].from.x).toBe(10)
    expect(connections[0].to.x).toBe(5)
    // 3 local bonds + 2 shared arcs. In particular no a:1 -> a:4 bond.
    expect(renderer.getConeEntries()).toHaveLength(3)
    expect(renderer.getConeEntries().some(e => e.fromNuc.bp_index === 1 && e.toNuc.bp_index === 4)).toBe(false)
    const audit = renderer.debugRenderedAudit()
    expect(audit.bond_audit.n_bonds).toBe(5)
    expect(audit.inventory.cross_helix_bonds).toBe(2)
  } finally { renderer.dispose() }
})

it('routes fluorophore selection to its live owner and preserves its terminal connection', () => {
  const tip = { ...nuc('__ext_tail', 's', 2, 1), is_modification: true, modification: 'cy3', extension_id: 'tail' }
  const geometry = [nuc('__ext_tail', 's', 1), tip]
  const design = { id: 'fluoro', helices: [], strands: [strand('s', '__ext_tail')], crossovers: [],
    forced_ligations: [], extensions: [], overhangs: [], deformations: [], cluster_transforms: [] }
  const state = createMockStore({ currentDesign: design, currentGeometry: geometry, currentHelixAxes: {},
    strandColors: {}, strandGroups: [], loopStrandIds: [] })
  const renderer = initDesignRenderer(new THREE.Scene(), state)
  try {
    const old = renderer.getFluoroEntries()[0]
    renderer.setBeadScale(old, 2)
    expect(new THREE.Vector3().setFromMatrixScale(matrix(old)).x).toBe(2)
    const updated = geometry.map(n => ({ ...n, backbone_position: n.backbone_position.map(v => v + 3),
      slab_position: n.slab_position.map(v => v + 3) }))
    state.setState({ currentGeometry: updated, lastPartialChangedHelixIds: ['__ext_tail'] })
    const live = renderer.getFluoroEntries()[0]
    expect(live).not.toBe(old)
    expect(renderer.getConeEntries()).toHaveLength(1)
    renderer.setBeadScale(live, 3); renderer.setBeadScale(old, 4)
    expect(new THREE.Vector3().setFromMatrixScale(matrix(live)).x).toBe(3)
    expect(new THREE.Vector3().setFromMatrixScale(matrix(old)).length()).toBe(0)
  } finally { renderer.dispose() }
})

it('retains insert buffers while refreshing endpoint frames to match an independent full build', () => {
  const geometry = [nuc('a', 's', 1), nuc('b', 't', 5, 0, 'REVERSE'), nuc('c', 'u', 10), nuc('d', 'v', 14, 0, 'REVERSE')]
  const design = { id: 'inserts', helices: [], strands: [strand('s', 'a'), strand('t', 'b'), strand('u', 'c'), strand('v', 'd')],
    crossovers: [['xo', 'a', 'b'], ['unaffected', 'c', 'd']].map(([id, a, b]) => ({ id, extra_bases: 'TT',
      half_a: { helix_id: a, index: 0, strand: 'FORWARD' }, half_b: { helix_id: b, index: 0, strand: 'REVERSE' } })),
    forced_ligations: [], extensions: [], overhangs: [], deformations: [], cluster_transforms: [] }
  const makeState = (currentGeometry, currentDesign = design) => createMockStore({ currentGeometry, currentDesign, currentHelixAxes: {},
    strandColors: {}, strandGroups: [], loopStrandIds: [] })
  const state = makeState(geometry), renderer = initDesignRenderer(new THREE.Scene(), state)
  let reference
  try {
    const old = renderer.getCrossoverDisplay()
    old.beadsMesh.computeBoundingSphere()
    const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI / 3)
    const moved = geometry.map(n => {
      if (n.helix_id !== 'a') return n
      const next = { ...n }
      for (const field of ['backbone_position', 'base_position', 'slab_position'])
        next[field] = new THREE.Vector3(...n[field]).applyQuaternion(q).add(new THREE.Vector3(0, 20, 10)).toArray()
      for (const field of ['base_normal', 'axis_tangent']) next[field] = new THREE.Vector3(...n[field]).applyQuaternion(q).toArray()
      next.slab_quaternion = q.clone().multiply(new THREE.Quaternion(...n.slab_quaternion)).toArray()
      return next
    })
    state.setState({ currentGeometry: moved, currentHelixAxes: { a: {} }, lastPartialChangedHelixIds: ['a'] })
    expect(renderer.getHelixCtrl().controllerCount()).toBe(2)
    reference = initDesignRenderer(new THREE.Scene(), makeState(structuredClone(moved)))
    const current = renderer.getCrossoverDisplay(), expected = reference.getCrossoverDisplay()
    current.beadsMesh.updateWorldMatrix(true, false)
    const beadMatrix = new THREE.Matrix4(); current.beadsMesh.getMatrixAt(0, beadMatrix)
    const beadPoint = new THREE.Vector3().setFromMatrixPosition(beadMatrix)
    expect(new THREE.Raycaster(beadPoint.clone().add(new THREE.Vector3(0, 5, 0)), new THREE.Vector3(0, -1, 0))
      .intersectObject(current.beadsMesh).some(hit => hit.instanceId === 0)).toBe(true)
    for (const field of ['beadsMesh', 'slabsMesh', 'connMesh', 'slabConnMesh']) {
      expect(current[field]).toBe(old[field])
      expect(current[field].count).toBe(expected[field].count)
      for (let i = 0; i < current[field].count; i++) {
        const a = new THREE.Matrix4(), b = new THREE.Matrix4()
        current[field].getMatrixAt(i, a); expected[field].getMatrixAt(i, b)
        a.elements.forEach((v, j) => expect(v).toBeCloseTo(b.elements[j], 5))
      }
    }
  } finally { reference?.dispose(); renderer.dispose() }
})
