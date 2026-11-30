import { torqueDisplayPose, transformTorquePose } from '../scene/torque_display_axis.js'
import '../styles/oxdna_torsion.css'
import { createTorqueProtocolPlot, annotatedTorqueRows } from './torque_protocol_plot.js'
import { initTorqueDriveSites } from './torque_drive_sites.js'
import { el } from './primitives/dom.js'
import { createButton } from './primitives/button.js'
import { createModal } from './primitives/modal.js'
import { downloadHref, downloadText, openMetricExportModal } from './metric_export_modal.js'

import { openProtocolEditor } from './simulation_protocol_editor.js'
import { protocolSteps, protocolError } from './simulation_protocol_model.js'

const modes = { rotation: 'Rotation ramp', tangential: 'Tangential load' }
export const DEFAULT_TORQUE_ARROW_SIZE = 100
const fmt = (value, units = '') => value == null ? '—' : `${Number(value).toLocaleString(undefined, { maximumFractionDigits: 3 })}${units ? ` ${units}` : ''}`

function field(label, control) {
  return el('label', { children: [el('span', { text: label }), control] })
}

function number(value, step = 'any') {
  return el('input', { attrs: { type: 'number', value, step } })
}

function select(entries) {
  return el('select', { children: Object.entries(entries).map(([value, name]) => el('option', { attrs: { value }, text: name })) })
}

function exportRows(rows) {
  const columns = Object.keys(rows[0])
  const csv = [columns.join(','), ...rows.map(row => columns.map(k => row[k] ?? '').join(','))].join('\n')
  downloadText('nadoc-torque.csv', csv)
}

export function fitTorsionalStiffness(rows, min, max) {
  if (!Number.isFinite(min) || !Number.isFinite(max) || min >= max) return null
  const points = rows.filter(r => r.twist_deg != null && r.twist_deg >= min && r.twist_deg <= max)
  if (new Set(points.map(r => r.twist_deg)).size < 3) return null
  const x = points.map(r => r.twist_deg * Math.PI / 180)
  const y = points.map(r => r.clamp_reaction_pn_nm)
  const avg = values => values.reduce((sum, n) => sum + n, 0) / values.length
  const xc = avg(x), yc = avg(y)
  const xx = x.reduce((sum, n) => sum + (n - xc) ** 2, 0)
  const yy = y.reduce((sum, n) => sum + (n - yc) ** 2, 0)
  const xy = x.reduce((sum, n, i) => sum + (n - xc) * (y[i] - yc), 0)
  return xx > 0 ? { slope: xy / xx, r2: yy > 0 ? xy ** 2 / (xx * yy) : null, samples: points.length } : null
}

function stiffnessControl(rows) {
  const from = number(''), to = number('')
  const status = el('p', { attrs: { role: 'status' } })
  const fit = createButton({ label: 'Fit stiffness', size: 'sm' })
  fit.addEventListener('click', () => {
    const result = fitTorsionalStiffness(rows, from.valueAsNumber, to.valueAsNumber)
    status.textContent = result
      ? `Apparent stiffness ${fmt(result.slope, 'pN·nm/rad')} · R² ${fmt(result.r2)} · ${result.samples} samples`
      : 'Choose an increasing twist range with at least three samples at distinct angles.'
  })
  return el('details', { children: [el('summary', { text: 'Fit torsional stiffness' }),
    el('div', { className: 'oxdna-torsion-grid', children: [field('From twist (°)', from), field('To twist (°)', to)] }), fit, status] })
}

