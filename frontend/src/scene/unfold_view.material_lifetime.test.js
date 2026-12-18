import { beforeEach, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { initUnfoldView } from './unfold_view.js'
import { store } from '../state/store.js'

vi.mock('./glow_layer.js', () => ({ createGlowLayer: () => ({ dispose() {}, refresh() {} }) }))
vi.mock('../state/store.js', () => ({ store: { getState: vi.fn(), subscribe: vi.fn() } }))

beforeEach(() => vi.clearAllMocks())

function fixture() {
  const listeners = new Set()
  store.subscribe.mockImplementation(fn => { listeners.add(fn); return () => listeners.delete(fn) })
  store.getState.mockReturnValue({ unfoldSpacing: 3, currentDesign: { helices: [], strands: [] } })
  let connections = ['scaffold', 'staple'].map(strand_type => ({
    from: new THREE.Vector3(), to: new THREE.Vector3(4, 0, 0), color: 0xff0000,
    fromHelixId: 'a', toHelixId: 'b',
    fromNuc: { helix_id: 'a', bp_index: 0, direction: 'FORWARD', strand_type },
    toNuc: { helix_id: 'b', bp_index: 0, direction: 'FORWARD', strand_type },
  }))
  const scene = new THREE.Scene(), renderer = {
    getCrossHelixConnections: () => connections, flushExtraBaseMeshes() {},
  }
  const view = initUnfoldView(scene, renderer)
  return { scene, view, renderer, listeners, replace: value => { connections = value }, connections }
}

it('keeps exact separate scaffold/staple materials through rebuild and empty history states, then releases once', () => {
  const f = fixture(), disposals = []
  f.view.refreshExternalGeometry()
  const first = ['scaffold', 'staple'].map(type => f.scene.getObjectByName(`xoverArcMerged_${type}`))
  expect(first[0].material).not.toBe(first[1].material)
  const oldGeometry = first.map(line => vi.spyOn(line.geometry, 'dispose'))
  first.forEach((line, i) => line.material.addEventListener('dispose', () => disposals.push(i)))
  try {
    f.replace(f.connections.map(c => ({ ...c, color: 0x00ff00, to: new THREE.Vector3(9, 0, 0) })))
    f.view.refreshExternalGeometry()
    const replacement = ['scaffold', 'staple'].map(type => f.scene.getObjectByName(`xoverArcMerged_${type}`))
    for (let i = 0; i < replacement.length; i++) {
      expect(replacement[i]).not.toBe(first[i])
      expect(replacement[i].material).toBe(first[i].material)
      expect(oldGeometry[i]).toHaveBeenCalledTimes(1)
      const positions = replacement[i].geometry.attributes.position
      expect(positions.getX(positions.count - 1)).toBe(9)
      expect(replacement[i].geometry.attributes.color.itemSize).toBe(4)
    }
    expect(disposals).toEqual([])
    f.replace([]); f.view.refreshExternalGeometry()
    expect(f.scene.getObjectByName('xoverArcMerged_scaffold')).toBeUndefined()
    f.replace(f.connections); f.view.refreshExternalGeometry()
    expect(f.scene.getObjectByName('xoverArcMerged_scaffold').material).toBe(first[0].material)
    expect(f.scene.getObjectByName('xoverArcMerged_staple').material).toBe(first[1].material)
  } finally { f.view.dispose() }
  f.view.dispose()
  expect(disposals.sort()).toEqual([0, 1])
  expect(f.listeners.size).toBe(0)
  expect(f.scene.getObjectByName('xoverArcLines')).toBeUndefined()
})

it('does not share owned materials between view controllers', () => {
  const a = fixture(), b = fixture()
  try {
    a.view.refreshExternalGeometry(); b.view.refreshExternalGeometry()
    expect(a.scene.getObjectByName('xoverArcMerged_scaffold').material)
      .not.toBe(b.scene.getObjectByName('xoverArcMerged_scaffold').material)
  } finally { a.view.dispose(); b.view.dispose() }
})

it('suppresses fully collapsed line buffers and brings them back for Full', () => {
  const f = fixture()
  try {
    f.view.refreshExternalGeometry()
    const line = f.scene.getObjectByName('xoverArcMerged_staple')
    const material = line.material
    expect(material.visible).toBe(true)
    f.renderer.columnRepAt = () => 'cylinders'
    f.view.refreshArcVisibility()
    expect(material.visible).toBe(false)
    f.renderer.columnRepAt = () => 'full'
    f.view.refreshArcVisibility()
    expect(material.visible).toBe(true)
  } finally { f.view.dispose() }
})
