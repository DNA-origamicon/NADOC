/** Read-only geometry comparison in the common design/assembly coordinate frame. */
import * as THREE from 'three'
import { atomBaseKey, baseKey } from './base_ref.js'
import { axisSegments } from './multiscale_nav.js'
import { computeGroupHiddenInstanceIds } from './assembly_groups_util.js'

export const DIFFERENCE_TOLERANCE_NM = 0.001
const matrix = pose => pose?.values ? new THREE.Matrix4().fromArray(pose.values).transpose() : new THREE.Matrix4()
const xyz = value => Array.isArray(value) ? value : [value?.x, value?.y, value?.z]

/** Identity is molecular, never mesh order, representation, color, or atom serial. */
export function comparisonGeometry(payload, { coordinates = true } = {}) {
  const points = new Map(), edges = new Map(), segments = []
  const add = (key, position, transform) => {
    if (!position?.every(Number.isFinite)) throw new Error('Invalid comparison coordinates')
    if (points.has(key)) throw new Error('Ambiguous comparison geometry identity')
    points.set(key, new THREE.Vector3(...position).applyMatrix4(transform).toArray())
  }
  const collect = (record, prefix, transform) => {
    const axes = axisSegments(record.design)
    for (let i = 0; i < axes.length; i += 3) segments.push(...new THREE.Vector3(...axes.slice(i, i + 3)).applyMatrix4(transform).toArray())
    if (!coordinates) return
    for (const n of record.nucleotides ?? []) {
      const key = baseKey(n, n.copy_k ?? 0)
      for (const [field, value] of Object.entries(n)) {
        if (field.endsWith('_position') && Array.isArray(value) && value.length === 3) add(`${prefix}/n/${key}/${field}`, value, transform)
      }
    }
    const atomKeys = [], proteinChains = new Map()
    for (const a of record.atoms?.atoms ?? []) {
      let owner = atomBaseKey(a)
      if (a.helix_id?.startsWith('__protein__')) {
        // Export chain tags are globally numbered; normalize within an attachment
        // so removing another protein cannot rename this protein's geometry.
        let chains = proteinChains.get(a.helix_id)
        if (!chains) proteinChains.set(a.helix_id, chains = new Map())
        if (!chains.has(a.chain_id)) chains.set(a.chain_id, chains.size)
        owner = `${a.helix_id}/${chains.get(a.chain_id)}/${a.seq_num}`
      }
      const key = `${prefix}/a/${owner}/${a.name}`
      add(key, [a.x, a.y, a.z], transform); atomKeys.push(key)
    }
    for (const [a, b] of record.atoms?.bonds ?? []) {
      if (!atomKeys[a] || !atomKeys[b]) throw new Error('Invalid comparison bond')
      const pair = [atomKeys[a], atomKeys[b]].sort()
      edges.set(JSON.stringify(pair), pair)
    }
    for (const particle of record.design?.nanoparticles ?? []) {
      if (particle.visible === false) continue
      const pose = transform.clone().multiply(matrix(particle.pose))
      // Sphere geometry is invariant under rotation; compare world center/radius.
      const center = new THREE.Vector3().applyMatrix4(pose)
      for (let axis = 0; axis < 3; axis++) for (const sign of [-1, 1]) {
        const p = center.toArray(); p[axis] += sign * particle.diameter_nm / 2
        add(`${prefix}/particle/${particle.id}/${axis}/${sign}`, p, new THREE.Matrix4())
      }
      for (const [i, coatingPose] of (particle.coating?.poses ?? []).entries()) {
        const coatingTransform = pose.clone().multiply(matrix(coatingPose))
        for (const [j, atom] of (particle.coating?.protein?.atoms ?? []).entries()) {
          add(`${prefix}/coating/${particle.id}/${i}/${j}`, xyz(atom.position ?? atom), coatingTransform)
        }
      }
    }
  }
  if (payload.part) collect(payload.part, 'part', new THREE.Matrix4())
  else {
    const hidden = computeGroupHiddenInstanceIds(payload.assembly)
    for (const instance of payload.assembly?.instances ?? []) {
      if (instance.visible === false || hidden.has(instance.id)) continue
      collect(payload.instances[instance.id], instance.id, matrix(instance.transform))
    }
    collect(payload.linkers ?? {}, 'linkers', new THREE.Matrix4())
  }
  return { points, edges, navigationSegments: new Float64Array(segments) }
}

export function compareGeometry(reference, candidate, tolerance = DIFFERENCE_TOLERANCE_NM) {
  const moved = [], onlyReference = [], onlyCandidate = [], changedEdges = []
  for (const [key, a] of reference.points) {
    const b = candidate.points.get(key)
    if (!b) onlyReference.push(a)
    else if (Math.hypot(...a.map((v, i) => v - b[i])) > tolerance) moved.push([a, b])
  }
  for (const [key, b] of candidate.points) if (!reference.points.has(key)) onlyCandidate.push(b)
  for (const [source, other] of [[reference, candidate], [candidate, reference]]) {
    for (const [key, pair] of source.edges) if (!other.edges.has(key)) changedEdges.push(pair.map(k => source.points.get(k)))
  }
  return { moved, onlyReference, onlyCandidate, changedEdges }
}

/** Dedicated overlays own their resources; the underlying scene is never recolored. */
export function mountDifferenceHighlights(scenes) {
  const overlays = scenes.map(scene => {
    const group = new THREE.Group(); group.name = 'multi-view-differences'; group.userData.overlay = true
    scene.add(group); return group
  })
  const points = (group, positions, color) => {
    if (!positions.length) return
    const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(positions.flat(), 3))
    const object = new THREE.Points(geometry, new THREE.PointsMaterial({ color, size: 5, sizeAttenuation: false, depthTest: false, depthWrite: false }))
    object.renderOrder = 1000; group.add(object)
  }
  const lines = (group, pairs, color) => {
    if (!pairs.length) return
    const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(pairs.flat(2), 3))
    const object = new THREE.LineSegments(geometry, new THREE.LineBasicMaterial({ color, depthTest: false, depthWrite: false, transparent: true, opacity: .65 }))
    object.renderOrder = 999; group.add(object)
  }
  const summaries = []
  for (let i = 1; i < scenes.length; i++) {
    const diff = compareGeometry(scenes[0].comparisonGeometry, scenes[i].comparisonGeometry)
    for (const [index, side] of [[0, 0], [i, 1]]) {
      const group = overlays[index]
      points(group, diff.moved.map(pair => pair[side]), 0xff4fce)
      points(group, side ? diff.onlyCandidate : diff.onlyReference, 0x39e6ee)
      points(group, side ? diff.onlyReference : diff.onlyCandidate, 0xffac45)
      lines(group, diff.moved, 0xff4fce); lines(group, diff.changedEdges, 0xffac45)
    }
    summaries.push(`1 ↔ ${i + 1}: ${diff.moved.length} moved, ${diff.onlyReference.length + diff.onlyCandidate.length} one-sided sites, ${diff.changedEdges.length} changed bonds`)
  }
  return {
    summary: `${summaries.join('; ')}. Magenta: moved; cyan: only in this state; amber: other state / changed bonds. Tolerance ${DIFFERENCE_TOLERANCE_NM} nm. Pane 1 is the reference.`,
    dispose() {
      for (const group of overlays) {
        group.removeFromParent()
        group.traverse(object => { object.geometry?.dispose(); object.material?.dispose() })
      }
    },
  }
}
