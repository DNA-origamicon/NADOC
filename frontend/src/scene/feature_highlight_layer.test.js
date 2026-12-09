import { it, expect } from 'vitest'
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

it('toggles prebuilt geometry, retains it across clicks and cleans up', () => {
  const scene = new THREE.Scene()
  const mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(), new THREE.MeshBasicMaterial(), 1)
  mesh.setMatrixAt(0, new THREE.Matrix4().makeTranslation(1, 2, 3))
  const state = { currentDesign: { strands: [{ id: 's', domains: [] }], feature_log: [{ params: { strand_id: 's' } }] } }
  const layer = createFeatureHighlightLayer({ scene, store: { getState: () => state, subscribe: () => () => {} },
    designRenderer: { getBackboneEntries: () => [{ instMesh: mesh, id: 0, nuc: { strand_id: 's', helix_id: 'h' } }] } })
  const root = scene.getObjectByName('feature-log-highlights'), object = root.children[0], geometry = object.geometry
  expect(object.visible).toBe(false)
  layer.select([], { featureKeys: ['1'] })
  expect(object.visible).toBe(true)
  expect([...geometry.attributes.position.array]).toEqual([1, 2, 3])
  layer.select([], { featureKeys: [] })
  expect(object.visible).toBe(false)
  expect(object.geometry).toBe(geometry)
  layer.dispose()
  expect(scene.children).toHaveLength(0)
  mesh.geometry.dispose(); mesh.material.dispose()
})
