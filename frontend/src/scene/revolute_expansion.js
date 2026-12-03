import { Vector3 } from 'three'
import { expandedHelixOffsetFrame, NATURAL_HELIX_SPACING_NM } from './expanded_helix_offsets.js'

const vector = p => Array.isArray(p) ? new Vector3(...p) : new Vector3(p.x, p.y, p.z)

/** Circle in an arbitrary posed plane. Arc centroid is deliberately not its center. */
export function circleFrame(points) {
  if (points.length < 3) return null
  const a = vector(points[0]), b = vector(points[Math.floor(points.length / 3)]), c = vector(points[Math.floor(2 * points.length / 3)])
  const u = b.sub(a), v = c.sub(a), n = u.clone().cross(v), nn = n.lengthSq()
  if (nn < 1e-12) return null
  const center = a.clone().add(v.clone().cross(n).multiplyScalar(u.lengthSq())
    .add(n.clone().cross(u).multiplyScalar(v.lengthSq())).multiplyScalar(1 / (2 * nn)))
  const normal = n.normalize(), radius = center.distanceTo(a)
  if (!Number.isFinite(radius) || radius < 1e-6) return null
  if (points.some(p => {
    const d = vector(p).sub(center)
    return Math.abs(d.dot(normal)) > 1e-3 || Math.abs(d.length() - radius) > Math.max(1e-3, radius * 1e-4)
  })) return null
  return { center, normal, radius }
}

/** A Map-compatible display field: exact native axis displacement per base,
 * with a circular-axis projection for tube vertices and unsampled markers.
 * Atom/bead size and all authored/native coordinates remain unchanged.
 */
export function addRevoluteExpansion(offsets, design, geometry, axes, spacingNm) {
  const sites = new Map(), frames = new Map(), centers = new Map()
  for (const nuc of geometry ?? []) {
    const p = nuc.helical_site?.axis_point
    if (!p || !p.every(Number.isFinite)) continue
    if (!sites.has(nuc.helix_id)) sites.set(nuc.helix_id, new Map())
    sites.get(nuc.helix_id).set(nuc.bp_index, vector(p))
  }
  const axisById = Array.isArray(axes) ? Object.fromEntries(axes.map(a => [a.helix_id, a])) : axes ?? {}
  for (const op of design?.deformations ?? []) {
    if (op.type !== 'bend' || !op.id?.startsWith('revolute_')) continue
    const group = new Map()
    for (const id of op.affected_helix_ids ?? []) {
      const samples = [...(sites.get(id) ?? [])].filter(([bp]) => bp >= op.plane_a_bp && bp <= op.plane_b_bp)
        .sort((a, b) => a[0] - b[0]).map(([, p]) => p)
      const frame = circleFrame(samples.length >= 3 ? samples : axisById[id]?.samples ?? [])
      if (frame) group.set(id, frame)
    }
    if (!group.size || group.size !== op.affected_helix_ids.length) continue
    const first = group.values().next().value
    if ([...group.values()].some(f => Math.abs(f.normal.dot(first.normal)) < 0.9999 ||
      f.center.clone().sub(first.center).cross(first.normal).length() > 1e-3)) continue
    const center = [...group.values()].reduce((sum, f) => sum.add(f.center), new Vector3()).divideScalar(group.size)
    for (const [id, frame] of group) { frames.set(id, frame); centers.set(id, center) }
  }
  if (!frames.size) return offsets
  // Straight bundles retain ordinary lateral spacing, independently of rings.
  const ordinary = expandedHelixOffsetFrame({ helices: design.helices.filter(h => !frames.has(h.id)) }, spacingNm)
  for (const [id, value] of ordinary?.offsets ?? []) offsets.set(id, vector(value))
  for (const id of frames.keys()) offsets.set(id, new Vector3())
  const delta = spacingNm / NATURAL_HELIX_SPACING_NM - 1
  offsets.radial = frames
  offsets.centers = centers
  offsets.at = (id, position, bp) => {
    const frame = frames.get(id)
    if (!frame) return offsets.get(id)
    let axis = sites.get(id)?.get(bp)?.clone()
    if (!axis) {
      if (!position) return offsets.get(id)
      const radial = vector(position).sub(frame.center)
      radial.addScaledVector(frame.normal, -radial.dot(frame.normal))
      if (radial.lengthSq() < 1e-14) return offsets.get(id)
      axis = frame.center.clone().add(radial.normalize().multiplyScalar(frame.radius))
    }
    return axis.sub(centers.get(id)).multiplyScalar(delta)
  }
  return offsets
}

export const displayHelixOffset = (offsets, id, position, bp) => offsets.at?.(id, position, bp) ?? offsets.get(id)

const tubeSources = new WeakMap()
/** Expand axis/domain tubes without scaling their cross-section radii. */
export function expandRevoluteTube(mesh, id, offsets, t) {
  const attr = mesh?.geometry?.attributes.position
  if (!attr) return
  if (!offsets.radial?.has(id)) {
    const original = tubeSources.get(attr)
    if (original) {
      attr.array.set(original)
      attr.needsUpdate = true
      mesh.geometry.computeBoundingBox(); mesh.geometry.computeBoundingSphere()
      tubeSources.delete(attr)
    }
    return
  }
  if (!tubeSources.has(attr)) tubeSources.set(attr, attr.array.slice())
  const original = tubeSources.get(attr), point = new Vector3()
  for (let i = 0; i < attr.count; i++) {
    point.fromArray(original, i * 3)
    if (t) point.addScaledVector(offsets.at(id, point), t)
    attr.setXYZ(i, point.x, point.y, point.z)
  }
  attr.needsUpdate = true
  mesh.geometry.computeBoundingBox(); mesh.geometry.computeBoundingSphere()
  if (!t) tubeSources.delete(attr)
}
