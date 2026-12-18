import { azimuthRow, bindAzimuth } from './join_azimuth.js'
import { bindJoinAngle, validPhaseAngle, phaseRange } from './join_angle.js'
import { braceAngleLimit } from './brace_limits.js'

/** The two angle controls follow Join's forward-axis convention at each end. */
export function createBraceControls(root, changed) {
  root.innerHTML = `<legend>Brace geometry</legend>
    ${['Fixed', 'Moving']
      .map(
        (role, i) => `
      <div class="join-angle" title="Angle from the increasing bp axis of the ${role.toLowerCase()} cluster into the brace">
        <div class="def-row">
          <label for="brace-angle-${i}">${role} angle</label>
          <div class="join-angle-track"><input id="brace-slider-${i}" type="range" data-angle-slider aria-label="${role} angle slider"></div>
          <input type="number" id="brace-angle-${i}" data-angle-number aria-describedby="brace-limit-${i}">
          <span class="unit">°</span>
        </div>
        <div id="brace-limit-${i}" class="brace-limit" data-angle-limit></div>
        ${azimuthRow('brace-azimuth-' + i, 'Azimuth ' + (i+1), role + ' azimuth ' + (i + 1))}
      </div>`
      )
      .join('')}
    <p class="tool-help">Each azimuth turns around its host’s increasing bp axis. The selected face is 0°.</p>
    <div class="def-row" title="Total brace length before the two corner cuts">
      <label for="brace-length">Brace length</label>
      <input type="number" id="brace-length" min="33" step="1" placeholder="Auto">
      <span class="unit">bp</span><button class="def-btn" type="button" data-auto-length>Auto</button>
    </div>
    <div class="brace-rolls">
      ${['Brace + moving', 'Moving only']
        .map(
          (name, i) => `
        <label for="brace-roll-${i}" title="${i ? 'Rotate the moving cluster relative to the brace' : 'Rotate the brace and moving cluster relative to the fixed cluster'}">
          ${name}
          <select id="brace-roll-${i}" aria-label="${name} roll">
            <option value="">Auto</option>
            ${[0, 1, 2, 3].map((t) => `<option value="${t}">${90 * t}°</option>`).join('')}
          </select>
        </label>`
        )
        .join('')}
    </div>`
  const rolls = [...root.querySelectorAll('select')]
  for (const select of rolls) select.onchange = () => changed('roll')
  function screen(checks = []) {
    rolls.forEach((select, i) => {
      const check = checks[i]
      select.options[0].textContent = check?.selected == null ? 'Auto' : 'Auto · ' + check.selected * 90 + '°'
      for (let t = 0; t < 4; t++) {
        const option = select.options[t + 1]
        option.disabled = !!check && !check.allowed.includes(t)
        option.textContent =
          t * 90 + '°' + (option.disabled ? (check.direction.includes(t) ? ' · polarity' : ' · no fit') : '')
      }
    })
  }
  const length = root.querySelector('#brace-length')
  const reset = root.querySelector('[data-auto-length]')
  let angles, azimuths, connected
  let ranges, registration
  const angleRows = [...root.querySelectorAll('.join-angle')]
  const turns = angleRows.map((el, i) =>
    bindAzimuth(el, 'brace-azimuth-' + i, ({ azimuth_deg }, mode) => {
      azimuths[i] = azimuth_deg
      changed(mode)
    })
  )
  const render = angleRows.map((el, i) =>
    bindJoinAngle(el, ({ intersection_angle_deg }, mode) => {
      angles[i] = intersection_angle_deg
      changed(mode)
    })
  )
  length.oninput = () => changed()
  reset.onclick = () => {
    length.value = ''
    changed('release')
  }
  function update(blocked) {
    render.forEach((draw, i) => {
      turns[i](azimuths[i], blocked)
      draw({ intersection_angle_deg: angles[i] }, blocked, ranges[i])
      angleRows[i].querySelector('[data-angle-slider]').title = ranges[i].join('–') + '°'
    })
    length.disabled = reset.disabled = blocked
    for (const select of rolls) select.disabled = blocked
  }
  return {
    reset(isConnected, inputs) {
      connected = isConnected
      ranges = [phaseRange, phaseRange]
      registration = null
      azimuths = [0, 1].map((i) => inputs?.sites[i].azimuth_deg ?? 0)
      angles = [0, 1].map((i) => inputs?.sites[i].angle_deg ?? 90)
      length.value = inputs?.length_bp ?? ''
      length.placeholder = 'Auto'
      rolls.forEach((select, i) => {
        select.value = inputs?.sites[i].quarter_turns ?? ''
      })
      screen()
      update(false)
    },
    setFixed(value) {
      connected = value
      registration = null
      screen()
    },
    show(visible, blocked) {
      root.hidden = !visible || connected
      update(blocked)
    },
    azimuthsValid() {
      return connected || azimuths.every(v => Number.isFinite(v) && Math.abs(v) <= 180)
    },
    valid() {
      return connected || (
        this.azimuthsValid() && angles.every((a, i) => validPhaseAngle(a, ranges[i])) && length.validity.valid
      )
    },
    limits(hosts, sites, cells, checks) {
      if (connected) return []
      const params = this.parameters(sites)
      // A previous length, face or depth must never pin Auto after an edit.
      const key = JSON.stringify([
        params.length_bp,
        ...params.sites.map((s) => [
          s.cluster_id, s.side_face, s.lateral_layer, s.lateral_nm, s.azimuth_deg, s.corner_depth, s.quarter_turns,
        ]),
      ])
      if (registration?.cells !== cells || registration?.key !== key) registration = null
      if (checks) registration = { cells, key, checks }
      const errors = []
      ranges = params.sites.map((site, i) => {
        const check = registration?.checks[i]
        const { range, locationError } = braceAngleLimit(hosts[i], site, cells, i, params.length_bp, check)
        if (locationError) errors.push(i)
        return range
      })
      update(false)
      return errors
    },
    parameters(sites) {
      if (connected) return { sites: sites.map((s) => ({ ...s })) }
      return {
        sites: sites.map((s, i) => ({
          ...s,
          angle_deg: angles[i],
          ...(azimuths[i] ? { azimuth_deg: azimuths[i] } : {}),
          quarter_turns: rolls[i].value === '' ? null : Number(rolls[i].value),
        })),
        length_bp: length.value === '' ? null : length.valueAsNumber,
      }
    },
    screen,
    resolved(bp) {
      if (!length.value) length.placeholder = String(bp)
    },
  }
}
