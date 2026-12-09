import {umbrellaResultActions} from './oxdna_umbrella_results.js'

import { snupiDynamicsProgress } from './snupi_progress.js'
import { thermalRunNumbers } from './oxdna_thermal_job.js'
import { whenOperationIdle } from '../perf/operation_timing.js'
import { beginPanelLoading } from './panel_loading.js'
import { sidebarPanelVisible } from './display_tab_policy.js'
/**
 * simulate_jobs.js — the unified simulation job list + master Job status card
 * (Phase C of the simulate-panel overhaul).
 *
 * The auto engine-policy picks oxDNA-GPU when the GPU is free and CPU-LAMMPS (the SAME
 * oxDNA2 force field, multi-core) when it's busy. The user shouldn't have to know which
 * ran — so EVERY run started from Simulate appears here in ONE hierarchical list
 * (`GET /simulate/jobs` → a common node shape merging oxDNA + LAMMPS via the shared
 * `job_tree` + `jobs_panel_model`). A LAMMPS run carries only a subtle **[L]** badge and
 * an expandable "ran on CPU because the GPU was busy" note.
 *
 * Selecting any node drives the master card: a status line + one status-coloured progress
 * bar (with the full stage/segment detail as its hover tooltip) + the selected engine's
 * stage timeline at the card bottom + one context Run/Stop/Resume button (via the pure
 * `job_run_control.runControlState`). Detail dispatches by engine — oxDNA/mrDNA/CanDo/NAMD
 * each light up their own panel via `selectJob(id)`; a LAMMPS run (oxDNA's CPU fallback,
 * same oxDNA2 bead model) shows in the oxDNA panel's OWN viz card via `selectLammpsJob(node)`,
 * with its Stop / re-Run on the master button.
 *
 * Factory: initSimulateJobs({ api, getWorkspacePath, oxdnaPanel, mrdnaPanel, candoPanel,
 * mdPanel, engineSelector }) → { refresh, selectJob, setActiveEngine, getSelected }.
 * Module-first: cohesive logic lives here / in the pure helpers below; main.js only inits.
 * Physical-layer / display-state only (topology is never touched).
 */

import { createOptimisticJobDeletion } from './simulation_job_deletion.js'
import { buildJobListModel, jobListSignature } from './jobs_panel_model.js'
import { thermalStageProgress } from './oxdna_thermal_progress.js'
import { getRunDir, mountDirectoryButton } from './run_location.js'
import { renderJobList } from './jobs_panel_render.js'
import { thermalSkipAction, skipThermalStage } from './oxdna_thermal_skip.js'
import { createContextMenu } from './primitives/context_menu.js'
import { runControlState, RUN_ACTION } from './job_run_control.js'
import { relaxIndexMap, relaxRowLabel, runIndicatorTags, runRowLabel, runChildTitle } from './oxdna_jobs_panel.js'
import { jobDisplayName as mrdnaDisplayName } from './mrdna_jobs_panel.js'
import { jobDisplayName as candoDisplayName } from './cando_jobs_panel.js'
import { jobDisplayName as snupiDisplayName } from './snupi_jobs_panel.js'
import { jobDisplayName as bladeDisplayName } from './blade_jobs_panel.js'
import { mdJobRowCtx } from './md_jobs_panel.js'
import { mdMinimizationRow } from './md_stage_timeline.js'
import { renderSnupiDynamicsTimeline } from './snupi_stage_timeline.js'
import { buildCreatePayload } from './lammps_jobs_logic.js'
import { getSectionCollapsed, setSectionCollapsed } from './section_collapse_state.js'
import { formatJobTime } from '../scene/trajectory_range.js'
import { formatBytes } from './format_bytes.js'
import { showToast } from './toast.js'
import { openThinJob, THIN_JOB_TOOLTIP } from './md_thin_job.js'

const POLL_MS = 1500
const _C = { ok: '#5cb85c', warn: '#e0a800', err: '#d9534f', accent: '#4a9eff', dim: '#8a8a8a' }
const _ACTIVE = ['queued', 'preparing', 'running']

// Per-engine badge shown on rows only in "Show all job types" mode, so a mixed list
// stays legible about which engine each run came from. LAMMPS keeps its own [L] badge
// (it's oxDNA's CPU fallback, grouped under the oxDNA tab) and is omitted here.
const _ENGINE_BADGE = {
  oxdna: { text: '[ox]', color: '#4a9eff', title: 'oxDNA' },
  mrdna: { text: '[mr]', color: '#9e6bff', title: 'mrDNA' },
  cando: { text: '[CD]', color: '#39c5cf', title: 'CanDo FEM' },
  snupi: { text: '[SN]', color: '#d29bff', title: 'SNUPI FEM' },
  blade: { text: '[BL]', color: '#58a6ff', title: 'BLADE implicit-solvent relax' },
  namd:  { text: '[MD]', color: '#3fb950', title: 'NAMD (Molecular Dynamics)' },
}

/** The engine TAB a node belongs to. LAMMPS is oxDNA's transparent CPU fallback, so its
 *  runs live under the oxDNA tab (the auto-policy picks GPU-oxDNA ⇄ CPU-LAMMPS). */
function engineGroup(node) {
  return node?.engine === 'lammps' ? 'oxdna' : node?.engine
}

function _transferEta(seconds) {
  const value = Number(seconds)
  if (!Number.isFinite(value) || value < 0) return ''
  if (value < 60) return `${Math.max(1, Math.round(value))}s`
  if (value < 3600) return `${Math.round(value / 60)}m`
  return `${Math.floor(value / 3600)}h ${Math.round((value % 3600) / 60)}m`
}

// ── Pure decisions (unit-tested) ──────────────────────────────────────────────

/** Is a node in an in-progress state (active spinner + Stop)? */
export function nodeIsActive(node) {
  return _ACTIVE.includes(node?.status)
}

/** Is this node's state going to change on its own, so the list must keep polling?
 *
 *  Deliberately NARROWER than `nodeIsActive`: a job that was CREATED but not started
 *  (`＋ New job → Create job`, i.e. `autostart:false`) sits at `queued` forever waiting
 *  for the user, so treating it as active would poll every 1.5 s indefinitely for a row
 *  that cannot change until someone clicks Run. A REMOTE queued job is different — its
 *  scheduler moves it without us — hence the id check.
 *
 *  Kept separate from `nodeIsActive` on purpose: that one drives the spinner and the
 *  master Stop button, where "queued" genuinely should read as pending. */
export function nodeNeedsPolling(node) {
  if (node?.remote_submit_progress) return true
  if (['queued', 'downloading', 'processing'].includes(node?.download_status?.state)) return true
  if (!nodeIsActive(node)) return false
  if (node?.status !== 'queued') return true
  return !!(node?.slurm_job_id || node?.runpod_pod_id)
}

/** Can the selected node be resumed? Only an oxDNA job that was stopped/failed —
 *  LAMMPS has no resume (a finished LAMMPS run is simply re-launchable). */
export function nodeIsResumable(node) {
  return node?.engine === 'oxdna' && ['stopped', 'failed'].includes(node?.status)
}

/** The launch verb for the master control given the selected node (null = the default
 *  front-door Relax). A LAMMPS run or an oxDNA production child reads "Run"; a root
 *  oxDNA relaxation reads "Relax". */
export function verbForNode(node) {
  if (!node) return 'Relax'
  if (node.engine === 'lammps') return 'Run'
  return node.kind === 'run' ? 'Run' : 'Relax'
}

/** Percent → ONE decimal (0.1, 0.2, …), clamped to 0..100.
 *
 *  Whole-percent rounding hid the start of every long run: a 500 ns production is
 *  125M steps, so its first hour is a fraction of a percent and `Math.round` pinned the
 *  bar at a flat 0 while the run was demonstrably progressing. A tenth of a percent is
 *  1.25 ns there — reached in minutes — so the bar leaves 0 almost immediately.
 *  Whole values are unaffected: 50 stays 50, and JS drops the trailing `.0` when
 *  interpolated, so short runs read exactly as before. */
function _pct1(x) {
  return Math.max(0, Math.min(100, Math.round(x * 1000) / 10))
}

/** A prepared remote NAMD package which has not been submitted yet. Its persisted
 * minimisation/segment plan describes future work, not completed work. */
export function namdAwaitingSubmission(node) {
  const remote = node?.execution_target === 'alpine' || node?.execution_target === 'runpod'
  return node?.engine === 'namd' && remote && node?.status === 'queued'
    && !node?.slurm_job_id && !node?.runpod_pod_id && !node?.remote_submit_progress
}

/** Progress % (one decimal) for the ONE master bar (no extra fetch): completed → 100;
 *  LAMMPS from current_step/steps; NAMD from the backend live fraction (else segments
 *  done/total); oxDNA likewise from stages; mrDNA/CanDo have no granular signal → 0
 *  while running (the bar COLOR conveys state). */
export function masterProgressPct(node) {
  if (!node) return 0
  const dynamics = snupiDynamicsProgress(node)
  if (dynamics) return _pct1(dynamics.fraction)
  // A prepared plan can carry an old/default progress_fraction (4.5% was observed on a
  // fresh VoltronCoreArm package). Until submission there is no executed work: showing
  // that fraction looks like NAMD is already running and hides the required Submit click.
  if (namdAwaitingSubmission(node)) return 0
  if (node.remote_submit_progress?.fraction != null) {
    return _pct1(Number(node.remote_submit_progress.fraction))
  }
  if (node.status === 'completed' || node.production_state === 'done') return 100
  if (node.engine === 'lammps') {
    const total = Number(node.steps) || 0
    const cur = Number(node.current_step) || 0
    return total > 0 ? _pct1(cur / total) : 0
  }
  if (node.engine === 'namd') {
    // Prefer the live within-segment fraction the backend stamps on a RUNNING NAMD job
    // (so a single-segment production child advances instead of sitting at 0 % until its
    // one segment flips to done). Fall back to the done/total segment count otherwise.
    if (node.progress_fraction != null) {
      return _pct1(Number(node.progress_fraction))
    }
    const seg = node.segments || []
    if (!seg.length) return 0
    return _pct1(seg.filter((s) => s.status === 'done').length / seg.length)
  }
  // oxDNA: prefer the live within-stage fraction the backend stamps on a running job
  // (so a SINGLE-stage run — e-field / surface / production child — advances smoothly
  // instead of sitting at 0 % until its one stage flips to done). Fall back to the
  // completed-stage count for jobs without it (queued / older list payloads).
  if (node.progress_fraction != null) {
    return _pct1(Number(node.progress_fraction))
  }
  const st = node.stages || []
  if (!st.length) return 0
  return _pct1(st.filter((s) => s.status === 'done').length / st.length)
}

