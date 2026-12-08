import {vmmcError, vmmcConfig, vmmcStages} from './oxdna_vmmc.js'
import { concentrationError } from './oxdna_concentration.js'
import { thermalError, thermalStages, thermalConfig, THERMAL_PHYSICS_DEFAULTS } from './oxdna_thermal_ramp.js'
// GPU default is user-authorized; further convergence and sampling checks are
// required for DNA/protein and fixed gold/strep/DNA (TD-OXDNA-PHYSICS).
const DEFAULTS = Object.freeze({
  backend: 'CUDA', device: '0', salt_concentration: 0.5,
  interaction_type: 'DNA2',
  engine_variant: 'auto',
  mc_steps: 1000, md_relax_steps: 1_000_000, equil_steps: 100_000,
  min_bp_retained: 0.5, max_relax_retries: 3,
})

export const OXDNA_ENGINE_VARIANTS = Object.freeze(['auto', 'adaptive-memory', 'dnanm', 'upstream'])

// Conventional standalone oxDNA monomer diffusion in reduced units, not the
// LAMMPS Langevin "damp" timescale: Sengar et al. (2021), supplement section 2.
// https://oliverhenrich.com/wp-content/uploads/2021/06/fmolb-08-693710_supplementarymaterial.pdf
export const OXDNA_DEFAULT_DIFFUSION = 2.5
export function oxdnaThermostatDefaults(thermostat, diffusion) {
  return ['langevin', 'brownian', 'john'].includes(thermostat)
    && (diffusion == null || diffusion === '')
    ? { diff_coeff: OXDNA_DEFAULT_DIFFUSION } : {}
}

export function validateOxdnaWizard(values = {}) {
  const v = oxdnaWizardDefaults(values)
  const errors = {}
  if (!['CUDA', 'CPU'].includes(v.backend)) errors.backend = 'Choose the CUDA or CPU backend.'
  if (!['DNA2', 'DNA'].includes(v.interaction_type)) errors.interaction_type = 'Choose oxDNA2 or oxDNA1.'
  if (!OXDNA_ENGINE_VARIANTS.includes(v.engine_variant)) errors.engine_variant = 'Choose a supported engine build.'
  if (!String(v.device).trim()) errors.device = 'Enter a CUDA device.'
  const range = (key, min, max, message) => {
    const n = Number(v[key])
    if (!Number.isFinite(n) || n < min || (max != null && n > max)) errors[key] = message
  }
  range('salt_concentration', 0.01, null, 'Salt concentration must be at least 0.01 M.')
  for (const key of ['mc_steps', 'md_relax_steps', 'equil_steps'])
    range(key, 100, null, 'Each stage must run for at least 100 steps.')
  range('min_bp_retained', 0, 1, 'Base-pair retention must be between 0 and 1.')
  range('max_relax_retries', 0, 3, 'Retries must be between 0 and 3.')
  for (const stage of oxdnaStagePlan(v)) {
    if (stage.sim_type !== 'MD') continue
    if (!['bussi', 'john', 'brownian', 'langevin', 'no'].includes(stage.thermostat))
      errors.thermostat = 'Choose bussi, john, brownian, langevin, or no thermostat.'
    if (['john', 'brownian', 'langevin'].includes(stage.thermostat)
      && !(Number.isFinite(Number(stage.diff_coeff)) && Number(stage.diff_coeff) > 0))
      errors.diff_coeff = 'Enter a positive diffusion coefficient for each local-bath stage.'
    if (!(Number.isFinite(Number(stage.dt)) && Number(stage.dt) > 0)) errors.dt = 'Time step must be positive.'
  }
  if (concentrationError(v.dna_concentration_uM)) errors.dna_concentration_uM = concentrationError(v.dna_concentration_uM)
  return { valid: Object.keys(errors).length === 0, errors }
}

export function oxdnaWizardDefaults(overrides = {}) { return { ...DEFAULTS, ...overrides, ...((overrides.cpd_present || overrides.cpd) ? { cpd_present: true } : {}) } }

const interval = steps => Math.max(1, Math.floor(Number(steps) / 100))

