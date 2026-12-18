import { afterEach, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import positions from './fixtures/native_animation_positions.json'
import { createStraightPoseCache } from './straight_pose_cache.js'
import { initDeformView } from './deform_view.js'
import { initUnfoldView } from './unfold_view.js'
import { nativeMapPosition, validateNativePoseMap } from '../viewer/native_placement.js'
import { store } from '../state/store.js'

vi.mock('../api/client.js', () => ({ getStraightGeometry: vi.fn(async () => {}) }))
vi.mock('./glow_layer.js', () => ({ createGlowLayer: () => ({ dispose() {}, refresh() {} }) }))
vi.mock('../state/store.js', () => ({ store: { getState: vi.fn(), setState: vi.fn(), subscribe: vi.fn() } }))
afterEach(() => vi.clearAllMocks())

it('updates both live views from exact consecutive attachment receipts and restores fresh poses on undo', async () => {
  const design = () => ({ id: 'part', helices: [], strands: [], deformations: [{}], cluster_transforms: [],
    overhangs: [], overhang_connections: [], extensions: [] })
  let state = { currentDesign: design(), currentGeometry: [], straightGeometry: [],
    currentHelixAxes: {}, straightHelixAxes: {}, unfoldSpacing: 3 }
  const listeners = new Set()
  store.subscribe.mockImplementation(fn => { listeners.add(fn); return () => listeners.delete(fn) })
  store.getState.mockImplementation(() => state)
  const renderer = { getCrossHelixConnections: () => [], flushExtraBaseMeshes() {},
    applyDeformLerp: vi.fn(), setAxisShaftMode() {} }
  const poses = createStraightPoseCache({ baseVectors: true })
  const unfold = initUnfoldView(new THREE.Scene(), renderer, null, null, null, null, null, poses)
  const deform = initDeformView(renderer, null, null, null, null, null, null, poses)
  async function publish(next) {
    const previous = state
    state = next
    for (const fn of listeners) await fn(state, previous)
  }
  const record = (helix, shift = 0, copy = 0) => ({ ...structuredClone(positions[0]),
    helix_id: helix, copy_k: copy, backbone_position: [shift, 1, 2], slab_position: [shift + 1, 2, 3] })
  const axes = shift => ({ start: [shift, 0, 0], end: [shift, 0, 10] })
  const original = { ...state, currentGeometry: [], straightGeometry: [record('fixed'), record('moving')],
    straightHelixAxes: { fixed: axes(0), moving: axes(0) } }
  try {
    await publish(original)
    const fixedUnfold = unfold.getStraightPosMap().get('fixed:0:FORWARD')
    const fixedDeform = renderer.applyDeformLerp.mock.lastCall[0].get('fixed:0:FORWARD')
    expect(fixedDeform).toBe(fixedUnfold)
    for (const revision of [1, 2]) {
      const previous = state, delta = [record('moving', revision * 10), record('moving', revision * 10 + 1, 1)]
      const next = { ...previous, currentDesign: design(), currentGeometry: [],
        straightGeometry: [previous.straightGeometry[0], ...delta],
        straightHelixAxes: { fixed: previous.straightHelixAxes.fixed, moving: axes(revision * 10) } }
      next.nativeAttachmentUpdate = { sourceDesign: previous.currentDesign, sourceGeometry: previous.currentGeometry,
        sourceStraightGeometry: previous.straightGeometry, sourceStraightHelixAxes: previous.straightHelixAxes,
        design: next.currentDesign, geometry: next.currentGeometry, straightGeometry: next.straightGeometry,
        straightHelixAxes: next.straightHelixAxes, baseRevision: revision, revision: revision + 1,
        changedHelixIds: ['moving'], straightNucleotides: delta, straightAxes: { moving: next.straightHelixAxes.moving } }
      await publish(next)
      const maps = [unfold.getStraightPosMap(), renderer.applyDeformLerp.mock.lastCall[0]]
      expect(maps[0].get('fixed:0:FORWARD')).toBe(fixedUnfold)
      expect(maps[1].get('fixed:0:FORWARD')).toBe(fixedDeform)
      for (const map of maps) {
        expect(() => validateNativePoseMap(map)).not.toThrow()
        expect(map.get('moving:0:FORWARD').nativeCopies).toHaveLength(2)
        expect(nativeMapPosition(map, delta[1], 1).nativePlacement).toEqual(delta[1])
      }
    }
    await publish({ ...original, currentGeometry: [], currentDesign: design(), nativeAttachmentUpdate: null })
    for (const map of [unfold.getStraightPosMap(), renderer.applyDeformLerp.mock.lastCall[0]]) {
      expect(map.get('moving:0:FORWARD').nativeCopies).toHaveLength(1)
      expect(map.get('moving:0:FORWARD').nativePlacement).toEqual(original.straightGeometry[1])
    }
    expect(unfold.getStraightPosMap().get('fixed:0:FORWARD')).not.toBe(fixedUnfold)
  } finally { deform.dispose(); unfold.dispose() }
})
