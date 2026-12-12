import { it, expect, vi } from 'vitest'
import * as THREE from 'three'
import { createFeatureHighlightLayer, featureHighlightIndices } from './feature_highlight_layer.js'
import { selectionRefKey } from './selection_ref.js'

it('resolves ordinary and exact-domain cluster footprints', () => {
  const entries = [0, 1].map(domain_index => ({ nuc: { strand_id: 's', domain_index, helix_id: 'h' } }))
  const design = { strands: [{ id: 's', domains: [{ helix_id: 'h' }, { helix_id: 'h' }] }],
    cluster_transforms: [{ id: 'c', helix_ids: ['h'], domain_ids: [{ strand_id: 's', domain_index: 1 }] }] }
  const index = featureHighlightIndices(design, entries)
  expect(index.get(selectionRefKey({ kind: 'strand', id: 's' }))).toEqual([0, 1])
  expect(index.get(selectionRefKey({ kind: 'cluster', id: 'c' }))).toEqual([1])
})

it('builds on the first highlight, retains it across clicks and cleans up', () => {
  const scene = new THREE.Scene()
  const mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(), new THREE.MeshBasicMaterial(), 1)
  mesh.setMatrixAt(0, new THREE.Matrix4().makeTranslation(1, 2, 3))
  const state = { currentDesign: { strands: [{ id: 's', domains: [] }], feature_log: [{ params: { strand_id: 's' } }] } }
  const layer = createFeatureHighlightLayer({ scene, store: { getState: () => state, subscribe: () => () => {} },
    designRenderer: { getBackboneEntries: () => [{ instMesh: mesh, id: 0, nuc: { strand_id: 's', helix_id: 'h' } }] } })
  const root = scene.getObjectByName('feature-log-highlights')
  expect(root.children).toHaveLength(0)
  layer.select([], { featureKeys: ['1'] })
  const object = root.children[0], geometry = object.geometry
  expect(object.visible).toBe(true)
  expect([...geometry.attributes.position.array]).toEqual([1, 2, 3])
  layer.select([], { featureKeys: [] })
  expect(object.visible).toBe(false)
  expect(object.geometry).toBe(geometry)
  layer.dispose()
  expect(scene.children).toHaveLength(0)
  mesh.geometry.dispose(); mesh.material.dispose()
})

it('keeps inactive changes lazy and uses the latest live geometry immediately on selection', async () => {
  const scene = new THREE.Scene(), mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(), new THREE.MeshBasicMaterial(), 1)
  let state = { currentDesign: { strands: [{ id: 's', domains: [] }], feature_log: [{ params: { strand_id: 's' } }] }, currentGeometry: [] }
  let subscriber
  const entries = [{ instMesh: mesh, id: 0, nuc: { strand_id: 's', helix_id: 'h' } }]
  const getBackboneEntries = vi.fn(() => entries)
  const layer = createFeatureHighlightLayer({ scene, store: { getState: () => state,
    subscribe: fn => { subscriber = fn; return () => {} } }, designRenderer: { getBackboneEntries } })
  const publish = () => { const previous = state; state = { ...state, currentGeometry: [] }; subscriber(state, previous) }
  const root = scene.getObjectByName('feature-log-highlights')
  try {
    mesh.setMatrixAt(0, new THREE.Matrix4().makeTranslation(4, 5, 6))
    publish(); publish(); window.dispatchEvent(new Event('nadoc:display-rebuilt'))
    await Promise.resolve()
    expect(getBackboneEntries).not.toHaveBeenCalled()
    layer.select([], { featureKeys: ['1'] })
    expect([...root.children[0].geometry.attributes.position.array]).toEqual([4, 5, 6])
    const old = root.children[0].geometry, disposed = vi.spyOn(old, 'dispose')
    mesh.setMatrixAt(0, new THREE.Matrix4().makeTranslation(7, 8, 9))
    publish(); window.dispatchEvent(new Event('nadoc:representation-change'))
    await Promise.resolve()
    expect(getBackboneEntries).toHaveBeenCalledTimes(2)
    expect(disposed).toHaveBeenCalledTimes(1)
    expect(root.children[0].visible).toBe(true)
    expect([...root.children[0].geometry.attributes.position.array]).toEqual([7, 8, 9])
    layer.select([], { featureKeys: [] })
    mesh.setMatrixAt(0, new THREE.Matrix4().makeTranslation(10, 11, 12))
    publish(); await Promise.resolve()
    expect(getBackboneEntries).toHaveBeenCalledTimes(2)
    expect(root.children[0].visible).toBe(false)
    layer.select([], { featureKeys: ['1'] })
    expect([...root.children[0].geometry.attributes.position.array]).toEqual([10, 11, 12])
  } finally { layer.dispose(); mesh.geometry.dispose(); mesh.material.dispose() }
})

it('coalesces active updates, handles selection before the queued update, and never rebuilds after disposal', async () => {
  const scene = new THREE.Scene(), getBackboneEntries = vi.fn(() => [])
  const layer = createFeatureHighlightLayer({ scene, store: { getState: () => ({}), subscribe: () => () => {} },
    designRenderer: { getBackboneEntries } })
  layer.select([], { featureKeys: ['1'] })
  window.dispatchEvent(new Event('nadoc:display-rebuilt'))
  layer.select([], { featureKeys: ['2'] })
  await Promise.resolve()
  expect(getBackboneEntries).toHaveBeenCalledTimes(2)
  window.dispatchEvent(new Event('nadoc:display-rebuilt'))
  layer.dispose(); await Promise.resolve()
  expect(getBackboneEntries).toHaveBeenCalledTimes(2)
})