export function oxdnaStagePlan(values = {}) {
  const v = oxdnaWizardDefaults(values)
  const interaction = v.cpd_present ? 'CpdDNA2' : v.protein_present ? 'DNANM' : v.interaction_type
  const shared = { ...(['DNA2', 'CpdDNA2'].includes(interaction) ? { use_average_seq: false, seq_dep_file: '../oxDNA2_average_sequence_parameters.txt' } : {}), interaction_type: interaction, ...(v.protein_present ? { parfile: 'anm.par' } : {}), temperature: '296K', salt_concentration: Number(v.salt_concentration), topology: 'topology.top', device: String(v.device) }
  const stages = [
    { name: '1_mc_relax', purpose: 'Clear local clashes with mutual base-pair traps', ...shared,
      sim_type: 'MC', backend: 'CPU', steps: Number(v.mc_steps), ensemble: 'NVT', delta_translation: 0.1,
      delta_rotation: 0.1, max_backbone_force: 5, max_backbone_force_far: 10,
      external_forces: true, forces_file: 'forces.txt', min_bp_retained: 0,
      conf_file: 'conf.dat', last_conf_file: 'last_conf.dat', trajectory_file: 'trajectory.dat', energy_file: 'energy.dat' },
    { name: '2_md_relax', purpose: 'Relax the assembly with a capped backbone potential', ...shared,
      sim_type: 'MD', backend: v.backend, steps: Number(v.md_relax_steps), dt: 0.002,
      thermostat: 'bussi', diff_coeff: null, refresh_vel: true, bussi_tau: 1000, newtonian_steps: 53, max_backbone_force: 5,
      max_backbone_force_far: 10, external_forces: true, forces_file: 'forces.txt',
      min_bp_retained: Number(v.min_bp_retained), conf_file: '../1_mc_relax/last_conf.dat',
      last_conf_file: 'last_conf.dat', trajectory_file: 'trajectory.dat', energy_file: 'energy.dat' },
    { name: '3_equil', purpose: 'Verify the relaxed assembly under near-standard forces', ...shared,
      sim_type: 'MD', backend: v.backend, steps: Number(v.equil_steps), dt: 0.003,
      thermostat: 'bussi', diff_coeff: null, refresh_vel: true, bussi_tau: 1000, newtonian_steps: 53, max_backbone_force: 50,
      max_backbone_force_far: 100, external_forces: false, forces_file: null,
      min_bp_retained: Number(v.min_bp_retained), conf_file: '../2_md_relax/last_conf.dat',
      last_conf_file: 'last_conf.dat', trajectory_file: 'trajectory.dat', energy_file: 'energy.dat' },
  ].map(stage => ({ ...stage, print_conf_interval: interval(stage.steps), print_energy_every: interval(stage.steps) }))
  for (const stage of stages) {
    if (v.protein_present) {
      stage.min_bp_retained = 0
      stage.external_forces = true
      stage.fix_diffusion = false
      if (stage.name === '3_equil') stage.forces_file = 'equil_forces.txt'
    }
  }
  const resolved = applyOxdnaStageOverrides(stages, v.stage_overrides)
  if (v.fixed_core_present) for (const stage of resolved) {
    stage.external_forces = true
    stage.fix_diffusion = false
    if (stage.sim_type === 'MD') stage.dt = Math.min(stage.dt, 0.0001)
  }
  if (v.cpd_present) for (const stage of resolved) {
    if (stage.sim_type === 'MC') stage.backend = 'CPU'
    stage.interaction_type = 'CpdDNA2'
    if (stage.sim_type === 'MD') stage.dt = Math.min(stage.dt, 0.0001)
  }
  return resolved
}

export function applyOxdnaStageOverrides(stages, overrides = {}) {
  return stages.map(stage => ({ ...stage, ...(overrides?.[stage.name] || {}) }))
}

export function oxdnaWizardPayload(values, targetFields = {}) {
  const v = oxdnaWizardDefaults(values)
  return { backend: v.backend, device: String(v.device), interaction_type: v.interaction_type,
    engine_variant: v.engine_variant,
    salt_concentration: Number(v.salt_concentration),
    ...(v.dna_concentration_uM != null ? {dna_concentration_uM:v.dna_concentration_uM} : {}),
    mc_steps: Number(v.mc_steps), md_relax_steps: Number(v.md_relax_steps), equil_steps: Number(v.equil_steps),
    min_bp_retained: Number(v.min_bp_retained), max_relax_retries: Number(v.max_relax_retries),
    stage_overrides: v.stage_overrides || {},
    ...(Number.isInteger(Number(v.seed)) && Number(v.seed) > 0 ? { seed: Number(v.seed) } : {}),
    ...targetFields }
}

