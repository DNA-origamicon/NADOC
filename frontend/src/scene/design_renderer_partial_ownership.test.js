import { expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { createMockStore } from '../test-helpers/mock_store.js'
import { initDesignRenderer } from './design_renderer.js'

const controllers = vi.hoisted(() => [])
vi.mock('./helix_renderer.js', async original => ({
  ...await original(), buildStapleColorMap: () => new Map(),
  buildHelixObjects: geometry => {
    const entries = geometry.map(nuc => ({ nuc, pos: new THREE.Vector3(...nuc.backbone_position) }))
    const ctrl = new Proxy({ root: new THREE.Group(), backboneEntries: entries, slabEntries: entries,
      coneEntries: [], getFluoroEntries: () => [], getPaletteColors: () => new Map(),
      lookupEntry: () => null, getCrossHelixConnections: () => [],
      setBeadScale: vi.fn(), setEntryColor: vi.fn(), setHiddenNucs: vi.fn(),
    }, { get: (target, key) => key in target ? target[key] : () => {} })
    ctrl.root.add(new THREE.Mesh(new THREE.BufferGeometry(), new THREE.MeshBasicMaterial()))
    controllers.push(ctrl)
    return ctrl
  },
}))
vi.mock('./crossover_connections.js', () => ({ buildCrossoverConnections: () => null }))

it('keeps partial scene poses, selection writers and synthetic suppression aligned', () => {
  vi.useFakeTimers(); controllers.length = 0
  const nuc = (helix_id, x) => ({ helix_id, bp_index: 0, direction: 'FORWARD', backbone_position: [x, 0, 0] })
  const design = { helices: [{ id: 'h' }, { id: 'other' }], crossovers: [], forced_ligations: [],
    extensions: [], overhangs: [], deformations: [], cluster_transforms: [],
    strands: [{ id: 's', strand_type: 'staple', domains: [
      { helix_id: 'h', start_bp: 0, end_bp: 0, direction: 'FORWARD' },
    ] }] }
  const store = createMockStore({ currentDesign: null, currentGeometry: null, currentHelixAxes: {},
    strandColors: {}, strandGroups: [], loopStrandIds: [] })
  const renderer = initDesignRenderer(new THREE.Scene(), store)
  try {
    store.setState({ currentDesign: design, currentGeometry: [nuc('h', 1), nuc('other', 2), nuc('__np__a', 3)] })
    const base = controllers[0], retired = base.backboneEntries[0], keep = base.backboneEntries[1]
    store.setState({ currentGeometry: [nuc('h', 9), nuc('other', 2), nuc('__np__a', 10)],
      lastPartialChangedHelixIds: ['h', '__np__a'] })
    expect(controllers).toHaveLength(2)
    const patch = controllers[1]
    expect(patch.backboneEntries).toHaveLength(2) // not a complete rebuild
    expect(renderer.getBackboneEntries()).toEqual([keep, ...patch.backboneEntries])
    expect(renderer.getDisplayGeometry().position(nuc('h', 0)).x).toBe(9)
    renderer.setBeadScale(patch.backboneEntries[0], 2)
    renderer.setBeadScale(keep, 3)
    renderer.setBeadScale(retired, 4)
    expect(patch.setBeadScale).toHaveBeenCalledExactlyOnceWith(patch.backboneEntries[0], 2)
    expect(base.setBeadScale).toHaveBeenCalledExactlyOnceWith(keep, 3)
    renderer.setHiddenNucs(new Set(['h:other']))
    renderer.setHiddenNucs(new Set())
    expect(base.setHiddenNucs.mock.calls.at(-1)[0]).toEqual(new Set(['h:h', 'h:__np__a']))
    expect(patch.setHiddenNucs.mock.calls.at(-1)[0]).toEqual(new Set())
    store.setState({ currentGeometry: [nuc('h', 12), nuc('other', 2), nuc('__np__a', 10)],
      lastPartialChangedHelixIds: ['h'] })
    expect(controllers).toHaveLength(3)
    expect(controllers[2].backboneEntries).toHaveLength(3)
    expect(renderer.getBackboneEntries()).toEqual(controllers[2].backboneEntries)
    expect(renderer.getDisplayGeometry().position(nuc('h', 0)).x).toBe(12)
  } finally { renderer.dispose(); vi.useRealTimers() }
})

it('holds detached attachment resources until the new draw while retaining shared geometry', async () => {
  controllers.length = 0
  const nuc = { helix_id: 'h', bp_index: 0, direction: 'FORWARD', backbone_position: [1, 0, 0] }
  const design = { helices: [{ id: 'h' }], crossovers: [], forced_ligations: [],
    extensions: [], overhangs: [], deformations: [], cluster_transforms: [], strands: [] }
  const store = createMockStore({ currentDesign: null, currentGeometry: null, currentHelixAxes: {},
    strandColors: {}, strandGroups: [], loopStrandIds: [] })
  const renderer = initDesignRenderer(new THREE.Scene(), store)
  try {
    store.setState({ currentDesign: design, currentGeometry: [nuc] })
    const old = controllers[0].root, mesh = old.children[0]
    const disposed = vi.fn(), sharedDisposed = vi.fn()
    mesh.geometry.addEventListener('dispose', disposed)
    const shared = new THREE.BufferGeometry()
    shared.userData.shared = true
    shared.addEventListener('dispose', sharedDisposed)
    old.add(new THREE.Mesh(shared, new THREE.MeshBasicMaterial()))
    const geometry = [{ ...nuc, backbone_position: [2, 0, 0] }], nextDesign = { ...design }
    store.setState({ currentDesign: nextDesign, currentGeometry: geometry,
      nativeAttachmentUpdate: { design: nextDesign, geometry } })
    expect(old.parent).toBeNull()
    expect(disposed).not.toHaveBeenCalled()
    controllers[1].root.children[0].onAfterRender()
    await Promise.resolve()
    expect(disposed).toHaveBeenCalledTimes(1)
    expect(sharedDisposed).not.toHaveBeenCalled()
  } finally { renderer.dispose() }
})

it('rebuilds the complete native attachment controller before deformation subscribers run', () => {
  vi.useFakeTimers(); controllers.length = 0
  const nuc = (helix_id, x) => ({ helix_id, bp_index: 0, direction: 'FORWARD', backbone_position: [x, 0, 0] })
  const design = { helices: [{ id: 'h' }, { id: 'other' }], crossovers: [], forced_ligations: [],
    extensions: [], overhangs: [], deformations: [], cluster_transforms: [], strands: [] }
  const store = createMockStore({ currentDesign: null, currentGeometry: null, currentHelixAxes: {},
    strandColors: {}, strandGroups: [], loopStrandIds: [] })
  const renderer = initDesignRenderer(new THREE.Scene(), store)
  try {
    store.setState({ currentDesign: design, currentGeometry: [nuc('h', 1), nuc('other', 2), nuc('__np__a', 3)] })
    const retired = controllers[0].backboneEntries[0]
    const nextDesign = { ...design }
    const nextGeometry = [nuc('h', 9), nuc('other', 2), nuc('__np__a', 10)]
    store.setState({ currentDesign: nextDesign, currentGeometry: nextGeometry,
      lastPartialChangedHelixIds: ['h', '__np__a'],
      nativeAttachmentUpdate: { design: nextDesign, geometry: nextGeometry } })
    expect(controllers).toHaveLength(2)
    expect(controllers[1].backboneEntries).toHaveLength(3)
    expect(renderer.getBackboneEntries()).toEqual(controllers[1].backboneEntries)
    expect(renderer.getBackboneEntries()).not.toContain(retired)
    expect(renderer.getDisplayGeometry().position(nuc('h', 0)).x).toBe(9)
    // Deform-view must retain the authoritative matrices from this rebuild.
    expect(renderer.consumeNativePoseBatch(nextGeometry)).toBe(true)
    expect(renderer.consumeNativePoseBatch(nextGeometry)).toBe(false)

    // A previous receipt must not force unrelated partial updates to rebuild.
    store.setState({ currentGeometry: [nuc('h', 12), nuc('other', 2), nuc('__np__a', 10)],
      lastPartialChangedHelixIds: ['h'] })
    expect(controllers).toHaveLength(2) // existing controller accepts the in-place patch
  } finally { renderer.dispose(); vi.useRealTimers() }
})
