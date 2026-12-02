import * as THREE from 'three'

/** Display-only transport: a synthetic record, never a nucleotide or authored pose. */
export function torqueAxisFromFrame(keys, frame) {
  const i = keys?.findIndex(k => k[0] === '__torque_axis__') ?? -1
  if (i < 0 || !frame) return null
  const stride = frame.length / keys.length, o = i * stride
  const position_nm = Array.from(frame.slice(o, o + 3)), direction = Array.from(frame.slice(o + 3, o + 6))
  if (![...position_nm, ...direction].every(Number.isFinite) || Math.hypot(...direction) < 0.5) return null
  return { position_nm, direction }
}

export function torqueDisplayPose(value) {
  if (!value) return null
  const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), new THREE.Vector3(...value.direction).normalize())
  const e = new THREE.Euler().setFromQuaternion(q, 'XYZ')
  return { kind: 'pose', position_nm: value.position_nm, rotation_deg: [e.x,e.y,e.z].map(THREE.MathUtils.radToDeg) }
}

export function emitTorqueDisplayAxis(value, jobId = null, editFrame = null, forces = []) {
  window.dispatchEvent(new CustomEvent('nadoc:torque-display-axis', {detail: {value, jobId, editFrame, forces}}))
}


/** Transform editor poses without changing the job's canonical design-frame storage. */
export function transformTorquePose(pose, frame, inverse = false) {
  if (!pose || !frame) return pose
  const r = frame.rotation, t = frame.translation_nm
  const matrix = new THREE.Matrix4().set(
    ...r[0], t[0], ...r[1], t[1], ...r[2], t[2], 0, 0, 0, 1)
  if (inverse) matrix.invert()
  const p = new THREE.Vector3(...pose.position_nm).applyMatrix4(matrix)
  const q = new THREE.Quaternion().setFromRotationMatrix(matrix).normalize().multiply(
    new THREE.Quaternion().setFromEuler(new THREE.Euler(...pose.rotation_deg.map(THREE.MathUtils.degToRad), 'XYZ')))
  const e = new THREE.Euler().setFromQuaternion(q, 'XYZ')
  return {kind:'pose',position_nm:p.toArray(),rotation_deg:[e.x,e.y,e.z].map(THREE.MathUtils.radToDeg)}
}

/** Force records carry pN vectors, not normalized nucleotide orientations. */
export function torqueForcesFromFrame(keys, frame) {
  if (!keys?.length || !frame) return []
  const stride = frame.length / keys.length
  return keys.flatMap((key,i) => key[0] === '__torque_force__' ? [{
    position_nm:Array.from(frame.slice(i*stride,i*stride+3)),
    force_pn:Array.from(frame.slice(i*stride+3,i*stride+6)),
  }] : [])
}
