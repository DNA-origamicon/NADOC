import * as THREE from 'three'
import { worldPosOf } from './base_pick.js'
import { selectionRefKey } from './selection_ref.js'
import { createSelectionHaloMaterial } from './selection_halo.js'
import { clusterMemberFilter } from './cluster_entries.js'
import { featureFootprints } from '../features/feature_footprints.js'
import { baseKey } from './base_ref.js'

/** Index display entries when a feature highlight is needed. Subsequent clicks
 * reuse the geometry until the displayed design changes. */
export function featureHighlightIndices(design, entries) {
  const groups = new Map(), bases = new Map()
  const add = (key, index) => {
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(index)
  }
  entries.forEach((entry, index) => {
    const nuc = entry.nuc
    if (!nuc) return
    bases.set(baseKey(nuc), index)
    for (const [kind, id] of [['strand', nuc.strand_id], ['overhang', nuc.overhang_id], ['extension', nuc.extension_id]])
      if (id) add(selectionRefKey({ kind, id }), index)
    if (nuc.strand_id && nuc.domain_index != null)
      add(selectionRefKey({ kind: 'domain', strandId: nuc.strand_id, domainIndex: nuc.domain_index }), index)
  })
  for (const xo of design?.crossovers ?? []) {
    const indices = [xo.half_a, xo.half_b].map(half => bases.get(`${half.helix_id}:${half.index}:${half.strand}`)).filter(i => i !== undefined)
    groups.set(selectionRefKey({ kind: 'crossover', id: xo.id }), indices)
  }
  for (const fl of design?.forced_ligations ?? []) {
    const indices = ['three_prime', 'five_prime'].map(end => bases.get(`${fl[`${end}_helix_id`]}:${fl[`${end}_bp`]}:${fl[`${end}_direction`]}`)).filter(i => i !== undefined)
    groups.set(selectionRefKey({ kind: 'crossover', id: fl.id, subtype: 'forced_ligation' }), indices)
  }
  for (const cluster of design?.cluster_transforms ?? []) {
    const match = clusterMemberFilter(cluster, design)
    const indices = []
    entries.forEach((entry, index) => { if (match?.(entry.nuc)) indices.push(index) })
    groups.set(selectionRefKey({ kind: 'cluster', id: cluster.id }), [...indices])
  }
  return groups
}

export function createFeatureHighlightLayer({ scene, store, designRenderer, loopSkipHighlight }) {
  const root = new THREE.Group()
  root.name = 'feature-log-highlights'
  scene.add(root)
  const material = createSelectionHaloMaterial()
  const objects = new Map()
  let active = new Set(), queued = false, disposed = false, dirty = true
  let hasLoopHighlight = false
  function rebuild() {
    queued = false
    if (disposed || !dirty || !active.size) return
    for (const child of root.children) child.geometry.dispose()
    root.clear(); objects.clear()
    const state = store.getState()
    dirty = false
    if (state.assemblyActive) return
    const entries = designRenderer.getBackboneEntries()
    const array = new Float32Array(entries.length * 3), point = new THREE.Vector3()
    entries.forEach((entry, i) => { worldPosOf(entry, point).toArray(array, i * 3) })
    const positions = new THREE.BufferAttribute(array, 3)
    const entityIndices = featureHighlightIndices(state.currentDesign, entries)
    for (const [key, refs] of featureFootprints(state.currentDesign)) {
      const indices = [...new Set(refs.flatMap(ref => entityIndices.get(selectionRefKey(ref)) ?? []))]
      if (!indices.length) continue
      const geometry = new THREE.BufferGeometry()
      geometry.setAttribute('position', positions)
      geometry.setIndex(indices)
      const points = new THREE.Points(geometry, material)
      points.name = key; points.visible = active.has(key); points.frustumCulled = false
      objects.set(key, points); root.add(points)
    }
  }
  const schedule = () => {
    dirty = true
    if (!disposed && active.size && !queued) { queued = true; queueMicrotask(rebuild) }
  }
  const unsubscribe = store.subscribe((next, previous) => {
    if (next.currentDesign !== previous.currentDesign || next.currentGeometry !== previous.currentGeometry
        || next.assemblyActive !== previous.assemblyActive) schedule()
  })
  for (const event of ['nadoc:display-rebuilt', 'nadoc:representation-change']) window.addEventListener(event, schedule)
  return {
    select(refs, context) {
      const hasMarks = !context.assembly && refs.some(ref => ref.kind === 'feature-loop-skip')
      if (loopSkipHighlight && (hasMarks || hasLoopHighlight)) {
        const state = store.getState()
        loopSkipHighlight.setFeatureHighlights(context.assembly ? [] : refs,
          [state.currentDesign, state.currentGeometry, state.currentHelixAxes])
      }
      hasLoopHighlight = hasMarks
      if (context.assembly) {
        store.setState({ activeInstanceId: refs[0]?.id ?? null, multiSelectedInstanceIds: refs.map(ref => ref.id) })
        return
      }
      for (const key of active) { const object = objects.get(key); if (object) object.visible = false }
      active = new Set(context.featureKeys ?? [])
      if (dirty) rebuild()
      for (const key of active) { const object = objects.get(key); if (object) object.visible = true }
    },
    dispose() {
      loopSkipHighlight?.setFeatureHighlights([])
      disposed = true; unsubscribe()
      for (const event of ['nadoc:display-rebuilt', 'nadoc:representation-change']) window.removeEventListener(event, schedule)
      for (const child of root.children) child.geometry.dispose()
      material.dispose(); scene.remove(root)
    },
  }
}
