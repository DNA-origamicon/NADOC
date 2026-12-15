import { residualColor } from './join_preview_regions.js'
import * as THREE from 'three'
import { miterCylinderGeometry } from './corner_cylinder_geometry.js'

const fixed = 0x318acb, moving = 0xe7a346, transition = 0x43bfa9

// Walk outwards from the joint. Keep curved routes intact and split the
// segment containing the edge of the provisional transition.
function split(path, distance) {
  for (let i = 1; i < path.length; i++) {
    const length = path[i - 1].distanceTo(path[i])
    if (distance < length - 1e-6) {
      if (distance > 1e-6) path.splice(i, 0, path[i - 1].clone().lerp(path[i], distance / length))
      else return i - 1
      return i
    }
    distance -= length
  }
  return path.length - 1
}

export function guideGeometry(cut, trimmed) {
  const vec = p => new THREE.Vector3(...p)
  const left = cut.incoming_path_nm.map(vec).reverse(), right = cut.outgoing_path_nm.map(vec)
  // A trim can project beyond the plane. Use it as a boundary, never as
  // a waypoint that would reverse the axis and invalidate the miter.
  const anchor = path => trimmed && path.length === 3 ? path.splice(1, 1)[0] : null
  const a = anchor(left), b = anchor(right)
  const direction = path => path.find(p => p.distanceToSquared(path[0]) > 1e-12)?.clone().sub(path[0]).normalize()
  const u = direction(left), v = direction(right)
  if (!u || !v) return null
  // A unit-radius miter ring extends tan(turn/2) along either axis.
  // Splitting any closer would fold the inner faces over the rigid arm.
  const cosine = THREE.MathUtils.clamp(-u.dot(v), -1, 1)
  const extent = Math.sqrt((1 - cosine) / (1 + cosine))
  const width = (point, path, axis) => Math.max(extent, point ? point.sub(path[0]).dot(axis) : 1, .05)
  const start = split(left, width(a, left, u))
  const first = left.length - 1 - start
  const end = split(right, width(b, right, v))
  const points = [...left.reverse(), ...right]
  const indexed = miterCylinderGeometry(points, 1, [], true)
  if (!indexed) return null
  // Groups refer to the original segment indices, even at welded joints.
  // Each triangle needs its own colour on both sides of a shared ring.
  const geometry = indexed.toNonIndexed()
  indexed.dispose()
  const rgb = geometry.getAttribute('color'), tint = new THREE.Color()
  for (const { start, count, materialIndex: i } of geometry.groups) {
    tint.setHex(i < first ? fixed : i >= left.length + end ? moving : transition)
    for (let j = start; j < start + count; j++) rgb.setXYZ(j, tint.r, tint.g, tint.b)
  }
  return geometry
}

// Use native site identities in Full. A spatial half-plane test would
// misclassify tails that cross the miter plane or overlap another lane.
export function colorCornerRegions(native, extras, topology, bounds, residual = new Map()) {
  const regions = new Map(Object.entries(bounds ?? {}))
  for (const h of topology.helices) {
    const frame = h.lattice_frame_id ?? ''
    if (frame.includes(':incoming-frame:') || frame.includes(':outgoing-frame:'))
      regions.set(h.id, [frame.includes(':outgoing-frame:')])
  }
  for (const link of topology.forced_ligations ?? []) {
    if (!link.id.includes(':seam:')) continue
    for (const end of ['three_prime', 'five_prime']) {
      const region = regions.get(link[end + '_helix_id'])
      if (region) region[1] = region[2] = link[end + '_bp']
    }
  }
  function site(nuc) {
    const window = residual.get(nuc.helix_id)
    if (window && nuc.bp_index >= window[0] && nuc.bp_index <= window[1]) return residualColor
    const region = regions.get(nuc.helix_id)
    if (!region) return
    for (let i = 1; i + 1 < region.length; i += 2) {
      if (nuc.bp_index >= region[i] && nuc.bp_index <= region[i + 1]) return transition
    }
    return region[0] ? moving : fixed
  }
  function bond(a, b) {
    const x = site(a), y = site(b)
    if (x === residualColor || y === residualColor) return residualColor
    return x === y ? x : transition
  }
  const tint = new THREE.Color(), changed = new Set()
  function paint(mesh, id, color) {
    if (!mesh || id == null || color == null) return
    mesh.setColorAt(id, tint.setHex(color))
    changed.add(mesh)
  }
  for (const entries of [native.backboneEntries, native.slabEntries]) for (const e of entries) {
    const color = site(e.nuc)
    paint(e.instMesh, e.id, color)
    paint(e.connectorMesh, e.connectorId, color)
  }
  for (const e of native.coneEntries) paint(e.instMesh, e.id, bond(e.fromNuc, e.toNuc))
  for (const arc of extras?.arcData ?? []) {
    const color = bond(arc.nucA, arc.nucB)
    for (let i = 0; i < arc.beadCount; i++)
      for (const mesh of [extras.beadsMesh, extras.slabsMesh, extras.slabConnMesh])
        paint(mesh, arc.beadStartIdx + i, color)
    for (let i = 0; i <= arc.beadCount; i++) paint(extras.connMesh, arc.connStartIdx + i, color)
  }
  for (const mesh of changed) mesh.instanceColor.needsUpdate = true
  return arc => bond(arc.fromNuc, arc.toNuc) ?? arc.color
}
