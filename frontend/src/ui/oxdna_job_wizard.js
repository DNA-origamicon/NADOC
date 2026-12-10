import { requirePreparedOxdnaJob } from './oxdna_job_workflow.js'
import { initJobCreationProgress } from './job_creation_progress.js'
import {vmmcControls, vmmcRecorded} from './oxdna_vmmc.js'
import { concentrationControl } from './oxdna_concentration.js'
import { saltControl, recordedStageConditions, recordedOptions } from './oxdna_conditions.js'
import '../styles/oxdna_wizard.css'
import { thermalControls, thermalConfig } from './oxdna_thermal_ramp.js'
import { thermalRecordedSettings, thermalRecordedPhysicsEditor, preserveThermalPhysics } from './oxdna_thermal_settings.js'
import { temperatureControl, updateTemperatureControl, oxdnaTemperature, oxdnaTemperatureOverrides } from './job_temperature.js'
import { showWizardJobId } from './job_wizard_identity.js'
import { createButton, createModal, createInput, createSelect, el } from './primitives/index.js'
import { initWizardTargetStep } from './md_job_wizard_target.js'
import { formatBytes } from './format_bytes.js'
import {
  oxdnaConfigDocument, oxdnaRunpodPlanShape, oxdnaStagePlan, oxdnaWizardDefaults, oxdnaWizardPayload, validateOxdnaWizard,
  oxdnaProductionDefaults, oxdnaProductionPayload, oxdnaProductionParents, oxdnaProductionStagePlan, validateOxdnaProductionWizard,
  oxdnaThermostatDefaults,
} from './oxdna_job_wizard_model.js'

const ALL_TABS = [['target', 'Where it runs'], ['settings', 'Parameters & options'], ['config', 'Full configuration']]
const PRODUCTION_TABS = [['settings', 'Run parameters'], ['config', 'Summary']]
const THERMOSTATS = [
  ['bussi', 'Bussi', 'Controls temperature by rescaling velocities; does not provide local solvent drag.'],
  ['langevin', 'Langevin', 'Adds local friction and thermal noise. Requires a positive diffusion coefficient; smaller values give stronger damping at fixed temperature.'],
  ['brownian', 'Brownian', 'Randomly refreshes particle velocities to produce diffusive motion. Requires a positive diffusion coefficient.'],
  ['john', 'John (Brownian alias)', 'Another name for the Brownian thermostat, with the same behavior. Requires a positive diffusion coefficient.'],
  ['no', 'None', 'Disables temperature control and thermostat drag; external forces can add energy to the system.'],
]

function thermostatSelect(value, stage, onChange, { unchanged = false } = {}) {
  const select = el('select', { className: 'select select--sm', attrs: { 'aria-label': `Thermostat on ${stage}` } })
  if (unchanged) select.append(el('option', { text: 'Keep recorded thermostat', attrs: { value: '' } }))
  for (const [key, label, help] of THERMOSTATS) {
    select.append(el('option', { text: label, attrs: { value: key, title: help } }))
  }
  select.value = value || ''
  const updateTitle = () => {
    // Native option tooltips vary by platform, so also expose all explanations
    // on the closed selector.
    select.title = THERMOSTATS.map(([, label, help]) => `${label}: ${help}`).join('\n')
  }
  updateTitle()
  select.addEventListener('change', () => { updateTitle(); onChange(select.value || undefined) })
  return select
}
const PRODUCTION_FIELDS = [
  { key: 'steps', label: 'Production steps', unit: 'steps', type: 'number', min: 1000, step: 1 },
  { key: 'steps_per_frame', label: 'Steps / frame', unit: 'steps', type: 'number', min: 1, step: 1,
    help: 'oxDNA print_conf_interval — simulation steps between saved trajectory frames.' },
]
const FIELDS = [
  { key: 'interaction_type', label: 'Force-field version', type: 'select',
    options: [['DNA2', 'oxDNA2 (recommended)'], ['DNA', 'oxDNA1 (legacy)']],
    help: 'oxDNA2 improves major/minor-groove geometry and is NADOC’s default. oxDNA1 is available for reproducing legacy studies.' },
  { key: 'backend', label: 'MD backend', type: 'select', options: [['CUDA', 'CUDA (GPU)'], ['CPU', 'CPU']], local: true, help: 'MC is always CPU. This selects the backend for MD relaxation and equilibration.' },
  { key: 'device', label: 'CUDA device', type: 'text', local: true },
  { key: 'mc_steps', label: 'MC relaxation', unit: 'steps', type: 'number', min: 100, step: 1 },
  { key: 'md_relax_steps', label: 'MD relaxation', unit: 'steps', type: 'number', min: 100, step: 1 },
  { key: 'equil_steps', label: 'Equilibration', unit: 'steps', type: 'number', min: 100, step: 1 },
  { key: 'min_bp_retained', label: 'Base-pair retention gate', type: 'number', min: 0, max: 1, step: .05, help: 'Stops a stage when retained designed base pairs fall below this fraction.' },
  { key: 'max_relax_retries', label: 'Escalating MD retries', type: 'number', min: 0, max: 3, step: 1, help: 'Retries a stuck backbone with longer runs and stronger force caps.' },
  { key: 'seed', label: 'Random seed', type: 'number', min: 1, step: 1, readOnly: true,
    help: 'This is the recorded base seed for the job. Copied jobs receive a new seed, which is preserved when their settings are edited.' },
]

const ENGINE_VARIANTS = [
  ['auto', 'Automatic', 'Choose the compatible build from the design and execution target.'],
  ['adaptive-memory', 'NADOC adaptive-memory', 'CUDA build for very large assemblies with compact adaptive neighbour lists.'],
  ['dnanm', 'Protein-capable DNANM', 'Hybrid DNA–protein build with the DNANM interaction model.'],
  ['upstream', 'Standard upstream oxDNA', 'General-purpose upstream engine without a required NADOC or protein extension.'],
]

const EDITABLE_STAGE_FIELDS = new Set([
  'backend', 'steps', 'temperature', 'salt_concentration', 'device', 'ensemble',
  'delta_translation', 'delta_rotation', 'dt', 'thermostat', 'diff_coeff', 'refresh_vel', 'bussi_tau',
  'newtonian_steps', 'max_backbone_force', 'max_backbone_force_far',
  'external_forces', 'min_bp_retained', 'print_conf_interval', 'print_energy_every', 'sequence_dependent',
])
const ROW_LABELS = {
  sim_type: 'Simulation type', interaction_type: 'Force-field version', backend: 'Backend',
  steps: 'Steps', temperature: 'Temperature', salt_concentration: 'Salt concentration (M)',
  device: 'CUDA device', ensemble: 'Ensemble', delta_translation: 'MC translation delta',
  delta_rotation: 'MC rotation delta', dt: 'Time step', thermostat: 'Thermostat',
  sequence_dependent: 'Sequence-dependent base strengths',
  diff_coeff: 'Diffusion coefficient', refresh_vel: 'Refresh velocities',
  use_average_seq: 'Use built-in average strengths', seq_dep_file: 'Sequence parameter file',
  bussi_tau: 'Bussi tau', newtonian_steps: 'Newtonian steps',
  max_backbone_force: 'Backbone force cap', max_backbone_force_far: 'Far-force cap',
  external_forces: 'External forces', forces_file: 'Forces file', min_bp_retained: 'BP retention gate',
  conf_file: 'Starting configuration', last_conf_file: 'Final configuration',
  trajectory_file: 'Trajectory file', energy_file: 'Energy file',
  print_conf_interval: 'Configuration interval', print_energy_every: 'Energy interval',
  topology: 'Topology',
}