export function oxdnaConfigDocument(values, targetFields = {}) {
  const payload = oxdnaWizardPayload(values, targetFields)
  const target = ['# NADOC oxDNA job',
    ...(values.cpd_present ? ['# Experimental isomer-specific CPD model; local CPU/CUDA; melting thermodynamics unvalidated.'] : []), `execution_target = ${payload.execution_target || 'local'}`,
    `engine_variant = ${payload.engine_variant}`,
    `# Total DNA strand concentration (µM): ${payload.dna_concentration_uM ?? 'automatic/inherited box'}`,
    ...(payload.partition ? [`partition = ${payload.partition}`] : []),
    ...(payload.runpod_gpu_key ? [`runpod_gpu_key = ${payload.runpod_gpu_key}`] : []),
    ...(payload.seed ? [`seed = ${payload.seed}`] : []),
    `max_relax_retries = ${payload.max_relax_retries}`]
  const blocks = oxdnaStagePlan(values).map(stage => {
    const lines = Object.entries(stage).filter(([key, value]) => key !== 'purpose' && value != null)
      .map(([key, value]) => `${key} = ${value === true ? 'true' : value === false ? 'false' : value}`)
    return `# ${stage.name}: ${stage.purpose}\n${lines.join('\n')}`
  })
  return `${target.join('\n')}\n\n${blocks.join('\n\n')}`
}

export function oxdnaRunpodPlanShape(values = {}) {
  const stages = oxdnaStagePlan(values)
  return { engine: 'oxdna', engine_variant: values.engine_variant || 'auto', memory_stages: stages, oxdna_job_id: values.oxdna_job_id || values.parentJobId || null, n_atoms: null, relax_ns: 0, relax_steps: stages.reduce((n, s) => n + s.steps, 0),
    relax_timestep_fs: 1, production_ns: 0, production_steps: 0, production_timestep_fs: 1,
    production_source: 'none', stages: stages.map(s => ({ steps: s.steps, dcd_freq: s.print_conf_interval })) }
}

// ── Production ("Full Sim" continuation of a completed relaxation) ─────────────
// Matches #oxdna-jobs-prod-steps / -steps-per-frame's prior UI defaults — NOT
// RunRequest's own schema default (2,000,000) — so this isn't a silent UX change.
const PRODUCTION_DEFAULTS = Object.freeze({ steps: 5_000_000, steps_per_frame: 10_000 })

export function oxdnaProductionDefaults(overrides = {}) { return { ...PRODUCTION_DEFAULTS, ...overrides } }

export function validateOxdnaProductionWizard(values = {}) {
  const v = oxdnaProductionDefaults(values)
  const errors = {}
  if (v.vmmc_melting) {
    if (v.thermal_ramp) errors.vmmc_melting = 'Choose VMMC or a thermal ramp.'
    if (vmmcError(v.vmmc_melting)) errors.vmmc_melting = vmmcError(v.vmmc_melting)
    if (!v.parentJobId) errors.parentJobId = 'Choose a prepared or relaxed duplex job.'
    if (concentrationError(v.dna_concentration_uM)) errors.dna_concentration_uM = concentrationError(v.dna_concentration_uM)
    const salt = v.stage_overrides?.['1_production']?.salt_concentration ?? v.inherited_parameters?.salt_concentration
    if (salt != null && !(Number(salt)>0)) errors.salt_concentration = 'Salt concentration must be positive.'
    return {valid:Object.keys(errors).length===0,errors}
  }
  if (v.backend != null && !['CPU', 'CUDA'].includes(v.backend)) errors.backend = 'Choose CPU or CUDA.'
  if (thermalError(v.thermal_ramp)) errors.thermal_ramp = thermalError(v.thermal_ramp)
  if (!v.parentJobId) errors.parentJobId = 'Choose a completed or stopped oxDNA job with a saved configuration.'
  const range = (key, min, max, message) => {
    const n = Number(v[key])
    if (!Number.isFinite(n) || n < min || (max != null && n > max)) errors[key] = message
  }
  // Bounds match RunRequest (backend/api/routes_oxdna.py): steps 1e3-2e8, steps_per_frame 1-2e8.
  if (!v.thermal_ramp) range('steps', 1000, 200_000_000, 'Production steps must be between 1,000 and 200,000,000.')
  range('steps_per_frame', 1, 200_000_000, 'Steps/frame must be between 1 and 200,000,000.')
  const [stage] = oxdnaProductionStagePlan(v)
  if (v.thermal_ramp && stage.thermostat === 'no') errors.thermostat = 'Thermal ramps require a thermostat.'
  if (!['bussi', 'john', 'brownian', 'langevin', 'no'].includes(stage.thermostat))
    errors.thermostat = 'Choose a supported thermostat.'
  if (['john', 'brownian', 'langevin'].includes(stage.thermostat)
      && !(stage.thermostat === 'langevin' && Number(stage.gamma_trans) > 0)
      && !(Number.isFinite(Number(stage.diff_coeff)) && Number(stage.diff_coeff) > 0))
    errors.diff_coeff = 'Enter a positive diffusion coefficient for the selected thermostat.'
  if (stage.salt_concentration != null && !(Number.isFinite(Number(stage.salt_concentration)) && Number(stage.salt_concentration) > 0)) errors.salt_concentration = 'Salt concentration must be positive.'
  for (const key of ['dt', 'bussi_tau', 'newtonian_steps', 'print_energy_every']) {
    if (!(Number.isFinite(Number(stage[key])) && Number(stage[key]) > 0)) errors[key] = `${key} must be positive.`
  }
  if (concentrationError(v.dna_concentration_uM)) errors.dna_concentration_uM = concentrationError(v.dna_concentration_uM)
  return { valid: Object.keys(errors).length === 0, errors }
}

