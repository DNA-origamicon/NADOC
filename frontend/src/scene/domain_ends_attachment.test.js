import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import * as THREE from 'three'

const state = vi.hoisted(() => ({ value: {}, listeners: [] }))
vi.mock('../state/store.js', () => ({ store: {
  getState: () => state.value,
  subscribe: fn => { state.listeners.push(fn); return () => {} },
} }))
import { initDomainEnds } from './domain_ends.js'

let controllers
beforeEach(() => {
  controllers = []
  state.value = { showHelixLabels: true }
  state.listeners = []
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
    beginPath() {}, arc() {}, fill() {}, stroke() {}, fillText() {},
  })
})
afterEach(() => { controllers.forEach(c => c.dispose()); vi.restoreAllMocks() })

function setup() {
  const scene = new THREE.Scene(), canvas = document.createElement('canvas')
  const controller = initDomainEnds(scene, new THREE.PerspectiveCamera(), canvas)
  controllers.push(controller)
  const receive = state.listeners.at(-1)
  return { controller, scene, receive }
}

function fixture() {
  const helices = [0, 1].map(i => ({ id: `h${i}`, label: i + 1, bp_start: 0,
    length_bp: 8, axis_start: { x: i * 5, y: 0, z: 0 }, axis_end: { x: i * 5, y: 0, z: 3 } }))
  return { helices, strands: helices.map(h => ({ id: `strand-${h.id}`, strand_type: 'staple',
    domains: [{ helix_id: h.id, start_bp: 0, end_bp: 7, direction: 'FORWARD' }] })),
  deformations: [], extensions: [], overhangs: [] }
}

function send(view, design, axes, receipt, previous = {}) {
  const geometry = []
  const next = { currentDesign: design, currentHelixAxes: axes, currentGeometry: geometry,
    showHelixLabels: true,
    nativeAttachmentUpdate: receipt ? { design, geometry } : null }
  state.value = next
  view.receive(next, previous)
  return next
}

it('retains GPU resources but reproduces fresh native end poses and exact owners after attachment', () => {
  const reuse = setup(), source = fixture()
  const before = send(reuse, source, {})
  const originalMeshes = new Set(reuse.scene.children[0].children)
  const after = structuredClone(source)
  after.strands.push({ ...after.strands[1], id: 'new-bound-handle' })
  const axes = { h1: { start: [10, 11, 12], end: [11, 13, 15] } }
  send(reuse, after, axes, true, before)
  expect(new Set(reuse.scene.children[0].children)).toEqual(originalMeshes)
  const fresh = setup()
  send(fresh, after, axes)
  expect(reuse.controller.getEndTable()).toEqual(fresh.controller.getEndTable())
  expect(reuse.controller.getVRToolEndTable()).toEqual(fresh.controller.getVRToolEndTable())
  expect(reuse.controller.getEndTable().filter(e => e.helixId === 'h1')
    .every(e => e.owners.some(owner => owner.strandId === 'new-bound-handle'))).toBe(true)
})

it('removes disappeared ends and label textures while preserving unrelated end resources', () => {
  const reuse = setup(), source = fixture()
  const before = send(reuse, source, {})
  const original = [...reuse.scene.children[0].children]
  const disposed = new Set()
  for (const mesh of original) mesh.material.addEventListener('dispose', () => disposed.add(mesh))
  const after = structuredClone(source)
  after.helices = [after.helices[1]]
  after.strands = [after.strands[1]]
  const next = send(reuse, after, {}, true, before)
  expect(disposed.size).toBe(6)
  expect(reuse.scene.children[0].children).toHaveLength(6)
  expect(reuse.scene.children[0].children.every(m => original.includes(m) && !disposed.has(m))).toBe(true)
  const fresh = setup()
  send(fresh, after, {})
  expect(reuse.controller.getEndTable()).toEqual(fresh.controller.getEndTable())
  // An unrelated update has no attachment receipt and keeps the full path.
  send(reuse, structuredClone(after), {}, false, next)
  expect(disposed.size).toBe(12)
})

it('keeps hidden disks pickable and allocates label textures only when shown', () => {
  const view = setup()
  const initial = { currentDesign: fixture(), currentGeometry: [], currentHelixAxes: {}, showHelixLabels: false }
  state.value = initial
  view.receive(initial, {})
  view.scene.updateMatrixWorld(true)
  const [ring, disk, label] = view.scene.children[0].children
  expect([ring, disk, label].every(o => o.visible && !o.material.visible)).toBe(true)
  expect(label.material.map).toBeNull()
  const normal = new THREE.Vector3(0, 0, 1).applyQuaternion(disk.quaternion)
  const ray = new THREE.Raycaster(disk.position.clone().add(normal), normal.negate())
  expect(ray.intersectObject(disk).length).toBeGreaterThan(0)
  state.value = { ...initial, showHelixLabels: true }
  view.receive(state.value, initial)
  expect(label.material.visible).toBe(true)
  expect(label.material.map.isCanvasTexture).toBe(true)
})