export function initOxdnaJobWizard({ api = {}, launch = async () => null, spawnProduction = async () => null,
  updateJob = async () => null, getInitialValues = () => ({}), getInitialTarget = () => 'local',
  getJobs = () => [], getPartPath = () => null, estimateRunSize = () => null,
  getParentLabels = () => new Map(),
  onParentChange = () => {}, onTargetChange = () => {} } = {}) {
  let creationProgress
  let modal, targetStep, currentTab = 'target', values = oxdnaWizardDefaults(), busy = false
  let editJob = null, derivedEditor = null, derivedError = null
  let readOnly = false
  let settingsStageTable = null
  let settingsEstimate = null
  let mode = 'relax', parentJobId = null
  const panels = {}, tabs = {}
  let previousBtn, nextBtn, createBtn, closeBtn, configPre, stageSummary, stageTable,
    engineDetails, validationNote, wizardShell, readOnlyPanel, sourceMount, submitError

  function tabsForMode() { return mode === 'production' ? PRODUCTION_TABS : ALL_TABS }

  const concentrationSources = new Map()
  function dnaControl() {
    const parent = mode === 'production' ? getJobs().find(j=>j.job_id===parentJobId) : null
    const recorded = concentrationSources.get(parentJobId) || parent?.box_conditions || parent?.run_config?.box_conditions
    if (parent && !recorded && api.getOxdnaJob && !concentrationSources.has(parentJobId)) {
      const id = parentJobId
      concentrationSources.set(id, null)
      Promise.resolve(api.getOxdnaJob(id)).then(job => {
        concentrationSources.set(id, job?.box_conditions || job?.run_config?.box_conditions || null)
        if (mode === 'production' && parentJobId === id && !readOnly && !editJob) renderSettings()
      }).catch(()=>{})
    }
    return concentrationControl({ value: values.dna_concentration_uM, inherit: mode === 'production',
      strands: recorded?.dna_strands ?? (mode === 'relax' ? values.dna_strand_count : null), recorded,
      onChange: value => { values.dna_concentration_uM=value; renderConfig(); paintValidation() } })
  }

  function renderSettings() {
    settingsStageTable = null
    settingsEstimate = el('div', { className: 'wizard-note', attrs: { 'data-oxdna-output-estimate': '', 'aria-live': 'polite' } })
    if (mode === 'production') return renderProductionSettings()
    const conditions = el('div', { className: 'oxdna-conditions', children: [temperatureControl({
      value: oxdnaTemperature(mode === 'production' ? oxdnaProductionStagePlan(values) : oxdnaStagePlan(values)),
      help: 'Temperature for all stages of this job. Individual stage values remain editable below.',
      onChange: value => { values.stage_overrides = oxdnaTemperatureOverrides(values.stage_overrides,
        mode === 'production' ? oxdnaProductionStagePlan(values) : oxdnaStagePlan(values), value); renderSettings(); renderConfig(); paintValidation() },
    }), saltControl({ value: mode === 'production' ? oxdnaProductionStagePlan(values)[0]?.salt_concentration : values.salt_concentration,
      inherit: mode === 'production', onChange: value => {
        if (mode === 'production') setStageValue('1_production', 'salt_concentration', value)
        else {
          values.salt_concentration = value
          for (const stage of oxdnaStagePlan(values)) {
            values.stage_overrides ||= {}
            values.stage_overrides[stage.name] = { ...values.stage_overrides[stage.name], salt_concentration: value }
          }
          renderConfig(); paintValidation()
        }
      } }), dnaControl()] })
    const grid = el('div', { className: 'wizard-field-grid' })
    panels.settings.replaceChildren(el('h3', { text: 'Temperature, salt & DNA concentration' }), conditions, el('details', { children: [
      el('summary', { text: 'Engine versions & installation' }), engineDetails,
    ] }), el('h3', { text: 'Engine build' }), el('div', {
      className: 'oxdna-engine-options', children: ENGINE_VARIANTS.map(([value, label, explanation]) => {
        const selected = values.engine_variant === value
        return el('button', { className: `wizard-preset${selected ? ' is-selected' : ''}`,
          attrs: { type: 'button', 'aria-pressed': String(selected) }, on: { click: () => {
            values.engine_variant = value; renderSettings(); renderConfig()
          } }, children: [el('div', { className: 'wizard-preset__label', text: label }),
            el('div', { className: 'wizard-preset__summary', text: explanation })] })
      }),
    }), el('h3', { text: 'Protocol options' }), grid)
    for (const field of FIELDS) {
      if (field.local && targetStep?.target !== 'local') continue
      if (field.readOnly && values[field.key] == null) continue
      const input = field.type === 'select' ? createSelect({ size: 'sm', options: [] }) : createInput({ size: 'sm', type: field.type, min: field.min, max: field.max, step: field.step, value: values[field.key] })
      input.dataset.oxdnaField = field.key
      if (field.options) for (const [value, label] of field.options) input.append(el('option', { text: label, attrs: { value } }))
      input.value = values[field.key]
      if (field.readOnly) {
        input.readOnly = true
        input.setAttribute('aria-readonly', 'true')
      }
      input.addEventListener('input', () => {
        if (field.readOnly) return
        values[field.key] = field.type === 'number' ? Number(input.value) : input.value
        renderConfig(); paintValidation(); targetStep?.refreshSizing?.()
      })
      grid.append(el('label', { className: 'wizard-field', children: [
        el('span', { className: 'wizard-field__label', text: field.label }), input,
        field.unit ? el('span', { className: 'wizard-field__unit', text: field.unit }) : null,
        field.help ? el('span', { className: 'wizard-field__help', text: field.help }) : null,
      ] }))
    }
    const engines = panels.settings.querySelector('.oxdna-engine-options')
    const heading = engines.previousElementSibling
    const engineSection = el('details', { children: [el('summary', { text: `Engine build: ${ENGINE_VARIANTS.find(([key]) => key === values.engine_variant)?.[1] || 'Automatic'}` })] })
    heading.replaceWith(engineSection)
    engineSection.append(engines)
    settingsStageTable = el('div', { className: 'wizard-stages' })
    panels.settings.append(settingsEstimate, el('h3', { text: 'Stage parameters' }), settingsStageTable)
    renderConfig()
  }

  function renderProductionSettings() {
    const vmmc = vmmcControls(values.vmmc_melting, config => {
      values.vmmc_melting = config
      if (config) { values.thermal_ramp = null; values.backend = 'CPU' }
      renderSettings(); renderConfig(); paintValidation()
    }, {salt:saltControl({value:oxdnaProductionStagePlan(values)[0]?.salt_concentration,inherit:true,onChange:value=>setStageValue('1_production','salt_concentration',value)}),dna:dnaControl()})
    if (values.vmmc_melting) {
      settingsStageTable = el('div',{className:'wizard-stages'})
      panels.settings.replaceChildren(vmmc, thermalControls(null,config=>{values.vmmc_melting=null;values.thermal_ramp=config;renderSettings();paintValidation()}), settingsEstimate, settingsStageTable)
      renderConfig();return
    }
    const conditions = el('div', { className: 'oxdna-conditions', children: [temperatureControl({
      value: oxdnaTemperature(mode === 'production' ? oxdnaProductionStagePlan(values) : oxdnaStagePlan(values)),
      help: 'Temperature for all stages of this job. Individual stage values remain editable below.',
      onChange: value => { values.stage_overrides = oxdnaTemperatureOverrides(values.stage_overrides,
        mode === 'production' ? oxdnaProductionStagePlan(values) : oxdnaStagePlan(values), value); renderSettings(); renderConfig(); paintValidation() },
    }), saltControl({ value: mode === 'production' ? oxdnaProductionStagePlan(values)[0]?.salt_concentration : values.salt_concentration,
      inherit: mode === 'production', onChange: value => {
        if (mode === 'production') setStageValue('1_production', 'salt_concentration', value)
        else {
          values.salt_concentration = value
          for (const stage of oxdnaStagePlan(values)) {
            values.stage_overrides ||= {}
            values.stage_overrides[stage.name] = { ...values.stage_overrides[stage.name], salt_concentration: value }
          }
          renderConfig(); paintValidation()
        }
      } }), dnaControl()] })
    const grid = el('div', { className: 'wizard-field-grid' })
    panels.settings.replaceChildren(el('h3', { text: 'Run conditions' }))
    if (!values.thermal_ramp) panels.settings.append(conditions)
    panels.settings.append(grid)
    const backend = createSelect({ size: 'sm' })
    backend.dataset.oxdnaField = 'backend'
    for (const [value, label] of [['CUDA', 'GPU (CUDA)'], ['CPU', 'CPU']]) {
      const option = document.createElement('option'); option.value = value; option.textContent = label; backend.append(option)
    }
    values.backend ??= 'CUDA'
    backend.value = values.backend
    backend.addEventListener('change', () => { values.backend = backend.value; renderConfig(); paintValidation() })
    grid.append(el('label', { className: 'wizard-field', children: [
      el('span', { className: 'wizard-field__label', text: 'Execution backend' }), backend,
    ] }))
    for (const field of PRODUCTION_FIELDS) {
      if (field.key === 'steps' && values.thermal_ramp) continue
      const input = createInput({ size: 'sm', type: field.type, min: field.min, step: field.step, value: values[field.key] })
      input.dataset.oxdnaField = field.key
      input.value = values[field.key]
      input.addEventListener('input', () => {
        values[field.key] = Number(input.value)
        renderConfig(); paintValidation()
      })
      grid.append(el('label', { className: 'wizard-field', children: [
        el('span', { className: 'wizard-field__label', text: field.label }), input,
        field.unit ? el('span', { className: 'wizard-field__unit', text: field.unit }) : null,
        field.help ? el('span', { className: 'wizard-field__help', text: field.help }) : null,
      ] }))
    }
    settingsStageTable = el('div', { className: 'wizard-stages' })
    const ramp = thermalControls(values.thermal_ramp, config => {
      values.thermal_ramp = config; renderSettings(); renderConfig(); paintValidation()
    }, { concentration: dnaControl(), salt: saltControl({ value: oxdnaProductionStagePlan(values)[0]?.salt_concentration,
      inherit: true, thermal: true, onChange: value => setStageValue('1_production', 'salt_concentration', value) }) })
    panels.settings.insertBefore(ramp, grid)
    panels.settings.insertBefore(vmmc, grid)
    panels.settings.append(settingsEstimate, el('h3', { text: 'Simulation parameters' }), settingsStageTable)
    renderConfig()
  }

  function paintValidation() {
    if (!validationNote) return
    const result = mode === 'production' ? validateOxdnaProductionWizard(values) : validateOxdnaWizard(values)
    validationNote.textContent = result.valid ? '' : Object.values(result.errors)[0]
    validationNote.hidden = result.valid
    const ready = mode === 'production' ? true : (targetStep?.isReady?.() ?? true)
    if (createBtn) createBtn.disabled = busy || !ready || !result.valid
  }

  function renderConfig() {
    if (!configPre) return
    if (mode === 'production') return renderProductionConfig()
    configPre.textContent = oxdnaConfigDocument(values, targetStep?.payloadFields?.() || {})
    const stages = oxdnaStagePlan(values)
    updateTemperatureControl(panels.settings, oxdnaTemperature(stages))
    stageSummary.textContent = `${stages.length} stages · ${stages.reduce((n, s) => n + s.steps, 0).toLocaleString()} scheduled steps`
      + ` · ${outputEstimate(stages)}`
    renderActiveStageTable(stages)
  }

  function renderActiveStageTable(stages) {
    const inSettings = currentTab === 'settings' && settingsStageTable
    const mount = inSettings ? settingsStageTable : stageTable
    const other = inSettings ? stageTable : settingsStageTable
    other?.replaceChildren()
    renderStageTable(stages, mount)
  }

  function outputEstimate(stages) {
    let frames = 0, trajectory = 0, checkpoints = 0, known = true
    for (const stage of stages) {
      const id = mode === 'production' ? parentJobId : null
      const estimate = estimateRunSize(stage.steps, stage.print_conf_interval, id)
      const single = estimateRunSize(stage.print_conf_interval, stage.print_conf_interval, id)
      frames += estimate?.frames ?? Math.floor(stage.steps / stage.print_conf_interval)
      trajectory += estimate?.bytes || 0
      checkpoints += single?.bytes || 0
      if (!(single?.bytes > 0)) known = false
    }
    const text = `${frames.toLocaleString()} saved frames · Estimated output: ${known ? '~' + formatBytes(Math.ceil((trajectory + checkpoints) * 1.15)) : 'size unknown'}`
    if (settingsEstimate) {
      settingsEstimate.textContent = text
      settingsEstimate.title = 'Estimate uses model particle count × ~130 bytes per particle per saved frame, plus stage checkpoints and 15% overhead allowance. Actual sizes vary; new-design estimates use the current DNA geometry and exclude additional protein/capture particles.'
    }
    return text
  }

  /** Preview the same stage settings that will be sent with the new job. */
  function renderProductionConfig() {
    const parentJob = getJobs().find(j => j.job_id === parentJobId) || {}
    const stages = oxdnaProductionStagePlan(values, parentJob)
    updateTemperatureControl(panels.settings, oxdnaTemperature(stages))
    const maxSteps = stages.reduce((total, stage) => total + stage.steps, 0)
    stageSummary.textContent = values.thermal_ramp || values.vmmc_melting
      ? `${stages.length} stages · ${maxSteps.toLocaleString()} steps · ${outputEstimate(stages)}`
      : `1 stage · ${stages[0].steps.toLocaleString()} scheduled steps · ${outputEstimate(stages)}`
    renderActiveStageTable(stages)
    configPre.textContent = `continue_from = ${parentJob.job_id || '(none selected)'}\n`
      + (values.checkpoint_stage ? `checkpoint_stage = ${values.checkpoint_stage}\n` : '')
      + (values.thermal_ramp ? `# thermal_ramp = ${JSON.stringify(thermalConfig(values.thermal_ramp))}\n` : '')
      + stages.map(stage => `# ${stage.name}: ${stage.purpose}\n` + Object.entries(stage)
        .filter(([key, value]) => key !== 'purpose' && value != null)
        .map(([key, value]) => `${key} = ${value}`).join('\n')).join('\n\n')
  }

  function displayValue(value) {
    if (value == null) return '—'
    if (typeof value === 'boolean') return value ? 'true' : 'false'
    return String(value)
  }

  function parseEdit(text, previous) {
    const raw = String(text).trim()
    if (!raw) return undefined
    if (raw.toLowerCase() === '(none)') return null
    if (typeof previous === 'boolean') return raw.toLowerCase() === 'true'
    if (typeof previous === 'number') {
      const number = Number(raw)
      return Number.isFinite(number) ? number : previous
    }
    return raw
  }

  function setStageValue(stage, key, value) {
    if (mode === 'production' && values.thermal_ramp) stage = '1_production'
    if (mode === 'production' && ['steps', 'print_conf_interval'].includes(key)) {
      const field = key === 'steps' ? 'steps' : 'steps_per_frame'
      values[field] = value ?? oxdnaProductionDefaults()[field]
      const input = panels.settings.querySelector(`[data-oxdna-field="${field}"]`)
      if (input) input.value = values[field]
      renderConfig(); paintValidation()
      return
    }
    values.stage_overrides ||= {}
    values.stage_overrides[stage] ||= {}
    if (key === 'thermostat') {
      const plan = mode === 'production' ? oxdnaProductionStagePlan(values) : oxdnaStagePlan(values)
      Object.assign(values.stage_overrides[stage],
        oxdnaThermostatDefaults(value, plan.find(row => row.name === stage)?.diff_coeff))
    }
    if (value === undefined) delete values.stage_overrides[stage][key]
    else values.stage_overrides[stage][key] = value
    if (!Object.keys(values.stage_overrides[stage]).length) delete values.stage_overrides[stage]
    renderConfig(); paintValidation(); targetStep?.refreshSizing?.()
    const salt = panels.settings.querySelector('[data-oxdna-salt]')
    if (key === 'salt_concentration' && salt && document.activeElement !== salt)
      salt.value = oxdnaProductionStagePlan(values)[0]?.salt_concentration ?? ''
  }

  function editStageCell(td, stage, key, value) {
    if (td.querySelector('input')) return
    const initialValue = value == null ? '' : String(value)
    const input = createInput({ size: 'sm', className: 'wizard-cell__input', type: 'text', value: initialValue, placeholder: displayValue(value) })
    input.setAttribute('aria-label', `${ROW_LABELS[key] || key} on ${stage}`)
    let finished = false
    const finish = commit => {
      if (finished) return
      finished = true
      if (commit && input.value !== initialValue) setStageValue(stage, key, parseEdit(input.value,
        value == null && ['diff_coeff', 'max_backbone_force', 'max_backbone_force_far'].includes(key) ? 0 : value))
      else renderConfig()
    }
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter') { event.preventDefault(); finish(true) }
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); finish(false) }
    })
    input.addEventListener('blur', () => finish(true))
    td.replaceChildren(input); input.focus(); input.select()
  }

  function editEveryStage(key, stages) {
    const first = stages.find(stage => stage[key] != null)?.[key]
    const next = window.prompt(`Set ${ROW_LABELS[key] || key} for every applicable stage.\nBlank restores defaults.`, '')
    if (next === null) return
    const parsed = parseEdit(next, first)
    for (const stage of stages) if (stage[key] != null) setStageValue(stage.name, key, parsed)
  }

  function renderStageTable(stages, mount = stageTable) {
    if (!mount) return
    if (values.vmmc_melting && mode === 'production') {
      mount.replaceChildren(el('table',{children:[el('thead',{children:[el('tr',{children:['Stage','Purpose','MC steps'].map(text=>el('th',{text}))})]}),el('tbody',{children:stages.map(s=>el('tr',{children:[s.name,s.purpose,s.steps.toLocaleString()].map(text=>el('td',{text}))}))})]}));return
    }
    const keys = [...new Set(stages.flatMap(stage => Object.keys(stage)))]
      .filter(key => !['name', 'purpose'].includes(key))
    const head = el('tr', { children: [el('th', { className: 'param', text: 'Parameter' }),
      ...stages.map(stage => el('th', { className: 'wizard-col', children: [
        el('div', { className: 'wizard-col__name', text: stage.name }),
        el('div', { className: 'wizard-col__meta', text: `${Number(stage.steps).toLocaleString()} steps` }),
      ] }))] })
    const body = el('tbody')
    for (const key of keys) {
      const editable = (!values.thermal_ramp || ['dt', 'thermostat', 'diff_coeff', 'newtonian_steps', 'salt_concentration', 'sequence_dependent'].includes(key)) && EDITABLE_STAGE_FIELDS.has(key)
        && !(mode === 'production' && ['backend', 'device', 'external_forces'].includes(key))
      body.append(el('tr', { children: [
        el('th', { className: 'param', children: [document.createTextNode(ROW_LABELS[key] || key),
          editable ? el('button', { className: 'wizard-row-all', text: '⋯', attrs: {
            type: 'button', title: `Set ${ROW_LABELS[key] || key} for every applicable stage`,
          }, on: { click: () => editEveryStage(key, stages) } }) : null] }),
        ...stages.map((stage, index) => {
          const present = stage[key] != null || (stage.sim_type === 'MD' && ['diff_coeff', 'max_backbone_force', 'max_backbone_force_far'].includes(key))
          const overridden = Object.prototype.hasOwnProperty.call(values.stage_overrides?.[values.thermal_ramp ? '1_production' : stage.name] || {}, key)
          const changed = index > 0 && displayValue(stage[key]) !== displayValue(stages[index - 1][key])
          const classes = ['wizard-cell', !present ? 'wizard-cell--absent' : '', changed ? 'wizard-cell--changed' : '',
            overridden ? 'wizard-cell--overridden' : '', !editable || !present ? 'wizard-cell--locked' : ''].filter(Boolean)
          const td = el('td', { className: classes.join(' '), text: displayValue(stage[key]), attrs: {
            title: editable && present ? (key === 'diff_coeff' ? 'Default: 2.5 in oxDNA simulation units when selecting John/Brownian/Langevin. Smaller values give stronger Langevin damping. Ignored by Bussi.' : key === 'refresh_vel' ? 'true generates new velocities; false carries velocities from the preceding stage.' : key === 'bussi_tau' ? 'Coupling time in integration steps. Scale with timestep changes to preserve physical coupling time.' : 'Click to edit. Blank restores the protocol value; (none) removes a force cap.') : 'Resolved by the job builder.',
          } })
          if (editable && present && key === 'thermostat') {
            td.replaceChildren(thermostatSelect(stage[key], stage.name,
              value => setStageValue(stage.name, key, value)))
          } else if (editable && present) {
            td.tabIndex = 0
            td.addEventListener('click', () => editStageCell(td, stage.name, key, stage[key]))
            td.addEventListener('keydown', event => { if (event.key === 'Enter') editStageCell(td, stage.name, key, stage[key]) })
          }
          return td
        }),
      ] }))
    }
    mount.replaceChildren(el('table', { children: [el('thead', { children: [head] }), body] }))
  }

  async function renderEngineDetails() {
    if (!engineDetails) return
    engineDetails.textContent = 'Detecting installed oxDNA engine…'
    const info = await api.getOxdnaAvailable?.().catch(() => null)
    if (!engineDetails) return
    engineDetails.innerHTML = info?.available
      ? `<strong>Installed engine</strong><br>${info.oxdna_bin || 'oxDNA'}<br>Build: ${info.build_flavor === 'adaptive-memory' ? 'NADOC adaptive-memory (large assemblies)' : 'Upstream oxDNA'}<br>${info.cuda_capable ? 'CUDA and CPU backends available' : 'CPU backend only'}${info.dnanm_capable ? '<br>DNANM hybrid support available' : ''}<br><br><strong>Target behavior</strong><br>Runpod uses NADOC’s adaptive-memory CUDA build for large assemblies. Local uses the binary shown above; Alpine and Delta use their installed cluster builds.<br><br><strong>Interaction models</strong><br>oxDNA2 / DNA2 — current NADOC default; improved groove geometry and salt-dependent electrostatics.<br>oxDNA1 / DNA — legacy model for reproducing older studies.`
      : '<strong>Engine not detected.</strong> Set <code>$OXDNA_BIN</code> or install oxDNA. Configuration remains available, but Run stays unavailable.'
  }

  function modeButton(id, label, help) {
    const selected = mode === id
    return el('button', { className: `wizard-mode${selected ? ' is-selected' : ''}`,
      attrs: { type: 'button', 'aria-pressed': String(selected) },
      on: { click: () => setMode(id) },
      children: [el('div', { className: 'wizard-mode__label', text: label }),
        el('div', { className: 'wizard-mode__help', text: help })] })
  }

  function setMode(newMode) {
    if (mode === newMode) return
    mode = newMode
    if (mode === 'production') {
      values = oxdnaProductionDefaults({ parentJobId })
      targetStep.setChoice({ target: 'local' })
      if (parentJobId) onParentChange(parentJobId)
    } else {
      values = oxdnaWizardDefaults(getInitialValues())
      targetStep.setChoice({ target: getInitialTarget() || 'local' })
    }
    currentTab = tabsForMode()[0][0]
    targetStep.render()
    renderSettings(); renderConfig(); paint()
  }

  /** Mode toggle + "Continue from" parent picker — always visible above the tab bar,
   *  mirroring NAMD's renderSource()/modeButton() (md_job_wizard.js). Overridable
   *  regardless of how open() seeded the mode. */
  function renderSource() {
    if (!sourceMount) return
    if (editJob) { sourceMount.replaceChildren(); return }   // editing an existing job's kind is fixed
    const modes = el('div', { className: 'wizard-modes', children: [
      modeButton('relax', 'Relaxation', 'Relax a fresh structure from its designed topology.'),
      modeButton('production', 'Production', 'Continue from the last saved frame of a completed or stopped oxDNA job.'),
    ] })
    const children = [modes]
    if (mode === 'production') {
      const parents = oxdnaProductionParents(getJobs(), getPartPath(), { includeJobId: parentJobId })
      if (!parents.length) {
        parentJobId = null
        values.parentJobId = null
        children.push(el('div', { className: 'wizard-note', children: [
          el('p', { text: 'No saved continuation is available for this design. Complete a relaxation, or stop a run after it has saved a configuration.' }),
          createButton({ label: 'Set up a relaxation instead', variant: 'ghost', onClick: () => setMode('relax') }),
        ] }))
      } else {
        if (!parents.some(j => j.job_id === parentJobId)) {
          parentJobId = parents[0].job_id
          onParentChange(parentJobId)
        }
        values.parentJobId = parentJobId
        const select = createSelect({ size: 'sm' })
        select.setAttribute('aria-label', 'Continue from')
        const parentLabels = getParentLabels()
        for (const job of parents) {
          select.append(el('option', {
            text: (parentLabels.get(job.job_id) || job.design_name || job.job_id) + (job.status === 'stopped' ? ' — stopped (last saved frame)' : ''),
            attrs: { value: job.job_id, title: `${job.design_name || 'Design'} — ${job.job_id}` },
          }))
        }
        select.value = parentJobId
        const checkpoints = createSelect({ size: 'sm' })
        checkpoints.setAttribute('aria-label', 'Starting checkpoint')
        const source = el('label', { className: 'wizard-field', children: [
          el('span', { className: 'wizard-field__label', text: 'Starting checkpoint' }), checkpoints,
        ] })
        const updateCheckpoints = () => {
          const parent = parents.find(job => job.job_id === parentJobId)
          const choices = parent?.torsion_checkpoints || []
          source.style.display = choices.length >= 2 || (choices.length && parent?.status === 'stopped') ? '' : 'none'
          checkpoints.replaceChildren(el('option', { text: 'Latest saved frame', attrs: { value: '' } }),
            ...choices.map(choice => el('option', { text: choice.kind === 'relaxation'
              ? 'Completed relaxation' : 'Finished production', attrs: { value: choice.stage } })))
          checkpoints.value = values.checkpoint_stage || ''
        }
        const inheritCheckpoint = () => {
          const parent = parents.find(job => job.job_id === parentJobId)
          const choice = parent?.torsion_checkpoints?.find(item => item.stage === values.checkpoint_stage)
          values.inherited_parameters = { salt_concentration: parent?.salt_concentration,
            ...(choice?.parameters || parent?.continuation_parameters || {}) }
        }
        updateCheckpoints()
        inheritCheckpoint()
        checkpoints.addEventListener('change', () => {
          values.checkpoint_stage = checkpoints.value || null
          inheritCheckpoint()
          renderSettings(); renderConfig(); paintValidation()
        })
        // Re-sync the shared Anchors/Electric-field/Hard-surface/PEG panels to whichever
        // job is chosen HERE, not whatever's selected in the main list — those are
        // independent once the wizard is open (fixes stale/false capture-strand state).
        select.addEventListener('change', () => {
          parentJobId = select.value
          values.parentJobId = parentJobId
          values.checkpoint_stage = null
          updateCheckpoints()
          inheritCheckpoint()
          onParentChange(parentJobId)
          renderSettings(); renderConfig(); paintValidation()
        })
        children.push(el('label', { className: 'wizard-field', children: [
          el('span', { className: 'wizard-field__label', text: 'Continue from' }), select,
        ] }), source)
      }
    }
    sourceMount.replaceChildren(...children)
  }

  function paint() {
    if (readOnly) {
      previousBtn.style.display = 'none'
      nextBtn.style.display = 'none'
      createBtn.style.display = 'none'
      return
    }
    renderSource()
    const activeTabs = tabsForMode()
    for (const [id] of ALL_TABS) {
      const activeEntry = activeTabs.find(([activeId]) => activeId === id)
      const inMode = !!activeEntry
      const selected = inMode && id === currentTab
      panels[id].hidden = !selected
      // .wizard-tab sets its own `display: flex` (author CSS), which beats the native
      // `[hidden] { display: none }` UA rule — the `hidden` property alone is a no-op
      // here, so the actual show/hide has to go through an inline style too.
      tabs[id].hidden = !inMode
      tabs[id].style.display = inMode ? '' : 'none'
      if (activeEntry) tabs[id].textContent = activeEntry[1]   // production relabels settings/config
      tabs[id].classList.toggle('is-selected', selected)
      tabs[id].setAttribute('aria-selected', String(selected))
    }
    const index = activeTabs.findIndex(([id]) => id === currentTab)
    if (derivedEditor) {
      previousBtn.style.display = 'none'
      nextBtn.style.display = 'none'
      createBtn.style.display = ''
      createBtn.disabled = busy
      return
    }
    previousBtn.style.display = index ? '' : 'none'
    nextBtn.style.display = index < activeTabs.length - 1 ? '' : 'none'
    createBtn.style.display = index === activeTabs.length - 1 ? '' : 'none'
    const ready = mode === 'production' ? true : (targetStep?.isReady?.() ?? true)
    nextBtn.disabled = currentTab === 'target' && !ready
    const validation = mode === 'production' ? validateOxdnaProductionWizard(values) : validateOxdnaWizard(values)
    createBtn.disabled = busy || !ready || !validation.valid
    if (currentTab === 'settings') renderSettings()
    if (currentTab === 'config') renderConfig()
  }

  function selectTab(id) {
    if (mode !== 'production' && id !== 'target' && !targetStep.isReady()) return
    currentTab = id; paint()
    if (id === 'target') targetStep?.refreshSizing?.()
  }
  function step(delta) {
    const activeTabs = tabsForMode()
    const i = activeTabs.findIndex(([id]) => id === currentTab)
    selectTab(activeTabs[Math.max(0, Math.min(activeTabs.length - 1, i + delta))][0])
  }
  async function submit() {
    if (readOnly || busy || (!derivedEditor && mode !== 'production' && !targetStep.isReady())) return
    submitError.hidden = true
    submitError.textContent = ''
    busy = true; paint()
    creationProgress.start()
    try {
      let payload
      if (derivedEditor) {
        try {
          payload = JSON.parse(derivedEditor.value)
          derivedError.textContent = ''
          derivedError.hidden = true
        } catch {
          derivedError.textContent = 'Enter valid JSON before saving.'
          derivedError.hidden = false
          return
        }
      } else if (mode === 'production') {
        payload = oxdnaProductionPayload(values)
      } else {
        payload = oxdnaWizardPayload(values, targetStep.payloadFields())
      }
      creationProgress.saving()
      const saved = editJob
        ? await updateJob(editJob.job_id, payload)
        : mode === 'production'
          ? await spawnProduction(parentJobId, payload)
          : await launch(payload)
      requirePreparedOxdnaJob(saved)
      creationProgress.complete(); modal.close()
    } catch (error) {
      submitError.textContent = error?.message || 'Could not create the job. Review the settings and retry.'
      submitError.hidden = false
    }
    finally {
      creationProgress.reset()
      busy = false; paint()
      if (!submitError.hidden) submitError.scrollIntoView?.({ block: 'start' })
    }
  }

  function build() {
    previousBtn = createButton({ label: '← Previous', variant: 'ghost', onClick: () => step(-1) })
    nextBtn = createButton({ label: 'Next →', variant: 'primary', onClick: () => step(1) })
    createBtn = createButton({ label: 'Create job', variant: 'primary', onClick: () => void submit() })
    closeBtn = createButton({ label: 'Cancel', variant: 'ghost', onClick: () => modal.close() })
    panels.target = el('section', { className: 'wizard-pane wizard-tabpanel' })
    panels.settings = el('section', { className: 'wizard-pane wizard-tabpanel' })
    engineDetails = el('div', { className: 'wizard-note' })
    configPre = el('pre', { className: 'oxdna-wizard-config' })
    stageTable = el('div', { className: 'wizard-stages' })
    stageSummary = el('div', { className: 'wizard-totals' })
    validationNote = el('div', { className: 'wizard-note oxdna-wizard-validation', attrs: { role: 'alert' } })
    panels.config = el('section', { className: 'wizard-pane wizard-tabpanel', children: [validationNote, stageSummary,
      el('p', { className: 'oxdna-wizard-note', text: 'Click an editable cell to override that stage. Blue cells change from the previous stage; amber cells are your overrides.' }),
      stageTable, el('details', { attrs: { open: true }, children: [el('summary', { text: 'Config document' }), configPre] })] })
    for (const [id, label] of ALL_TABS) tabs[id] = el('button', { className: 'wizard-tab', text: label, attrs: { type: 'button', role: 'tab' }, on: { click: () => selectTab(id) } })
    targetStep = initWizardTargetStep({ mount: panels.target, fetchHardware: api.fetchHardware,
      getVramPreview: api.getOxdnaResourcePreview,
      fetchAvailability: api.fetchAvailability, getSlurmPreview: api.getSlurmPreview, getTotalNs: () => 0,
      getJobPreview: api.getRunpodJobPreview, getVolumes: api.getRunpodVolumes, setVolume: api.setRunpodVolume,
      getPlanShape: () => oxdnaRunpodPlanShape({ ...values, oxdna_job_id: editJob?.job_id }), fsApi: api.fsApi,
      onChange: selection => { onTargetChange(selection); renderSettings(); renderConfig(); paint() } })
    submitError = el('div', { className: 'wizard-note oxdna-wizard-submit-error', attrs: { role: 'alert' } })
    submitError.hidden = true
    sourceMount = el('div', { className: 'wizard-source' })
    wizardShell = el('div', { className: 'wizard', children: [sourceMount, el('div', { className: 'wizard-tabbar', children: [
        el('div', { className: 'wizard-tabs', attrs: { role: 'tablist' }, children: Object.values(tabs) })] }),
      panels.target, panels.settings, panels.config] })
    readOnlyPanel = el('section', { className: 'wizard-pane oxdna-job-settings-view' })
    readOnlyPanel.hidden = true
    modal = createModal({ title: 'New oxDNA job', size: 'xl', className: 'modal--wizard modal--oxdna-wizard',
      body: [submitError, wizardShell, readOnlyPanel], actions: [closeBtn, previousBtn, nextBtn, createBtn] })
    creationProgress = initJobCreationProgress({ modal, button: createBtn })
  }

  function open(initialMode = 'relax', { parentJobId: seedParentId = null } = {}) {
    if (!modal) build()
    readOnly = false
    submitError.hidden = true
    editJob = null
    derivedEditor = null
    modal.header.querySelector('.modal__title').textContent = 'New oxDNA job'
    showWizardJobId(modal, null)
    wizardShell.hidden = false
    readOnlyPanel.hidden = true
    closeBtn.textContent = 'Cancel'
    createBtn.textContent = 'Create job'
    mode = initialMode === 'production' ? 'production' : 'relax'
    parentJobId = seedParentId
    if (mode === 'production') {
      values = oxdnaProductionDefaults({ parentJobId })
      targetStep.setChoice({ target: 'local' })
      if (parentJobId) onParentChange(parentJobId)
    } else {
      values = oxdnaWizardDefaults(getInitialValues())
      targetStep.setChoice({ target: getInitialTarget() || 'local' })
    }
    currentTab = tabsForMode()[0][0]
    targetStep.render(); renderSource(); renderSettings()
    void renderEngineDetails()
    renderConfig(); paint(); modal.open()
  }

  function openEditable(job = {}) {
    if (!modal) build()
    readOnly = false
    submitError.hidden = true
    editJob = job
    derivedEditor = null
    modal.header.querySelector('.modal__title').textContent = 'Edit oxDNA job'
    showWizardJobId(modal, job.job_id)
    const kind = job.run_config?.kind || (job.parent_job_id ? 'run' : 'relax')
    if (kind !== 'relax' || job.parent_job_id) {
      wizardShell.hidden = true
      readOnlyPanel.hidden = false
      closeBtn.textContent = 'Cancel'
      createBtn.textContent = 'Save changes'
      currentTab = 'config'
      const config = { ...(job.run_config || {}) }
      if (config.surface_strands?.built) {
        config.surface_strands = { ...config.surface_strands }
        delete config.surface_strands.built
      }
      let editable = {
        ...config,
        seed: job.random_seed ?? config.seed ?? null,
        execution_target: job.execution_target || config.execution_target || 'local',
        cluster_name: job.cluster_name || config.cluster_name || null,
        partition: job.partition || config.partition || null,
        slurm_resources: job.requested_resources || config.slurm_resources || null,
        runpod_gpu_key: job.runpod_gpu_key || config.runpod_gpu_key || null,
        runpod_budget_usd: job.runpod_budget_usd || config.runpod_budget_usd || null,
        runpod_volume_id: job.runpod_volume_id || config.runpod_volume_id || null,
        backend: job.backend,
        device: job.device,
        salt_concentration: job.salt_concentration,
        stages: (job.stages || []).map(stage => ({
          name: stage.name, kind: stage.kind, steps: stage.steps,
        })),
      }
      if (editable.thermal_ramp) editable = preserveThermalPhysics(editable, job)
      derivedError = el('div', { className: 'wizard-note oxdna-wizard-validation', attrs: { role: 'alert' } })
      derivedError.hidden = true
      derivedEditor = el('textarea', { className: 'oxdna-wizard-config', attrs: {
        rows: 24, spellcheck: 'false', 'aria-label': 'Editable oxDNA job configuration',
        style: 'box-sizing:border-box;width:100%;resize:vertical',
      } })
      if (editable.thermal_ramp) editable.thermal_ramp = thermalConfig(editable.thermal_ramp)
      derivedEditor.value = JSON.stringify(editable, null, 2)
      const thermostatControls = el('div', { className: editable.thermal_ramp ? '' : 'wizard-grid' })
      for (const stage of editable.stages.filter(stage => !editable.thermal_ramp && !editable.vmmc_melting && stage.kind !== 'mc' && !stage.name.includes('mc_relax'))) {
        const overrides = { ...job.stage_specs?.find(spec => spec.name === stage.name), ...(editable.inherited_parameters || {}), ...(editable.stage_overrides?.[stage.name] || {}), ...stage }
        const change = (key, value) => {
          try {
            const current = JSON.parse(derivedEditor.value)
            // The backend merges stage rows over stage_overrides; write here so
            // the visible choice wins without discarding other advanced edits.
            const row = current.stages?.find(row => row.name === stage.name)
            if (!row) throw new Error('missing stage')
            if (value === undefined) {
              delete row[key]
              if (current.stage_overrides?.[stage.name]) delete current.stage_overrides[stage.name][key]
            } else row[key] = value
            if (key === 'thermostat') {
              const recordedDiffusion = Object.hasOwn(row, 'diff_coeff') ? row.diff_coeff
                : (current.stage_overrides?.[stage.name]?.diff_coeff ?? current.inherited_parameters?.diff_coeff)
              Object.assign(row, oxdnaThermostatDefaults(value, recordedDiffusion))
              diffusion.value = row.diff_coeff ?? recordedDiffusion ?? ''
            }
            derivedEditor.value = JSON.stringify(current, null, 2)
            derivedError.hidden = true
          } catch {
            derivedError.textContent = 'Correct the configuration JSON and its stage list before changing thermostat settings.'
            derivedError.hidden = false
          }
        }
        thermostatControls.append(el('label', { className: 'wizard-field', children: [
          el('span', { text: `${stage.name} thermostat` }),
          thermostatSelect(overrides.thermostat, stage.name, value => change('thermostat', value), { unchanged: true }),
        ] }))
        const diffusion = el('input', { className: 'input input--sm', attrs: {
          type: 'number', step: 'any', min: '0', value: overrides.diff_coeff ?? '',
          'aria-label': `Diffusion coefficient on ${stage.name}`,
          title: 'Default: 2.5 in oxDNA simulation units when selecting Langevin or Brownian/John. Must be positive. Smaller values give stronger Langevin damping at fixed temperature. Blank keeps the recorded value.',
        } })
        diffusion.addEventListener('change', () => change('diff_coeff', diffusion.value === '' ? undefined : Number(diffusion.value)))
        thermostatControls.append(el('label', { className: 'wizard-field', children: [
          el('span', { text: `${stage.name} diffusion coefficient` }), diffusion,
        ] }))
      }
      const thermalMount = el('div')
      const changeCondition = (key, value) => {
        try {
          const current = JSON.parse(derivedEditor.value)
          if (value === undefined) return
          if (key === 'salt_concentration') current.salt_concentration = value
          current.stage_overrides ||= {}
          for (const stage of current.stages || []) {
            stage[key] = value
            if (!current.thermal_ramp && !current.vmmc_melting) {
              current.stage_overrides[stage.name] ||= {}
              current.stage_overrides[stage.name][key] = value
            }
          }
          if (current.thermal_ramp || current.vmmc_melting) {
            current.stage_overrides['1_production'] ||= {}
            current.stage_overrides['1_production'][key] = value
          }
          derivedEditor.value = JSON.stringify(current, null, 2)
          derivedError.hidden = true
        } catch { derivedError.textContent = 'Correct the advanced configuration before editing conditions.'; derivedError.hidden = false }
      }
      const drawThermal = () => {
        const current = JSON.parse(derivedEditor.value)
        const salt = saltControl({ value: current.salt_concentration, thermal: !!current.thermal_ramp,
          onChange: value => changeCondition('salt_concentration', value) })
        const dna = concentrationControl({value:current.dna_concentration_uM, inherit:true,
          recorded:job.box_conditions || current.box_conditions,
          strands:(job.box_conditions || current.box_conditions)?.dna_strands,
          onChange:value=>{const edited=JSON.parse(derivedEditor.value);edited.dna_concentration_uM=value;derivedEditor.value=JSON.stringify(edited,null,2)} })
        const conditions = el('div', { className: 'oxdna-conditions', children: [
          temperatureControl({ value: oxdnaTemperature((current.stages || []).map(row => ({
            ...job.stage_specs?.find(spec => spec.name === row.name),
            ...current.inherited_parameters, ...current.stage_overrides?.[row.name], ...row,
          }))), help: 'Applies to every stage.', onChange: value => changeCondition('temperature', `${value}K`) }), salt, dna,
        ] })
        const ramp = kind === 'run' ? thermalControls(current.thermal_ramp, config => {
          try {
            const updated = JSON.parse(derivedEditor.value)
            updated.thermal_ramp = config
            derivedEditor.value = JSON.stringify(updated, null, 2)
            thermostatControls.hidden = !!config && !editable.thermal_ramp
            drawThermal()
          } catch { derivedError.textContent = 'Correct the advanced configuration before editing the thermal ramp.'; derivedError.hidden = false }
        }, { salt: current.thermal_ramp ? salt : null, concentration: current.thermal_ramp ? dna : null }) : null
        if (current.vmmc_melting) {
          thermalMount.replaceChildren(vmmcControls(current.vmmc_melting,config=>{const updated=JSON.parse(derivedEditor.value);updated.vmmc_melting=config;updated.thermal_ramp=null;updated.backend='CPU';derivedEditor.value=JSON.stringify(updated,null,2);drawThermal()}, {salt,dna}))
          return
        }
        const vmmcToggle = kind === 'run' ? vmmcControls(null, config => {
          const updated = JSON.parse(derivedEditor.value)
          updated.vmmc_melting = config; updated.thermal_ramp = null; updated.backend = 'CPU'
          derivedEditor.value = JSON.stringify(updated, null, 2); drawThermal()
        }) : null
        thermalMount.replaceChildren(...(current.thermal_ramp ? [ramp] : [conditions, ...(ramp ? [ramp] : [])]), ...(vmmcToggle ? [vmmcToggle] : []))
      }
      drawThermal()
      if (editable.thermal_ramp) thermostatControls.append(thermalRecordedPhysicsEditor(editable, (key,value) => {
        if (value === undefined) return // An empty field keeps the recorded override.
        try {
          const current = JSON.parse(derivedEditor.value)
          current.stage_overrides ||= {}
          current.stage_overrides['1_production'] ||= {}
          current.stage_overrides['1_production'][key] = value
          if (key === 'salt_concentration') current.salt_concentration = value
          if (key === 'thermostat') Object.assign(current.stage_overrides['1_production'],
            oxdnaThermostatDefaults(value, current.stage_overrides['1_production'].diff_coeff))
          derivedEditor.value = JSON.stringify(current, null, 2)
          derivedError.hidden = true
        } catch { derivedError.textContent = 'Correct the advanced configuration before editing parameters.'; derivedError.hidden = false }
      }, { includeSalt: false }))
      readOnlyPanel.replaceChildren(
        el('div', { className: 'wizard-note', text: 'Edit the run conditions below. Advanced configuration contains additional execution and stage settings.' }),
        thermalMount, thermostatControls, derivedError,
        el('details', { children: [el('summary', { text: 'Advanced configuration (JSON)' }), derivedEditor] }),
      )
      paint(); modal.open()
      return
    }
    wizardShell.hidden = false
    readOnlyPanel.hidden = true
    closeBtn.textContent = 'Cancel'
    createBtn.textContent = 'Save changes'
    mode = 'relax'
    values = oxdnaWizardDefaults({
      ...(job.run_config || {}),
      dna_strand_count: (job.box_conditions || job.run_config?.box_conditions)?.dna_strands,
      seed: job.random_seed ?? job.run_config?.seed,
    })
    targetStep.setChoice({
      target: job.cluster_name === 'delta' && job.execution_target === 'alpine' ? 'delta' : job.execution_target || job.run_config?.execution_target || 'local',
      partition: job.partition || job.run_config?.partition || null,
      resources: job.requested_resources || job.resources || job.run_config?.slurm_resources || null,
    })
    currentTab = 'target'
    targetStep.render(); renderSource(); renderSettings()
    void renderEngineDetails()
    renderConfig(); paint(); modal.open()
  }

  function openReadOnly(job = {}) {
    if (!modal) build()
    readOnly = true
    editJob = null
    derivedEditor = null
    modal.header.querySelector('.modal__title').textContent = 'oxDNA job settings'
    showWizardJobId(modal, job.job_id)
    wizardShell.hidden = true
    readOnlyPanel.hidden = false
    closeBtn.textContent = 'Close'
    previousBtn.style.display = 'none'
    nextBtn.style.display = 'none'
    createBtn.style.display = 'none'
    const config = { ...(job.run_config || {}) }
    // Writer-resolved build output can contain thousands of capture-particle indices;
    // the settings view shows the user's input, not that generated bookkeeping.
    if (config.surface_strands?.built) {
      config.surface_strands = { ...config.surface_strands }
      delete config.surface_strands.built
    }
    const snapshot = {
      ...config,
      box_conditions: job.box_conditions || config.box_conditions,
      job_id: job.job_id,
      kind: config.kind || (job.parent_job_id ? 'run' : 'relax'),
      execution_target: job.execution_target || config.execution_target || 'local',
      cluster_name: job.cluster_name || config.cluster_name || null,
      backend: job.backend ?? config.backend,
      device: job.device ?? config.device,
      salt_concentration: job.salt_concentration ?? config.salt_concentration,
      seed: job.random_seed ?? config.seed ?? 'not recorded',
      stages: (job.stages || []).map(stage => ({
        name: stage.name, kind: stage.kind, steps: stage.steps,
      })),
    }
    const recordedFields = entries => el('dl', {
      className: 'oxdna-recorded-fields',
      children: entries.map(([label, value]) => el('div', { children: [
        el('dt', { text: label }),
        el('dd', { text: value == null ? 'Not recorded'
          : typeof value === 'object' ? JSON.stringify(value, null, 2) : String(value) }),
      ] })),
    })
    const target = snapshot.execution_target
    const recordedPanels = {
      target: el('section', { className: 'wizard-pane wizard-tabpanel', children: [
        el('h3', { text: 'Recorded execution target' }),
        recordedFields([
          ['Run on', { local: 'Local', alpine: snapshot.cluster_name === 'delta' ? 'Delta' : 'Alpine', delta: 'Delta', runpod: 'RunPod' }[target] || target],
          ['Backend', snapshot.backend], ['Device', snapshot.device],
          ['Job status', job.status],
          ...(target === 'local' ? [] : [
            ['Cluster', job.cluster_name ?? config.cluster_name],
            ['Partition', job.partition ?? config.partition],
            ['Resources', job.requested_resources ?? config.slurm_resources],
            ['GPU', job.runpod_gpu_key ?? config.runpod_gpu_key],
          ]),
        ]),
      ] }),
      settings: el('section', { className: 'wizard-pane wizard-tabpanel', children: [
        el('h3', { text: 'Recorded parameters' }),
        ...(config.vmmc_melting ? [vmmcRecorded(job)] : config.thermal_ramp ? [thermalRecordedSettings(job)] : [recordedFields(recordedOptions(Object.fromEntries(Object.entries(snapshot).filter(([key]) => !['job_id', 'execution_target', 'backend', 'device'].includes(key))))), recordedStageConditions(job)]),
      ] }),
      config: el('section', { className: 'wizard-pane wizard-tabpanel', children: [
        el('pre', { className: 'oxdna-wizard-config', text: JSON.stringify(snapshot, null, 2) }),
      ] }),
    }
    const recordedTabs = {}
    const selectRecordedTab = selected => {
      for (const [id] of ALL_TABS) {
        recordedPanels[id].hidden = id !== selected
        recordedTabs[id].classList.toggle('is-selected', id === selected)
        recordedTabs[id].setAttribute('aria-selected', String(id === selected))
      }
    }
    for (const [id, label] of ALL_TABS) {
      recordedPanels[id].setAttribute('role', 'tabpanel')
      recordedPanels[id].setAttribute('aria-label', label)
      recordedTabs[id] = el('button', { className: 'wizard-tab', text: label,
        attrs: { type: 'button', role: 'tab' }, on: { click: () => selectRecordedTab(id) } })
    }
    selectRecordedTab(config.thermal_ramp || config.vmmc_melting ? 'settings' : 'target')
    readOnlyPanel.replaceChildren(
      el('div', { className: 'wizard-note', text: 'Read-only settings recorded for this job.' }),
      el('div', { className: 'wizard-tabbar', children: [
        el('div', { className: 'wizard-tabs', attrs: { role: 'tablist' }, children: Object.values(recordedTabs) }),
      ] }),
      ...Object.values(recordedPanels),
    )
    modal.open()
  }
  return { open, openEditable, openReadOnly, close: () => modal?.close(), isOpen: () => !!modal?.isOpen?.(), currentValues: () => ({ ...values }) }
}