/** Fill colour of the master bar, by status: green done · red failed · orange WARNING
 *  (design changed since the run — stale/out-of-date) · grey stopped/queued · blue active. */
export function masterProgressColor(node) {
  if (!node) return _C.accent
  if (node.remote_submit_progress) return _C.accent
  if (node.out_of_date) return _C.warn                                   // orange — stale
  if (node.status === 'failed' || node.production_state === 'failed') return _C.err
  if (node.status === 'completed' || node.production_state === 'done') return _C.ok
  if (node.status === 'stopped' || node.status === 'queued') return _C.dim
  return _C.accent                                                        // running / preparing
}

/** The full progress detail (stage / segments / % / status) — shown as the master bar's
 *  hover TOOLTIP (what used to sit inline in each engine's #*-jobs-progress). */
export function masterProgressTooltip(node) {
  if (!node) return ''
  if (namdAwaitingSubmission(node)) return 'NAMD - queued - waiting for submission'
  if (node.remote_submit_progress) {
    const p = node.remote_submit_progress
    const destination = p.target === 'runpod' || node.execution_target === 'runpod'
      ? 'transferring to RunPod volume' : `submitting to ${(p.cluster_name || node.cluster_name) === 'delta' ? 'Delta' : 'Alpine'}`
    const files = p.files_total ? `\n${p.files_done || 0}/${p.files_total} files` : ''
    const bytes = Number(p.bytes_total) > 0
      ? `\n${formatBytes(p.bytes_done || 0)} / ${formatBytes(p.bytes_total)}` : ''
    return `NAMD · ${destination}\n${p.label || p.phase || 'Working…'}${files}${bytes}`
  }
  const pct = masterProgressPct(node)
  const stale = node.out_of_date ? '\n⚠ current design differs from saved job inputs' : ''
  if (node.prep_progress) {
    const p = node.prep_progress
    const phase = Number.isInteger(p.phase_index) && Number(p.n_phases) > 0
      ? `Phase ${p.phase_index + 1}/${p.n_phases}` : 'Preparation'
    const mode = p.measured === false ? 'estimated' : 'measured'
    const lines = [`NAMD · preparing · ${pct}% (${mode})`, `${phase}: ${p.message || p.label || p.phase || 'Working…'}`]
    if (p.warning) lines.push(`⚠ ${p.warning}`)
    return lines.join('\n') + stale
  }
  if (node.engine === 'lammps') {
    return `LAMMPS (CPU) · ${node.status}${node.status === 'running' ? ` · ${pct}%` : ''}${stale}`
  }
  if (node.engine === 'namd') {
    const seg = node.segments || []
    const done = seg.filter((s) => s.status === 'done').length
    const run = seg.find((s) => s.status === 'running')
    const lines = [`NAMD · ${node.status}`]
    if (seg.length) lines.push(`${done}/${seg.length} segments · ${pct}% overall`)
    // Minimisation runs before segment 1 and is not one of them, so the bar legitimately
    // sits at 0 % throughout — say what it is doing rather than let it look stalled.
    const min = mdMinimizationRow(node)
    if (min && min.status === 'running') {
      const step = Number(node?.live_metrics?.segment === min.name ? node.live_metrics?.step : NaN)
      const total = Number(min.steps)
      const detail = Number.isFinite(step) && total > 0
        ? ` · ${Math.max(0, Math.min(total, Math.round(step))).toLocaleString()} / ${total.toLocaleString()} steps`
        : ''
      lines.push(`Current: ${min.stage} (before segment 1)${detail}`)
    }
    if (run) lines.push(`Current: ${run.name || run.stage || 'running'}${run.percent != null ? ` · ${run.percent}%` : ''}`)
    return lines.join('\n') + stale
  }
  const eng = engineLabel(node)
  const state = node.production_state && node.production_state !== 'none'
    ? `production ${node.production_state}` : node.status
  const st = node.stages || []
  const parts = [`${eng} · ${state}`]
  if (st.length) parts.push(`${st.filter((s) => s.status === 'done').length}/${st.length} stages · ${pct}%`)
  return parts.join('\n') + stale
}

/** Human engine label for a node — used by the status line + tooltip so a NAMD/mrDNA/
 *  CanDo run isn't mislabeled "oxDNA". */
export function engineLabel(node) {
  switch (node?.engine) {
    case 'lammps': return 'LAMMPS (CPU)'
    case 'namd':   return 'NAMD'
    case 'mrdna':  return 'mrDNA'
    case 'cando':  return 'CanDo'
    case 'snupi':  return 'SNUPI'
    case 'blade':  return 'BLADE'
    case 'oxdna':  return 'oxDNA'
    default:       return node?.engine || 'run'
  }
}

function _stepTotal(node) {
  const direct = Number(node?.steps ?? node?.total_steps ?? node?.n_steps)
  if (Number.isFinite(direct) && direct > 0) return direct
  const parts = node?.engine === 'namd' ? (node.segments || []) : (node.stages || [])
  const values = parts.map(p => Number(p.steps ?? p.total_steps ?? p.num_steps ?? p.n_steps) || 0)
  const sum = values.reduce((a, b) => a + b, 0)
  if (sum > 0) return sum
  if (node?.engine === 'mrdna') return (Number(node.coarse_steps) || 0) + 2 * (Number(node.fine_steps) || 0)
  // Linear FEM solves are one solve step; nonlinear CanDo/SNUPI normally expose n_steps.
  if (node?.engine === 'cando' || node?.engine === 'snupi' || node?.engine === 'blade') return 1
  return 0
}

/** Time left on the whole job, as ` · ~2d 06h remaining`, or '' when no engine-supplied
 *  estimate exists. "remaining" rather than "left" so it can't be misread as a second
 *  step count next to "… 124,035,000 left". */
function _etaSuffix(node) {
  const eta = Number(node?.eta_seconds)
  return Number.isFinite(eta) && eta > 0 ? ` · ~${formatEta(eta)} remaining` : ''
}

/** Marks a bar whose position is CARRIED FORWARD from the last cluster reading rather
 *  than measured.  A remote job is only observable while the user is signed in (Duo),
 *  so between sign-ins the number is a projection at the last known rate — it has to
 *  read as one, or a stale estimate passes for a live measurement. */
export function progressIsEstimated(node) {
  return !!node?.progress_estimated
}

/** Prefix for an estimated readout: "~" the way the ETA already hedges. */
function _estPrefix(node) {
  return progressIsEstimated(node) ? '~' : ''
}

/** Engine-symmetric numeric progress appended beneath the unified Jobs bar. */
export function masterStepText(node) {
  if (!node) return ''
  const dynamics = snupiDynamicsProgress(node)
  if (dynamics) return dynamics.text + _etaSuffix(node)
  if (namdAwaitingSubmission(node)) return ''
  const pct = masterProgressPct(node)
  if (node.prep_progress) {
    const p = node.prep_progress
    const phase = Number.isInteger(p.phase_index) && Number(p.n_phases) > 0
      ? `phase ${p.phase_index + 1}/${p.n_phases}` : ''
    const estimated = p.measured === false ? '~' : ''
    const elapsed = p.measured === false && Number(p.elapsed_seconds) >= 0
      ? `estimating · ${formatEta(p.elapsed_seconds)} elapsed` : ''
    return [`${estimated}${pct}%`, phase, elapsed].filter(Boolean).join(' · ') + _etaSuffix(node)
  }
  const min = node?.engine === 'namd' ? mdMinimizationRow(node) : null
  const liveMinStep = Number(node?.live_metrics?.segment === min?.name ? node.live_metrics?.step : NaN)
  // While minimising, show that phase's exact counter. The backend's progress_fraction
  // is whole-job progress (minimisation + ladder), so deriving a minimisation step from
  // it would display a plausible but incorrect number.
  if (min?.status === 'running' && Number(min.steps) > 0 && Number.isFinite(liveMinStep)) {
    const total = Number(min.steps)
    const completed = Math.max(0, Math.min(total, Math.round(liveMinStep)))
    const phasePct = _pct1(completed / total)
    return `${phasePct}% minimization · ${completed.toLocaleString()} / ${total.toLocaleString()} steps`
      + ` · ${(total - completed).toLocaleString()} left${_etaSuffix(node)}`
  }
  // Local NAMD runs persist minimisation.percent but do not populate the remote-only
  // live_metrics object.  Use that phase-local value rather than multiplying the
  // whole-job fraction by the ladder's step total, which produces a plausible-looking
  // but unrelated counter while minimisation is running.
  const persistedMinPct = Number(min?.percent)
  if (min?.status === 'running' && Number(min.steps) > 0 && Number.isFinite(persistedMinPct)) {
    const total = Number(min.steps)
    const phasePct = Math.max(0, Math.min(100, persistedMinPct))
    const completed = Math.max(0, Math.min(total, Math.round(total * phasePct / 100)))
    return `${_pct1(phasePct / 100)}% minimization · ${completed.toLocaleString()} / ${total.toLocaleString()} steps`
      + ` · ${(total - completed).toLocaleString()} left${_etaSuffix(node)}`
  }
  const total = _stepTotal(node)
  const est = _estPrefix(node)
  let tail = progressIsEstimated(node)
    ? ' · estimated from last cluster sync'
    : node?.progress_synced ? ' · synced'
    : node?.progress_last_known ? ' · last known' : ''
  if (node?.execution_target === 'alpine' && Number.isFinite(node.live_metrics?.retrieved_at)) {
    tail += ` · Last synced ${formatJobTime(node.live_metrics.retrieved_at)}`
  }
  if (!(total > 0)) return `${est}${pct}%${_etaSuffix(node)}${tail}`
  const explicit = Number(node.current_step ?? node.completed_steps ?? node.steps_completed)
  // Derive the step count from the RAW fraction, not the displayed percent: rounding to
  // a tenth of a percent is 125,000 steps of slop on a 125M-step production, which would
  // make the step readout visibly disagree with the checkpoint it came from.
  const fraction = Number(node.progress_fraction)
  const completed = Number.isFinite(explicit)
    ? Math.max(0, Math.min(total, Math.round(explicit)))
    : Number.isFinite(fraction)
      ? Math.max(0, Math.min(total, Math.round(total * fraction)))
      : Math.max(0, Math.min(total, Math.round(total * pct / 100)))
  const left = Math.max(0, total - completed)
  return `${est}${pct}% · ${completed.toLocaleString()} / ${total.toLocaleString()} steps`
       + ` · ${left.toLocaleString()} left${_etaSuffix(node)}${tail}`
}

