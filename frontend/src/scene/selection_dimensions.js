/** Resolve selected DNA elements and exact distance extrema in displayed coordinates. */
import * as THREE from 'three'
import { assemblyAnnotationSelection } from './assembly_annotation_refs.js'
import { baseKey, parseBaseKey } from './base_ref.js'
import { groupRefMemberFilter } from './part_group_selection.js'

function member(ref, design) {
  if (ref.kind === 'cluster' || ref.kind === 'part_group') {
    const match = groupRefMemberFilter(ref, design)
    return c => match(c.nuc)
  }
  if (ref.kind === 'base' || ref.kind === 'end') return c => c.key === ref.key
  if (ref.kind === 'bond') return c => c.key === ref.fromKey || c.key === ref.toKey
  if (ref.kind === 'strand') return c => c.nuc?.strand_id === ref.id
  if (ref.kind === 'domain') return c => c.nuc?.strand_id === ref.strandId && c.nuc?.domain_index === ref.domainIndex
  if (ref.kind === 'overhang') return c => c.nuc?.overhang_id === ref.id
  if (ref.kind === 'extension') return c => c.nuc?.extension_id === ref.id || c.nuc?.helix_id === `__ext_${ref.id}`
  if (ref.kind === 'crossover') {
    const link = (ref.subtype === 'forced_ligation' ? design?.forced_ligations : design?.crossovers)?.find(x => x.id === ref.id)
    const endpoints = link?.half_a ? [link.half_a, link.half_b].map(h => baseKey({ helix_id: h.helix_id, bp_index: h.index, direction: h.strand }))
      : link ? ['three_prime', 'five_prime'].map(end => baseKey({ helix_id: link[`${end}_helix_id`], bp_index: link[`${end}_bp`], direction: link[`${end}_direction`] })) : []
    return c => endpoints.includes(c.key) || c.key?.startsWith(`__xb__:${ref.id}:`)
  }
  return () => false // Proteins/nanoparticles have no DNA bases to measure.
}

export function selectedElementBases(refs, candidates, design, geometry = []) {
  if (refs?.length !== 2) return []
  // Flexible/linker meshes carry stable keys but no strand metadata. Resolve
  // membership from canonical geometry while retaining their live display poses.
  const byKey = new Map(geometry.map(nuc => [baseKey(nuc, nuc.copy_k ?? 0), nuc]))
  const resolved = candidates.map(c => c.nuc ? c : { ...c, nuc: byKey.get(c.key) ?? parseBaseKey(c.key) })
  return refs.map(ref => {
    const match = member(ref, design), seen = new Set(), matrix = new THREE.Matrix4()
    return resolved.filter(c => {
      if (seen.has(c.key) || c.nuc?.is_modification || !match(c)) return false
      seen.add(c.key)
      return true
    }).map(c => {
      c.instMesh.updateWorldMatrix(true, false)
      c.instMesh.getMatrixAt(c.id, matrix)
      return { key: c.key, nuc: c.nuc, pos: new THREE.Vector3().setFromMatrixPosition(matrix).applyMatrix4(c.instMesh.matrixWorld) }
    }).filter(c => c.pos.toArray().every(Number.isFinite))
  })
}

// A bounding tree avoids materializing the Cartesian product and prunes both
// extrema searches. All bounds are conservative; results are exact, not sampled.
function tree(points) {
  const box = new THREE.Box3().setFromPoints(points.map(p => p.pos))
  if (points.length <= 16) return { box, points }
  const size = box.getSize(new THREE.Vector3())
  const axis = size.x >= size.y && size.x >= size.z ? 'x' : size.y >= size.z ? 'y' : 'z'
  const sorted = [...points].sort((a, b) => a.pos[axis] - b.pos[axis]), mid = sorted.length >> 1
  return { box, children: [tree(sorted.slice(0, mid)), tree(sorted.slice(mid))] }
}
function bound(point, box, farthest) {
  let sum = 0
  for (const axis of ['x', 'y', 'z']) {
    const lo = box.min[axis] - point[axis], hi = box.max[axis] - point[axis]
    const d = farthest ? Math.max(Math.abs(lo), Math.abs(hi)) : Math.max(lo, -hi, 0)
    sum += d*d
  }
  return sum
}
export function dimensionExtremes(groups, { individual = false } = {}) {
  if (groups?.length !== 2 || groups.some(g => !g.length)) return []
  const [a, b] = groups, root = tree(b)
  const result = []
  for (const farthest of individual ? [false] : [false, true]) {
    let best = farthest ? -Infinity : Infinity, pair
    function visit(point, node) {
      const limit = bound(point.pos, node.box, farthest)
      if (pair && (farthest ? limit <= best : limit >= best)) return
      if (node.points) for (const other of node.points) {
        const distance = point.pos.distanceToSquared(other.pos)
        if (farthest ? distance > best : distance < best) { best = distance; pair = [point, other] }
      }
      else {
        const children = [...node.children].sort((x, y) => (farthest ? -1 : 1) * (bound(point.pos, x.box, farthest) - bound(point.pos, y.box, farthest)))
        for (const child of children) visit(point, child)
      }
    }
    for (const point of a) visit(point, root)
    result.push({ a: pair[0].pos.clone(), b: pair[1].pos.clone(), labels: ['Base A', 'Base B'], name: individual ? null : farthest ? 'Farthest bases' : 'Nearest bases' })
  }
  return result
}


export function assemblyElementBases(state, renderer) {
  const refs = assemblyAnnotationSelection(state)
  if (refs.length !== 2) return []
  return refs.map(ref => {
    const data = renderer.getInstanceBackboneEntries(ref.instanceId) ?? {}
    const matrixWorld = renderer.getLiveTransform?.(ref.instanceId) ?? data.matrixWorld
    if (!matrixWorld) return []
    // Shared hull/cylinder renderers omit bead meshes. Their authoritative
    // nucleotide coordinates still resolve the selected part's bases.
    const entries = data.entries?.length ? data.entries
      : (data.nucleotides ?? []).filter(nuc => nuc.backbone_position).map(nuc => ({ nuc, pos: new THREE.Vector3(...nuc.backbone_position) }))
    const matrix = new THREE.Matrix4(), seen = new Set()
    return entries.filter(entry => {
      const key = baseKey(entry.nuc, entry._copy ?? entry.nuc.copy_k ?? 0)
      if (!key || (!entry.instMesh && !entry.pos) || seen.has(key) || entry.nuc.is_modification ||
          (ref.kind === 'assembly-overhang' && entry.nuc.overhang_id !== ref.overhangId)) return false
      seen.add(key)
      return true
    }).map(entry => {
      const pos = entry.pos?.clone() ?? new THREE.Vector3()
      // Shared assembly sources expose live source-local entry positions;
      // their mesh matrices may be placeholders for shared GPU geometry.
      if (!entry.pos && entry.instMesh) {
        entry.instMesh.getMatrixAt(entry.id, matrix)
        pos.setFromMatrixPosition(matrix)
      }
      return { nuc: entry.nuc, pos: pos.applyMatrix4(matrixWorld) }
    }).filter(c => c.pos.toArray().every(Number.isFinite))
  })
}
