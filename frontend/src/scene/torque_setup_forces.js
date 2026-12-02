import * as THREE from 'three'
import { resolveAnchorEntries } from './anchor_glow.js'
import { protocolError } from '../ui/simulation_protocol_model.js'

/** First commanded direction, skipping unloaded holds. Not a predicted trajectory. */
export function setupLoadSign(settings) {
  const protocol = settings?.protocol_draft
  const channel = settings?.mode === 'rotation' ? 'rotation' : 'torque'
  if (!protocol?.enabled || protocolError(protocol, channel)) return 0
  for (const row of protocol.segments) {
    const values = row.kind === 'hold' ? [row.value] : row.kind === 'ramp'
      ? [row.from, row.to / row.steps] : [row.offset, row.amplitude * Math.sin(2 * Math.PI * row.cycles / row.steps)]
    for (const value of values) if (value) {
      const force = channel === 'rotation' ? Math.sin(THREE.MathUtils.degToRad(value)) : value
      return Math.abs(force) > 1e-12 ? Math.sign(force) : 0
    }
  }
  return 0
}

/** Direction preview: tangent to the displayed axis, lengths proportional to radius.
 * Uses current rendered backbone locations; these are not native COM force samples.
 * Unit torque gives relative vectors only, including for rotation-control previews.
 */
export function setupForceVectors(settings, pose, entries, design) {
  const sign = setupLoadSign(settings)
  if (!sign || !pose || !settings?.drive?.length) return []
  const axis = new THREE.Vector3(0, 0, 1).applyEuler(new THREE.Euler(
    ...pose.rotation_deg.map(THREE.MathUtils.degToRad), 'XYZ'))
  const center = new THREE.Vector3(...pose.position_nm)
  return resolveAnchorEntries(settings.drive, entries, design).map(entry => {
    const position = entry.pos.clone()
    const tangent = new THREE.Vector3().crossVectors(axis, position.clone().sub(center)).multiplyScalar(sign)
    return { position_nm: position.toArray(), force_pn: tangent.toArray() }
  })
}
