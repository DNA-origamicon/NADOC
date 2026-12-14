import { hexAngleRange } from './join_honeycomb_limits.js'

/** Red shoulders mark the unsupported ends of the 0–180° beam arc. */
export const joinAngles = [60, 75, 90, 105, 120]
export const phaseRange = [5, 175]
export const validPhaseAngle = (angle, range = phaseRange) => Number.isFinite(angle) &&
  angle >= range[0] && angle <= range[1]

export function bindJoinAngle(root, onParameters) {
  const number = root.querySelector('#join-intersection-angle')
  const slider = root.querySelector('#join-angle-slider')
  const limit = root.querySelector('#join-angle-limit')
  const track = slider.parentElement
  let current, phase, range

  function sync(value) {
    const valid = phase ? validPhaseAngle(value,range) : joinAngles.includes(value)
    number.setAttribute('aria-invalid', String(!valid))
    if (valid) {
      slider.value = String(value)
      slider.setAttribute('aria-valuetext', value + '°')
    }
    limit.textContent = phase
      ? (valid ? `${range[0]}–${range[1]}° · Continuous` : `Choose ${range[0]}° to ${range[1]}°`)
      : (valid ? '60–120° · 15° steps' : 'Choose 60°, 75°, 90°, 105° or 120°')
    limit.classList.toggle('join-angle-error', !valid)
  }
  function change(value) {
    sync(value)
    onParameters({ intersection_angle_deg: value })
  }
  slider.oninput = () => {
    if (slider.disabled) return
    number.value = slider.value
    if (!phase) return change(slider.valueAsNumber)
    sync(slider.valueAsNumber)
    onParameters({ intersection_angle_deg: slider.valueAsNumber }, 'drag')
  }
  slider.onchange = () => {
    if (phase && !slider.disabled) onParameters({ intersection_angle_deg: slider.valueAsNumber }, 'release')
  }
  number.oninput = () => { if (!number.disabled) change(number.valueAsNumber) }
  number.onchange = () => {
    if (!number.disabled && number.valueAsNumber !== current) change(number.valueAsNumber)
  }
  return (params, blocked, limits = phaseRange) => {
    range = limits
    phase = !!params.phaseAware
    const min = phase ? range[0] : joinAngles[0]
    const max = phase ? range[1] : joinAngles.at(-1)
    track.style.setProperty('--valid-width', (max-min)/1.8 + '%')
    track.style.setProperty('--valid-offset', (min+max-180)/3.6 + '%')
    for (const control of [number, slider]) {
      control.min = String(min)
      control.max = String(max)
      control.step = phase ? (control === slider ? '0.1' : 'any') : '15'
      control.disabled = blocked
    }
    current = params.intersection_angle_deg ?? 90
    if (document.activeElement !== number) number.value = Number.isFinite(current) ? String(current) : ''
    sync(current)
  }
}

const pitch = 2.25, rise = 0.334
const roundDownAtTie = x => Math.ceil(x - .5 - 1e-9)

// Express the last legal return on each core axis as a bound on cot(alpha).
// A turn must clear both endpoints. Each endpoint needs at least one
// possible partner. The server still checks the complete matching.
function returnBound(core, end, radius, direction) {
  let limit = Infinity
  for (const [id, site] of core) {
    const links = site.returns?.[end]
    if (!links) continue
    let best = -Infinity
    for (const [other, last] of Object.entries(links)) {
      if (!core.has(other) || other === id) continue
      const u = Math.max(direction * site.u, direction * core.get(other).u)
      // pivot = 8 + round(R cot(alpha)/rise), with at most half a bp
      // of relief. The return offset rounds up at the later of the two sites.
      best = Math.max(best, (last - 7.5) * rise / (radius + u))
    }
    limit = Math.min(limit, best)
  }
  return limit
}

