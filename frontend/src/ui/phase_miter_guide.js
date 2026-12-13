import { Vector3, Quaternion } from 'three'
import { BDNA_RISE_PER_BP as rise } from '../constants.js'

let cutsByPhase
// Exact grid only. Do not extrapolate calibration trim indices to other phases.
function trimReference(axes, angle, bp, direction) {
  if (direction !== 0 || !Number.isSafeInteger(bp) || bp < 1 ||
      typeof __PHASE_MITER_CUTS__ === 'undefined' || !__PHASE_MITER_CUTS__) return null
  cutsByPhase ??= atob(__PHASE_MITER_CUTS__)
  if (cutsByPhase.length !== 960 * 64) return null
  const visited = new Set()
  const outside = Math.min(...axes.map(h => h.grid_pos?.[0] ?? NaN))
  const index = 64 * (32 * (angle / 5 - 1) + bp % 32)
  const plans = []
  const deepCuts = typeof __PHASE_MITER_DEPTH__ === 'undefined' ? {} : __PHASE_MITER_DEPTH__
  const intermediateColumns = new Set(axes.filter(h => {
    const depth = h.grid_pos?.[0] - outside
    return depth > 0 && depth < 15
  }).map(h => h.grid_pos[1]))
  for (const h of axes) {
    const [r, c] = h.grid_pos ?? []
    const key = `${r},${c}`, depth = r - outside
    if (![r, c].every(Number.isSafeInteger) || depth >= 16 || visited.has(key)) return null
    visited.add(key)
    const parity = Math.abs((r + c) % 2)
    const phase = parity ? 4.777838827334477 : 5.301437602932776
    if (h.direction !== (parity ? 'REVERSE' : 'FORWARD') ||
        !(Math.abs(h.phase_offset - phase) < 1e-8 && Math.abs(h.twist_per_bp_rad - 3 * Math.PI / 16) < 1e-8) ||
        h.bp_start !== 0 || Math.abs(h.axis_start.x - 2.25 * c) > 1e-6 ||
        Math.abs(h.axis_start.y - 2.25 * r) > 1e-6 || Math.abs(h.axis_start.z) > 1e-6 ||
        h.axis_end.x !== h.axis_start.x || h.axis_end.y !== h.axis_start.y || h.axis_end.z < 0) return null
    const at = index + 4 * (2 * depth + parity)
    const cuts = depth < 8 ? Array.from({ length: 4 }, (_, j) => cutsByPhase.charCodeAt(at + j))
      : deepCuts[`${angle}/${bp % 32}/${depth}/${parity}`]
    if (!cuts || (depth >= 8 && angle === 90 && bp % 32 && intermediateColumns.has(c))) return null
    const [fixed, moving, scaffold, staple] = cuts
    if (bp - fixed < 0 || bp + moving >= h.length_bp)
      throw Error(`Insufficient length for the exact cuts at cell (${r}, ${c}). Move the plane or reduce the angle.`)
    plans.push({ fixed, moving, scaffold, staple })
  }
  return plans
}

/** Rigid construction guide only. The outside support line contains the pivot.
 * A lane at depth d meets the bisector d tan(turn/2) before the pivot.
 * This neither moves a nucleotide nor certifies a sequence or a routing. */
export function phaseMiterGuide(design, cluster, { angleDeg, positionBp, directionDeg }) {
  if (design.lattice_type !== 'SQUARE') throw Error('Phase-Aware Miter currently supports square lattices.')
  if (angleDeg < 5 || angleDeg > 150 || angleDeg % 5) throw Error('Choose a turn from 5° to 150° in 5° steps.')
  const members = new Set(cluster.helix_ids)
  const axes = design.helices.filter(h => members.has(h.id))
  if (!axes.length || axes.length !== members.size || axes.length !== design.helices.length ||
      cluster.parent_cluster_id || cluster.translation?.some(x => x !== 0) ||
      cluster.rotation?.some((v, i) => v !== Number(i === 3)) || design.deformations?.length)
    throw Error('Select one straight, untransformed square bundle occupying the entire part.')
  const vec = p => new Vector3(p.x, p.y, p.z)
  const rad = Math.PI / 180
  const forward = vec(axes[0].axis_end).sub(vec(axes[0].axis_start)).normalize()
  const inward = new Vector3(0, 1, 0).projectOnPlane(forward)
  if (inward.lengthSq() < 1e-10) inward.set(1, 0, 0)
  inward.normalize().applyAxisAngle(forward, directionDeg * rad)
  const bend = new Quaternion().setFromAxisAngle(forward.clone().cross(inward), angleDeg * rad)
  const half = angleDeg * rad / 2
  const normal = forward.clone().multiplyScalar(Math.cos(half)).addScaledVector(inward, Math.sin(half))
  const lanes = axes.map(h => {
    const start = vec(h.axis_start), end = vec(h.axis_end)
    const axis = end.clone().sub(start)
    if (axis.lengthSq() < 1e-10 || axis.normalize().dot(forward) < 1 - 1e-8 || h.loop_skips?.length)
      throw Error('The guide requires parallel straight axes without insertions or deletions.')
    const at = start.clone().addScaledVector(forward, (positionBp - (h.bp_start ?? 0)) * rise)
    return { start, end, at, depth: at.dot(inward) }
  })
  const outside = Math.min(...lanes.map(l => l.depth))
  const pivot = lanes.find(l => l.depth === outside).at
  const center = new Vector3()
  const trim = trimReference(axes, angleDeg, positionBp, directionDeg)
  const span = 1 + Math.round((Math.max(...lanes.map(l => l.depth)) - outside) / 2.25)
  const cuts = lanes.map(({ start, end, at, depth }, index) => {
    if (Math.abs(at.clone().sub(pivot).dot(forward)) > 1e-5)
      throw Error('The selected plane must align across all helix axes.')
    const setback = (depth - outside) * Math.tan(half)
    const joint = at.clone().addScaledVector(forward, -setback)
    if (joint.clone().sub(start).dot(forward) <= 0 || end.clone().sub(at).dot(forward) <= setback)
      throw Error('Not enough length for this turn. Move the plane or decrease the angle.')
    const tip = end.sub(pivot).applyQuaternion(bend).add(pivot)
    center.add(joint)
    if (trim) {
      const { fixed, moving } = trim[index]
      const incoming = at.clone().addScaledVector(forward, -fixed * rise)
      const outgoing = at.clone().addScaledVector(forward, moving * rise).sub(pivot).applyQuaternion(bend).add(pivot)
      return { incoming_nm: incoming.toArray(), outgoing_nm: outgoing.toArray(),
        incoming_path_nm: [start.toArray(), incoming.toArray(), joint.toArray()],
        outgoing_path_nm: [joint.toArray(), outgoing.toArray(), tip.toArray()] }
    }
    return { incoming_nm: joint.toArray(), outgoing_nm: joint.toArray(),
      incoming_path_nm: [start.toArray(), joint.toArray()], outgoing_path_nm: [joint.toArray(), tip.toArray()] }
  })
  return { cuts, trim, span, center_nm: center.divideScalar(cuts.length).toArray(), plane_normal: normal.toArray() }
}