/** One-line master status text for the selected node (engine-symmetric). */
export function masterStatusText(node) {
  if (!node) return 'Select a run above, or press ▶ Relax to start one.'
  if (namdAwaitingSubmission(node)) return 'NAMD - queued - waiting for submission'
  const eng = engineLabel(node)
  if (node.remote_submit_progress) {
    const p = node.remote_submit_progress
    const destination = p.target === 'runpod' || node.execution_target === 'runpod'
      ? 'transferring to RunPod volume' : `submitting to ${(p.cluster_name || node.cluster_name) === 'delta' ? 'Delta' : 'Alpine'}`
    return `${eng} · ${destination} · ${p.label || p.phase || 'Working…'} · ${masterProgressPct(node)}%`
  }
  if (node.engine === 'namd' && node.status === 'preparing' && node.prep_progress) {
    const p = node.prep_progress
    return `${eng} · preparing · ${p.message || p.label || p.phase || 'Working…'} · ${masterStepText(node)}`
  }
  if (node.engine === 'lammps') {
    return `${eng} · ${node.status} · ${masterStepText(node)}`
  }
  if (node.status === 'running' && node.production_state === 'running') return `${eng} · production running · ${masterStepText(node)}`
  if (node.status === 'completed' && node.production_state === 'done') return `${eng} · production done · ${masterStepText(node)}`
  if (node.status === 'failed' && node.production_state === 'failed') return `${eng} · production failed · ${masterStepText(node)}`
  // NAMD (and any engine with a live/segment fraction) shows overall % while running so a
  // single-segment production reads as progress, not a bare "running".
  if (node.engine === 'namd' && node.status === 'running') return `${eng} · running · ${masterStepText(node)}`
  if (node.engine === 'namd' && node.progress_last_known) {
    return `${eng} · ${node.status} · ${masterStepText(node)}`
      + (node.runpod_sync_notice ? ` · ⚠ ${node.runpod_sync_notice}` : '')
  }
  // BLADE reports a REAL fraction streamed out of the OpenMM process, plus its phase. Naming the
  // phase matters here: `build` is psfgen constructing the CHARMM topology, which on a large design
  // is a minute of legitimately step-less work that would otherwise read as a stuck bar.
  // (The ETA is no longer appended here — `masterStepText` carries it for every engine.)
  if (node.engine === 'blade' && node.status === 'running') {
    const parts = [`${eng} · running · ${masterStepText(node)}`]
    if (node.phase) parts.push(node.phase)
    return parts.join(' · ')
  }
  // SNUPI reports a REAL fraction (a fixed GJF step count) + an ETA measured from the observed rate,
  // plus the current phase — building the hydrodynamic friction is a slow, step-less phase, so name it
  // or the bar looks stuck. This line sits directly under the master bar.
  if (node.engine === 'snupi' && node.status === 'running') {
    const parts = [`${eng} · running · ${masterStepText(node)}`]
    if (node.phase) parts.push(node.phase)
    return parts.join(' · ')
  }
  if (node.engine === 'mrdna' && ['preparing', 'queued', 'running'].includes(node.status)) {
    const parts = [`${eng} · ${node.status} · ${masterStepText(node)}`]
    if (node.phase || node.stage_name) parts.push(node.phase || node.stage_name)
    return parts.join(' · ')
  }
  if (node.engine === 'cando' && ['preparing', 'queued', 'running'].includes(node.status)) {
    return [`${eng} · ${node.status} · ${masterStepText(node)}`, node.progress_label]
      .filter(Boolean).join(' · ')
  }
  const stages = node.stages || node.segments || []
  const stageText = stages.length
    ? `${stages.filter(s => s.status === 'done').length}/${stages.length} ${node.engine === 'namd' ? 'segments' : 'stages'}`
    : ''
  return [`${eng} · ${node.status}`, stageText, masterStepText(node)].filter(Boolean).join(' · ')
}

/** Requested SLURM allocation and its wall-clock remainder. Queue time is deliberately
 * excluded: slurm_started_at is stamped only when the scheduler reports RUNNING. */
export function slurmAllocationText(node, nowMs = Date.now()) {
  if (node?.engine !== 'namd' || node?.execution_target !== 'alpine') return ''
  const walltime = node?.resources?.walltime || node?.requested_resources?.walltime
  if (!walltime) return ''
  const parts = String(walltime).split(':').map(Number)
  if (parts.length !== 3 || parts.some((n) => !Number.isFinite(n) || n < 0)) return ''
  const total = parts[0] * 3600 + parts[1] * 60 + parts[2]
  if (!(total > 0)) return ''
  const started = Number(node.slurm_started_at)
  if (!Number.isFinite(started) || started <= 0) {
    return `SLURM runtime requested: ${walltime} · starts counting when the job begins`
  }
  const ran = Math.max(0, nowMs / 1000 - started)
  const remaining = Math.max(0, total - ran)
  const state = remaining > 0 ? `${formatEta(remaining)} remaining` : 'allocation elapsed'
  return `SLURM runtime requested: ${walltime} · ${formatEta(ran)} run · ${state}`
}

/** Remote output can be accepted and transferred whether the allocation/pod is live or
 * already paused/stopped/failed. `archived` does NOT exclude it: archive-from-birth jobs
 * can still have unfetched output on Alpine or a RunPod network volume. */
export function canEndAndDownload(node) {
  return node?.engine === 'namd'
    && ['alpine', 'runpod'].includes(node?.execution_target)
}

/** Whether an action can reach the remote service that owns this job. */
export function remoteSourceConnected(node, {
  clusterState = 'disconnected', runpodConnected = false,
} = {}) {
  if (node?.execution_target === 'alpine') return clusterState === 'connected'
  if (node?.execution_target === 'runpod') return !!runpodConnected
  return true
}

/** Seconds → a two-unit duration: `45s` · `1m 35s` · `3h 07m` · `2d 06h`.
 *
 *  Coarsens as it grows: a NAMD production is measured in DAYS (a 500 ns run at 221
 *  ns/day is ~2d 6h), and the m:ss form this used to always emit would have rendered
 *  that as "3255m 12s". Sub-hour output is unchanged — the FEM/SNUPI solves that were
 *  its only callers still read exactly as before. */
export function formatEta(seconds) {
  const s = Math.max(0, Math.ceil(Number(seconds) || 0))
  if (s < 60) return `${s}s`
  if (s < 3600) return `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, '0')}s`
  const pad = (n) => String(n).padStart(2, '0')
  if (s < 86400) return `${Math.floor(s / 3600)}h ${pad(Math.floor((s % 3600) / 60))}m`
  return `${Math.floor(s / 86400)}d ${pad(Math.floor((s % 86400) / 3600))}h`
}

/**
 * The expandable detail note under the master bar. This note is oxDNA-SPECIFIC: an oxDNA run gets a
 * brief size line (its rich detail lives in the oxDNA panel), and a LAMMPS run explains why it fell
 * back to CPU (LAMMPS runs are oxDNA's CPU fallback and group under the oxDNA tab).
 *
 * ``activeEngine`` is the engine TAB currently selected. The note only renders on the oxDNA tab: with
 * "Show all job types" on you can select an oxDNA run from any tab, and an oxDNA-flavoured line has no
 * business appearing under, say, the SNUPI panel.
 *
 * It also returns '' for every other engine. It used to FALL THROUGH — any non-LAMMPS node with
 * ``n_units`` was labelled "oxDNA (GPU) · N nucleotides", so selecting a SNUPI / mrDNA / CanDo / NAMD
 * run claimed it had run on oxDNA. Engines other than oxDNA have no detail note here; theirs lives in
 * their own panel.
 */
export function nodeDetailText(node, activeEngine = 'oxdna') {
  if (!node) return ''
  if (activeEngine !== 'oxdna') return ''            // not the oxDNA tab → no oxDNA note
  if (node.engine === 'lammps') {
    const cores = Number(node.ranks) || 1
    return `Ran on CPU (LAMMPS, ${cores} core${cores === 1 ? '' : 's'}) because the GPU was busy — ` +
           'the same oxDNA2 force field, multi-core, faster than single-core.'
  }
  if (node.engine !== 'oxdna') return ''             // never label another engine's run "oxDNA"
  const n = Number(node.n_units) || 0
  return n ? `oxDNA (GPU) · ${n.toLocaleString()} nucleotides` : ''
}

// ── Stateful factory ──────────────────────────────────────────────────────────

