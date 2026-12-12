import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { initSequenceOverlay } from './sequence_overlay.js'

const overlays = []
beforeEach(() => {
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
    clearRect: vi.fn(), fillText: vi.fn(),
  })
})
afterEach(() => { for (const overlay of overlays.splice(0)) overlay.dispose(); vi.restoreAllMocks() })

const nuc = (letter, x = 1) => ({ helix_id: 'h', bp_index: 0, direction: 'FORWARD',
  strand_id: 's', strand_type: 'staple', nucleobase: letter, backbone_position: [x, 0, 0] })
const design = id => ({ id, strands: [{ id: 's', strand_type: 'staple' }] })
const axes = () => ({ h: { start: [0, 0, 0], end: [0, 0, 5] } })
function harness(initial = {}) {
  let state = { currentDesign: design('part'), currentGeometry: [nuc('A')], currentHelixAxes: axes(),
    showSequences: false, debugOverlayActive: false, ...initial }
  const subscribers = new Set()
  const store = { getState: () => state,
    subscribe(fn) { subscribers.add(fn); return () => subscribers.delete(fn) },
    setState(patch) { const previous = state; state = { ...state, ...patch }; for (const fn of subscribers) fn(state, previous) } }
  const scene = new THREE.Scene()
  const initialize = () => { const overlay = initSequenceOverlay(scene, store); overlays.push(overlay); return overlay }
  return { store, scene, initialize, subscribers }
}
function position(scene, letter) {
  const mesh = scene.getObjectByName(`seqLabel_${letter}`)
  expect(mesh).toBeTruthy()
  const matrix = new THREE.Matrix4(); mesh.getMatrixAt(0, matrix)
  return new THREE.Vector3().setFromMatrixPosition(matrix)
}
function expectPosition(actual, expected) {
  expect(actual.distanceTo(new THREE.Vector3(...expected))).toBeLessThan(1e-5)
}

describe('sequence overlay visibility and native pose ownership', () => {
  it('does no hidden geometry work and builds only the latest labels on show', () => {
    const h = harness(), overlay = h.initialize()
    const unread = new Proxy([], { get() { throw new Error('Hidden geometry was scanned') } })
    h.store.setState({ currentGeometry: unread, currentDesign: design('part') })
    h.store.setState({ currentGeometry: [nuc('C', 4)], currentDesign: design('part') })
    expect(h.scene.children).toHaveLength(0)
    expect(HTMLCanvasElement.prototype.getContext).not.toHaveBeenCalled()
    h.store.setState({ showSequences: true })
    expectPosition(position(h.scene, 'C'), [4.28, 0, 0])
    expect(h.scene.getObjectByName('seqLabel_A')).toBeUndefined()
    expect(HTMLCanvasElement.prototype.getContext).toHaveBeenCalledTimes(1)
    overlay.setVisible(false); overlay.setVisible(true)
    expect(HTMLCanvasElement.prototype.getContext).toHaveBeenCalledTimes(1)
  })

  it('retains hidden resources until latest replacement and releases only owned buffers', () => {
    const h = harness({ showSequences: true }); h.initialize()
    const old = h.scene.getObjectByName('seqLabel_A')
    const sharedDispose = vi.spyOn(old.geometry, 'dispose'), instanceDispose = vi.spyOn(old, 'dispose')
    const materialDispose = vi.spyOn(old.material, 'dispose')
    h.store.setState({ showSequences: false })
    h.store.setState({ currentGeometry: [nuc('T', 7)] })
    expect(h.scene.getObjectByName('seqLabel_A')).toBe(old)
    expect(old.parent.visible).toBe(false)
    expect(instanceDispose).not.toHaveBeenCalled()
    h.store.setState({ showSequences: true })
    expectPosition(position(h.scene, 'T'), [7.28, 0, 0])
    expect(instanceDispose).toHaveBeenCalledOnce()
    expect(materialDispose).toHaveBeenCalledOnce()
    expect(sharedDispose).not.toHaveBeenCalled()
  })

  it.each([false, true])('reapplies current unfold positions after a rebuild when visible=%s', visible => {
    const h = harness({ showSequences: visible })
    let overlay
    h.store.subscribe((next, previous) => {
      if (next.currentGeometry === previous.currentGeometry) return
      overlay.applyUnfoldOffsets(new Map([['h', new THREE.Vector3(0, 12, 0)]]), 0.5,
        new Map([['h:0:FORWARD', new THREE.Vector3(3, 0, 2)]]))
    })
    overlay = h.initialize()
    h.store.setState({ currentGeometry: [nuc('G', 8)], currentHelixAxes: axes() })
    if (!visible) h.store.setState({ showSequences: true })
    expectPosition(position(h.scene, 'G'), [3.28, 6, 2])
  })

  it('keeps the latest expanded-spacing layout while hidden', () => {
    const h = harness(), overlay = h.initialize()
    const offsets = new Map([['h', new THREE.Vector3(0, 10, 0)]])
    overlay.applyUnfoldOffsets(offsets, 0.2, null)
    overlay.applyUnfoldOffsets(offsets, 0.8, null)
    h.store.setState({ showSequences: true })
    expectPosition(position(h.scene, 'A'), [1.28, 8, 0])
  })

  it('does not reuse a previous model layout after replacement or empty input', () => {
    const h = harness(), overlay = h.initialize()
    overlay.applyUnfoldOffsets(new Map([['h', new THREE.Vector3(0, 50, 0)]]), 1,
      new Map([['h:0:FORWARD', new THREE.Vector3(99, 0, 0)]]))
    h.store.setState({ currentDesign: design('other'), currentGeometry: [nuc('T', 6)] })
    h.store.setState({ showSequences: true })
    expectPosition(position(h.scene, 'T'), [6.28, 0, 0])
    h.store.setState({ currentDesign: null, currentGeometry: [] })
    expect(h.scene.children).toHaveLength(0)
  })

  it('unsubscribes on disposal and cannot rebuild from later edits or direct calls', () => {
    const h = harness({ showSequences: true }), overlay = h.initialize()
    expect(h.subscribers.size).toBe(1)
    overlay.dispose()
    expect(h.subscribers.size).toBe(0)
    h.store.setState({ currentGeometry: [nuc('G')], showSequences: true })
    overlay.setVisible(true)
    overlay.applyUnfoldOffsets(new Map(), 1)
    expect(h.scene.children).toHaveLength(0)
  })
})
