import './corner_controls.css'
import { miterLimits } from './phase_miter_limits.js'
import { createCornerScore } from './corner_score.js'
import { createPhaseMiterLab } from './phase_miter_lab.js'
import { createToolPopup } from './tool_popup.js'
import { el } from './primitives/dom.js'
import { cornerParameters, cornerPositionStep, cornerPositionNm, cornerPositionBp } from './corner_parameters.js'

/** Shared NADOC popup, fields and buttons; calculation is owned by the tool. */
export function createCornerPopup({ onChange, onCancel, onApply, onSelect, onInvalid }) {
  const inputs = {}
  const fields = el('div', { className: 'def-fields' })
  const hint = el('p', { className: 'tool-picking-hint', text: 'Select a cluster.' })
  const selection = el('button', { className: 'btn btn--sm', text: 'Change selection',
    attrs: { type: 'button' }, on: { click: onSelect } })
  const parameters = el('fieldset', { className: 'tool-section', children: [el('legend', { text: 'Corner' })] })
  const status = el('p', { attrs: { role: 'status', 'aria-live': 'polite' } })
  const progress = el('progress', { attrs: { max: 100, 'aria-label': 'Corner operation progress' } })
  const detail = el('p', { className: 'tool-picking-hint', attrs: { 'data-ref': 'corner-progress-detail' } })
  progress.hidden = true
  const apply = el('button', { className: 'def-btn primary', text: 'Apply',
    attrs: { type: 'button', disabled: true }, on: { click: onApply } })
  const cancel = el('button', { className: 'def-btn', text: 'Cancel', attrs: { type: 'button' }, on: { click: onCancel } })
  const panel = el('div', { id: 'corner-panel', children: [fields,
    el('div', { className: 'def-btn-row', children: [cancel, apply] })] })
  panel.style.display = 'none'
  fields.append(el('div', { className: 'corner-target', children: [hint, selection] }),
    parameters, progress, status, detail)
  const method = el('select', { id: 'corner-method', children: [
    el('option', { text: 'Phase-Aware Miter', attrs: { value: 'phase' } }),
    el('option', { text: 'Routed Corner', attrs: { value: 'standard' } }),
  ] })
  fields.prepend(el('div', { className: 'def-row corner-method', children: [
    el('label', { text: 'Method', attrs: { for: method.id } }), method,
  ] }))
  const slider = el('input', { id: 'corner-angle-slider', attrs: {
    type: 'range', 'aria-label': 'Corner angle slider', value: 90,
  } })
  const track = el('div', { className: 'corner-angle-track', children: [slider] })
  const bound = el('div', { className: 'corner-limit', attrs: { id: 'corner-angle-limit' } })
  slider.setAttribute('aria-describedby', bound.id)
  const compass = el('input', { id: 'corner-direction-slider', attrs: {
    type: 'range', min: '0', max: '359.99', step: '0.01', value: '0', 'aria-label': 'Corner direction slider',
  } })
  compass.addEventListener('input', () => {
    inputs.directionDeg.value = compass.value
    changed('directionDeg')
  })
  let guideInput = null
  function updateLimit() {
    const direction = inputs.directionDeg
    const limits = isPhase() ? miterLimits(guideInput, inputs.positionBp.valueAsNumber, direction.valueAsNumber) : null
    direction.disabled = isPhase() && limits?.continuous === false
    direction.step = isPhase() ? '0.01' : '15'
    direction.title = direction.disabled ? 'This lookup supports only the 0° direction.'
      : isPhase() ? 'Azimuth from +Y toward −X. Enter a fractional angle or drag the slider.' : ''
    compass.disabled = direction.disabled
    compass.hidden = !isPhase()
    direction.parentElement.classList.toggle('corner-angle', isPhase())
    lab?.setActive(isPhase() && !honeycomb && direction.valueAsNumber === 0)
    const max = limits?.max ?? (isPhase() ? 179.99 : 179)
    const step = isPhase() ? (limits?.continuous === false ? '5' : '0.01') : '1'
    Object.assign(slider, { min: isPhase() ? '5' : '0', max: String(Math.max(5, max)), step })
    slider.disabled = max < 5
    inputs.angleDeg.step = isPhase() ? (step === '5' ? '5' : 'any') : '15'
    inputs.angleDeg.max = isPhase() ? String(max) : '179.999'
    inputs.angleDeg.min = isPhase() ? '5' : '0'
    const pct = limits ? Math.max(0, (max - 5) / 175) * 100 : 100
    track.style.setProperty('--corner-available', pct + '%')
    bound.hidden = !limits
    bound.textContent = !limits ? '' : max < 5 ? 'Move the plane to leave room for both arms.'
      : (limits.continuous ? 'Upper bound ' : 'Grid limit ') + max + '°'
    track.title = !limits ? '' : bound.textContent + ' · Red exceeds the available length or lookup range. Individual fits may fail earlier.'
    return limits
  }
  const hasReview = import.meta.env.DEV && typeof __PHASE_MITER_REVIEW__ !== 'undefined' &&
    __PHASE_MITER_REVIEW__ && ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname)
  const lab = hasReview ? createPhaseMiterLab(fields, onCancel, () => hasSelection ? {
    turn: inputs.angleDeg.valueAsNumber, offset: ((inputs.positionBp.valueAsNumber % 32) + 32) % 32,
  } : null) : null
  const popup = createToolPopup({ panel, title: 'Corner', onClose: onCancel, panelDisplay: 'flex', minCanvasWidth: 1080 })
  popup.setAvoidCanvas(true)
  const score = createCornerScore()
  popup.root.querySelector('.tool-popup__header').insertBefore(score.button, popup.root.querySelector('.tool-popup__header > button'))
  fields.prepend(score.details)
  let hasSelection = false, setting = false, valid = false, editing = false, busy = false

  const isPhase = () => method.value === 'phase'
  let routedDirection = 0, phaseDirection = 0, honeycomb = false
  function angleLimits() {
    score.button.hidden = isPhase()
    if (isPhase()) {
      score.details.hidden = true
      score.button.setAttribute('aria-expanded', 'false')
    }
    updateLimit()
  }
  method.addEventListener('change', () => {
    if (isPhase()) {
      routedDirection = inputs.directionDeg.value
      inputs.directionDeg.value = phaseDirection
    } else {
      phaseDirection = inputs.directionDeg.value
      inputs.directionDeg.value = routedDirection
    }
    angleLimits()
    if (hasSelection) changed('method')
  })
  slider.addEventListener('input', () => {
    inputs.angleDeg.value = slider.value
    changed('angleDeg')
  })
  function anchorSteps() {
    // Native spinners otherwise snap to multiples of step from the initial
    // value (or min), rather than adding a full increment to the typed value.
    for (const input of Object.values(inputs)) input.defaultValue = input.value
    if (!isPhase()) inputs.angleDeg.min = String(Number(inputs.angleDeg.value) % 15)
    compass.value = inputs.directionDeg.value
    compass.setAttribute('aria-valuetext', inputs.directionDeg.value + '°')
    slider.value = inputs.angleDeg.value
    slider.setAttribute('aria-valuetext', inputs.angleDeg.value + '°')
  }

  function changed(name) {
    if (setting) return
    apply.disabled = true
    valid = false
    try {
      if (name === 'positionNm') inputs.positionBp.value = cornerPositionBp(inputs.positionNm.valueAsNumber)
      const params = cornerParameters(Object.fromEntries(
        ['positionBp', 'angleDeg', 'directionDeg'].map(key => [key, inputs[key].valueAsNumber])))
      inputs.positionNm.value = String(Number(cornerPositionNm(params.positionBp).toFixed(6)))
      if (inputs.directionDeg.valueAsNumber !== params.directionDeg) inputs.directionDeg.value = String(params.directionDeg)
      const limits = updateLimit()
      if (name === 'directionDeg' && limits?.max >= 5 && params.angleDeg > limits.max) {
        params.angleDeg = limits.max
        inputs.angleDeg.value = String(limits.max)
      }
      anchorSteps()
      if (limits && params.angleDeg > limits.max) throw Error(limits.max < 5
        ? 'Insufficient arm length. Move the plane.'
        : 'Reduce the angle to ' + limits.max + '° or move the plane.')
      valid = true
      onChange(isPhase() ? { ...params, method: 'phase' } : params)
    } catch (error) { valid = false; progress.hidden = true; status.textContent = error.message; detail.textContent = ''; onInvalid?.() }
  }
  for (const [name, label, unit, step, initial] of [
    ['positionBp', 'Plane position', 'bp', 8, 0],
    ['positionNm', 'Plane position', 'nm', 2.672, 0],
    ['angleDeg', 'Angle', '°', 15, 90],
    ['directionDeg', 'Direction', '°', 15, 0],
  ]) {
    const input = el('input', { attrs: { id: `corner-${name}`, type: 'number', step, value: initial,
      'aria-label': `${label} (${unit})` }, on: { input: () => changed(name) } })
    if (name === 'angleDeg') { input.min = '0'; input.max = '179.999' }
    inputs[name] = input
    parameters.append(el('div', { className: name === 'angleDeg' ? 'def-row corner-angle' : 'def-row', children: [
      el('label', { text: `${label}:`, attrs: { for: input.id } }), name === 'angleDeg' ? track : name === 'directionDeg' ? compass : null, input,
      el('span', { className: 'unit', text: unit }),
    ] }))
  }
  parameters.append(bound)
  angleLimits()
  return {
    root: popup.root,
    guideInput(design) {
      guideInput = design
      updateLimit()
      anchorSteps()
    },
    method: () => method.value,
    score: score.update,
    setEditing(value) {
      editing = !!value
      method.disabled = selection.disabled = editing || busy
      lab?.setEditing(editing)
      selection.hidden = editing
      popup.setTitle(editing ? 'Edit Corner' : 'Corner')
    },
    setBusy(value) {
      busy = value
      method.disabled = selection.disabled = editing || busy
      lab?.setBusy(busy)
      parameters.disabled = value || !hasSelection
      cancel.disabled = value
      if (value) apply.disabled = true
    },
    open(initialMethod = 'phase') {
      hasSelection = false
      guideInput = null
      routedDirection = phaseDirection = 0
      method.value = initialMethod
      angleLimits()
      score.update()
      valid = false
      busy = false
      parameters.disabled = true
      apply.disabled = true
      status.textContent = ''
      detail.textContent = ''
      progress.hidden = true
      hint.textContent = 'Select a cluster.'
      popup.show()
    },
    selected(label, lattice, values, original = null) {
      guideInput = original
      phaseDirection = 0
      hasSelection = true
      honeycomb = lattice === 'HONEYCOMB'
      lab?.setActive(isPhase() && !honeycomb)
      setting = true
      const step = cornerPositionStep(lattice)
      inputs.positionBp.step = String(step)
      inputs.positionNm.step = String(cornerPositionNm(step))
      for (const name of ['positionBp', 'angleDeg', 'directionDeg']) inputs[name].value = String(values[name])
      inputs.positionNm.value = String(Number(cornerPositionNm(values.positionBp).toFixed(6)))
      updateLimit()
      anchorSteps()
      hint.textContent = label
      parameters.disabled = false
      valid = true
      setting = false
    },
    guide(message, explanation = '', eligible = false) {
      apply.disabled = !eligible || !valid || busy || !isPhase()
      progress.hidden = true
      status.textContent = message
      detail.textContent = explanation
    },
    calculating(percent, message, explanation = '') {
      apply.disabled = isPhase() || busy || !valid; progress.hidden = false
      detail.textContent = explanation
      if (Number.isFinite(percent)) { progress.value = Math.max(0, Math.min(100, percent)); status.textContent = `${Math.round(progress.value)}% — ${message}` }
      else { progress.removeAttribute('value'); status.textContent = message }
    },
    error(message) { apply.disabled = true; progress.hidden = true; status.textContent = message; detail.textContent = '' },
    ready(message) { if (valid && !busy && !isPhase()) { progress.hidden = true; apply.disabled = false; status.textContent = message; detail.textContent = 'Apply reuses this prepared result without fitting it again.' } },
    hide() { popup.hide() },
    dispose() { lab?.dispose(); popup.dispose() },
  }
}