export function initSimulateJobs({
  api,
  getWorkspacePath = null,
  oxdnaPanel = null,
  mrdnaPanel = null,
  candoPanel = null,
  snupiPanel = null,
  bladePanel = null,
  mdPanel = null,
  engineSelector = null,
  getClusterState = null,
  getRunpodConnected = null,
} = {}) {
  const $ = (id) => document.getElementById(id)
  const root = $('simulate-jobs')
  const listEl = $('simulate-jobs-list')
  const statusEl = $('simulate-jobs-status')
  const allocationEl = $('simulate-jobs-allocation')
  const progressBar = root?.querySelector('#simulate-jobs-progress .bar')
  const progressWrap = $('simulate-jobs-progress')
  const runBtn = $('simulate-jobs-run-btn')
  const endDownloadBtn = $('simulate-jobs-end-download-btn')
  const detailEl = $('simulate-jobs-detail')
  // The one stage-timeline block at the bottom of the jobs card + each engine's timeline
  // element (relocated here from its panel by main.js); the selected engine's is shown.
  const timelineBlock = $('simulate-jobs-timeline')
  const _timelineEls = {
    oxdna: $('oxdna-jobs-timeline'), namd: $('md-jobs-timeline'),
    mrdna: $('mrdna-jobs-timeline'), cando: $('cando-jobs-timeline'),
    snupi: $('snupi-jobs-timeline'),
    blade: $('blade-jobs-timeline'),
  }
  if (!root || !listEl) return { refresh: () => {}, selectJob: () => {}, getSelected: () => null, setActiveEngine: () => {} }

  // collapsible "Jobs" card (header/body/chevron) + "Show all job types" toggle + the
  // engine-scope label in the header.
  const cardHeader = $('simulate-jobs-toggle')
  const cardBody = $('simulate-jobs-body')
  const cardArrow = $('simulate-jobs-arrow')
  const engineLabel = $('simulate-jobs-engine-label')
  const showAllToggle = $('simulate-jobs-show-all-types')

  // Consolidated Change-directory/Delete controls above the jobs card. Acts on
  // the selected run by dispatching to that run's engine panel; hidden until a deletable
  // run is selected. Directory moves are supported by oxDNA / NAMD.
  const actionsHost = $('simulate-job-actions')
  const archiveActionBtn = $('simulate-jobs-archive-btn')
  const deleteActionBtn = $('simulate-jobs-delete-btn')
  const archiveProgress = $('simulate-jobs-archive-progress')

  // The directory control follows the selected engine and remembers its own folder.
  const directoryButton = mountDirectoryButton($('simulate-run-dir'), {
    api, engine: engineSelector?.getSelected?.() || 'oxdna',
  })

  let _nodes = []
  let _pendingSelectionId = null
  let _sel = { engine: null, id: null }
  let _listSig = null
  let _busy = false
  // The tab controller sends the authoritative initial + subsequent state.
  // Defaulting true made every ordinary design edit fetch the full job list
  // before the user had ever opened Simulations.
  let _dynamicsActive = false
  let _pollTimer = null
  let _activeEngine = engineSelector?.getSelected?.() || 'oxdna'
  let _showAllTypes = false
  // job_id → {phase:'downloading'|'moving'|'done', pct, moved, total}. Kept outside the
  // fetched node so a list refresh cannot erase feedback while the request is in flight.
  const _endTransfers = new Map()
  const _legend = { el: null }

  // Nodes shown for the current view: the active engine tab's runs (LAMMPS grouped under
  // oxDNA), or every engine's when "Show all job types" is on.
  const _visibleNodes = () =>
    _showAllTypes ? _nodes : _nodes.filter((n) => engineGroup(n) === _activeEngine)

  const _currentPath = () => (getWorkspacePath ? getWorkspacePath() : null) || null
  const _selectedNode = () => _nodes.find((n) => n.engine === _sel.engine && n.job_id === _sel.id) || null
  const _setStatus = (el, text, color = _C.dim) => { if (el) { el.textContent = text; el.style.color = color } }
  // The engine panel owning a node's Archive/Delete (LAMMPS has no panel — its runs are
  // oxDNA's CPU fallback and carry no per-job delete UI).
  const _panelFor = (node) =>
    ({ oxdna: oxdnaPanel, mrdna: mrdnaPanel, cando: candoPanel, snupi: snupiPanel,
       blade: bladePanel, namd: mdPanel }[node?.engine]) || null

  // ── list ─────────────────────────────────────────────────────────────────
  // Per-engine row labels: each engine's own display/child-label fns render its rows
  // in the shared list. NAMD reuses its canonical row ctx (mdJobRowCtx) so its
  // production/replica labels, seeded/remote badges + hourglass override stay identical
  // to the NAMD tab; oxDNA/mrDNA/CanDo use their exported label fns.
  function _mdCtx(nodes) {
    return mdJobRowCtx({ jobs: nodes.filter((n) => n.engine === 'namd'),
                         selectedId: _sel.id, formatTime: formatJobTime })
  }
  function _displayName(n, md, relaxNo, pos) {
    switch (n.engine) {
      case 'oxdna': case 'lammps': return relaxRowLabel(n, relaxNo.get(n.job_id))
      case 'mrdna': return mrdnaDisplayName(n)
      case 'cando': return candoDisplayName(n)
      case 'snupi': return snupiDisplayName(n)
      case 'blade': return bladeDisplayName(n)
      case 'namd':  return md.displayName(n, pos)
      default:      return n.job_id
    }
  }
  function _childLabel(n, i, md) {
    if (n.engine === 'oxdna') return runRowLabel(n, i)
    if (n.engine === 'namd') return md.childLabel(n, i)
    return ''
  }
  function _childTitle(n, md) {
    if (n.engine === 'oxdna') return runChildTitle(n)
    if (n.engine === 'namd') return md.childTitle(n)
    return null
  }
  function _tags(n) {
    const out = []
    if (_showAllTypes && n.engine !== 'lammps' && _ENGINE_BADGE[n.engine]) {
      const b = _ENGINE_BADGE[n.engine]
      out.push({ text: b.text, color: b.color, title: b.title })
    }
    if (n.engine === 'lammps') {
      out.push({ text: '[L]', color: '#9e6bff', title: 'Ran on CPU (LAMMPS) — the GPU was busy' })
    } else if (n.engine === 'oxdna' && (oxdnaPanel?.autorefineJobIds?.() || new Set()).has(n.job_id)) {
      out.push({ text: '[AR]', color: '#e3b341', title: 'Created by Autorefine skips/loops' })
    }
    return out
  }

  function _rowCtx(nodes) {
    const md = _mdCtx(nodes)
    // "relax N" numbering is scoped to the oxDNA group (GPU oxDNA + its CPU/LAMMPS
    // fallback runs) over ALL nodes, so it reads the same here as on the oxDNA tab
    // and in the animation panel's trajectory dropdown — showing other engines or
    // hiding a design must not renumber it.
    const relaxNo = relaxIndexMap(_nodes.filter((n) => engineGroup(n) === 'oxdna'))
    return {
      thermalNumbers: thermalRunNumbers(_nodes),
      selectedThermalStage: _sel.engine === 'oxdna' ? oxdnaPanel?.getSelectedThermalStage?.() ?? null : null,
      engine: 'oxdna',                       // fallback; engineOf resolves per row
      engineOf: (n) => (n.engine === 'lammps' ? 'lammps' : n.engine),
      selectedId: _sel.id,
      hierarchical: true,
      displayName: (n, pos) => _displayName(n, md, relaxNo, pos),
      childLabel: (n, i) => _childLabel(n, i, md),
      childTitle: (n) => _childTitle(n, md),
      productionState: (n) => (n.engine === 'oxdna' ? n.production_state : null),
      isActive: nodeIsActive,
      isStale: (n) => !!n.out_of_date,
      staleClass: 'oxdna-job-stale-warn',
      staleTitle: 'Current design differs from this job’s saved inputs. View the job’s simulation loadout to see the exact input design.',
      tags: _tags,
      postLabelMarkers: (n, meta) => (n.engine === 'namd' ? md.postLabelMarkers(n, meta) : []),
      symbolOverride: (n) => (n.engine === 'namd' ? md.symbolOverride(n) : null),
      showIndex: (n) => n.engine !== 'namd',
      compactColumns: (n) => n.engine === 'namd',
      archived: (n) => !!n.archived,
      archivePath: (n) => n.archive_path || '',
      sizeBytes: (n) => n.size_bytes ?? null,
      formatTime: formatJobTime,
      formatSize: formatBytes,
      sizeLabel: (n, total) => n.engine === 'namd' && n.dcd_size_bytes != null && total != null
        ? `${formatBytes(n.dcd_size_bytes)} DCD / ${formatBytes(total)} total`
        : (total ? formatBytes(total) : ''),
      rowSig: (n) => `${n.engine}:${n.job_id}:${n.status}:${n.production_state}:${n.engine === 'oxdna' ? runIndicatorTags(n) : ''}:${n.out_of_date ? 1 : 0}:${n.archived ? 1 : 0}:${n.storage_available}:${n.size_bytes ?? ''}:${n.dcd_size_bytes ?? ''}`,
      colors: { dim: _C.dim, warn: _C.warn },
    }
  }

  function _renderList() {
    const nodes = _visibleNodes()
    const ctx = _rowCtx(nodes)
    const sig = `${_activeEngine}:${_showAllTypes ? 1 : 0}|` + jobListSignature(nodes, ctx)
    if (sig === _listSig && listEl.childElementCount > 0) { _paintPendingSelection(); return }
    _listSig = sig
    renderJobList(listEl, buildJobListModel(nodes, ctx), {
      onClick: (jobId) => {
        if (selectionPending) return
        if (jobId !== _sel.id || (_sel.engine === 'oxdna' && oxdnaPanel?.getSelectedThermalStage?.())) { _select(jobId, true); return }
        const node = _selectedNode()
        if (node?.engine === 'namd' && !selectionExplicit) { selectionExplicit = true; _dispatchDetail(node, true); return }
        // A freshly launched SNUPI job remains highlighted while it transitions
        // preparing → running → completed. The user's first click after completion
        // is an intent to open its visualization controls, not to silently deselect
        // the already-highlighted row and disable every visualization radio.
        if (node?.engine === 'mrdna' || (node?.engine === 'snupi' && node.status === 'completed')) {
          _dispatchDetail(node)
          return
        }
        _deselect()
      },
      onWarning: (jobId) => {
        const node = _nodes.find(n => n.job_id === jobId)
        const panel = _panelFor(node)
        if (node?.out_of_date && panel?.restoreSubmittedDesign) {
          void panel.restoreSubmittedDesign(jobId)
        }
      },
      onContextMenu: (jobId, e) => _openRowMenu(jobId, e),
      onThermalSelect: (jobId, stage) => _select(jobId, true, stage),
      emptyText: _showAllTypes
        ? 'No simulation runs for this design yet — press ▶ Relax to start one.'
        : `No ${_activeEngine === 'namd' ? 'NAMD' : _activeEngine} runs for this design yet. Toggle “Show all job types” to see every engine’s runs.`,
      dimColor: _C.dim,
      legendState: _legend,
    })
    _paintPendingSelection()
  }

  function _paintPendingSelection() {
    for (const row of listEl.querySelectorAll('[data-job-id]')) {
      const pending = row.dataset.jobId === _pendingSelectionId
      if (pending) row.setAttribute('aria-busy', 'true')
      else row.removeAttribute('aria-busy')
      const marker = row.querySelector('[data-selection-pending]')
      if (!pending) { marker?.remove(); continue }
      if (!marker) {
        const spinner = document.createElement('span')
        spinner.className = 'nadoc-spinner'
        spinner.dataset.selectionPending = ''
        spinner.setAttribute('aria-label', 'Selecting job')
        spinner.title = 'Selecting job…'
        row.append(spinner)
      }
    }
  }

  /**
   * Right-click on a row of the unified list.
   */
  function _openRowMenu(jobId, e) {
    const node = _nodes.find((n) => n.job_id === jobId)
    if (node?.creating) { e.preventDefault(); return }
    const panel = node?.engine === 'namd' ? mdPanel
      : node?.engine === 'oxdna' ? oxdnaPanel : null
    if (!panel?.copyJob && !node?.remote_only) return
    e.preventDefault()
    const items = [
      { type: 'header', label: `${node.design_name || 'job'} · ${formatJobTime(node.created_at)}` },
    ]
    if (!node.remote_only && node.engine === 'namd' && mdPanel?.openJobSettings) {
      items.push({
        label: mdPanel.hasJobSettings?.(jobId) === false
          ? 'Settings were not recorded for this run'
          : (mdPanel.canEditJob?.(jobId) ? 'Edit…' : 'View settings…'),
        disabled: mdPanel.hasJobSettings?.(jobId) === false,
        onClick: () => { void mdPanel.openJobSettings(jobId) },
      })
      items.push({ type: 'separator' })
    } else if (!node.remote_only && node.engine === 'oxdna' && oxdnaPanel?.openJobSettings) {
      items.push({
        label: oxdnaPanel.canEditJob?.(jobId) ? 'Edit…' : 'View settings…',
        onClick: () => { void oxdnaPanel.openJobSettings(jobId) },
      })
      items.push({ type: 'separator' })
    }
    if (!node.remote_only && node.engine === 'oxdna') items.push(...umbrellaResultActions(node))
    const skip = thermalSkipAction(node)
    if (skip) items.push({ label: 'Skip to next stage', disabled: !skip.enabled, title: skip.title,
      onClick: () => { void skipThermalStage(node, { api, refresh: _fetch, toast: showToast }) },
    })
    if (node.remote_only && ['namd', 'oxdna'].includes(node.engine)) {
      items.push({
        label: `Transfer job to this computer${node.source_peer_name ? ` from ${node.source_peer_name}` : ''}`,
        disabled: ['queued', 'preparing', 'running', 'paused'].includes(node.status),
        onClick: () => { void _startPeerTransfer(node) },
      })
    } else {
      items.push({
        label: 'Copy job (new seed)',
        disabled: node.engine === 'namd' && mdPanel.hasJobSettings?.(jobId) === false,
        onClick: () => { void panel.copyJob(jobId) },
      })
    }
    if (!node.remote_only && node.engine === 'namd') {
      items.push({
        label: 'Thin job',
        title: node.status === 'completed' ? THIN_JOB_TOOLTIP : 'Thinning is available after the job completes.',
        disabled: node.status !== 'completed',
        onClick: () => openThinJob({ jobId, api,
          onApplying: () => mdPanel?.invalidateTrajectory?.(jobId),
          onApplied: async result => {
            await mdPanel?.invalidateTrajectory?.(jobId, { broadcast: true })
            await _fetch()
            showToast(`Job thinned: ${formatBytes(result.saved_bytes)} saved.`, { severity: 'success' })
          },
        }),
      })
    }
    createContextMenu({
      x: e.clientX, y: e.clientY,
      items,
    })
  }

  async function _startPeerTransfer(node) {
    if (!node?.source_peer_id || !node?.project_id || _endTransfers.has(node.job_id)) return
    const engine = node.engine === 'namd' ? 'md' : node.engine
    _sel = { engine: node.engine, id: node.job_id }
    _endTransfers.set(node.job_id, { phase: 'queued', pct: 0, moved: 0, total: 0 })
    _renderMaster()
    const started = await api.startPeerArtifactTransfer(
      node.source_peer_id, node.project_id, engine, node.job_id,
    )
    if (!started?.transfer_id) {
      _endTransfers.set(node.job_id, { phase: 'failed', error: api.lastErrorMessage?.() || 'Transfer could not be started' })
      _renderMaster()
      return
    }
    for (;;) {
      const status = await api.getPeerArtifactTransfer(started.transfer_id)
      if (!status) {
        _endTransfers.set(node.job_id, { phase: 'failed', error: api.lastErrorMessage?.() || 'Transfer status is unavailable' })
        _renderMaster()
        return
      }
      const moved = Number(status.transferred_bytes) || 0
      const total = Number(status.total_bytes) || 0
      _endTransfers.set(node.job_id, {
        ...status, phase: status.phase || status.state, moved, total,
        pct: total > 0 ? Math.min(100, Math.round(moved / total * 100)) : 0,
      })
      _renderMaster()
      if (status.state === 'done') {
        showToast('Simulation job transferred and verified.', { severity: 'ok' })
        await _fetch()
        return
      }
      if (['failed', 'cancelled', 'interrupted'].includes(status.state)) {
        showToast(status.error || 'Simulation transfer did not complete.', { severity: 'error' })
        return
      }
      await new Promise((resolve) => setTimeout(resolve, 700))
    }
  }

  function _renderMaster() {
    const node = _selectedNode()
    const stageProgress = thermalStageProgress(node, oxdnaPanel?.getSelectedThermalStage?.(),
      oxdnaPanel?.getSelectedProgress?.(node?.job_id))
    const progressNode = stageProgress || node
    const progressText = stageProgress
      ? `oxDNA · ${stageProgress.thermal_stage_label} · ${stageProgress.status} · ${masterStepText(stageProgress)}`
      : masterStatusText(node)
    let transfer = node ? _endTransfers.get(node.job_id) : null
    const remoteName = node?.execution_target === 'runpod' ? 'RunPod' : node?.cluster_name === 'delta' ? 'Delta' : 'Alpine'
    if (!transfer && node?.execution_target === 'runpod' && !nodeIsActive(node)) {
      const ds = node.download_status
      if (ds?.state === 'verified') transfer = { ...ds, phase: 'done', pct: 100 }
      else if (ds?.local_verification_error || ds?.state === 'interrupted') {
        const pct = ds.total_bytes ? Math.round((ds.verified_bytes || 0) / ds.total_bytes * 100) : 0
        transfer = { ...ds, phase: 'unverified', pct }
      }
    }
    if (!transfer && node?.execution_target === 'alpine') {
      const ds = node.download_status
      if (ds?.state === 'verified') transfer = { phase: 'done', pct: 100, ...ds }
      else if (ds?.state === 'queued') transfer = { phase: 'queued', pct: 0, ...ds }
      else if (ds?.state === 'processing') transfer = { phase: 'processing', pct: 100, ...ds }
      else if (ds?.state === 'downloading') {
        const moved = Math.min(Number(ds.transferred_bytes ?? ds.verified_bytes) || 0,
          Number(ds.total_bytes) || Infinity)
        const pct = ds.total_bytes ? Math.min(100, Math.round(moved / ds.total_bytes * 100)) : 0
        transfer = { phase: 'downloading', moved, total: ds.total_bytes, pct, ...ds }
      } else if (ds?.state === 'interrupted' || node.status === 'completed') {
        const pct = ds?.total_bytes ? Math.round((ds.verified_bytes || 0) / ds.total_bytes * 100) : 0
        transfer = { phase: 'unverified', pct, ...(ds || {}) }
      }
    }
    const peerDetail = transfer?.peer_id
      ? `${transfer.total ? ` · ${formatBytes(transfer.moved || 0)} / ${formatBytes(transfer.total)} (${transfer.pct || 0}%)` : ''}`
        + `${transfer.file_count ? ` · ${transfer.files_completed || 0}/${transfer.file_count} files` : ''}`
        + `${transfer.bytes_per_second ? ` · ${formatBytes(transfer.bytes_per_second)}/s` : ''}`
        + `${_transferEta(transfer.eta_seconds) ? ` · ETA ${_transferEta(transfer.eta_seconds)}` : ''}`
        + `${transfer.current_file ? ` · ${transfer.current_file}` : ''}`
      : ''
    const transferText = transfer?.phase === 'queued' ? (node?.execution_target === 'alpine'
      ? `Finished on ${node.cluster_name === 'delta' ? 'Delta' : 'Alpine'} — waiting to download results…` : 'Simulation transfer queued…')
      : transfer?.phase === 'cancelling' ? 'Cancelling simulation transfer…'
      : transfer?.phase === 'downloading'
      ? (transfer.peer_id ? `Transferring simulation from ${transfer.source_peer_name || 'peer'}${peerDetail}…`
        : `Downloading results from ${remoteName}${transfer.total ? ` · ${formatBytes(transfer.moved || 0)} / ${formatBytes(transfer.total)} (${transfer.pct || 0}%)` : ''}…`)
      : transfer?.phase === 'moving'
        ? `Moving downloaded results · ${formatBytes(transfer.moved || 0)} / ${formatBytes(transfer.total || 0)} (${transfer.pct || 0}%)`
        : transfer?.phase === 'processing'
          ? 'Download verified — processing trajectory health and metrics…'
        : transfer?.phase === 'verifying' ? `Transfer complete — verifying ${transfer.file_count || 0} files…`
        : transfer?.phase === 'installing' ? 'Transfer verified — installing the local simulation job…'
        : transfer?.phase === 'done' ? (transfer.peer_id
          ? 'Transfer verified complete — every simulation file matches its remote size.'
          : `Download verified complete — every ${remoteName} result file matches its remote size.`)
        : ['failed', 'cancelled', 'interrupted'].includes(transfer?.phase) ? `Transfer ${transfer.phase}: ${transfer.error || 'unknown error'}`
          : transfer?.phase === 'unverified' || transfer?.phase === 'interrupted'
            ? `Download incomplete locally${transfer.total_bytes ? ` · ${formatBytes(transfer.verified_bytes || 0)} / ${formatBytes(transfer.total_bytes)}` : ''}`
              + `${transfer.local_verification_error ? ` · ${transfer.local_verification_error}` : ''}. Retry to resume.` : ''
    _setStatus(statusEl, transferText || progressText,
      transfer ? (transfer.phase === 'done' ? _C.ok
        : ['unverified', 'interrupted', 'failed', 'cancelled'].includes(transfer.phase) ? _C.warn : _C.accent)
        : progressNode?.status === 'failed' ? _C.err : progressNode && nodeIsActive(progressNode) ? _C.warn : _C.dim)
    if (allocationEl) {
      const allocation = slurmAllocationText(node)
      allocationEl.textContent = allocation
      allocationEl.style.display = allocation ? '' : 'none'
    }
    // ONE progress bar (below the list): width from the node, colour by status, and the
    // detailed stage/segment text as a hover tooltip.
    if (progressBar) {
      const opaquePrep = !transfer && ((node?.status === 'preparing'
        && node?.prep_progress?.measured === false) || snupiDynamicsProgress(node)?.indeterminate)
      progressBar.style.width = transfer
        ? `${transfer.phase === 'downloading' && !transfer.total ? 100 : ['done', 'processing'].includes(transfer.phase) ? 100 : transfer.pct || 0}%`
        : opaquePrep ? '100%' : `${progressNode ? masterProgressPct(progressNode) : 0}%`
      progressBar.style.background = opaquePrep
        ? 'repeating-linear-gradient(135deg,#4a9eff 0,#4a9eff 8px,#245f9c 8px,#245f9c 16px)'
        : transfer?.phase === 'done' ? _C.ok
        : ['unverified', 'interrupted', 'failed', 'cancelled'].includes(transfer?.phase) ? _C.warn
        : transfer ? 'repeating-linear-gradient(135deg,#4a9eff 0,#4a9eff 8px,#2f6fae 8px,#2f6fae 16px)'
          : progressNode ? masterProgressColor(progressNode) : _C.accent
      progressBar.style.opacity = ['downloading', 'processing'].includes(transfer?.phase) ? '0.65' : '1'
      progressBar.style.backgroundSize = opaquePrep ? '32px 32px' : ''
      progressBar.style.animation = opaquePrep ? 'prep-progress-stripes 0.8s linear infinite' : ''
    }
    if (progressWrap) progressWrap.title = transferText || (stageProgress ? progressText : node ? masterProgressTooltip(node) : '')
    if (detailEl) {
      // oxDNA-only note, gated to the oxDNA tab. Collapse the element when there's nothing to say,
      // so other engines don't get a blank gap under the bar.
      const text = nodeDetailText(node, _activeEngine)
      detailEl.textContent = text
      detailEl.style.display = text ? '' : 'none'
    }
    _renderTimeline(node)
    _renderRunButton()
    _renderActions(node)
    if (endDownloadBtn) {
      const show = canEndAndDownload(node)
      const transferLocked = ['queued', 'downloading', 'moving', 'processing', 'done'].includes(transfer?.phase)
      const sourceConnected = remoteSourceConnected(node, {
        clusterState: getClusterState?.() ?? 'disconnected',
        runpodConnected: getRunpodConnected?.() ?? false,
      })
      const podUnavailable = node?.execution_target === 'runpod' && node.runpod_pod_connected === false
      endDownloadBtn.style.display = show ? '' : 'none'
      endDownloadBtn.disabled = _busy || transferLocked || !sourceConnected || podUnavailable
      endDownloadBtn.textContent = transfer?.phase === 'done' ? 'Download complete'
        : transfer?.phase === 'queued' ? 'Waiting to download…'
        : transfer?.phase === 'processing' ? 'Processing…'
          : ['downloading', 'moving'].includes(transfer?.phase) ? 'Downloading…'
          : transfer ? 'Retry download'
            : nodeIsActive(node) || node?.pending_scancel ? 'Terminate run and download' : 'Download results'
      endDownloadBtn.style.opacity = endDownloadBtn.disabled ? '0.5' : '1'
      endDownloadBtn.style.cursor = endDownloadBtn.disabled ? 'not-allowed' : 'pointer'
      endDownloadBtn.title = !sourceConnected
        ? `Connect to ${remoteName} to ${nodeIsActive(node) || node?.pending_scancel ? 'terminate and download this run' : 'download results'}.`
        : podUnavailable ? 'No live RunPod pod is connected to this run. Downloading requires access to its remote output.'
        : ''
    }
  }

  // ── consolidated Change directory / Delete (above the jobs card) ───────────
  function _renderActions(node = _selectedNode()) {
    const eng = node?.engine
    const canDelete = !!node && !node.creating && eng !== 'lammps' && node.status !== 'running'
    const canArchive = canDelete && (eng === 'oxdna' || eng === 'namd')
    if (actionsHost) actionsHost.style.display = canDelete ? '' : 'none'
    if (deleteActionBtn) deleteActionBtn.style.display = canDelete ? '' : 'none'
    if (archiveActionBtn) {
      archiveActionBtn.style.display = canArchive ? '' : 'none'
      archiveActionBtn.textContent = 'Change directory'
    }
  }

  // Byte-move progress for an archive/unarchive (rendered here, driven by the engine panel).
  function _setArchiveProgress(st) {
    if (!archiveProgress) return
    if (!st) { archiveProgress.style.display = 'none'; archiveProgress.textContent = ''; return }
    const pct = st.total_bytes ? Math.round((st.moved_bytes / st.total_bytes) * 100) : 0
    archiveProgress.style.display = ''
    archiveProgress.textContent =
      `${formatBytes(st.moved_bytes || 0)} / ${formatBytes(st.total_bytes || 0)} (${pct}%)`
  }

  async function _onArchive() {
    const node = _selectedNode()
    const panel = _panelFor(node)
    if (!panel?.archiveSelected) return
    if (archiveActionBtn) archiveActionBtn.disabled = true
    if (deleteActionBtn) deleteActionBtn.disabled = true
    try {
      await panel.archiveSelected({ onProgress: _setArchiveProgress })
    } finally {
      if (archiveActionBtn) archiveActionBtn.disabled = false
      if (deleteActionBtn) deleteActionBtn.disabled = false
      _setArchiveProgress(null)
      await _fetch()
    }
  }
  const deletion = createOptimisticJobDeletion({
    getNodes: () => _nodes,
    update: nodes => { _fetchEpoch++; _nodes = nodes; _renderList(); _renderMaster() },
    deselect: node => {
      if (_sel.engine === node.engine && _sel.id === node.job_id) _deselect()
    },
    onError: error => showToast(`Delete failed: ${error.message}`, { severity: 'error' }),
  })
  async function _onDelete() {
    const node = _selectedNode()
    const panel = _panelFor(node)
    if (!panel?.deleteSelected) return
    await deletion.remove(node, panel)
  }
  archiveActionBtn?.addEventListener('click', _onArchive)
  deleteActionBtn?.addEventListener('click', _onDelete)

  // Show the selected engine's stage timeline (relocated to the bottom of the jobs card);
  // hide the others. LAMMPS has no stage timeline.
  function _renderTimeline(node) {
    renderSnupiDynamicsTimeline(_timelineEls.snupi, node)
    const eng = node && node.engine !== 'lammps' ? node.engine : null
    let anyShown = false
    for (const [k, el] of Object.entries(_timelineEls)) {
      if (!el) continue
      const show = k === eng
      el.style.display = show ? '' : 'none'
      if (show) anyShown = true
    }
    if (timelineBlock) timelineBlock.style.display = anyShown ? '' : 'none'
  }

  function _runControl() {
    return runControlState(_selectedNode(), {
      verb: verbForNode(_selectedNode()),
      isActive: nodeIsActive,
      isResumable: nodeIsResumable,
      busy: _busy,
    })
  }
  function _renderRunButton() {
    if (!runBtn) return
    // LAMMPS-only: an oxDNA node's Relax/Stop/Resume lives in the oxDNA panel, so a button
    // here too would duplicate it (two "▶ Relax" stacked). An [L] node has no other
    // control, so the master card owns its Stop / re-Run.
    const node = _selectedNode()
    if (!node || (node.engine !== 'lammps' && !(node.creating && !['namd', 'oxdna'].includes(node.engine)))) { runBtn.style.display = 'none'; return }
    runBtn.style.display = ''
    const rc = _runControl()
    runBtn.textContent = _busy ? 'Working…' : rc.label
    if (rc.spinner) {
      const spinner = document.createElement('span')
      spinner.className = 'nadoc-spinner'
      runBtn.prepend(spinner)
    }
    runBtn.disabled = rc.disabled
    runBtn.dataset.runAction = rc.action
  }

  // ── selection ────────────────────────────────────────────────────────────
  let selectionExplicit = false
  let selectionPending = false
  function _select(jobId, explicit = false, thermalStage = null) {
    if (!_listReady) return
    const node = _nodes.find((n) => n.job_id === jobId)
    if (!node) return
    if (_sel.engine === node.engine && _sel.id === jobId && thermalStage === (node.engine === 'oxdna' ? oxdnaPanel?.getSelectedThermalStage?.() ?? null : null)) return
    if (selectionPending) return
    const previous = _sel
    const path = _currentPath()
    const commit = accepted => {
      // An engine may reject selection when the user keeps a loaded trajectory.
      // Do not highlight a job whose controls still belong to the previous job.
      if (accepted === false || _sel !== previous || _currentPath() !== path) return false
      selectionExplicit = explicit
      _sel = { engine: node.engine, id: jobId }
      _renderList()
      _renderMaster()
      return true
    }
    selectionPending = true
    _pendingSelectionId = jobId
    _paintPendingSelection()
    const finish = () => {
      selectionPending = false
      _pendingSelectionId = null
      _paintPendingSelection()
    }
    try {
      const result = _dispatchDetail(node, explicit, thermalStage)
      if (!result?.then) { const accepted = commit(result); finish(); return accepted }
      return result.then(commit).finally(finish)
    } catch (error) { finish(); throw error }
  }

  // Clicking the ALREADY-selected row deselects it: the highlight, master card and job
  // actions clear here, and the owning engine panel drops its own selection the same
  // non-destructive way — nothing loaded for that job (trajectory, RMSF/deviation map,
  // relaxed overlay, live stream) is unloaded.  Only selecting a DIFFERENT job does that.
  function _deselect() {
    const node = _selectedNode()
    _sel = { engine: null, id: null }
    _renderList()
    _renderMaster()
    if (!node) return
    // A LAMMPS run is shown in the oxDNA panel's viz card (selectLammpsJob), so its
    // deselection routes there too.
    const panel = { oxdna: oxdnaPanel, lammps: oxdnaPanel, mrdna: mrdnaPanel, cando: candoPanel,
                    snupi: snupiPanel, blade: bladePanel, namd: mdPanel }[node.engine]
    panel?.deselectJob?.()
  }

  window.addEventListener('nadoc:submodel-new-setup', event => {
    if (_sel.engine !== event.detail?.engine) return
    // The engine panel clears its own selection; keep the master list in sync.
    _sel = { engine: null, id: null }
    _renderList()
    _renderMaster()
  })

  // Rich detail dispatch by engine: reveal the selected job's engine tab and light up
  // that panel's own detail/viz via selectJob (identical to a row click on that tab).
  // A LAMMPS run is the CPU fallback for oxDNA (same oxDNA2 bead model), so it shows in
  // the oxDNA panel's OWN viz card via selectLammpsJob — same display/RMSF/deviation/
  // trajectory tools, just a different loader.
  function _dispatchDetail(node, explicit = false, thermalStage = null) {
    if (node.engine !== 'namd') mdPanel?.deselectJob?.()
    if (node.engine === 'lammps') {
      engineSelector?.select?.('oxdna')
      return oxdnaPanel?.selectLammpsJob?.(node)
    }
    const panel = { oxdna: oxdnaPanel, mrdna: mrdnaPanel, cando: candoPanel, snupi: snupiPanel,
                    blade: bladePanel, namd: mdPanel }[node.engine]
    if (!panel) return
    engineSelector?.select?.(node.engine)     // reveal that engine's detail host
    if (node.engine === 'namd') return panel?.selectJob?.(node.job_id, { explicit, snapshotJobs: _nodes })
    return node.engine === 'oxdna' && thermalStage ? panel?.selectJob?.(node.job_id, { thermalStage }) : panel?.selectJob?.(node.job_id)
  }

  // ── run / stop / resume (dispatch by node engine) ──────────────────────────
  async function _onRun() {
    if (_busy) return
    const node = _selectedNode()
    const action = _runControl().action
    _busy = true; _renderRunButton()
    try {
      if (action === RUN_ACTION.STOP) await _stop(node)
      else if (action === RUN_ACTION.RESUME) await _resume(node)
      else await _run(node)               // RUN
    } finally {
      _busy = false
      await _fetch()                      // repaint from fresh state
    }
  }
  async function _stop(node) {
    if (!node) return
    const ok = node.engine === 'lammps'
      ? await api.stopLammpsJob(node.job_id)
      : await api.stopOxdnaJob(node.job_id)
    if (!ok) showToast(api.lastErrorMessage?.() || 'Could not stop the run', { severity: 'error' })
  }
  async function _resume(node) {
    if (!node || node.engine !== 'oxdna') return
    await api.startOxdnaJob(node.job_id)
  }
  async function _run(node) {
    // Nothing / an oxDNA job selected → the front-door action is an oxDNA relax (owns
    // the GPU-busy dialog + disk forecast in the oxDNA panel). A LAMMPS job selected →
    // re-launch it directly from its stored params (there's no manual LAMMPS launch UI).
    if (!node || node.engine === 'oxdna') { await oxdnaPanel?.launchRelax?.(); return }
    const payload = buildCreatePayload({
      steps: node.steps, dumpEvery: node.dump_every, temperature: node.temperature,
      salt: node.salt_molar, ranks: node.ranks,
      designSourcePath: node.design_source_path || _currentPath(),
    })
    const job = await api.createLammpsJob(payload)
    if (!job) showToast(api.lastErrorMessage?.() || 'Could not start the LAMMPS run', { severity: 'error' })
    else showToast(`LAMMPS run started (${job.n_atoms} nt)`, { severity: 'ok' })
  }
  runBtn?.addEventListener('click', _onRun)
  async function _pollEndMove(jobId) {
    for (;;) {
      const st = await api.mdArchiveStatus(jobId)
      if (!st) throw new Error(api.lastErrorMessage?.() || 'Could not read transfer progress')
      if (st.state === 'error') throw new Error(st.error || 'Directory move failed')
      const total = Number(st.total_bytes) || 0
      const moved = Number(st.moved_bytes) || 0
      _endTransfers.set(jobId, {
        phase: st.state === 'done' ? 'done' : 'moving', moved, total,
        pct: total > 0 ? Math.min(100, Math.round(moved / total * 100)) : 0,
      })
      _renderMaster()
      if (st.state === 'done') return
      await new Promise((resolve) => setTimeout(resolve, 700))
    }
  }
  function _watchDownloadProgress(jobId) {
    let stopped = false
    void (async () => {
      while (!stopped) {
        try {
          const st = await api.mdDownloadStatus(jobId)
          if (st?.state === 'downloading') {
            const transferred = Number(st.transferred_bytes ?? st.verified_bytes) || 0
            const total = Number(st.total_bytes) || 0
            _endTransfers.set(jobId, {
              phase: 'downloading', moved: transferred, total,
              pct: total > 0 ? Math.min(100, Math.round(transferred / total * 100)) : 0,
            })
            _renderMaster()
          }
        } catch { /* the POST owns the actionable error; polling is advisory */ }
        if (!stopped) await new Promise((resolve) => setTimeout(resolve, 700))
      }
    })()
    return () => { stopped = true }
  }
  endDownloadBtn?.addEventListener('click', async () => {
    const node = _selectedNode()
    if (_busy || node?.engine !== 'namd') return
    _busy = true
    _renderMaster()
    let stopWatching = () => {}
    try {
      // null means the server's default folder, which the Directory button already
      // displays. Resolve that same folder instead of treating null as no choice.
      let destRoot = getRunDir('namd')
      if (!destRoot) {
        const directory = await api.getMdRunDirStatus(null)
        if (!directory?.ok || !directory.path) {
          throw new Error(directory?.detail || 'Could not check the storage directory.')
        }
        destRoot = directory.path
      }
      _endTransfers.set(node.job_id, { phase: 'downloading', pct: 0, moved: 0, total: 0 })
      _renderMaster()
      stopWatching = _watchDownloadProgress(node.job_id)
      const result = await api.finishMdJob(node.job_id, destRoot)
      await stopWatching()
      if (!result) throw new Error(api.lastErrorMessage?.() || 'Transfer could not be started')
      if (result.verified !== true) throw new Error('Server did not verify the downloaded files')
      if (result.action === 'archive') await _pollEndMove(node.job_id)
      else {
        _endTransfers.set(node.job_id, { phase: 'done', pct: 100, moved: 0, total: 0 })
        _renderMaster()
      }
      showToast(nodeIsActive(node) || node.pending_scancel
        ? 'Run terminated and results downloaded.' : 'Results downloaded.', { severity: 'ok' })
      await _fetch()
    } catch (err) {
      await stopWatching()
      _endTransfers.delete(node.job_id) // unlock retry after a genuine failure
      showToast(err.message, { severity: 'error' })
    } finally {
      await stopWatching()
      _busy = false; _renderMaster()
    }
  })

  const creatingNodes = new Map()
  function mergeCreatedNodes(nodes) {
    for (const node of nodes) {
      if (!creatingNodes.get(node.job_id)?.creating) creatingNodes.delete(node.job_id)
    }
    return deletion.filter([...creatingNodes.values(), ...nodes.filter(n => !creatingNodes.has(n.job_id))])
  }
  window.addEventListener('nadoc:sim-job-creation', ({ detail }) => {
    _fetchEpoch++
    if (detail.removeJobId) {
      creatingNodes.delete(detail.removeJobId)
      _nodes = _nodes.filter(n => n.job_id !== detail.removeJobId)
    }
    const node = detail.node
    if (node) {
      _collapsed = false
      _applyCollapsed(false)
      creatingNodes.set(node.job_id, node)
      _nodes = [node, ..._nodes.filter(n => n.job_id !== node.job_id)]
      _listReady = true
      _loadedPath = _currentPath()
      listEl.inert = false
      setActiveEngine(node.engine)
      _sel = { engine: node.engine, id: node.job_id }
      _dispatchDetail(node)
    } else if (_sel.id === detail.removeJobId) {
      _panelFor({ engine: _sel.engine })?.deselectJob?.()
      _sel = { engine: null, id: null }
    }
    _renderList()
    _renderMaster()
    _schedulePoll()
  })

  // ── fetch + poll ──────────────────────────────────────────────────────────
  let _fetchPending = null
  let _fetchEpoch = 0
  let _loadedPath = undefined
  let _listReady = false
  let _documentGeneration = 0
  let _endDocumentLoading = null
  const loadStatus = document.createElement('div')
  loadStatus.setAttribute('role', 'status')
  loadStatus.dataset.jobsLoadStatus = 'true'
  loadStatus.hidden = true
  listEl.before(loadStatus)
  function _fetch() {
    if (_fetchPending) return _fetchPending
    if (_loadedPath !== _currentPath()) {
      _listReady = false
      listEl.inert = true
      _nodes = []
      _sel = { engine: null, id: null }
      _listSig = null
      listEl.replaceChildren()
      _renderMaster()
    }
    const endLoading = beginPanelLoading(_loadedPath !== _currentPath() ? [
      cardHeader, document.querySelector('.left-tab-btn[data-tab="dynamics"]'),
    ] : [], 'Loading simulation jobs…')
    _endDocumentLoading = endLoading
    const generation = _documentGeneration
    const pending = (async () => {
      // Membership first: this request never waits for geometry, remote services,
      // artifact verification, or an old document's outstanding refresh.
      if (_loadedPath !== _currentPath() && api.listSimJobSnapshot) {
        const path = _currentPath()
        const nodes = await api.listSimJobSnapshot(path).catch(() => null)
        if (generation !== _documentGeneration) return
        if (path === _currentPath() && Array.isArray(nodes)) {
          _nodes = mergeCreatedNodes(nodes)
          _loadedPath = path
          _listReady = true
          listEl.inert = false
          listEl.removeAttribute('aria-busy')
          loadStatus.hidden = true
          _renderList()
          _renderMaster()
          endLoading()
        }
      }
      while (true) {
        if (generation !== _documentGeneration) return
        if (_loadedPath !== _currentPath()) {
          _listReady = false
          listEl.inert = true
          listEl.setAttribute('aria-busy', 'true')
          loadStatus.hidden = false
          loadStatus.textContent = 'Loading jobs…'
        }
        // Resolve the path AFTER geometry/operation deferral, not at the initial
        // tab event when the file being opened may not yet have its workspace path.
        await whenOperationIdle()
        if (generation !== _documentGeneration) return
        const path = _currentPath()
        const epoch = _fetchEpoch
        const nodes = await api.listSimJobs(path, false, { waitForIdle: false }).catch(() => null)
        if (generation !== _documentGeneration) return
        if (path !== _currentPath() || epoch !== _fetchEpoch) continue
        if (!Array.isArray(nodes)) {
          loadStatus.hidden = false
          loadStatus.textContent = _listReady ? 'Showing saved jobs; status refresh failed. ' : 'Could not load jobs. '
          const retry = document.createElement('button')
          retry.type = 'button'; retry.textContent = 'Retry'
          retry.onclick = () => { void _fetch() }
          loadStatus.append(retry)
          _schedulePoll({ retryFailedFetch: true })
          return
        }
        const previousAvailability = _selectedNode()?.storage_available
        _nodes = mergeCreatedNodes(nodes)
        if (_sel.id && previousAvailability !== _selectedNode()?.storage_available) {
          const panel = _sel.engine === 'namd' ? mdPanel : _sel.engine === 'oxdna' ? oxdnaPanel : null
          void panel?.refresh?.()
        }
        _loadedPath = path
        _listReady = true
        listEl.inert = false
        listEl.removeAttribute('aria-busy')
        loadStatus.hidden = true
        if (_sel.id && !_selectedNode()) _sel = { engine: null, id: null }
        _renderList()
        _renderMaster()
        _schedulePoll()
        return
      }
    })().finally(() => {
      if (_fetchPending === pending) _fetchPending = null
      endLoading()
    })
    _fetchPending = pending
    return pending
  }
  function _schedulePoll({ retryFailedFetch = false } = {}) {
    if (_pollTimer) { clearTimeout(_pollTimer); _pollTimer = null }
    const bodyVisible = document.getElementById('simulate-body')?.style.display !== 'none'
    // A transient list failure must not turn itself into a permanent empty list. Large
    // remote-result transfers can briefly delay this request while the independent
    // /jobs/active poll continues to report the run; retry even if this was the first
    // fetch and there are therefore no cached nodes from which to infer activity.
    if (_dynamicsActive && bodyVisible && (retryFailedFetch || _nodes.some(n => nodeNeedsPolling(n) || n.archived))) {
      _pollTimer = setTimeout(_fetch, POLL_MS)
    }
  }

  // ── lifecycle ─────────────────────────────────────────────────────────────
  window.addEventListener('nadoc:left-tab-change', (e) => {
    _dynamicsActive = sidebarPanelVisible(e.detail, 'dynamics')
    if (_dynamicsActive) _fetch()
    else if (_pollTimer) { clearTimeout(_pollTimer); _pollTimer = null }
  })
  // A design edit / feature-log seek re-evaluates staleness + list membership.
  window.addEventListener('nadoc:design-changed', () => {
    // Editing geometry cannot create a simulation job. Keep a successfully loaded
    // empty list idle; panel opens, document switches and job events still discover.
    if (!_fetchPending && _listReady && _loadedPath === _currentPath() && !_nodes.length) return
    _fetchEpoch++
    if (_dynamicsActive) _fetch()
  })
  // A cluster-submit request can upload for minutes before sbatch returns. Wake the
  // unified card immediately, then let its normal poll replace this optimistic phase
  // with the durable phase/fraction written by the backend.
  window.addEventListener('nadoc:md-submit-progress', (e) => {
    const { jobId, active, label, clusterName } = e.detail || {}
    const node = _nodes.find(n => n.engine === 'namd' && n.job_id === jobId)
    if (node && active) {
      node.remote_submit_progress = {
        phase: 'starting', label: label || 'Starting cluster submission…', fraction: 0, cluster_name: clusterName,
      }
      _renderList()
      _renderMaster()
      _schedulePoll()
    } else {
      void _fetch()
    }
  })
  // A design switch re-filters the list + drops any selection/overlay (keyed to the old design).
  function _clearDocumentJobs() {
    deletion.reset()
    creatingNodes.clear()
    _documentGeneration++
    _endDocumentLoading?.()
    _endDocumentLoading = null
    _fetchEpoch++
    _fetchPending = null
    if (_pollTimer) { clearTimeout(_pollTimer); _pollTimer = null }
    _loadedPath = undefined
    _listReady = false
    listEl.inert = true
    listEl.removeAttribute('aria-busy')
    loadStatus.hidden = true
    _sel = { engine: null, id: null }
    _nodes = []
    _listSig = null
    listEl.replaceChildren()
    _renderMaster()
  }
  window.addEventListener('nadoc:document-reset', _clearDocumentJobs)
  window.addEventListener('nadoc:workspace-path-change', () => {
    _clearDocumentJobs()
    // Closing is synchronous; never query the old backend document with a null path.
    if (_currentPath()) void _fetch()
  })
  // A job launched / stopped / resumed from an engine panel (each polls its OWN hidden
  // list) must WAKE the master: its poll re-arms only while it already has an active
  // node, so a launch made while the master is idle would otherwise not surface until a
  // manual refresh. _fetch() picks up the new job AND re-arms the poll from there.
  window.addEventListener('nadoc:sim-jobs-changed', (event) => {
    _fetchEpoch++
    const removeJobId = event.detail?.removeJobId
    if (removeJobId) {
      _nodes = _nodes.filter(n => n.job_id !== removeJobId)
      if (_sel.id === removeJobId) _sel = { engine: null, id: null }
    }
    const optimistic = event.detail?.node
    if (optimistic?.job_id) {
      _nodes = [optimistic, ..._nodes.filter(n => n.job_id !== optimistic.job_id)]
      if (event.detail?.select) _sel = { engine: optimistic.engine, id: optimistic.job_id }
      _renderList()
      _renderMaster()
      _schedulePoll()
      return
    }
    if (_dynamicsActive) _fetch()
  })
  // Cluster authentication completes before the backend's post-login reconciliation:
  // that background pass may discover that an Alpine run finished while NADOC was
  // disconnected and immediately start a large result download.  Wake this visible
  // master card at login rather than waiting for an engine-panel poll or a tab switch.
  window.addEventListener('nadoc:cluster-state-change', (e) => {
    if (_dynamicsActive && e.detail?.state === 'connected') void _fetch()
  })

  // ── engine scope: filter to the active tab + "Show all job types" toggle ───
  function _engineTabName() {
    return { oxdna: 'oxDNA', mrdna: 'mrDNA', cando: 'CanDo', snupi: 'SNUPI', blade: 'BLADE',
             namd: 'NAMD' }[_activeEngine] || _activeEngine
  }
  function _updateEngineLabel() {
    if (engineLabel) engineLabel.textContent = _showAllTypes ? '· all engines' : `· ${_engineTabName()}`
  }
  /** Called by the engine selector's onSelect (main.js): the list re-scopes to the
   *  newly-active tab. No-op refetch — the same design's nodes are re-filtered client-side.
   *  Switching to a different engine tab also drops a selection that belongs to the OLD
   *  engine (a NAMD job selected, then the SNUPI tab clicked): the master card — status,
   *  progress bar, stage timeline, detail, run/archive buttons — is shared across engines,
   *  so clearing the selection + re-rendering it prevents the previous engine's stages from
   *  lingering under the new tab. In "show all job types" mode every run stays visible, so
   *  the selection (still highlighted in the list) is preserved. */
  function setActiveEngine(engine) {
    if (!engine || engine === _activeEngine) return
    _activeEngine = engine
    directoryButton?.setEngine?.(engine)
    _updateEngineLabel()
    if (_sel.id && !_visibleNodes().some((n) => n.engine === _sel.engine && n.job_id === _sel.id)) {
      if (_sel.engine === 'namd') mdPanel?.deselectJob?.()
      _sel = { engine: null, id: null }
    }
    // ALWAYS re-render the master block on a tab switch, not only when the selection was cleared:
    // in "show all job types" mode the selection SURVIVES the switch, and the detail note is gated on
    // the active tab (oxDNA-only) — without this it would linger under another engine's panel.
    _renderMaster()
    _renderList()
  }
  showAllToggle?.addEventListener('change', () => {
    _showAllTypes = !!showAllToggle.checked
    _updateEngineLabel()
    _renderList()
  })

  // ── collapsible "Jobs" card (persisted per Dynamics tab) ───────────────────
  function _applyCollapsed(collapsed) {
    if (cardBody) cardBody.style.display = collapsed ? 'none' : ''
    if (cardArrow) cardArrow.classList.toggle('is-collapsed', collapsed)
  }
  let _collapsed = getSectionCollapsed('dynamics', 'simulate-jobs', false)
  _applyCollapsed(_collapsed)
  _updateEngineLabel()
  cardHeader?.addEventListener('click', () => {
    _collapsed = !_collapsed
    setSectionCollapsed('dynamics', 'simulate-jobs', _collapsed)
    _applyCollapsed(_collapsed)
  })

  function refresh() { return _fetch() }
  function selectJob(jobId) { return _select(jobId) }

  // Initial population is driven by the tab controller's authoritative initial
  // nadoc:left-tab-change event. Closed Simulations tabs do no disk/job scan.

  return { refresh, selectJob, setActiveEngine, getSelected: () => ({ ..._sel }),
    getJobDetails: id => _nodes.find(node => node.job_id === id) ?? null,
    getSelectedDetails: () => {
      const node = _selectedNode()
      return node ? { ..._sel, name: _rowCtx(_nodes).displayName(node, _nodes.indexOf(node)), createdAt: node.created_at } : null
    },
  }
}