function renderResults(container, result, viewState = {}) {
  const last = result.rows.at(-1)
  const relative = result.fixture.clamp_particles && result.rows.some(row => row.twist_deg != null)
  const angle = relative ? 'twist_deg' : 'drive_rotation_deg'
  const axisLabel = relative ? 'Relative twist' : 'Drive rotation'
  const table = el('dl', { className: 'oxdna-torsion-values' })
  for (const [label, value] of [
    [axisLabel, fmt(last[angle], '°')],
    ['Peak clamp reaction', fmt(result.peak_clamp_reaction_pn_nm, 'pN·nm')],
    ['Late applied torque', fmt(result.late_mean_applied_pn_nm, 'pN·nm')],
    ['Late clamp reaction', fmt(result.late_mean_reaction_pn_nm, 'pN·nm')],
    ['Reaction / applied', fmt(result.late_reaction_to_applied)],
    ['Maximum clamp motion', fmt(result.max_clamp_displacement_nm, 'nm')],
    ['Backbone bonds past FENE limit', fmt(result.max_backbone_over_limit)],
  ]) table.append(el('dt', { text: label }), el('dd', { text: value }))
  const plot = createTorqueProtocolPlot(result, viewState)
  const losses = result.pairing_loss.filter(row => row.lost > 0)
  const bond = result.most_stretched_backbone_bond
  const failure = el('details', { children: [
    el('summary', { text: 'Failure indicators' }),
    ...(bond ? [el('p', { text: `Longest backbone bond ${fmt(bond.length_nm, 'nm')} at step ${fmt(bond.step)}. ${bond.from} → ${bond.to}.` })] : []),
    el('p', { text: `Peak loss of paired geometry at step ${fmt(result.peak_pair_loss_step)}.` }),
    el('p', { text: 'Counts use initially paired base sites and a 0.8 nm separation threshold.' }),
    ...(losses.length ? losses.map(row => el('div', { text: `${row.group} · ${row.lost} of ${row.initially_paired}` }))
      : [el('p', { text: 'All initially paired sites remained within the threshold in the sampled frames.' })]),
  ] })
  container.replaceChildren(
    ...(result.job_error ? [el('p', { className: 'oxdna-torsion-error', text: result.job_error })] : []),
    el('p', { text: `${result.rows.length} sampled frames · from step ${fmt(result.rows[0]?.step ?? result.latest_attempt_from_step)}. Late means use ${result.late_window_samples} samples from the ${result.late_window_basis || 'last 20% of sampled frames'}.` }),
    ...(result.transfer_ratio_note ? [el('p', {text:result.transfer_ratio_note})] : []),
    plot.root, table,
    ...(relative ? [stiffnessControl(result.rows)] : []), failure,
  )
  return plot.canvas
}