/** Mirrors build_run_stage defaults. Execution hardware and salt are inherited. */
export function oxdnaProductionStagePlan(values = {}, parentJob = {}) {
  const v = oxdnaProductionDefaults(values)
  if (v.vmmc_melting) return vmmcStages(v.vmmc_melting, v.stage_overrides?.['1_production']?.salt_concentration ?? parentJob?.salt_concentration ?? v.inherited_parameters?.salt_concentration ?? .3)
  const stage = {
    name: '1_production', purpose: 'Sample from the relaxed structure', sim_type: 'MD',
    backend: v.backend ?? parentJob?.backend ?? null, device: parentJob?.device ?? null,
    salt_concentration: parentJob?.salt_concentration ?? null,
    temperature: '296K', dt: 0.005, thermostat: 'bussi', diff_coeff: null,
    refresh_vel: true, bussi_tau: 1000, newtonian_steps: 53,
    max_backbone_force: null, max_backbone_force_far: null, min_bp_retained: 0,
    print_energy_every: Math.max(1, Math.floor(Number(v.steps) / 100)),
    ...(parentJob.continuation_parameters || {}),
    ...(v.inherited_parameters || {}),
    ...(v.thermal_ramp ? THERMAL_PHYSICS_DEFAULTS : {}),
    ...(v.stage_overrides?.['1_production'] || {}),
    steps: Number(v.steps), print_conf_interval: Number(v.steps_per_frame),
  }
  const overrides = v.stage_overrides?.['1_production'] || {}
  if ('diff_coeff' in overrides || stage.thermostat !== 'langevin') delete stage.gamma_trans
  if (v.thermal_ramp) stage.print_energy_every = overrides.print_energy_every ?? null
  return thermalStages(stage, v.thermal_ramp)
}

/** Payload sent to POST /oxdna/jobs/{parentId}/run. Deliberately excludes field/surface/anchors —
 *  those stay sourced from the shared Anchors/Electric-field/Hard-surface panel state at submit
 *  time in oxdna_jobs_panel.js, exactly as the (removed) Full Sim button already did. */
export function oxdnaProductionPayload(values) {
  const v = oxdnaProductionDefaults(values)
  return { ...(v.dna_concentration_uM != null ? {dna_concentration_uM:v.dna_concentration_uM} : {}), steps: Number(v.thermal_ramp ? thermalConfig(v.thermal_ramp).block_steps : v.steps), steps_per_frame: Number(v.steps_per_frame),
    ...(v.checkpoint_stage ? { checkpoint_stage: v.checkpoint_stage } : {}),
    ...(v.backend || v.vmmc_melting ? { backend: v.vmmc_melting ? 'CPU' : v.backend } : {}),
    ...(v.vmmc_melting ? {vmmc_melting:vmmcConfig(v.vmmc_melting)} : {}),
    ...(v.thermal_ramp ? { thermal_ramp: thermalConfig(v.thermal_ramp) } : {}),
    ...(Object.keys(v.stage_overrides || {}).length ? { stage_overrides: structuredClone(v.stage_overrides) } : {}),
  }
}

/** Jobs eligible as a production "Continue from" parent: completed or stopped with a saved configuration, and belonging to the current
 *  design (unless includeJobId names one already chosen — e.g. by the panel's selected-job seed —
 *  which must survive even if the part-path filter would otherwise drop it). Newest first. */
export function oxdnaProductionParents(jobs, partPath, { includeJobId = null } = {}) {
  const norm = p => String(p || '').replace(/\\/g, '/').replace(/\/+$/, '')
  const want = norm(partPath)
  return (jobs || [])
    .filter(j => j?.can_seed_production === true || (j?.can_seed_production == null && j?.status === 'completed'))
    .filter(j => !want || j.job_id === includeJobId || norm(j.design_source_path) === want)
    .sort((a, b) => (b.created_at || 0) - (a.created_at || 0))
}
