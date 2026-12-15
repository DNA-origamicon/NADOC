import { Vector3, Quaternion, Matrix3 } from 'three'
import { BDNA_RISE_PER_BP as rise, BDNA_TWIST_PER_BP, HONEYCOMB_COL_PITCH,
  HONEYCOMB_LATTICE_RADIUS, HONEYCOMB_ROW_PITCH, SQUARE_HELIX_SPACING } from '../constants.js'

let cutsByPhase, hcCutsByPhase
export const miterPeriod = lattice => lattice === 'HONEYCOMB' ? 21 : 32

function trimReader(honeycomb) {
  if (honeycomb) {
    if (typeof __PHASE_MITER_HC_CUTS__ === 'undefined' || !__PHASE_MITER_HC_CUTS__) return null
    hcCutsByPhase ??= new DataView(Uint8Array.from(atob(__PHASE_MITER_HC_CUTS__), ch => ch.charCodeAt(0)).buffer)
    return hcCutsByPhase.byteLength === 630 * 64 * 2 ? i => hcCutsByPhase.getUint16(2 * i, true) : null
  }
  if (typeof __PHASE_MITER_CUTS__ === 'undefined' || !__PHASE_MITER_CUTS__) return null
  cutsByPhase ??= atob(__PHASE_MITER_CUTS__)
  return cutsByPhase.length === 960 * 64 ? i => cutsByPhase.charCodeAt(i) : null
}

// Exact grid only. Do not extrapolate calibration trim indices to other phases.
function trimReference(axes, angle, bp, direction, lattice) {
  if (direction !== 0 || !Number.isSafeInteger(bp) || bp < 1) return null
  const honeycomb = lattice === 'HONEYCOMB', period = miterPeriod(lattice)
  const read = trimReader(honeycomb)
  if (!read) return null
  const visited = new Set()
  const outside = Math.min(...axes.map(h => h.grid_pos?.[0] ?? NaN))
  const index = 64 * (period * (angle / 5 - 1) + bp % period)
  const plans = []
  const deepCuts = typeof __PHASE_MITER_DEPTH__ === 'undefined' ? {} : __PHASE_MITER_DEPTH__
  const intermediateColumns = new Set(axes.filter(h => {
    const depth = h.grid_pos?.[0] - outside
    return depth > 0 && depth < 15
  }).map(h => h.grid_pos[1]))
  for (const h of axes) {
    const [r, c] = h.grid_pos ?? []
    const key = `${r},${c}`, depth = r - outside
    if (![r, c].every(Number.isSafeInteger) || depth >= (honeycomb ? 8 : 16) || visited.has(key)) return null
    visited.add(key)
    const parity = Math.abs((r + c) % 2)
    const phase = honeycomb ? ((parity ? 60 : 90) + BDNA_TWIST_PER_BP / 2) * Math.PI / 180
      : (parity ? 4.777838827334477 : 5.301437602932776)
    const twist = honeycomb ? 4 * Math.PI / 21 : 3 * Math.PI / 16
    const x = c * (honeycomb ? HONEYCOMB_COL_PITCH : SQUARE_HELIX_SPACING)
    const y = honeycomb ? r * HONEYCOMB_ROW_PITCH + parity * HONEYCOMB_LATTICE_RADIUS : r * SQUARE_HELIX_SPACING
    if (h.direction !== (parity ? 'REVERSE' : 'FORWARD') ||
        !(Math.abs(h.phase_offset - phase) < 1e-8 && Math.abs(h.twist_per_bp_rad - twist) < 1e-8) ||
        h.bp_start !== 0 || Math.abs(h.axis_start.x - x) > 1e-6 ||
        Math.abs(h.axis_start.y - y) > 1e-6 || Math.abs(h.axis_start.z) > 1e-6 ||
        h.axis_end.x !== h.axis_start.x || h.axis_end.y !== h.axis_start.y || h.axis_end.z < 0) return null
    const at = index + 4 * (2 * depth + parity)
    const cuts = depth < 8 ? Array.from({ length: 4 }, (_, j) => read(at + j))
      : deepCuts[`${angle}/${bp % 32}/${depth}/${parity}`]
    if (!cuts || (depth >= 8 && angle === 90 && bp % 32 && intermediateColumns.has(c))) return null
    const [fixed, moving, scaffold, staple] = cuts
    if (bp - fixed < 0 || bp + moving >= h.length_bp)
      throw Error('Insufficient length for the exact cuts. Move the plane or reduce the angle.')
    plans.push({ fixed, moving, scaffold, staple })
  }
  return plans
}