export function initOxdnaTorque({ mount, gizmo, getSelection, getSelectionCenter, getDefaultCenter, onChange }) {
  if (!mount) return { apply() {}, refresh() {}, settings: () => null, arrowSize: () => DEFAULT_TORQUE_ARROW_SIZE, valid: () => true }
  let jobId = null, axis = null, drive = [], editable = false, visible = true, engine = 'oxdna'
  let legacy = null, fixed = [], forceLaw = 'legacy'
  let displayedAxis = null, displayJobId = null, displayFrame = null
  let protocolDraft = null, protocolModal = null, durationSteps = 2000000
  const previewSizes = new Map()
  const enabled = el('input', { attrs: { type: 'checkbox' } })
  const mode = select(modes)
  let legacyTarget = 10 // Compatibility metadata; execution is controlled by the protocol.
  const redistribute = el('input', { attrs: { type: 'checkbox', 'aria-label': 'Maintain torque' } })
  const redistributeField = el('label', { className: 'oxdna-torque-enable', children: [redistribute, el('span', { text: 'Maintain torque' })] })
  redistributeField.title = 'Forces stay tangent to the selected axis. Maintain torque adjusts magnitudes each step to preserve torque about that axis. Net force and other moment components are not cancelled.'
  const draftSummary = el('p', { className: 'protocol-editor__note' })
  const protocolButton = createButton({ label: 'Protocol editor', size: 'sm', onClick: () => {
    protocolModal?.close()
    const draft = protocolDraft?.channel === channel() ? protocolDraft : defaultProtocol()
    if (!editable && !protocolDraft) draft.enabled = false
    protocolModal = openProtocolEditor({ protocol: draft, channel: draft.channel,
      unit: draft.channel === 'rotation' ? '°' : 'pN·nm', readOnly: !editable, saved: draft === protocolDraft,
      onApply: value => {
        protocolDraft = value
        if (value.enabled) mode.value = value.channel === 'rotation' ? 'rotation' : 'tangential'
        if (legacy) legacy = { ...legacy, mode: mode.value, protocol_draft: value }
        paint()
        if (editable) {
          status.textContent = valid() ? '' : 'Save an active protocol for this control mode before running.'
          onChange?.()
        }
      },
      onClose: () => { protocolModal = null },
      note: !editable && !protocolDraft
        ? 'Equivalent profile for the recorded single-value loading. This job did not use a saved protocol.'
        : 'An active protocol controls the load and duration. Rotation values are absolute angles relative to the initial fixture; signs follow the displayed axis.',
    })
  } })
  protocolButton.dataset.protocolEditor = 'loading'
  const driveStiffness = number('5')
  const modeField = field('Control mode', mode)
  const stiffnessField = field('Drive stiffness (oxDNA units)', driveStiffness)
  const position = ['X', 'Y', 'Z'].map(() => number('0'))
  const rotation = ['X', 'Y', 'Z'].map(() => number('0'))
  const status = el('p', { attrs: { role: 'status' } })
  const driveMount = el('div', { className: 'oxdna-torsion-grip', attrs: { id: 'oxdna-torque-drive' } })
  const center = createButton({ label: 'Center on Selection', size: 'sm' })
  const editAxis = createButton({ label: 'Select axis in viewport', size: 'sm' })
  const size = el('input', { attrs: { type: 'range', min: 50, max: 300, step: 1, value: DEFAULT_TORQUE_ARROW_SIZE,
    'aria-label': 'Arrow size' } })
  const sizeValue = el('output')
  const sizeField = el('label', { className: 'oxdna-torque-arrow-size', children: [
    el('span', { text: 'Arrow size' }), sizeValue, size,
  ] })
  const vector = (legend, prefix, fields) => el('fieldset', { children: [
    el('legend', { text: legend }),
    el('div', { className: 'oxdna-torsion-vector', children: fields.map((input, i) => {
      const name = 'XYZ'[i]
      input.setAttribute('aria-label', prefix + ' ' + name)
      return field(name, input)
    }) }),
  ] })
  editAxis.title = 'Select the arrow and press Tab to switch between translation and rotation.'
  driveMount.title = 'Setup arrows preview the first nonzero protocol direction on the current geometry, with relative lengths; they do not predict motion. Cyan trajectory arrows show reconstructed actuator forces in oxDNA display and saved trajectory frames. Lengths are proportional within each frame; zero forces have no arrow. Smooth playback interpolates saved vectors.'
  const axisFrameNote = el('p', {className:'protocol-editor__note'})
  const axisFields = el('details', { className: 'oxdna-torsion-coordinates', children: [
    el('summary', { text: 'Position and rotation' }),
    vector('Position (nm)', 'Axis position', position), vector('Rotation (°)', 'Axis rotation', rotation),
  ] })
  const setup = el('div', { className: 'oxdna-torsion-setup', children: [
    redistributeField, modeField, stiffnessField,
    protocolButton, draftSummary, driveMount,
    el('strong', { text: 'Axis of Rotation' }), sizeField, editAxis,
    axisFields, center,
  ] })
  const enableLabel = el('label', { className: 'oxdna-torque-enable', children: [
    enabled, el('span', { text: 'Apply torque' }),
  ] })
  mount.append(el('summary', { className: 'ox-card__header', children: [
    el('span', { className: 'ox-card__chevron icon icon--xs icon--rotates',
      attrs: { 'data-icon': 'chevron-down', 'aria-hidden': 'true' } }),
    el('span', { className: 'ox-card__title', text: 'Torque' }),
  ] }), el('div', { className: 'ox-card__body oxdna-torsion', children: [enableLabel, setup, status] }))

  function defaultAxis() {
    return { kind: 'pose', position_nm: getDefaultCenter?.() || [0, 0, 0], rotation_deg: [0, 0, 0] }
  }
  function viewAxis(value) {
    if (displayJobId !== jobId) return value
    if (displayFrame) return transformTorquePose(value, displayFrame)
    return !editable && displayedAxis ? torqueDisplayPose(displayedAxis) : value
  }
  function fromView(value) {
    return displayJobId === jobId ? transformTorquePose(value, displayFrame, true) : value
  }
  function canEditAxis() {
    return editable && (!displayJobId || (displayJobId === jobId && !!displayFrame))
  }
  function setAxis(value, updateInputs = true, updateViewport = true) {
    axis = value
    const shown = viewAxis(value)
    if (updateInputs) {
      position.forEach((input, i) => { input.value = String(shown.position_nm[i]) })
      rotation.forEach((input, i) => { input.value = String(shown.rotation_deg[i]) })
    }
    if (updateViewport) gizmo?.setPose(shown)
  }
  const drivePicker = initTorqueDriveSites({ mount: driveMount, getSelection,
    canEdit: () => editable,
    onChange: refs => { drive = refs; commit() },
  })
  function paintDrive() { drivePicker.apply(drive) }
  function paint() {
    enabled.disabled = !editable
    redistributeField.title = !editable && forceLaw === 'legacy'
      ? 'Recorded legacy model: fixed force vectors or distributed full-moment forces. Force arrows show the original applied forces.'
      : 'Forces stay tangent to the selected axis. Maintain torque adjusts magnitudes each step to preserve torque about that axis. Net force and other moment components are not cancelled.'
    setup.hidden = !enabled.checked
    for (const control of setup.querySelectorAll('input, select, button')) control.disabled = !editable
    for (const control of [...position, ...rotation, center, editAxis]) control.disabled = !canEditAxis()
    axisFrameNote.textContent = displayFrame && displayJobId === jobId
      ? 'Coordinates follow the displayed checkpoint. Edits are saved relative to the design and mapped once into the frozen simulation input.'
      : displayJobId ? 'Use OxDNA display of this job’s starting checkpoint, or turn display off, to edit the axis.'
        : 'Coordinates are in the design frame. The axis is registered to the relaxed checkpoint when the job is prepared.'
    axisFields.title = axisFrameNote.textContent
    center.title = axisFrameNote.textContent
    size.disabled = false
    protocolButton.disabled = false
    draftSummary.textContent = protocolDraft
      ? `${protocolDraft.channel === 'rotation' ? 'Rotation' : 'Torque'} protocol · ${protocolDraft.segments.length} segments · ${protocolSteps(protocolDraft).toLocaleString()} steps. ${protocolDraft.enabled ? 'Active' : 'Inactive'}`
      : 'No protocol'
    draftSummary.title = 'Use a protocol for holds, ramps or cyclic loading. An active protocol controls load and duration. Changing control mode deactivates the saved protocol and retains its original units.'
    mode.title = 'Tangential load prescribes torque about the axis. Rotation ramp uses tangential restoring forces toward rotating targets; radial and axial motion remain free.'
    mode.disabled = !editable
    if (editable && enabled.checked) status.textContent = valid() ? ''
      : !inputsValid() ? 'Enter finite axis and positive stiffness values.' : 'Save an active protocol for this control mode before running.'
    drivePicker.refresh()
    stiffnessField.hidden = mode.value !== 'rotation'
    redistributeField.hidden = mode.value === 'rotation'
    if (mode.value === 'rotation') redistribute.checked = false
    gizmo?.setEditable?.(canEditAxis())
    const axisVisible = !!jobId && visible && engine === 'oxdna' && mount.open && !setup.hidden
      && (!displayJobId || (displayJobId === jobId && (!!displayedAxis || !!displayFrame)))
    window.dispatchEvent(new CustomEvent('nadoc:torque-display', { detail: {
      enabled: enabled.checked, visible: axisVisible, engine, fixed, jobId, hasDrivenSites: drive.length > 0,
    } }))
    gizmo?.show(axisVisible)
    window.dispatchEvent(new CustomEvent('nadoc:torque-setup-preview', { detail: {
      visible: axisVisible, settings: settings(), pose: axis ? viewAxis(axis) : null,
    } }))
  }
  function paintSize() {
    sizeValue.value = size.value + '%'
    gizmo?.setSize?.(size.valueAsNumber)
  }
  function selectAxis() {
    paint()
    if (canEditAxis()) gizmo?.select()
  }
  const channel = () => mode.value === 'rotation' ? 'rotation' : 'torque'
  function defaultProtocol() {
    return { version: 1, enabled: true, channel: channel(), segments: [
      mode.value === 'rotation' ? { kind: 'ramp', from: 0, to: legacyTarget, steps: durationSteps }
        : { kind: 'hold', value: legacyTarget, steps: durationSteps },
    ] }
  }
  function inputsValid() {
    return Number.isFinite(driveStiffness.valueAsNumber) && driveStiffness.valueAsNumber > 0
      && [...position, ...rotation].every(input => Number.isFinite(input.valueAsNumber))
  }
  function valid() {
    return !enabled.checked || (inputsValid() && !!protocolDraft?.enabled && !protocolError(protocolDraft, channel()))
  }
  function settings() {
    if (!enabled.checked) return null
    if (legacy) return editable ? { ...legacy, force_law: 'tangential', ...(protocolDraft ? { protocol_draft: protocolDraft } : {}) } : legacy
    return { ...(editable || forceLaw === 'tangential' ? { force_law: 'tangential' } : {}), ...(redistribute.checked ? { redistribute: true } : {}), mode: mode.value, target: legacyTarget, axis, drive, drive_stiffness: driveStiffness.valueAsNumber, ...(protocolDraft ? { protocol_draft: protocolDraft } : {}) }
  }
  function commit() {
    legacy = null
    paint()
    status.textContent = valid() ? '' : !inputsValid() ? 'Enter finite axis and positive stiffness values.' : 'Save an active protocol for this control mode before running.'
    if (editable && inputsValid()) onChange?.()
  }
  enabled.addEventListener('change', () => {
    if (enabled.checked && !axis) setAxis(defaultAxis())
    if (enabled.checked && !protocolDraft) protocolDraft = defaultProtocol()
    paint()
    commit()
  })
  redistribute.addEventListener('change', () => { paint(); commit() })
  mode.addEventListener('change', () => {
    // Torque and rotation have different units. Retain the saved protocol, but
    // deactivate it when switching control mode instead of reinterpreting values.
    if (protocolDraft?.enabled) protocolDraft = { ...protocolDraft, enabled: false }
    legacyTarget = mode.value === 'rotation' ? 10 : 50
    if (!(driveStiffness.valueAsNumber > 0)) driveStiffness.value = '5'
    paint()
    commit()
  })
  driveStiffness.addEventListener('input', commit)
  size.addEventListener('input', () => {
    paintSize()
    selectAxis()
    if (!editable && jobId) previewSizes.set(jobId, size.valueAsNumber)
    if (editable && inputsValid()) onChange?.()
  })
  for (const input of [...position, ...rotation]) input.addEventListener('input', () => {
    if (!canEditAxis()) return
    if ([...position, ...rotation].every(n => Number.isFinite(n.valueAsNumber))) setAxis(fromView({ kind: 'pose', position_nm: position.map(n => n.valueAsNumber),
      rotation_deg: rotation.map(n => n.valueAsNumber) }), false)
    selectAxis()
    commit()
  })
  gizmo?.setOnChange(value => {
    if (!canEditAxis() || !enabled.checked) return
    setAxis(fromView(value), true, false)
    commit()
  })
  center.addEventListener('click', () => {
    if (!canEditAxis()) return
    const point = getSelectionCenter?.()
    if (!point) { status.textContent = 'Select one or more elements in the viewport.'; return }
    setAxis(fromView({ ...viewAxis(axis), position_nm: point }))
    selectAxis()
    commit()
  })
  editAxis.addEventListener('click', selectAxis)
  axisFields.addEventListener('toggle', () => {
    if (axisFields.open) selectAxis()
  })
  window.addEventListener('nadoc:torque-display-axis', ({detail}) => {
    displayedAxis = detail.value
    displayJobId = detail.jobId
    displayFrame = detail.editFrame || null
    if (axis) setAxis(axis)
    paint()
  })
  mount.addEventListener('toggle', paint)
  window.addEventListener('nadoc:left-tab-change', ({ detail }) => {
    visible = (detail?.openPanels?.includes('dynamics') ?? detail?.activeTab === 'dynamics') && !detail?.collapsed
    paint()
  })
  window.addEventListener('nadoc:simulation-engine', ({ detail }) => { engine = detail.engine; paint() })

  function refresh(job, canEdit) {
    if ((job?.job_id ?? null) !== jobId) { apply(job, canEdit); return }
    if (editable !== canEdit) protocolModal?.close()
    editable = canEdit
    if (!editable || job?.job_id !== jobId) {
      status.textContent = job?.run_config?.torsion
        ? 'Saved job settings (read-only). See Graphs and Metrics for results.'
        : 'Create and select a local production job to set up torque.'
    }
    paint()
  }
  function apply(job, canEdit) {
    // A settings autosave may finish while the user is editing the popup.
    if (job?.job_id !== jobId || editable !== canEdit) protocolModal?.close()
    const config = job?.run_config?.torsion
    forceLaw = config?.force_law || 'legacy'
    protocolDraft = config?.protocol_draft ? JSON.parse(JSON.stringify(config.protocol_draft)) : null
    durationSteps = Number(job?.run_config?.steps || job?.stages?.[0]?.steps || 2000000)
    const savedAxis = config?.axis?.kind === 'pose' ? config.axis : null
    const sameJob = jobId === job?.job_id
    jobId = job?.job_id ?? null
    editable = canEdit
    legacy = config && !savedAxis ? config : null
    enabled.checked = !!config
    mode.value = config?.mode || 'rotation'
    redistribute.checked = !!config?.redistribute
    legacyTarget = Number(config?.target ?? 10)
    if (editable && config && !protocolDraft) protocolDraft = defaultProtocol()
    driveStiffness.value = String(config?.drive_stiffness ?? 5)
    size.value = String((!editable && previewSizes.get(jobId)) || job?.run_config?.torque_arrow_size || DEFAULT_TORQUE_ARROW_SIZE)
    paintSize()
    drive = config?.drive || []
    fixed = [...(config?.clamp || []), ...(config?.clamp_anchors || [])]
    if (savedAxis || !sameJob || !axis) setAxis(savedAxis || defaultAxis())
    paintDrive()
    status.textContent = ''
    refresh(job, canEdit)
  }
  paintSize()
  paint()
  return { apply, refresh, settings, arrowSize: () => size.valueAsNumber, valid }
}