function footprint(frame, roll, depth) {
  const {row, axis} = frame
  const col = [row[1]*axis[2]-row[2]*axis[1], row[2]*axis[0]-row[0]*axis[2], row[0]*axis[1]-row[1]*axis[0]]
  const dir = roll % 2 ? col : row
  const positions = frame.axes.map(({start}) =>
    (roll < 2 ? 1 : -1) * start.reduce((sum, x, i) => sum + x * dir[i], 0))
  let min = Infinity, max = -Infinity
  for (const n of positions) { min = Math.min(min, n); max = Math.max(max, n) }
  const span = Math.round((max - min) / pitch) + 1
  if (span < 2 * depth || span % 2) return null
  const radius = ((span + 1) / 2 - depth) * pitch
  const core = new Map()
  frame.axes.forEach(({helix_id, last_returns}, i) => {
    const layer = Math.round((positions[i] - min) / pitch)
    if (layer >= depth && layer < span - depth)
      core.set(helix_id, {u: (layer - (span-1)/2) * pitch, returns: last_returns})
  })
  return {radius, core}
}

/** Solve the two ends of the beam arc independently. Every occupied
 * outer layer is solved for both parities. The donor bank can save at
 * most 3 bp on one required parity, plus 2 search bp and 1 wrap bp.
 * The rounding envelopes only reject angles known to lack stock.
 */
export function phaseAngleRange(catalog, second, params, first) {
  const stem = catalog?.find(c => c.cluster_id === second?.cluster_id)
  const host = catalog?.find(c => c.cluster_id === first?.cluster_id)
  if (host?.lattice_type === 'HONEYCOMB' && stem)
    return hexAngleRange(host,stem,first,params)
  const length = stem?.max_bp - stem?.min_bp + 1
  const {corner_depth: depth, attachment_bp: bp} = params
  const frame = stem?.display_frame
  if (!frame?.axes?.length || !Number.isInteger(length) || !Number.isInteger(depth) || depth < 1)
    return phaseRange

  const rolls = params.autoRoll ? [0,1,2,3] : [params.quarter_turns ?? 0]
  const sections = rolls.map(roll => footprint(frame, roll, depth)).filter(Boolean)
  if (!sections.length) return phaseRange
  const arms = host && Number.isInteger(bp) && Number.isInteger(host.min_bp) && Number.isInteger(host.max_bp)
    ? [bp - host.min_bp, host.max_bp - bp] : [Infinity, Infinity]
  const inset = (depth - .5) * pitch
  const height = (depth - 1) * pitch + 1

  function bound({radius, core}, direction) {
    const [near, far] = direction > 0 ? arms : [arms[1], arms[0]]
    const maxCot = returnBound(core, second.face_id, radius, direction)
    const fits = angle => {
      const radians = angle * Math.PI / 180
      const sin = Math.sin(radians), cos = Math.cos(radians)
      if (cos / sin > maxCot + 1e-9) return false
      const setback = roundDownAtTie(radius * cos / (sin * rise))
      const trim = Math.max(1, roundDownAtTie(height / (Math.tan(radians/2) * rise)) - 6)
      if (10 + 2 * setback + trim > length) return false
      // Acute flank needs at least one cut and one surviving bp. Adding
      // its projected trim gives a second bound, allowing 2 half-bp errors.
      const scale = sin * rise
      if (roundDownAtTie((radius + inset*cos) / scale) + 2 > near) return false
      const offset = inset - height
      if ((radius + height + offset*cos) / scale - 6 > near + 1e-9) return false
      // The opposite projection can be negative. Use its minimum over
      // [0, angle] so a small turn near 90° cannot break monotonicity.
      const x = Math.max(cos, offset / (radius + height))
      return (radius + height - offset*x) / (rise * Math.sqrt(1-x*x)) - 6 <= far + 1e-9
    }
    if (fits(5)) return 50
    let lo = 5, hi = 90
    for (let i=0; i<24; i++) {
      const mid = (lo+hi)/2
      if (fits(mid)) hi = mid
      else lo = mid
    }
    return Math.floor(lo*10) // outward for finer number-box input
  }
  const lower = direction => Math.min(...sections.map(s => bound(s, direction)))
  return [lower(1)/10, (1800-lower(-1))/10]
}