/** Rigid construction guide only. The outside support line contains the pivot.
 * A lane at depth d meets the bisector d tan(turn/2) before the pivot.
 * This neither moves a nucleotide nor certifies a sequence or a routing. */
export function phaseMiterGuide(design, cluster, { angleDeg, positionBp, directionDeg }, pose) {
  const honeycomb = design.lattice_type === 'HONEYCOMB'
  if (!honeycomb && design.lattice_type !== 'SQUARE') throw Error('Select a square or honeycomb lattice.')
  if (!Number.isFinite(angleDeg) || angleDeg < 5 || angleDeg >= 180) throw Error('Choose a turn from 5° to below 180°.')
  if (!Number.isFinite(directionDeg) || directionDeg < 0 || directionDeg >= 360)
    throw Error('Choose a direction from 0° to below 360°.')
  const offGrid = angleDeg > 150 || angleDeg % 5 !== 0
  const continuous = offGrid || directionDeg !== 0
  const members = new Set(cluster.helix_ids)
  const axes = design.helices.filter(h => members.has(h.id))
  if (!axes.length || axes.length !== members.size || axes.length !== design.helices.length ||
      cluster.parent_cluster_id || cluster.translation?.some(x => x !== 0) ||
      cluster.rotation?.some((v, i) => v !== Number(i === 3)) || (design.deformations?.length && !pose))
    throw Error('Select one native bundle occupying the entire part.')
  if (honeycomb && axes.some(h => !Number.isSafeInteger(h.grid_pos?.[0]) || !Number.isSafeInteger(h.grid_pos?.[1])))
    throw Error('Select a native honeycomb grid with the original lattice positions.')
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
    if (axis.lengthSq() < 1e-10 || axis.normalize().dot(forward) < 1 - 1e-8)
      throw Error('The guide requires parallel straight axes.')
    const at = start.clone().addScaledVector(forward, (positionBp - (h.bp_start ?? 0)) * rise)
    return { start, end, at, depth: at.dot(inward) }
  })
  const rows = axes.map(h => h.grid_pos?.[0])
  // A sparse outer row can contain only odd cells. The reference plane still
  // passes through the even axis of that row, not its first occupied site.
  const virtual = honeycomb && directionDeg === 0
  const outside = virtual ? Math.min(...rows) * HONEYCOMB_ROW_PITCH : Math.min(...lanes.map(l => l.depth))
  const pivot = virtual ? new Vector3(0, outside, positionBp * rise) : lanes.find(l => l.depth === outside).at
  // Several outside axes can share the hinge. Mark one central occupied
  // axis, independent of input order. Project onto the virtual HC support
  // when the reference row contains only staggered sites.
  const shallowest = Math.min(...lanes.map(l => l.depth))
  const lateral = inward.clone().cross(forward)
  const face = lanes.filter(l => l.depth - shallowest < 1e-8)
    .sort((a, b) => a.at.dot(lateral) - b.at.dot(lateral))
  const site = face[Math.floor(face.length / 2)]
  const anchor = site.at.clone().addScaledVector(inward, outside - site.depth)
  const center = new Vector3()
  const trim = continuous ? null : trimReference(axes, angleDeg, positionBp, directionDeg, design.lattice_type)
  const span = rows.every(Number.isSafeInteger) ? 1 + Math.max(...rows) - Math.min(...rows)
    : 1 + Math.round((Math.max(...lanes.map(l => l.depth)) - outside) / SQUARE_HELIX_SPACING)
  if (continuous && (span > 8 || (offGrid && axes.some(h => !h.grid_pos))))
    throw Error('Continuous angles require a native bundle up to eight rows deep.')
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
  center.divideScalar(cuts.length)
  if (pose) {
    // A deformed part uses Full for the arms. Only the plane, its extent
    // and the annotation use this rigid map at the seam.
    const rotation = new Matrix3().set(...pose.rotation.flat())
    const offset = new Vector3(...pose.offset)
    const place = point => point.applyMatrix3(rotation).add(offset)
    place(anchor)
    place(center)
    normal.applyMatrix3(rotation)
    for (const cut of cuts) {
      cut.incoming_nm = place(new Vector3(...cut.incoming_nm)).toArray()
      cut.outgoing_nm = place(new Vector3(...cut.outgoing_nm)).toArray()
    }
  }
  return { cuts, trim, span, continuous, anchor_nm: anchor.toArray(),
    center_nm: center.toArray(), plane_normal: normal.toArray() }
}