/** Result generation follows the same Generate / Display / Export flow as the other metrics. */
export function initTorqueMetrics({ mount, getJob, result, lastError }) {
  if (!mount) return { refresh() {} }
  const generate = mount.querySelector('[data-torque-generate]')
  const display = mount.querySelector('[data-torque-display]')
  const download = mount.querySelector('[data-torque-export]')
  const status = mount.querySelector('[role=status]')
  let popup = null
  let chart = null
  function closePopup() { popup?.close() }
  let selected = null
  let pending = null
  const cached = new Map()
  const views = new Map()
  function refresh() {
    const job = getJob?.()
    const id = job?.job_id ?? null
    if (selected !== id) {
      selected = id
      closePopup()
      status.textContent = ''
    }
    mount.hidden = !job?.run_config?.torsion
    generate.disabled = !['completed', 'stopped', 'failed'].includes(job?.status) || pending === id
    display.disabled = download.disabled = !cached.has(id)
  }
  generate.addEventListener('click', async () => {
    const id = selected
    pending = id
    status.textContent = 'Generating…'
    refresh()
    try {
      const data = await result(id)
      if (!data) throw new Error(lastError?.() || 'Could not generate torque metrics.')
      cached.set(id, data)
      if (selected === id) {
        closePopup()
        status.textContent = data.rows.length + ' sampled frames'
      }
    } catch (error) {
      if (selected === id) status.textContent = error.message
    } finally {
      if (pending === id) pending = null
      refresh()
    }
  })
  display.addEventListener('click', () => {
    if (!cached.has(selected) || popup) return
    const body = el('div', { className: 'oxdna-torsion oxdna-torsion-measurement' })
    if (!views.has(selected)) views.set(selected, {})
    chart = renderResults(body, cached.get(selected), views.get(selected))
    const title = `Torque metrics · ${getJob()?.name || selected}`
    popup = createModal({ title, body, size: 'lg', className: 'oxdna-torque-results',
      actions: [createButton({ label: 'Export', onClick: exportMetrics })],
      onClose: () => {
        popup = null
        chart = null
        if (!mount.hidden && !display.disabled) display.focus()
      },
    })
    popup.root.setAttribute('aria-label', title)
    popup.open()
    popup.header.querySelector('button').focus()
  })
  async function exportMetrics() {
    const jobId = selected
    const data = cached.get(jobId)
    if (!data) return
    const choice = await openMetricExportModal()
    if (choice?.png) {
      const displayed = jobId === selected ? chart : null
      const exportChart = displayed || renderResults(el('div'), data, views.get(jobId) || {})
      downloadHref('nadoc-torque.png', exportChart.toDataURL('image/png'))
    }
    if (choice?.data) exportRows(annotatedTorqueRows(data))
  }
  download.addEventListener('click', exportMetrics)
  refresh()
  return { refresh }
}
