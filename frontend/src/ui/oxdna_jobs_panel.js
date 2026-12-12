import { oxdnaJobEditable, oxdnaTargetLabel, oxdnaRunControl, oxdnaSubmissionStatus, requirePreparedOxdnaJob } from './oxdna_job_workflow.js'
export { oxdnaJobEditable } from './oxdna_job_workflow.js'
import { syncWizardClusterSelection, paintClusterSelection } from './wizard_cluster_selection.js'
import { initOxdnaVisualizationOptions } from './oxdna_visualization_options.js'
import {umbrellaResultActions} from './oxdna_umbrella_results.js'
import { initThermalSelection } from './oxdna_thermal_selection.js'
import { isThermalRun, thermalRunNumbers } from './oxdna_thermal_job.js'
import { docKey } from '../shared/doc_id.js'
import { mergeCreatingJobs } from '../api/sim_job_creation.js'
import { store } from '../state/store.js'
import { gateStorageVisualization, storageUnavailable } from './job_storage.js'
/**
 * oxDNA relaxation jobs panel (Dynamics tab).
 *
 * Sibling of md_jobs_panel.js: launches and monitors a managed 3-stage oxDNA
 * coarse-grained relaxation on the CURRENTLY-LOADED design, shows a scrollable
 * jobs list filtered to that design, a stage timeline, per-stage health
 * readouts, and an "OxDNA display" toggle that deforms the NADOC model to the
 * job's last relaxed positions (oxdna_display.js).
 *
 * REST-poll based (no WebSocket) — an oxDNA relaxation is short and single-frame
 * compared to a NAMD trajectory, so a light poll while the panel is open is
 * enough.  oxDNA output is display state only; topology is never touched.
 *
 * Factory: initOxdnaJobsPanel({ oxdnaDisplay, getWorkspacePath }) — pulls API
 * via dynamic import of api/client.js (mirrors md_jobs_panel usage).
 */

import { initJobsPanelBase } from './jobs_panel_base.js'
import { resetControlsToDefaults } from './form_defaults.js'
import { showToast } from './toast.js'
import { selectionUpdatesVisualization } from './visualization_selection_policy.js'
import { createOxdnaJobSettings, continuationElementsSettings, relaxationElementsSettings, relaxationElementsSignature } from './oxdna_job_settings.js'
import { jobOutOfDate, ensureJobCurrent, restoreSubmittedDesign, jobStalenessTitle } from './job_staleness.js'
import { filterJobsForPart } from './md_jobs_panel.js'
import { isUndefinedSequenceError, showSequenceWarningModal } from './sequence_warning_modal.js'
import { initOxdnaTrajectoryPlayer, fieldAtFrame } from './oxdna_trajectory_player.js'
import { initOxdnaMetricsCard } from './oxdna_metrics_card.js'
import { DEFAULT_TORQUE_ARROW_SIZE, initOxdnaTorque } from './oxdna_torsion.js'
import { initOxdnaExportCard } from './oxdna_export_card.js'
import { showConfirm } from './primitives/confirm.js'
import { createModal } from './primitives/modal.js'
import { createContextMenu } from './primitives/context_menu.js'
import { createButton } from './primitives/button.js'
import { runExclusive } from './primitives/button_busy.js'
import { RUN_ACTION } from './job_run_control.js'
import { el } from './primitives/dom.js'
import { makeSpinner } from './job_status_symbol.js'
import { buildJobListModel, jobListSignature } from './jobs_panel_model.js'
import { renderJobList } from './jobs_panel_render.js'
import { formatJobTime } from '../scene/trajectory_range.js'
import { formatBytes } from './format_bytes.js'
import { initJobArchive } from './job_archive_action.js'
import { initOxdnaJobWizard } from './oxdna_job_wizard.js'
import { initClusterConnection } from './cluster_connection.js'
import { initClusterAvailability } from './cluster_availability.js'
import { initRunpodSetup } from './runpod_setup.js'
import { initRunpodStatus } from './runpod_status.js'
import { initRunpodGpuPicker } from './runpod_gpu_picker.js'
import { helixDisplayLabel } from './design_display_labels.js'
import { confirmNoConcurrentJob, confirmDiskSpaceOk } from './job_activity.js'
import { shouldTearDownDisplays, sidebarPanelVisible } from './display_tab_policy.js'
import * as api from '../api/client.js'

const POLL_MS = 1500

const _C = {
  ok:   '#5cb85c', warn: '#e0a800', err: '#d9534f',
  accent: '#4a9eff', dim: '#8a8a8a', text: '#d8d8d8',
}

const _STATUS_COLOR = {
  queued: _C.dim, preparing: _C.accent, running: _C.warn,
  completed: _C.ok, failed: _C.err, stopped: _C.dim,
}

const LAMMPS_DISPLAY_PHASE_LABELS = {
  'final-frame': 'Read and align final frame',
  'rmsf-analysis': 'Read, align, and analyze trajectory',
  'deviation-analysis': 'Compute mean deviation from design',
  'trajectory-download': 'Download trajectory frames',
  'trajectory-decode': 'Decode trajectory frames',
  'trajectory-data': 'Load trajectory frames',
  transform: 'Transform final coordinates',
  apply: 'Apply final structure',
}

/** Render one labelled, determinate progress bar per LAMMPS display subprocess. */
export function renderLammpsDisplayProgress(target, phases) {
  if (!target) return
  target.replaceChildren()
  for (const [phase, progress] of phases) {
    const row = document.createElement('div')
    row.dataset.lammpsDisplayPhase = phase
    row.style.marginTop = target.childElementCount ? '4px' : '0'
    const track = document.createElement('div')
    track.style.cssText = 'height:4px;background:#21262d;border-radius:3px;overflow:hidden'
    const fill = document.createElement('div')
    fill.style.cssText = 'height:100%;background:#4a9eff;transition:width .15s'
    const total = Number(progress.total) || 0
    const done = Math.max(0, Number(progress.done) || 0)
    fill.style.width = `${total ? Math.min(100, 100 * done / total) : 0}%`
    track.appendChild(fill)
    const label = document.createElement('div')
    label.style.cssText = 'margin-top:3px;color:#8b949e;font-size:10px'
    label.textContent = `${LAMMPS_DISPLAY_PHASE_LABELS[phase] || phase} · ${total ? `${Math.min(done, total)} of ${total}` : 'working…'}`
    row.append(track, label)
    target.appendChild(row)
  }
}

/** Pure: overall progress % string for a job + progress payload. */
export function formatProgress(job, progress) {
  const total = job?.stages?.length ?? 0
  const done = job?.stages?.filter(s => s.status === 'done').length ?? 0
  const frac = progress?.overall ?? (total ? done / total : 0)
  return { pct: Math.round(frac * 100), done, total }
}

// One oxDNA trajectory config is ~130 text bytes per nucleotide plus a 3-line header.
// MUST track backend/core/disk_guard.py's _OXDNA_CONF_BYTES_PER_NT / _HEADER_BYTES —
// this hint and the pre-launch disk forecast should quote the same number.
const OXDNA_CONF_BYTES_PER_NT = 130
const OXDNA_CONF_HEADER_BYTES = 80

/**
 * Pure: what a production run's trajectory will cost, given total steps, the
 * steps-per-frame (oxDNA's print_conf_interval) and the design's nucleotide count.
 * Returns { frames, bytes } — bytes is 0 when the nucleotide count is unknown, which
 * the caller renders as "size unknown" rather than a confident 0 B.
 */
export function trajectoryFrameEstimate(steps, stepsPerFrame, nNucleotides) {
  const s = Number(steps), spf = Number(stepsPerFrame), nt = Number(nNucleotides)
  if (!isFinite(s) || !isFinite(spf) || s <= 0 || spf < 1) return { frames: 0, bytes: 0 }
  const frames = Math.floor(s / spf)
  if (!isFinite(nt) || nt <= 0) return { frames, bytes: 0 }
  return { frames, bytes: frames * (nt * OXDNA_CONF_BYTES_PER_NT + OXDNA_CONF_HEADER_BYTES) }
}

/** Pure: human ETA from seconds ("45s" / "2m 30s" / "1h 5m"); '' when unknown. */
export function formatEta(seconds) {
  if (seconds == null || !isFinite(seconds) || seconds < 0) return ''
  const s = Math.round(seconds)
  if (s < 60) return `${s}s`
  const m = Math.floor(s / 60), rs = s % 60
  if (m < 60) return rs ? `${m}m ${rs}s` : `${m}m`
  const h = Math.floor(m / 60), rm = m % 60
  return rm ? `${h}h ${rm}m` : `${h}h`
}

/** Pure: the name to show for a job — prefer the loaded file name (design_source_path
 * stem) over design_name, which a "save as" can leave stale (e.g. 6hb_OxDNA_test
 * carrying "6hb_primitive"). */
export function jobDisplayName(job) {
  const src = job?.design_source_path
  if (src) {
    const base = String(src).split(/[\\/]/).pop() || src
    const stem = base.replace(/\.[^.]+$/, '')
    if (stem) return stem
  }
  return job?.design_name || 'design'
}

/** Pure: job_id → 1-based relax number over the ROOT (relaxation) jobs in `jobs`,
 *  numbered per design, oldest first.  Creation order — not list order — so an
 *  existing relaxation keeps its number when a newer one is started, the same rule
 *  `flattenJobTree` uses for the "Run N" child numbering. */
export function relaxIndexMap(jobs) {
  const list = jobs || []
  const ids = new Set(list.map(j => j?.job_id))
  const perDesign = new Map()
  const out = new Map()
  list.filter(j => j && !(j.parent_job_id && ids.has(j.parent_job_id)))
    .slice().sort((a, b) => (a.created_at || 0) - (b.created_at || 0))
    .forEach((j) => {
      const key = j.design_source_path || j.design_name || ''
      const n = (perDesign.get(key) || 0) + 1
      perDesign.set(key, n)
      out.set(j.job_id, n)
    })
  return out
}

/** Pure: list-row label for a root job — "relax 1", "relax 2", …  The design-file
 *  stem this used to show is identical on every row (one list = one design), so the
 *  run number is the only part that tells two relaxations apart; it also gives the
 *  "Run N" children something to hang off.  Falls back to the stem when the job has
 *  no number (not in the map it was built from). */
export function relaxRowLabel(job, relaxNo) {
  return relaxNo ? `relax ${relaxNo}` : jobDisplayName(job)
}

/** Pure: latest health sample of a job (or null). */
export function latestHealth(job) {
  const hs = job?.health_samples
  return hs && hs.length ? hs[hs.length - 1] : null
}

/** Pure: which health snapshot the cards should show. While a stage is RUNNING,
 *  the live snapshot from /progress (`progress.live_health`) ticks every poll;
 *  otherwise fall back to the last persisted end-of-stage sample. This is what
 *  stops the cards freezing mid-stage. */
export function healthForDisplay(job, progress) {
  if (job?.status === 'running' && progress && progress.live_health) {
    return progress.live_health
  }
  return latestHealth(job)
}

/** Pure: the detail status line text for a job — the begin/monitor/finish readout. */
export function detailStatusText(job, progress) {
  const { pct, done, total } = formatProgress(job, progress)
  if (job?.status === 'running') {
    const stageName = job.stages?.[job.current_stage_idx]?.name ?? '—'
    return `Running · ${done}/${total} stages · ${stageName} · ${pct}%`
  }
  return `${job?.status ?? 'unknown'} · ${done}/${total} stages`
}

const _STAGE_GLYPH = { done: '●', failed: '✗', running: '○', pending: '·' }

/** Pure: did the job fail at the job level OR in any stage? Drives the
 *  "View error log" button's visibility. */
export function jobHasFailure(job) {
  if (!job) return false
  return job.status === 'failed' || (job.stages || []).some(s => s.status === 'failed')
}

/** Pure: the identity+state fingerprint that decides whether the panel re-announces
 *  its selection (`nadoc:oxdna-job-selected`).  Listeners of that event do real work
 *  — the export card counts frames across the whole job lineage — so it must be
 *  EDGE-triggered, not fired on every 1.5 s poll re-render.  Empty string for "no
 *  job": a deselect always announces. */
export function jobSelectionSignature(job) {
  if (!job) return ''
  return `${job.job_id}|${job.status}|${(job.stages || []).map(s => s.status).join(',')}`
}

/** Pure: build the text shown in the error-log popup from the /error-log payload.
 *  Leads with a plain-language diagnosis for the most common failure — a CUDA run
 *  against a CPU-only binary — then the job error, then the raw oxDNA log. */
export function errorLogText(payload) {
  if (!payload) return 'No error details available.'
  const d = payload.diagnostics || {}
  const out = []
  // Targeted hint for the CUDA/CPU-binary mismatch.
  if (d.requested_backend === 'CUDA' && d.oxdna_bin && d.cuda_capable === false) {
    out.push(
      'DIAGNOSIS: this run requested the GPU (CUDA) backend, but the oxDNA binary ' +
      `in use is CPU-only:\n  ${d.oxdna_bin}\n` +
      'Build a CUDA-enabled oxDNA (terminal: `just oxdna-doctor --fix`, or the MD ' +
      'Engines panel), then start the run again. To run on CPU instead, pick the ' +
      'CPU backend.\n')
  }
  if (payload.error) out.push(`Error: ${payload.error}`)
  if (payload.stage) out.push(`Failed stage: ${payload.stage}`)
  if (d.oxdna_bin !== undefined) {
    out.push(`Binary: ${d.oxdna_bin || '(none resolved)'} · backend requested: ` +
      `${d.requested_backend || '?'} · CUDA-capable: ${d.cuda_capable ? 'yes' : 'no'}`)
  }
  if (payload.log_path) out.push(`Log: ${payload.log_path}`)
  out.push('\n— oxDNA output ' + '—'.repeat(28))
  out.push(payload.log || '(no log output)')
  return out.join('\n')
}

/** Pure: per-stage timeline chips (glyph + kind + status) for a job. */
export function stageChips(job) {
  return (job?.stages || []).map((s) => ({
    kind: s.kind,
    status: s.status,
    glyph: _STAGE_GLYPH[s.status] || '·',
  }))
}

/** Pure: production-stage state — 'none' | 'pending' | 'running' | 'done' | 'failed'.
 *  Reflects the LATEST production run (jobs can have several). */
export function productionState(job) {
  const prods = (job?.stages || []).filter(s => s.kind === 'production')
  const prod = prods.length ? prods[prods.length - 1] : null
  if (!prod) return 'none'
  if (prod.status === 'done')   return 'done'
  if (prod.status === 'failed') return 'failed'
  if (prod.status === 'running' || prod.status === 'pending') return prod.status
  return 'none'
}

/** Pure: how many production runs a job has (done or otherwise). */
export function productionRunCount(job) {
  return (job?.stages || []).filter(s => s.kind === 'production').length
}

/** Pure: latest SAMPLING-stage state — 'none'|'running'|'done'|'failed' — over
 *  production AND electric-field stages.  The flexibility map (RMSF) pools either,
 *  so its toggle is gated on this (not productionState, which is production-only). */
export function samplingState(job) {
  const ss = (job?.stages || []).filter(s => s.kind === 'production' || s.kind === 'field')
  const last = ss.length ? ss[ss.length - 1] : null
  if (!last) return 'none'
  if (last.status === 'done')   return 'done'
  if (last.status === 'failed') return 'failed'
  if (last.status === 'running' || last.status === 'pending') return 'running'
  return 'none'
}

/** Pure: does the job have any trajectory data to scrub (≥1 stage started)? */
export function hasTrajectory(job) {
  return (job?.stages || []).some(s => s.status === 'done' || s.status === 'running')
}

/** Pure: is the job in an in-progress state (a spinner should show)? */
export function jobIsActive(job) {
  return ['queued', 'preparing', 'running'].includes(job?.status)
}

/** Settings may change only before local execution or remote submission owns the job. */


/** Pure: is the job actively running a RELAXATION stage (mc/md_relax/equil)? */
export function isRelaxRunning(job) {
  return (job?.status === 'running' || (job?.status === 'queued' && job?.execution_target === 'alpine' && !!job?.slurm_job_id)) && !isProductionRunning(job)
}

/** Pure: is the job actively running its PRODUCTION stage? */
export function isProductionRunning(job) {
  return job?.status === 'running' && productionState(job) === 'running'
}

// Out-of-date detection + the roll-or-cancel guard are shared with the MD panel.
export { jobOutOfDate }

/** Pure: a job whose relaxation has completed can seed a NAMD run (Phase 2).
 *  A completed status means the relaxation (and any production) finished, so a
 *  relaxed last_conf exists to hand off to NAMD. */
export function seedReady(job) {
  return job?.status === 'completed'
}

/** Pure: one-line confidence readout for a flexibility-map result.
 *  `r` = the displayRmsf return ({ nFrames, confidence:{rel_error, preliminary}, running }).
 *  Shows frames pooled + statistical RMSF error %, and a "Preliminary" warning for
 *  short or still-running runs.  Returns { text, preliminary }. */
export function flexConfidenceText(r) {
  const c = r?.confidence || {}
  const frames = c.n_frames ?? r?.nFrames ?? 0
  const errTxt = c.rel_error != null ? ` · est. RMSF error ±${Math.round(c.rel_error * 100)}%` : ''
  let warn = ''
  if (c.preliminary) {
    warn = r?.running ? ' · ⚠ Preliminary — production still running'
                      : ' · ⚠ Preliminary — short run'
  }
  return { text: `${frames} frame${frames === 1 ? '' : 's'} pooled${errTxt}${warn}`, preliminary: !!c.preliminary }
}

/** Pure: a "Resuming from checkpoint" note when the current running stage was
 *  resumed from its own checkpoint — so the progress bar resetting to 0 (the
 *  resumed run measures itself 0→100%) isn't mistaken for a restart from scratch. */
export function resumeNote(job) {
  if (job?.status !== 'running') return ''
  const cur = job?.stages?.[job.current_stage_idx]
  return cur?.resumed ? 'Resuming from checkpoint' : ''
}

/** Resume only after execution began; preparation can fail with every stage pending. */
export function isResumable(job) {
  if (!['stopped', 'failed'].includes(job?.status)) return false
  // Older job summaries may omit stages; retain their status-based behavior.
  if (!Array.isArray(job.stages)) return true
  return job.current_stage_idx > 0 || job.stages.some(stage =>
    stage.started_at != null || stage.completed_steps > 0 || stage.resumed
    || ['running', 'done', 'failed'].includes(stage.status))
}

function canStartJob(job) {
  return job?.status === 'queued'
    || (['stopped', 'failed'].includes(job?.status) && !isResumable(job))
}

/** The interrupted stage owns its resume control: relaxation stages resume from
 *  Relax, while an interrupted production stage resumes from Full Sim. */
export function isProductionResumable(job) {
  if (!isResumable(job)) return false
  return job?.stages?.[job.current_stage_idx]?.kind === 'production'
}

export function isRelaxResumable(job) {
  return isResumable(job) && !isProductionResumable(job)
}

/** Pure: label for the start/resume button. A never-run `queued` job reads
 *  "Start"; an interrupted (`stopped`/`failed`) job reads "Resume". */
export function startButtonLabel(job) {
  return isResumable(job) ? '↻ Resume' : '▶ Start'
}

/** Pure: list/detail status label + color — derives "production ready" + production states. */
export function jobListStatus(job) {
  const ps = productionState(job)
  if (job?.status === 'queued' && job.error) return { label: 'submission failed — retry', color: _C.err }
  if (job?.status === 'completed' && ps === 'none') return { label: 'production ready', color: _C.accent }
  if (job?.status === 'running' && ps === 'running') return { label: 'production', color: _C.warn }
  if (job?.status === 'completed' && ps === 'done') return { label: 'production done', color: _C.ok }
  if (job?.status === 'failed' && ps === 'failed') return { label: 'production failed', color: _C.err }
  return { label: job?.status ?? 'unknown', color: _STATUS_COLOR[job?.status] || _C.dim }
}

// Job-tree flatten + descendant-cascade helpers now live in the shared job_tree.js
// (both panels render the same parent→child hierarchy). The canonical row/list
// model + renderer live in jobs_panel_model.js / jobs_panel_render.js (U3).
// IMPORT them (a bare `export … from` re-export does NOT create a local binding, so
// the delete handler's descendantIds() call threw ReferenceError → the cascade-delete
// silently did nothing), then re-export so existing importers/tests keep resolving them.
import { flattenJobTree, descendantIds } from './job_tree.js'
export { flattenJobTree, descendantIds }
export { makeSpinner } from './job_status_symbol.js'

/** Pure: the confirm-dialog copy for deleting a job.  A relaxed parent with
 *  field children warns that the children go too (cascade); a field child / a
 *  childless job gets a plain permanent-delete warning. */
export function deleteConfirmMessage(job, nChildren = 0) {
  const isChild = !!job?.parent_job_id
  if (nChildren > 0) {
    const s = nChildren === 1 ? '' : 's'
    if (isChild) {
      return { title: 'Delete field run + branches', confirmLabel: `Delete all (${nChildren + 1})`,
        message: `This field run has ${nChildren} electric-field run${s} chained off it.\n\n` +
          `Deleting it will permanently delete it AND all ${nChildren} field run${s}. This cannot be undone.` }
    }
    return { title: 'Delete relaxation + field runs', confirmLabel: `Delete all (${nChildren + 1})`,
      message: `This relaxed job has ${nChildren} electric-field run${s} branched from it.\n\n` +
        `Deleting it will permanently delete the relaxation AND all ${nChildren} field run${s}. This cannot be undone.` }
  }
  if (isChild) {
    return { title: 'Delete field run', confirmLabel: 'Delete',
      message: 'This electric-field run and its results will be permanently deleted. This cannot be undone.' }
  }
  return { title: 'Delete oxDNA job', confirmLabel: 'Delete',
    message: 'This oxDNA job and its results will be permanently deleted. This cannot be undone.' }
}

/** Pure: normalize a job's stored run conditions into the values the panel cards
 *  echo when the job is selected.  Reads `job.run_config` (surface / anchors /
 *  field / steps / bp-gate) plus the top-level backend/device/salt, falling back
 *  to the stage list for step counts and to `efield` for the field direction on
 *  jobs saved before run_config existed.  Returns:
 *    { advanced:{backend,device,salt,mcSteps,mdSteps,equilSteps,bpGate}|null,
 *      field:{field_pN,dir}|null, surface:{dir,offset_nm,stiff}|null,
 *      anchors:[…descriptors], prodSteps:number|null }
 *  `advanced` is null for an E-field/run child (it has no relaxation controls). */
export function runConfigForJob(job) {
  const rc = job?.run_config || {}
  const stages = job?.stages || []
  const stepOf = (kind) => {
    const s = stages.find(st => st.kind === kind)
    return s?.steps ?? null
  }
  const isChild = !!job?.parent_job_id
  const advanced = isChild ? null : {
    backend:    rc.backend ?? job?.backend ?? 'CUDA',
    device:     rc.device ?? job?.device ?? '0',
    salt:       rc.salt_concentration ?? job?.salt_concentration ?? null,
    mcSteps:    rc.mc_steps ?? stepOf('mc'),
    mdSteps:    rc.md_relax_steps ?? stepOf('md_relax'),
    equilSteps: rc.equil_steps ?? stepOf('equil'),
    bpGate:     rc.min_bp_retained ?? null,
  }
  // Field: prefer run_config.field; fall back to the efield record (older field
  // children stored {force_pN, dir} there before run_config existed).
  let field = rc.field ?? null
  const ef = job?.efield
  if (!field && ef && ef.force_pN != null && Array.isArray(ef.dir)) {
    field = { field_pN: ef.force_pN, dir: ef.dir }
  }
  return {
    advanced,
    field,
    surface:   rc.surface ?? null,
    surfaceStrands: rc.surface_strands ?? null,
    anchors:   rc.anchors ?? [],
    surfaceAnchors: rc.surface_anchors ?? [],
    prodSteps: rc.steps ?? stepOf('production') ?? null,
  }
}

/**
 * Pure: what a production run can do with the capture-strand card.
 *
 * Capture strands are TOPOLOGY, not a production-time force — the Phase-2 decision was
 * "build, not overlay": they are appended to the system before relaxation so the origami
 * can actually hybridise to them while it settles. A production run branches off an
 * already-relaxed parent by copying its topology/conf, so it can only ever INHERIT the
 * strands the parent was built with, and re-pin their attach-end traps. It cannot add
 * them to an origami-only structure.
 *
 * So the card's toggle means two different things depending on the parent, and silently
 * dropping it (what the run body used to do) is the worst of the three:
 *   'none'    — the user does not want capture strands.
 *   'inherit' — the parent carries `nBeads` capture beads; the run keeps them.
 *   'unbuilt' — the user wants them but this relaxation has none. The run must refuse
 *               and say so, not launch a strand-free run and flip the toggle off.
 *
 * @param {object} parentJob      the relaxed job the run branches from
 * @param {object|null} strandsSpec  the card's current surfaceStrandsSpec
 */
export function captureStrandRunPlan(parentJob, strandsSpec) {
  const built = ((parentJob?.run_config || {}).surface_strands || {}).built || {}
  const nBeads = Number(built.n_beads) || 0
  if (!strandsSpec?.enabled) return { mode: 'none', nBeads }
  if (nBeads > 0) return { mode: 'inherit', nBeads }
  return { mode: 'unbuilt', nBeads: 0 }
}

/** Pure: hover title for an E-field child sub-item (its field params). */
export function fieldChildTitle(job) {
  const e = job?.efield || {}
  const dir = Array.isArray(e.dir) ? e.dir.map(n => (+n).toFixed(2)).join(', ') : '—'
  const pN = e.force_pN != null ? e.force_pN : '?'
  const na = e.n_anchored != null ? e.n_anchored : '?'
  return `E-field ${pN} pN/nt · dir (${dir}) · ${na} anchored`
}

/** Pure: which extra elements a consolidated run added — anchors / hard surface /
 *  electric field.  Reads `run_config` (with an `efield` fallback for older field
 *  children that predate run_config). */
export function runElements(job) {
  const cfg = runConfigForJob(job)
  const field = !!cfg.field
  const surface = !!cfg.surface
  const anchors = (Array.isArray(cfg.anchors) && cfg.anchors.length > 0) ||
                  (Array.isArray(cfg.surfaceAnchors) && cfg.surfaceAnchors.length > 0) ||
                  (job?.efield?.n_anchored > 0)
  const surfaceDeposition = job?.run_config?.kind === 'surface_deposition'
  return { anchors, surface, field, surfaceDeposition }
}

/** Pure: bracketed indicator tags for a run's added elements. Surface-deposition
 *  protocol jobs use the more specific [SD] instead of the generic [H]. */
export function runIndicatorTags(job) {
  const el = runElements(job)
  return (el.anchors ? '[A]' : '')
    + (el.surfaceDeposition ? '[SD]' : (el.surface ? '[H]' : ''))
    + (el.field ? '[E]' : '')
}

/** Pure: all positional anchors enabled for a production continuation. Surface
 * deposition keeps its anchors in a separate card, but the run API accepts one
 * combined anchor list. Deduplicate in case the same base appears in both cards. */
export function productionRunAnchors(elements = {}) {
  const out = []
  const seen = new Set()
  for (const anchor of [...(elements.anchors || []), ...(elements.surfaceAnchors || [])]) {
    const key = JSON.stringify(anchor)
    if (!seen.has(key)) { seen.add(key); out.push(anchor) }
  }
  return out
}

/** Pure: list-row label for a run child — "Run N" plus its element indicators.
 *  No lightning-bolt icon: the [E] tag denotes the electric field instead. */
export function runRowLabel(job, index) {
  if (job.run_config?.torsion) return `Torque ${index}`
  const tags = runIndicatorTags(job)
  return `${job.run_config?.vmmc_melting ? 'VMMC Run' : isThermalRun(job) ? 'Tm Run' : 'Run'} ${index}${tags ? ' ' + tags : ''}`
}

/** Pure: hover title for a run child describing its added elements. */
export function runChildTitle(job) {
  if (job.run_config?.torsion) return 'Torque run'
  const el = runElements(job)
  if (el.field) return fieldChildTitle(job)
  const parts = []
  if (el.surfaceDeposition) parts.push('surface deposition')
  else if (el.surface) parts.push('hard surface')
  if (el.anchors) {
    const cfg = runConfigForJob(job)
    const n = job?.efield?.n_anchored || cfg.anchors?.length || cfg.surfaceAnchors?.length || 0
    parts.push(n ? `${n} anchored` : 'anchored')
  }
  return parts.length ? `Production run · ${parts.join(' · ')}` : 'Production run'
}

export function initOxdnaJobsPanel({ submodel = null, oxdnaDisplay = null, lammpsDisplay = null, getAnchorSelection = null, getWorkspacePath = null, flexScale = null, getRunElements = null, applyRunConfig = null, onTrajectoryField = null, oxdnaLive = null, getDesignLattice = null, getCurrentDesign = null, getCandoJob = null, getMrdnaJob = null, getMdJob = null, simGuard = null, torqueGizmo = null, getTorqueSelectionCenter = null, getTorqueDefaultCenter = null } = {}) {
  const panel   = document.getElementById('oxdna-jobs-panel')
  const heading = document.getElementById('oxdna-jobs-heading')
  const arrow   = document.getElementById('oxdna-jobs-arrow')
  const body    = document.getElementById('oxdna-jobs-body')
  // heading was removed (the tab names the engine); it's optional now — the collapse
  // base guards a null heading. Only panel + body are required to wire the panel.
  if (!panel || !body) return
  const torque = initOxdnaTorque({
    mount: document.getElementById('oxdna-torsion'), gizmo: torqueGizmo, getSelection: getAnchorSelection,
    getSelectionCenter: getTorqueSelectionCenter, getDefaultCenter: getTorqueDefaultCenter,
    onChange: _runElementsChanged,
  })
  const torqueEditable = job => !!job?.parent_job_id && oxdnaJobEditable(job)
    && (job.execution_target || 'local') === 'local' && job.run_config?.kind === 'run'
    && !job.run_config?.thermal_ramp && !job.run_config?.vmmc_melting

  const statusEl      = document.getElementById('oxdna-jobs-status')
  const newBtn        = document.getElementById('oxdna-jobs-new-btn')
  const runBtn        = document.getElementById('oxdna-jobs-run-btn')
  const depositionBtn = document.getElementById('oxdna-surface-deposition-run')
  const prodStatus    = document.getElementById('oxdna-jobs-prod-status')
  const autorefineBtn     = document.getElementById('oxdna-jobs-autorefine-btn')
  const autorefineStopBtn = document.getElementById('oxdna-jobs-autorefine-stop-btn')
  const autorefineStatus  = document.getElementById('oxdna-jobs-autorefine-status')
  const autorefineResult  = document.getElementById('oxdna-jobs-autorefine-result')
  const autorefineDevToggle = document.getElementById('oxdna-jobs-deviation-toggle')
  const autorefineDevStatus = document.getElementById('oxdna-jobs-deviation-status')
  const strainToggle  = document.getElementById('oxdna-jobs-strain-toggle')
  const strainStatus  = document.getElementById('oxdna-jobs-strain-status')
  const strainBar     = document.getElementById('oxdna-jobs-strain-bar')
  const strainMetricSel = document.getElementById('oxdna-jobs-strain-metric')
  const strainAggregationSel = document.getElementById('oxdna-jobs-strain-aggregation')
  const strainDsOnlyToggle = document.getElementById('oxdna-jobs-strain-dsdna-only')
  let _strainBusy = false
  let _autorefineRunning = false
  let _autorefineRunId = null
  let _autorefineFinalJobId = null    // the run's final oxDNA job (auto-selected on completion)
  let _autorefineLastAppliedPeriod = null  // last skip period applied live to the design
  let _autorefineCleanForDesign = false  // a run finished + design unchanged since (re-run guard)
  const _autorefineJobs = new Set()   // distinct job ids seen → live iteration count
  const _arJobIds = new Set()         // jobs created by autorefine → [AR] tag in the list (persists across runs)
  let _arSelectedJobId = null         // in-flight autorefine job auto-selected during the run
  let _arBase = '', _arColor = '#8b949e', _arSpin = 0, _arSpinTimer = null
  let _devBusy = false
  const exportBtn     = document.getElementById('oxdna-jobs-export-btn')
  const advToggle     = document.getElementById('oxdna-jobs-adv-toggle')
  const advArrow      = document.getElementById('oxdna-jobs-adv-arrow')
  const advBody       = document.getElementById('oxdna-jobs-adv-body')
  const backendSel    = document.getElementById('oxdna-jobs-backend')
  const deviceInput   = document.getElementById('oxdna-jobs-device')
  const saltInput     = document.getElementById('oxdna-jobs-salt')
  const mcStepsInput  = document.getElementById('oxdna-jobs-mc-steps')
  const mdStepsInput  = document.getElementById('oxdna-jobs-md-steps')
  const equilStepsInput = document.getElementById('oxdna-jobs-equil-steps')
  const bpGateInput   = document.getElementById('oxdna-jobs-bp-gate')
  const showAllToggle = document.getElementById('oxdna-jobs-show-all')
  const runTargetRadios = [...document.querySelectorAll('input[name="oxdna-run-target"]')]
  const targetPanes = {
    local: document.getElementById('oxdna-jobs-local-pane'),
    alpine: document.getElementById('oxdna-jobs-alpine-pane'),
    delta: document.getElementById('oxdna-jobs-delta-pane'),
    runpod: document.getElementById('oxdna-jobs-runpod-pane'),
  }
  const alpineConnectionMount = document.getElementById('oxdna-cluster-connection-mount')
  const alpineAvailabilityMount = document.getElementById('oxdna-jobs-alpine-availability')
  const runpodSetupMount = document.getElementById('oxdna-runpod-setup-mount')
  const runpodStatusMount = document.getElementById('oxdna-jobs-runpod-status')
  const runpodPickerMount = document.getElementById('oxdna-jobs-runpod-picker')

  // These are the same live controls used by NAMD's Clusters card. Alpine chips share
  // the backend session through `nadoc:cluster-state-change`; RunPod setup/preflight
  // writes the shared backend session used by both this card and the job wizard.
  const _deltaConnection = initClusterConnection({ mount: document.getElementById('oxdna-delta-connection-mount'), clusterName: 'delta' })
  const _clusterConnection = initClusterConnection({ mount: alpineConnectionMount })
  const _clusterAvailability = initClusterAvailability({
    mount: alpineAvailabilityMount,
    fetchAvailability: opts => api.getClusterAvailability?.(opts),
    getJobId: () => null,
  })
  const _runpodStatus = initRunpodStatus({ mount: runpodStatusMount })
  initRunpodSetup({
    mount: runpodSetupMount,
    onConnected: () => _runpodStatus.refresh(),
  })
  let _selectedRunpodGpu = null
  const _runpodPicker = initRunpodGpuPicker({
    mount: runpodPickerMount,
    fetchOptions: () => api.getRunpodGpuOptions?.(),
    onSelect: row => { _selectedRunpodGpu = row },
  })

  const _currentRunTarget = () => runTargetRadios.find(radio => radio.checked)?.value || 'local'
  let _previousRunTarget = null
  const _syncTargetPane = () => {
    const target = _currentRunTarget()
    for (const [name, pane] of Object.entries(targetPanes)) if (pane) pane.hidden = name !== target
    if (_previousRunTarget === 'runpod' && target !== 'runpod') {
      _selectedRunpodGpu = null
      _runpodPicker.clear()
    }
    if (target === 'delta') void _deltaConnection.refresh()
    if (target === 'alpine') void _clusterConnection.refresh()
    if (target === 'runpod') {
      void _runpodStatus.refresh()
      void _runpodStatus.refreshBilling()
    }
    _previousRunTarget = target
  }
  runTargetRadios.forEach(radio => radio.addEventListener('change', _syncTargetPane))
  _syncTargetPane()

  const listEl     = document.getElementById('oxdna-jobs-list')
  const detailEl   = document.getElementById('oxdna-jobs-detail')
  const detailStatus = document.getElementById('oxdna-jobs-detail-status')
  // Relax start/stop/resume is owned by the master run control; the detail Stop is kept
  // only for the PRODUCTION phase. Archive/Delete are consolidated into the section-level
  // #simulate-job-actions and dispatched here via archiveSelected/deleteSelected.
  const stopBtn    = document.getElementById('oxdna-jobs-stop-btn')
  const _archive   = initJobArchive({ api, kind: 'oxdna' })
  const errorEl    = document.getElementById('oxdna-jobs-detail-error')
  const errorLogBtn = document.getElementById('oxdna-jobs-errorlog-btn')
  const progressEl = document.getElementById('oxdna-jobs-progress')
  const timelineEl = document.getElementById('oxdna-jobs-timeline')
  const healthEl   = document.getElementById('oxdna-jobs-health')
  const displayToggle = document.getElementById('oxdna-jobs-display-toggle')
  const alignToggle   = document.getElementById('oxdna-jobs-align-toggle')
  const displayStatus = document.getElementById('oxdna-jobs-display-status')
  const flexToggle    = document.getElementById('oxdna-jobs-flex-toggle')
  const flexStatus    = document.getElementById('oxdna-jobs-flex-status')
  const flexBar       = document.getElementById('oxdna-jobs-flex-bar')
  const flexLegend    = document.getElementById('oxdna-jobs-flex-legend')
  const seedBtn       = document.getElementById('oxdna-jobs-seed-btn')
  const seedStatus    = document.getElementById('oxdna-jobs-seed-status')
  const trajToggle    = document.getElementById('oxdna-jobs-traj-toggle')
  let vizOptions = null
  const trajStatus    = document.getElementById('oxdna-jobs-traj-status')
  const thermalSelection = initThermalSelection({ stopTrajectory: () => _setTrajOff(), host: document.getElementById('oxdna-jobs-viz-body') })
  const trajLoadProgress = document.getElementById('oxdna-jobs-traj-load-progress')
  const trajControls  = document.getElementById('oxdna-jobs-traj-controls')
  const trajPlay      = document.getElementById('oxdna-jobs-traj-play')
  const trajPrev      = document.getElementById('oxdna-jobs-traj-prev')
  const trajNext      = document.getElementById('oxdna-jobs-traj-next')
  const trajSlider    = document.getElementById('oxdna-jobs-traj-slider')
  const trajMarkers   = document.getElementById('oxdna-jobs-traj-markers')
  const trajLabel     = document.getElementById('oxdna-jobs-traj-label')
  const heavyGranSel  = document.getElementById('oxdna-jobs-heavy-granularity')
  const heavyWarn     = document.getElementById('oxdna-jobs-heavy-warn')
  const vizOffRadio   = document.getElementById('oxdna-jobs-viz-off')

  // The OxDNA display / Flexibility / Deviation / Strain / Trajectory views are
  // mutually-exclusive radios in the "Visualizations & processing" card (they share one
  // bead overlay).  Keep the "Off" radio checked whenever no view is active, so the group
  // always shows a selection — including after a programmatic turn-off (job switch,
  // lost trajectory, live-mode takeover, design edit).
  function _syncVizOffRadio() {
    vizOptions?.sync()
    if (!vizOffRadio) return
    const anyOn = [displayToggle, flexToggle, trajToggle, autorefineDevToggle,
                   strainToggle].some(t => t?.checked)
    if (!anyOn) vizOffRadio.checked = true
  }

  // Atomistic/surface reconstruction detail (coarse=snap to downsampled bake /
  // fine=rebuild every frame). Applies to all three displays; only visible effect
  // when the scene is in an atomistic or surface representation.
  heavyGranSel?.addEventListener('change', () => {
    const g = heavyGranSel.value === 'fine' ? 'fine' : 'coarse'
    oxdnaDisplay?.setGranularity?.(g)
    if (heavyWarn) heavyWarn.style.display = g === 'fine' ? 'block' : 'none'
  })

  // ── State ──────────────────────────────────────────────────────────────────
  let _jobs       = []
  let _selectedId = null
  // LAMMPS-viz mode: a CPU-fallback (LAMMPS) run selected from the unified list is shown
  // in THIS same viz card, driven by the LAMMPS display controller. The oxDNA viz handlers
  // early-return in this mode; a parallel, self-contained set of LAMMPS handlers (bound to
  // the same radios) drive `lammpsDisplay`. Same oxDNA2 bead model → same viz applies.
  let _lammpsMode = false
  let _lammpsNode = null
  let _progress   = null
  let _listSig    = null   // last-rendered list signature (avoids spinner-restart churn)
  const _legend   = { el: null }   // status-symbol legend, inserted once after the list
  let _advOpen    = false
  let _available  = false
  let _launching  = false
  let _seeding    = false
  let _flexBusy   = false
  let _trajBusy   = false
  // The job the frames currently on screen were loaded from. Not the same thing as
  // `_selectedId`: deselecting a row leaves the trajectory up with nothing selected, and
  // the "Unload trajectory?" prompt must key off the OWNER of the frames, not the selection.
  let _trajJobId  = null
  let _lastFrameIndex = null   // last live frame the relaxed display was refreshed to
  let _displayRequest = 0
  let _displayLoading = false
  let _displayBaseText = ''    // base display-status text (countdown appended while running)
  let _displayBaseColor = _C.ok

  // ── Autorefine skips/loops (square-lattice self-consistency tuning loop) ────────
  const _SPIN = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
  function _renderArStatus() {
    if (!autorefineStatus) return
    const prefix = _autorefineRunning ? _SPIN[_arSpin % _SPIN.length] + ' ' : ''
    autorefineStatus.textContent = prefix + (_arBase || '')
    autorefineStatus.style.color = _arColor
  }
  function _setAutorefineStatus(msg, color, spinning = false) {
    _arBase = msg || ''; _arColor = color || '#8b949e'
    if (spinning && !_arSpinTimer) {
      _arSpinTimer = setInterval(() => { _arSpin++; _renderArStatus() }, 120)
    } else if (!spinning && _arSpinTimer) {
      clearInterval(_arSpinTimer); _arSpinTimer = null
    }
    _renderArStatus()
  }
  function _updateAutorefineButton() {
    if (!autorefineBtn) return
    const lattice = getDesignLattice?.()
    const ok = lattice === 'SQUARE' && !_autorefineRunning && _available
    autorefineBtn.disabled = !ok
    autorefineBtn.style.cursor = ok ? 'pointer' : 'not-allowed'
    autorefineBtn.style.background = ok ? '#3a2a12' : '#2a1f12'
    autorefineBtn.style.color = ok ? '#e3b341' : '#484f58'
    autorefineBtn.style.borderColor = ok ? '#bb8009' : '#30363d'
    autorefineBtn.title = (lattice && lattice !== 'SQUARE')
      ? 'Autorefine currently supports SQUARE lattice designs only (curved/twisted '
        + 'designs and other lattices are planned).'
      : 'Autorefine skips/loops: iteratively tune the design\'s skip/loop placement, '
        + 'relaxing in oxDNA each round, until the simulated time-averaged structure '
        + 'matches the geometry your design depicts. Reports a before-vs-after deviation score.'
    if (autorefineStopBtn) {
      autorefineStopBtn.style.display = _autorefineRunning ? 'block' : 'none'
      if (_autorefineRunning) autorefineStopBtn.disabled = false
    }
  }
  const _fmtTwist = v => (v == null ? '—' : `${Number(v).toFixed(1)}°`)
  const _fmtNm    = v => (v == null ? '—' : `${Number(v).toFixed(2)} nm`)
  const _fmtHelix = id => helixDisplayLabel(getCurrentDesign?.(), id)
  const _SUBSTAGE = { mc: 'relaxing', md_relax: 'relaxing', equil: 'equilibrating',
                      production: 'producing' }
  function _iterRow(it) {
    const badge = it.early_reject ? '<span style="color:#f0883e">rejected (early)</span>'
      : it.status === 'met' ? '<span style="color:#3fb950">accepted ✓</span>'
      : it.status === 'unmet' ? '<span style="color:#f0883e">rejected</span>'
      : `<span style="color:#6e7681">${it.status || '—'}</span>`
    return `<div style="display:flex;justify-content:space-between;gap:8px;color:#8b949e">`
      + `<span>period ${it.period} → ${_fmtTwist(it.twist_residual_deg)}</span>${badge}</div>`
  }
  // Fine-tune summary: edits kept + the worst-local-deviation before→after they achieved.
  function _finetuneBlock(ft) {
    if (!ft) return ''
    const kept = ft.edits_kept || []
    const rows = kept.map(e =>
      `<div style="color:#c9d1d9">• ${e.op} helix ${_fmtHelix(e.helix_id)} bp${e.bp_index} → dev ${_fmtNm(e.dev_max)}, twist ${_fmtTwist(e.twist)}</div>`).join('')
    const b = ft.before || {}, a = ft.after || {}
    return `<div style="margin-top:4px;border-top:1px solid #21262d;padding-top:3px">`
      + `<div style="color:#6e7681;margin-bottom:2px">Fine-tune — ${kept.length} of ${ft.n_candidates ?? 0} `
      + `hotspot edit${kept.length === 1 ? '' : 's'} kept</div>`
      + `<div style="color:#8b949e">Worst local deviation ${_fmtNm(b.dev_max)} → `
      + `<span style="color:#3fb950">${_fmtNm(a.dev_max)}</span></div>`
      + (rows || '<div style="color:#6e7681">no edit improved the structure — left as uniform</div>')
      + `</div>`
  }
  function _renderAutorefineResult(res) {
    if (!autorefineResult || !res) return
    const b = res.before || {}, a = res.after || {}
    const row = (label, before, after, hi) => `<tr${hi ? ' style="font-weight:600"' : ''}>`
      + `<td style="padding:1px 6px;color:#8b949e">${label}</td>`
      + `<td style="padding:1px 6px;text-align:right;color:#f0883e">${before}</td>`
      + `<td style="padding:1px 6px;text-align:right;color:#3fb950">${after}</td></tr>`
    const twist = (hi) => row('Global twist deviation', _fmtTwist(b.twist_residual_deg), _fmtTwist(a.twist_residual_deg), hi)
    const dev   = (hi) => row('Deviation from design', _fmtNm(b.rmsd_nm), _fmtNm(a.rmsd_nm), hi)
    // Plain square lattice (no bend/twist) headlines global twist; otherwise RMSD.
    const headline = res.primary_metric === 'global_twist_deg' ? twist(true) + dev(false)
                                                               : dev(true) + twist(false)
    const iters = (res.iterations || []).map(_iterRow).join('')
    autorefineResult.innerHTML = `
      <div style="font-size:var(--text-xs);border:1px solid #30363d;border-radius:3px;padding:5px;background:#0d1117">
        <div style="color:#e3b341;font-weight:600;margin-bottom:3px">Autorefine — before vs after</div>
        <table style="width:100%;border-collapse:collapse;font-size:var(--text-xs)">
          <tr style="color:#6e7681"><td></td><td style="text-align:right">Before</td><td style="text-align:right">After</td></tr>
          ${headline}
          <tr><td style="padding:1px 6px;color:#8b949e">Skip period (bp)</td>
              <td style="padding:1px 6px;text-align:right;color:#6e7681">—</td>
              <td style="padding:1px 6px;text-align:right;color:#c9d1d9">${res.converged_period ?? '—'}</td></tr>
        </table>
        ${iters ? `<div style="margin-top:4px;border-top:1px solid #21262d;padding-top:3px">`
          + `<div style="color:#6e7681;margin-bottom:2px">Iterations tried</div>${iters}</div>` : ''}
        ${_finetuneBlock(res.finetune)}
        <div style="color:#6e7681;margin-top:3px">${
          res.status === 'met' ? 'Converged: simulated structure matches the design within tolerance.'
          : res.status === 'stopped' ? 'Stopped — showing the best result reached so far.'
          : 'Best achieved (did not fully converge within the iteration budget).'}</div>
      </div>`
  }
  // Apply a period's skips to the design LIVE (deduped), so the user watches the skips
  // move each iteration and can stop early if they dislike the automated placement.
  async function _maybeApplyPeriod(runId, period) {
    if (period == null || period === _autorefineLastAppliedPeriod) return
    const applied = await api.applyAutorefineSkips(runId, period)
    if (applied) {
      api.syncDesignResponse(applied)   // editor + Feature Log update (fires design-changed)
      _autorefineLastAppliedPeriod = period
    }
  }
  function _pollAutorefine(id) {
    const tick = async () => {
      const s = await api.getAutorefine(id)
      if (!s) {
        _autorefineRunning = false
        _setAutorefineStatus('Status unavailable: ' + (api.lastErrorMessage?.() || 'error'), '#f85149')
        _updateAutorefineButton(); return
      }
      if (s.state === 'running') {
        const ev = s.last_event || {}
        // Live sub-stage from the in-flight job (relaxing / producing); iteration count
        // = distinct jobs the run has spawned so far.
        let sub = s.phase === 'before' ? 'baseline' : 'working'
        if (s.current_job_id) {
          _autorefineJobs.add(s.current_job_id)
          _arJobIds.add(s.current_job_id)         // tag it [AR] in the job list
          const job = await api.getOxdnaJob(s.current_job_id).catch(() => null)
          const run = (job?.stages || []).find(st => st.status === 'running')
          if (run) sub = _SUBSTAGE[run.kind] || run.kind
          // Select the in-flight autorefine job as soon as it appears (and follow each
          // new iteration's job) so the user watches the active run in the list.
          if (s.current_job_id !== _arSelectedJobId) {
            _arSelectedJobId = s.current_job_id
            await _fetchJobs()
            if (_jobs.some(j => j.job_id === s.current_job_id)) await _selectJob(s.current_job_id)
          }
        }
        const iter = _autorefineJobs.size
        if (s.phase === 'finetune') {
          // Fine-tune pass: report the greedy edit search (hotspots found, each add/remove
          // kept or reverted).  The exact pattern lands on the design at completion.
          let t = 'Fine-tuning'
          if (ev.ft_phase === 'candidates') t += ` · ${ev.n ?? 0} hotspot${ev.n === 1 ? '' : 's'} found`
          else if (ev.ft_phase === 'edit')
            t += ` · edit ${(ev.i ?? 0) + 1}: ${ev.op} helix ${_fmtHelix(ev.helix_id)} bp${ev.bp_index}`
              + ` — ${ev.accepted ? '✓ kept' : '✗ reverted'} (dev ${_fmtNm(ev.dev_max)})`
          else t += ' · measuring'
          _setAutorefineStatus(`${t} · ${sub}…`, '#e3b341', true)
        } else {
          let last = ''
          if (s.phase === 'iteration')
            last = `  ·  last: period ${ev.period} → ${_fmtTwist(ev.steering?.bundle_twist_residual_deg)}`
              + (ev.early_reject ? ' (rejected early)' : '')
          _setAutorefineStatus(`Autorefine · iteration ${iter} · ${sub}…${last}`, '#e3b341', true)
          // Land THIS iteration's (uniform) skip pattern on the design so the user sees it move.
          await _maybeApplyPeriod(id, s.current_period)
        }
        setTimeout(tick, 3000)
      } else if (s.state === 'done' || s.state === 'stopped') {
        _autorefineRunning = false; _autorefineRunId = null
        const finalJob = s.current_job_id || null
        const period = s.result?.converged_period
        _setAutorefineStatus(s.state === 'stopped' ? '■ Autorefine stopped.' : '✓ Autorefine complete.',
                             s.state === 'stopped' ? '#f0883e' : '#3fb950')
        _renderAutorefineResult(s.result)
        // Ensure the final converged pattern is on the design (a revertable/seekable feature-log
        // entry).  A fine-tuned/regional run has an EXPLICIT non-uniform pattern → apply it with
        // no period (the backend lays converged_skips verbatim); a plain uniform run applies the
        // converged period (per-iteration applies usually landed it already).
        const placement = s.result?.placement
        if (placement === 'finetuned' || placement === 'regional') {
          const applied = await api.applyAutorefineSkips(id)   // no period → explicit pattern
          if (applied) {
            api.syncDesignResponse(applied)
            showToast(`Autorefine ${placement} skips applied — see the Feature Log`, 'ok')
          }
        } else if (period != null) {
          await _maybeApplyPeriod(id, period)
          showToast(`Autorefine skips applied (period ${period} bp) — see the Feature Log`, 'ok')
        }
        // Set AFTER the apply's design-changed event (which clears these) so they persist.
        _autorefineFinalJobId = finalJob
        _autorefineCleanForDesign = true
        await _fetchJobs()                     // the run's jobs are now listed…
        if (finalJob && _jobs.some(j => j.job_id === finalJob))
          await _selectJob(finalJob)           // …select the final one → deviation unlocks
        _updateAutorefineButton(); _updateButtons(_selectedJob())
      } else {
        _autorefineRunning = false; _autorefineRunId = null
        _setAutorefineStatus('✕ Autorefine error: ' + (s.error || 'unknown'), '#f85149')
        _updateAutorefineButton()
      }
    }
    tick()
  }
  autorefineBtn?.addEventListener('click', async () => {
    if (autorefineBtn.disabled || _autorefineRunning) return
    if (getDesignLattice?.() !== 'SQUARE') {
      _setAutorefineStatus('Square-lattice designs only for now.', '#f85149'); return
    }
    // If a run already finished on this exact design (nothing edited since), make the
    // user confirm a redundant re-run.
    if (_autorefineCleanForDesign) {
      if (!confirm('You already autorefined this design and nothing has changed since. '
                 + 'Running again will repeat the same simulations. Run anyway?')) return
    } else if (!confirm('Autorefine runs many oxDNA simulations (a relax + production each round) '
               + 'and can take a long time. Start now?')) return
    _autorefineRunning = true
    _autorefineJobs.clear()
    _arSelectedJobId = null
    _autorefineLastAppliedPeriod = null
    _updateAutorefineButton()
    if (autorefineResult) autorefineResult.innerHTML = ''
    _setAutorefineStatus('Starting autorefine…', '#e3b341', true)
    const r = await api.startAutorefine({
      backend: backendSel?.value || 'CUDA',
      device: deviceInput?.value || '0',
      salt_concentration: parseFloat(saltInput?.value || '0.5'),
      design_source_path: _currentPartPath(),   // so the run's jobs list with this design
      // fine-tune (gentle global + local skip edits) is the standard autorefine now —
      // always on (the route defaults finetune=True).
    })
    if (!r || !r.autorefine_id) {
      _autorefineRunning = false
      _setAutorefineStatus('Failed to start: ' + (api.lastErrorMessage?.() || 'error'), '#f85149')
      _updateAutorefineButton(); return
    }
    _autorefineRunId = r.autorefine_id
    _updateAutorefineButton()        // reveal the Stop button
    _pollAutorefine(r.autorefine_id)
  })
  autorefineStopBtn?.addEventListener('click', async () => {
    if (!_autorefineRunId) return
    autorefineStopBtn.disabled = true
    _setAutorefineStatus('Stopping autorefine…', '#f0883e', true)
    await api.stopAutorefine(_autorefineRunId)   // poll loop transitions to stopped
  })

  // ── Deviation map toggle (mean structure of the latest autorefine, coloured by
  //    per-base deviation from design) — enabled only after a run completes. ────────
  // Deviation map is a per-JOB display (like the flexibility map): the selected job's
  // production mean structure recoloured by per-base deviation from its design.  Gated
  // (in _updateButtons, mirroring the flex toggle) on the selected job having sampling.
  function _setDevStatus(text, color = '#8b949e') {
    if (autorefineDevStatus) { autorefineDevStatus.textContent = text || ''; autorefineDevStatus.style.color = color }
  }
  function _setDeviationOff() {
    _devAbort?.abort()
    _devAbort = null
    _devBusy = false
    if (oxdnaDisplay?.mode() === 'deviation') oxdnaDisplay.stopAndRestore()
    if (autorefineDevToggle) autorefineDevToggle.checked = false
    _flexScale.hide()
    _setDevStatus('')
    _syncVizOffRadio()
    _updateButtons(_selectedJob())
  }
  let _devAbort = null
  async function _refreshDeviation() {
    if (!_selectedId) return
    _devAbort?.abort()
    const abort = new AbortController()
    _devAbort = abort
    _devBusy = true; _updateButtons(_selectedJob())
    _setDevStatus('Loading deviation map…')
    const resp = await api.getOxdnaDeviation(_selectedId,
      { align: alignToggle ? alignToggle.checked : true, signal: abort.signal })
    if (abort.signal.aborted) return
    if (_devAbort === abort) _devAbort = null
    _devBusy = false; _updateButtons(_selectedJob())
    if (!resp || !resp.ready) {
      if (autorefineDevToggle) autorefineDevToggle.checked = false
      _setDevStatus('Deviation map unavailable: ' + (resp?.reason || api.lastErrorMessage?.() || 'not ready'), '#f85149')
      return
    }
    const r = oxdnaDisplay?.displayDeviation(resp)
    if (!r?.ok) {
      if (autorefineDevToggle) autorefineDevToggle.checked = false
      _setDevStatus('Could not render deviation map (' + (r?.reason || 'error') + ')', '#f85149')
      return
    }
    _setDevStatus(`Mean vs design — deviation ${_fmtNm(r.min)} (green) → ${_fmtNm(r.max)} (red), `
      + `mean ${_fmtNm(r.mean)}, ${r.nFrames ?? '?'} frames`, '#3fb950')
    _flexScale.show({ title: 'Deviation (nm)', min: r.min, max: r.max, mapType: 'deviation',
      onRecolor: (lo, hi, cmap) => oxdnaDisplay?.recolorDeviation?.(lo, hi, cmap) })
    _updateButtons(_selectedJob())
  }
  autorefineDevToggle?.addEventListener('change', async () => {
    if (_lammpsMode) { _lammpsViz('deviation'); return }
    if (autorefineDevToggle.checked) {
      if (!_selectedId) { autorefineDevToggle.checked = false; showToast('Select an oxDNA job first', 'warn'); _syncVizOffRadio(); return }
      oxdnaLive?.stop()                 // mutually exclusive with relaxed / flex / trajectory / live
      // Tear down by ACTIVE mode (radios already cleared the peer checkboxes).
      if (oxdnaDisplay?.mode() === 'relaxed') _setDisplayOff()
      if (oxdnaDisplay?.mode() === 'rmsf') _setFlexOff()
      if (oxdnaDisplay?.mode() === 'trajectory') _setTrajOff()
      if (oxdnaDisplay?.mode() === 'strain') _setStrainOff()
      await _refreshDeviation()
    } else {
      _setDeviationOff()
    }
  })

  // ── Strain map toggle (mean structure false-coloured by SIGNED local strain) ──────
  // Same per-JOB gate as the flexibility/deviation maps (the selected job must have a
  // production or field run).  Two metrics, chosen by the sibling <select>: backbone
  // FENE bond stretch, or Watson–Crick base-pair stretch.  Values are dimensionless
  // (Δ/L0) and shown as a percentage; the diverging ramp puts 0 (relaxed) at its middle.
  function _setStrainStatus(text, color = '#8b949e') {
    if (strainStatus) { strainStatus.textContent = text || ''; strainStatus.style.color = color }
  }
  // Same indeterminate-stripe treatment the flexibility map uses.  The strain map pays a
  // trajectory walk (tens of seconds cold on a large design, sub-second warm), which is
  // well past the point where a silent panel reads as "nothing happened" — and below the
  // global "Working…" popup's 5 s threshold on a warm cache, so a targeted in-panel bar is
  // the right surface (see memory/feedback_busy_popup_threshold.md).
  function _setStrainBar(state) {
    // state: 'computing' (indeterminate stripe) | 'done' | 'off'
    if (!strainBar) return
    if (state === 'computing') {
      strainBar.style.display = ''
      strainBar.innerHTML =
        `<div style="position:relative;height:6px;border-radius:4px;overflow:hidden;background:#222">` +
        `<div style="position:absolute;top:0;height:100%;width:35%;background:${_C.accent};` +
        `animation:gromacs-indeterminate 1.1s linear infinite"></div></div>`
    } else if (state === 'done') {
      strainBar.style.display = ''
      strainBar.innerHTML = `<span style="color:${_C.ok};font-size:11px">✓ Strain map ready</span>`
    } else {
      strainBar.style.display = 'none'
      strainBar.innerHTML = ''
    }
  }
  const _fmtPct = (v) => (Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${(v * 100).toFixed(1)}%` : '—')
  // Last displayStrain() result, so the ssDNA filter can re-render the status + legend from
  // cache without re-fetching (only `min`/`max`/`n` change when it flips).
  let _strainLast = null
  function _renderStrainResult() {
    const r = _strainLast
    if (!r) return
    const dsOnly = !!strainDsOnlyToggle?.checked
    const what = (r.aggregation === 'peak' ? 'Sampled peak · ' : 'Time mean · ') + (r.metric === 'wc' ? 'WC pair stretch' : 'Backbone stretch')
      + (dsOnly ? ' (dsDNA only)' : '')
    // The colour scale is the ROBUST symmetric range, which is NOT the data range when some
    // pairs are melted — report both, or the legend and the quoted extremes silently disagree.
    const clipped = Math.abs(r.dataMax) > r.max * 1.001 || Math.abs(r.dataMin) > r.max * 1.001
    // Bond samples thrown out as outside the FENE window are a trajectory-reconstruction
    // artifact, not physics — but a map built mostly from discarded samples is weak
    // evidence, so say so rather than presenting it with the same confidence.
    const rej = r.rejectedFraction || 0
    const torn = r.framesTorn || 0
    const repaired = r.framesRepaired || 0
    const rejNote = (rej > 0.005 ? ` · ${(rej * 100).toFixed(1)}% of bond samples discarded` : '')
      + (torn ? ` · ${torn} frame${torn === 1 ? '' : 's'} skipped (invalid backbone reconstruction)` : '')
      + (repaired ? ` · ${repaired} frames recovered with covalent-chain unwrapping` : '')
    // `n` = coloured bases; `nMoved` = bases deformed to the simulated mean.  They differ by
    // the unmeasured/ssDNA ones, which move with the structure but take no colour — worth
    // stating, or "1023 bases" on a 16168-bead model reads like most of it was dropped.
    const moved = (r.nMoved && r.nMoved !== r.n) ? ` (${r.nMoved} moved)` : ''
    _setStrainStatus(`${what} — scale ${_fmtPct(r.min)} (blue) → ${_fmtPct(r.max)} (red), `
      + `mean ${_fmtPct(r.mean)}, range ${_fmtPct(r.dataMin)}…${_fmtPct(r.dataMax)}`
      + `${clipped ? ' (outliers clipped)' : ''}, ${r.n} bases coloured${moved}, `
      + `${r.nFrames ?? '?'} sampled frames${r.aggregation === 'peak' ? ' · peaks may occur at different times; mean geometry' : ''}${rejNote}`,
      (rej > 0.05 || torn > (r.nFrames || 0)) ? _C.warn : '#3fb950')
    // Bounds are the SYMMETRIC range the controller coloured with, so the legend's
    // midpoint is exactly 0 = relaxed.  Recolour keeps whatever the user drags to.
    _flexScale.show({
      title: (r.metric === 'wc' ? 'WC strain (Δ/r₀)' : 'Backbone strain (Δ/r₀)')
        + (r.aggregation === 'peak' ? ' · sampled peak' : ' · mean') + (dsOnly ? ' · dsDNA' : ''),
      min: r.min, max: r.max, mapType: 'strain',
      onRecolor: (lo, hi, cmap) => oxdnaDisplay?.recolorStrain?.(lo, hi, cmap) })
  }
  function _setStrainOff() {
    _strainAbort?.abort()
    _strainAbort = null
    _strainBusy = false
    if (oxdnaDisplay?.mode() === 'strain') oxdnaDisplay.stopAndRestore()
    if (strainToggle) strainToggle.checked = false
    _strainLast = null
    _flexScale.hide()
    _setStrainBar('off')
    _setStrainStatus('')
    _syncVizOffRadio()
    _updateButtons(_selectedJob())
  }
  let _strainAbort = null
  async function _refreshStrain() {
    if (!_selectedId) return
    _strainAbort?.abort()
    const abort = new AbortController()
    _strainAbort = abort
    _strainBusy = true; _updateButtons(_selectedJob())
    const metric = strainMetricSel?.value === 'wc' ? 'wc' : 'backbone'
    _setStrainBar('computing')
    _setStrainStatus(metric === 'wc'
      ? 'Measuring Watson–Crick pair stretch over the trajectory…'
      : 'Measuring backbone bond strain over the trajectory…', _C.accent)
    const aggregation = strainAggregationSel?.value === 'auto' || !strainAggregationSel?.value
      ? (_selectedJob()?.run_config?.torsion ? 'peak' : 'mean') : strainAggregationSel.value
    const resp = await api.getOxdnaStrain(_selectedId,
      { align: alignToggle ? alignToggle.checked : true, metric, aggregation, signal: abort.signal })
    if (abort.signal.aborted) return
    if (_strainAbort === abort) _strainAbort = null
    _strainBusy = false; _updateButtons(_selectedJob())
    if (!resp || !resp.ready) {
      if (strainToggle) strainToggle.checked = false
      _setStrainBar('off')
      _setStrainStatus('Strain map unavailable: ' + (resp?.reason || api.lastErrorMessage?.() || 'not ready'), '#f85149')
      _syncVizOffRadio()
      return
    }
    const r = oxdnaDisplay?.displayStrain(resp)
    if (!r?.ok) {
      if (strainToggle) strainToggle.checked = false
      _setStrainBar('off')
      _setStrainStatus('Could not render strain map (' + (r?.reason || 'error') + ')', '#f85149')
      _syncVizOffRadio()
      return
    }
    _setStrainBar('done')
    _strainLast = r
    _renderStrainResult()
    _updateButtons(_selectedJob())
  }
  strainToggle?.addEventListener('change', async () => {
    if (_lammpsMode) return   // LAMMPS runs have no strain endpoint — radio stays disabled
    if (strainToggle.checked) {
      if (!_selectedId) { strainToggle.checked = false; showToast('Select an oxDNA job first', 'warn'); _syncVizOffRadio(); return }
      oxdnaLive?.stop()                 // mutually exclusive with relaxed / flex / deviation / traj / live
      if (oxdnaDisplay?.mode() === 'relaxed') _setDisplayOff()
      if (oxdnaDisplay?.mode() === 'rmsf') _setFlexOff()
      if (oxdnaDisplay?.mode() === 'trajectory') _setTrajOff()
      if (oxdnaDisplay?.mode() === 'deviation') _setDeviationOff()
      await _refreshStrain()
    } else {
      _setStrainOff()
    }
  })

  // Switching metric while the map is up re-fetches it in place (backbone ⇄ WC).
  strainAggregationSel?.addEventListener('change', async () => {
    if (strainToggle?.checked) await _refreshStrain()
  })
  strainMetricSel?.addEventListener('change', async () => {
    if (strainToggle?.checked) await _refreshStrain()
  })
  // The ssDNA filter is a pure DISPLAY choice over the payload we already hold — recolour
  // from cache instead of re-walking the trajectory.  Positions never change: excluded
  // bases keep riding at their simulated coordinates, they just lose their colour.
  strainDsOnlyToggle?.addEventListener('change', () => {
    const r = oxdnaDisplay?.setStrainDsdnaOnly?.(!!strainDsOnlyToggle.checked)
    if (!r || !_strainLast) return     // map not active — the flag applies on next display
    // r carries the new bounds AND the new mean/data-range for the coloured population.
    Object.assign(_strainLast, r)
    _renderStrainResult()
  })
  // Trajectory status: base summary text, OR a "building…" / "preparing playback…"
  // overlay while a heavy reconstruction is in flight (declared here, before the player
  // init below, because the player's onBeforePlay callback reads _trajPrep).
  let _trajBaseText = '', _trajBaseColor = _C.ok, _heavyBuildKind = null, _trajPrep = null
  let _flexBaseText = '', _flexBaseColor = _C.dim
  // Composite-trajectory stage list (each {name, kind, n_frames, field}) — lets the
  // E-field arrow follow whichever run in a chain is on screen as the user scrubs.
  // _lastTrajField tracks the last-applied field so a seek only re-aims the arrow at
  // a stage boundary, not every frame.
  let _trajStages = [], _lastTrajField
  const _applyTrajField = (i) => {
    const f = fieldAtFrame(_trajStages, i)
    if (f === _lastTrajField) return
    _lastTrajField = f
    onTrajectoryField?.(f)
  }

  // Trajectory player (play/pause + scrub slider); seeks drive the display frame.
  // The initial load joins heavy-frame preparation before advertising a ready Play.
  const trajPlayer = initOxdnaTrajectoryPlayer({
    playBtn: trajPlay, slider: trajSlider, markersEl: trajMarkers, label: trajLabel,
    loadProgressEl: trajLoadProgress,
    prevBtn: trajPrev, nextBtn: trajNext,
    frameDuration: () => oxdnaDisplay?.smoothFrameDuration?.(),
    interpolationToggle: document.getElementById('oxdna-jobs-traj-interpolate'),
    preparationKey: () => `${oxdnaDisplay?.trajectoryPreparationKey?.()}|${_lammpsMode}`,
    previewReady: () => !_lammpsMode && !!oxdnaDisplay?.hasInteractivePreview?.(),
    onPreview: i => { const shown = oxdnaDisplay?.showTrajectoryPreview?.(i); if (shown) _applyTrajField(Math.floor(i)); return shown },
    onBeforeSeek: i => _lammpsMode ? true : oxdnaDisplay?.ensureTrajectoryFrame?.(i),
    onExactSeek: (i, live) => oxdnaDisplay?.showExactTrajectoryFrame?.(i, live),
    onBeforeInterpolate: (from, to, neighbors) => _lammpsMode
      ? true : oxdnaDisplay?.ensureInterpolationFrames?.(from, to, neighbors),
    onInterpolate: (from, to, t, neighbors) => {
      if (_lammpsMode) lammpsDisplay?.showInterpolatedFrame?.(from, to, t, neighbors)
      else oxdnaDisplay?.showInterpolatedFrame?.(from, to, t, neighbors)
    },
    onSeek: (i) => {
      if (_lammpsMode) { lammpsDisplay?.showFrame(i); return }   // CG only — no field arrow
      oxdnaDisplay?.showFrame(i); _applyTrajField(i)
      oxdnaDisplay?.prefetchPlaybackFrames?.(i)
    },
    onBeforePlay: async () => {
      if (_lammpsMode) return true   // LAMMPS is CG — no heavy-rep prebuild
      if (!oxdnaDisplay) return true
      const preview = await oxdnaDisplay.prepareInteractivePreview?.((done, total) => {
        trajPlayer.setLoading({ phase: 'preview', done, total, label: 'Prepare interactive preview' })
      })
      if (preview) {
        if (preview.ok === false) return false
        return await (oxdnaDisplay.preparePlaybackFrames?.(trajPlayer.current())
          ?? oxdnaDisplay.ensureTrajectoryFrame?.(trajPlayer.current())) !== false
      }
      const r = await oxdnaDisplay.prebuildHeavy((done, total) => {
        _trajPrep = total > 1 ? { done, total } : null   // total≤1 = CG (instant) → no notice
        trajPlayer.setLoading({ phase: 'atoms', done, total, label: 'Prepare visible trajectory frames' })
        _renderTrajStatus()
      }, {smoothSurface: !!document.getElementById('oxdna-jobs-traj-interpolate')?.checked})
      _trajPrep = null
      _renderTrajStatus()
      return r?.ok !== false
    },
    onPlayStateChange: (playing) => {
      oxdnaDisplay?.setPlaying(playing)
      if (playing) oxdnaDisplay?.prefetchPlaybackFrames?.(trajPlayer.current())
      if (!playing) { _trajPrep = null; _renderTrajStatus() }
    },
  })
  window.addEventListener('nadoc:representation-change', () => {
    if (!_trajJobId || _trajBusy || _lammpsMode || oxdnaDisplay?.mode?.() !== 'trajectory') return
    trajPlayer.pause()
    void trajPlayer.prepare().finally(() => trajPlayer.setLoading(null))
  })

  // The shared workspace colour-scale widget (middle-right, injected from main.js) is
  // driven per-map via flexScale.show({ mapType, onRecolor }); editing its bounds /
  // colormap re-colours the active map live without re-fetching.  A no-op stub keeps
  // the panel safe if the widget wasn't provided (e.g. isolated tests).
  const _flexScale = flexScale || { show: () => {}, hide: () => {} }
  const _SHOW_ALL_KEY = 'nadoc:oxdna-jobs-show-all'

  if (showAllToggle) showAllToggle.checked = localStorage.getItem(_SHOW_ALL_KEY) === '1'

  // ── collapse (section) + poll — shared jobs-panel base (U3 slice 2c-3a) ──────
  // oxDNA accommodations: section arrow via the `is-collapsed` class
  // (arrowStyle:'class'); the poll gate is open AND (a visible job is active OR the
  // selected job is running). The base adds a `clearPoll()` on collapse the bespoke
  // path lacked (harmless: a trailing timer only ever re-fetched then found itself
  // collapsed and stopped). The ADVANCED drawer stays bespoke below — oxDNA tracks
  // it with an `_advOpen` boolean (starts closed) whose first click opens to `grid`
  // (the body is a 2-col grid, so it can't use the base's `display:''` open which
  // would drop to block). `initCollapsed` runs at the end (with
  // the other mount probes) to preserve the original apply-then-onOpen ordering.
  const _base = initJobsPanelBase({
    deferUntilVisible: true,
    section: 'oxdna-jobs-panel',
    els: { heading, body, arrow },
    pollMs: POLL_MS,
    arrowStyle: 'class',
    collapsible: false,   // engine header is a static label; Simulate owns the collapse
    hasActive: () => _hasActiveJob() ||
      (!!_selectedId && !!_jobs.find(j => j.job_id === _selectedId && j.status === 'running')),
    tick: () => _fetchJobs(),
    onOpen: () => _onOpen(),
  })

  advToggle?.addEventListener('click', () => {
    _advOpen = !_advOpen
    // Open to `grid` (the body is a 2-col grid): setting display '' would strip the
    // inline rule entirely and drop to `.ox-card__body`'s block, losing the layout.
    if (advBody) advBody.style.display = _advOpen ? 'grid' : 'none'
    advArrow?.classList.toggle('is-collapsed', !_advOpen)
  })

  // Jobs + Visualizations + Health cards: simple collapse (start open).
  for (const [tid, bid, aid] of [
    ['oxdna-jobs-list-toggle',   'oxdna-jobs-list-body',   'oxdna-jobs-list-arrow'],
    ['oxdna-jobs-viz-toggle',    'oxdna-jobs-viz-body',    'oxdna-jobs-viz-arrow'],
    ['oxdna-jobs-health-toggle', 'oxdna-jobs-health-body', 'oxdna-jobs-health-arrow'],
    ['oxdna-jobs-cluster-toggle', 'oxdna-jobs-cluster-body', 'oxdna-jobs-cluster-arrow'],
  ]) {
    const t = document.getElementById(tid)
    const bd = document.getElementById(bid)
    const ar = document.getElementById(aid)
    t?.addEventListener('click', () => {
      const open = bd && bd.style.display !== 'none'
      if (bd) bd.style.display = open ? 'none' : ''
      ar?.classList.toggle('is-collapsed', open)
    })
  }

  // ── Availability ─────────────────────────────────────────────────────────
  async function _checkAvailable() {
    if (!statusEl) return
    const d = await api.oxdnaAvailable().catch(() => null)
    _available = !!d?.available
    // Broadcast to the engine tab (the ⚠ not-installed marker lives there now).
    window.dispatchEvent(new CustomEvent('nadoc:engine-availability', { detail: {
      engine: 'oxdna', ok: _available,
      reason: 'oxDNA binary not found — set $OXDNA_BIN or build ~/oxDNA.' } }))
    if (_available) {
      _setStatus(`oxDNA ready · ${d.oxdna_bin}`, _C.ok)
      if (deviceInput && d.recommended_device && !deviceInput.dataset.userSet) {
        deviceInput.value = d.recommended_device
      }
    } else {
      _setStatus('oxDNA binary not found — set $OXDNA_BIN or build ~/oxDNA', _C.err)
    }
    _updateButtons(_selectedJob())
  }
  deviceInput?.addEventListener('input', () => { if (deviceInput) deviceInput.dataset.userSet = '1' })

  function _setStatus(text, color = _C.dim) {
    if (statusEl) { statusEl.textContent = text; statusEl.style.color = color }
  }
  function _setDisplayStatus(text, color = _C.dim) {
    if (displayStatus) { displayStatus.textContent = text; displayStatus.style.color = color }
  }

  // ── Job filtering (current design only, unless "show all") ────────────────
  function _currentPartPath() {
    const raw = getWorkspacePath ? getWorkspacePath() : null
    return raw || null
  }
  function _visibleJobs() {
    return filterJobsForPart(_jobs, _currentPartPath(), !!showAllToggle?.checked)
  }

  showAllToggle?.addEventListener('change', () => {
    localStorage.setItem(_SHOW_ALL_KEY, showAllToggle.checked ? '1' : '0')
    _renderList()
  })

  // ── Fetch + poll ───────────────────────────────────────────────────────────
  let _applyingRunControls = false
  let _controlsJobId = null
  let _controlsSignature = null
  let _settingsEpoch = 0
  const _settingsSignature = job => JSON.stringify(job?.run_config || {})
  const _jobSettings = createOxdnaJobSettings({
    storage: window.localStorage,
    storageKey: docKey('nadoc:oxdna-pending-settings'),
    save: (id, patch) => api.updateOxdnaJobSettings(id, patch),
    onSaved: (saved, latest) => {
      _settingsEpoch++
      _jobs = _jobs.map(job => job.job_id === saved.job_id ? saved : job)
      _renderList()
      if (_selectedId === saved.job_id && latest) {
        _applyRunControls(saved)
        _updateButtons(saved)
        if (displayToggle?.checked) void _refreshDisplay()
      }
      window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed'))
    },
    onError: () => showToast(api.lastErrorMessage?.() || 'Simulation settings were not saved. Retry before running.', 'error'),
  })
  function _runElementsChanged() {
    if (!getRunElements || _applyingRunControls || _controlsJobId !== _selectedId) return
    const job = _selectedJob()
    if (!oxdnaJobEditable(job)) return
    const kind = job.run_config?.kind || 'relax'
    if (!['relax', 'run', 'surface_deposition'].includes(kind)) return
    let patch = job.parent_job_id
      ? continuationElementsSettings(getRunElements())
      : relaxationElementsSettings(getRunElements())
    if (job.parent_job_id) patch.surface_deposition = !!depositionBtn?.checked
    const saved = _jobSettings.overlay(job).run_config
    const canEditTorque = torqueEditable(job)
    const torqueSpec = canEditTorque ? torque.settings() : saved?.torsion
    const torqueSignature = spec => spec && JSON.stringify([spec.mode, spec.target, spec.axis, spec.drive, spec.drive_stiffness, spec.protocol_draft, !!spec.redistribute])
    const torqueChanged = torqueSignature(torqueSpec ?? null) !== torqueSignature(saved?.torsion ?? null)
    const pending = _jobSettings.hasPending(job.job_id)
    if (!pending && torqueSpec?.protocol_draft && saved?.torsion
        && torqueSignature({ ...torqueSpec, protocol_draft: null }) === torqueSignature({ ...saved.torsion, protocol_draft: null })
        && JSON.stringify(torqueSpec.protocol_draft) !== JSON.stringify(saved.torsion.protocol_draft)) {
      _jobSettings.change(job, { torsion: { ...saved.torsion, protocol_draft: torqueSpec.protocol_draft } })
      _controlsSignature = _settingsSignature(_jobSettings.overlay(job))
      return
    }
    const size = torque.arrowSize()
    const sizeChanged = canEditTorque && size !== (saved?.torque_arrow_size ?? DEFAULT_TORQUE_ARROW_SIZE)
    const elementsChanged = torqueChanged || relaxationElementsSignature(patch) !== relaxationElementsSignature(saved)
      || (job.parent_job_id && patch.surface_deposition !== (saved?.surface_deposition ?? kind === 'surface_deposition'))
    if (!elementsChanged && !sizeChanged) return
    if (sizeChanged && !elementsChanged && !pending) {
      patch = { torque_arrow_size: size }
    } else {
      if (torqueChanged || (canEditTorque && (torqueSpec || pending))) patch.torsion = torqueSpec ?? null
      if (canEditTorque && (sizeChanged || saved?.torque_arrow_size != null)) patch.torque_arrow_size = size
    }
    _jobSettings.change(job, patch)
    _controlsSignature = _settingsSignature(_jobSettings.overlay(job))
  }

  let _designFreshnessEpoch = 0
  async function _fetchJobs() {
    const freshnessEpoch = _designFreshnessEpoch
    const settingsEpoch = _settingsEpoch
    const jobs = await api.listOxdnaJobs().catch(() => null)
    if (settingsEpoch !== _settingsEpoch) { _base.schedulePoll(); return }
    if (freshnessEpoch !== _designFreshnessEpoch) { _base.schedulePoll(); return }
    if (Array.isArray(jobs)) {
      _jobs = mergeCreatingJobs(jobs, 'oxdna')
      _jobSettings.restore(_jobs)
      _renderList()
      // Refresh the launch-button spinners from live job state even when nothing
      // is selected (e.g. after a page reload while a job is still running).
      _updateButtons(_selectedJob())
      if (_selectedId) {
        const sel = _jobs.find(j => j.job_id === _selectedId)
        if (sel) {
          if (!_jobSettings.hasPending(sel.job_id) &&
              (_controlsJobId !== sel.job_id || _controlsSignature !== _settingsSignature(sel))) _applyRunControls(sel)
          const progress = sel.creating ? null : await api.getOxdnaProgress(sel.job_id).catch(() => null)
          if (_selectedId !== sel.job_id) return
          _progress = progress
          _renderDetail(sel)
          // Relaxed display follows the run live: pull a new frame whenever the
          // sim writes one (frame_index advances) or the job finishes; between
          // frames just tick the "next frame ~Xs" countdown.  Gate on the toggle
          // (user intent) not the controller's active flag, so a job switched to
          // before it has written a frame still gets followed once it does.
          if (displayToggle?.checked && oxdnaDisplay
              && oxdnaDisplay.mode() !== 'rmsf' && oxdnaDisplay.mode() !== 'trajectory') {
            if (sel.status === 'completed') {
              _refreshDisplay()
            } else if (sel.status === 'running') {
              const fi = _progress?.frame_index
              if (fi != null && fi !== _lastFrameIndex) {
                _refreshDisplay()   // _refreshDisplay syncs _lastFrameIndex
              } else {
                _renderDisplayStatus()   // tick the countdown only
              }
            }
          }
        }
      }
      _notifyIfJobsChanged()
    }
    _base.schedulePoll()
  }

  function _hasActiveJob() {
    return _visibleJobs().some(j => ['queued', 'preparing', 'running'].includes(j.status))
  }

  // Wake the master job list + progress bar (simulate_jobs.js, the VISIBLE list) whenever
  // THIS panel's job set/statuses change — a launch, stop, resume, autorefine, or
  // completion. The master self-polls only while it already holds an active node, so a run
  // launched while it's idle (e.g. a production run off a completed parent) would otherwise
  // not surface until a manual page refresh. Fires from _fetchJobs so every path is covered.
  let _prevJobsSig = null
  function _notifyIfJobsChanged() {
    const sig = _jobs.map(j => `${j.job_id}:${j.status}`).sort().join('|')
    if (_prevJobsSig !== null && sig !== _prevJobsSig) {
      window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed'))
    }
    _prevJobsSig = sig
  }

  function _onOpen() {
    _checkAvailable()
    _fetchJobs()
  }

  // ── Primary run control: ▶ Run ⇄ ■ Stop ⇄ ↻ Resume (Phase C) ───────────────
  // One button, three meanings driven by the SELECTED job's state (job_run_control).
  // Covers BOTH relaxation and production — a production run is always its own child
  // job with a single kind:"production" stage, so isProductionRunning/-Resumable are
  // already correct per-job; Full Sim's own button is gone, this is now the only
  // control that starts, stops, or resumes either kind.
  function _runControl() {
    return oxdnaRunControl(_selectedJob(), {
      verb: 'Run',
      isActive: job => isRelaxRunning(job) || isProductionRunning(job),
      isResumable: job => isRelaxResumable(job) || isProductionResumable(job),
      busy: _launching,
    })
  }
  let _runActionLabel = null
  function _setRunActionLabel(label) {
    _runActionLabel = label
    _updateButtons(_selectedJob())
  }
  async function _withRunAction(label, action) {
    if (_runActionLabel) return
    _runActionLabel = label
    try {
      return await runExclusive(runBtn, action, { label })
    } catch (error) {
      showToast(api.lastErrorMessage?.() || error.message || 'Could not update the oxDNA run.', 'error')
    } finally {
      // runExclusive restores the pre-click DOM. Repaint AFTER that restoration
      // so Stop/Resume reflect the response rather than the old queued state.
      _runActionLabel = null
      _updateButtons(_selectedJob())
    }
  }
  function _stopSelected() {
    const jobId = _selectedId
    return _withRunAction('Stopping…', async () => {
      if (!jobId) return
      await api.stopOxdnaJob(jobId)
      await _fetchJobs()
    })
  }
  function _resumeSelected() {
    const jobId = _selectedId
    return _withRunAction('Checking running jobs…', async () => {
      if (!jobId) return
      if (!oxdnaTargetLabel(_selectedJob()) && !(await confirmNoConcurrentJob({
        excludeJobId: jobId,
        usesGpu: !submodel?.capture('oxdna') && (_selectedJob()?.backend || 'CUDA') === 'CUDA',
      }))) return
      if (_selectedId !== jobId) return
      oxdnaLive?.stop()   // any job start/resume supersedes a live session (shared overlay)
      _setRunActionLabel(oxdnaTargetLabel(_selectedJob()) ? `Submitting to ${oxdnaTargetLabel(_selectedJob())}…` : 'Resuming…')
      await submodel?.flush?.('oxdna')
      const started = await api.startOxdnaJob(jobId)
      if (!started) throw new Error('Could not resume the oxDNA job.')
      await _fetchJobs()
    })
  }
  function _startSelected() {
    return _withRunAction('Checking running jobs…', async () => {
      const job = _selectedJob()
      if (!canStartJob(job)) return
      const jobId = job.job_id
      if (!oxdnaTargetLabel(job) && !(await confirmNoConcurrentJob({
        excludeJobId: _selectedId,
        usesGpu: !submodel?.capture('oxdna') && (job.backend || 'CUDA') === 'CUDA',
      }))) return
      if (_selectedId !== jobId) return
      if (!torque.valid()) {
        showToast('Complete the Torque settings before running.', 'error')
        return
      }
      // Capture even a typed edit whose card debounce has not fired yet.
      _runElementsChanged()
      _setRunActionLabel('Saving settings…')
      try { await _jobSettings.flush(jobId) } catch {
        showToast(api.lastErrorMessage?.() || 'Save the simulation settings before running.', 'error')
        return
      }
      if (_selectedId !== jobId) return
      oxdnaLive?.stop()   // any job start/resume supersedes a live session (shared overlay)
      if (_selectedId !== jobId) return
      _setRunActionLabel(oxdnaTargetLabel(job) ? `Submitting to ${oxdnaTargetLabel(job)}…` : 'Starting…')
      await submodel?.flush?.('oxdna')
      const started = await api.startOxdnaJob(jobId)
      if (!started) {
        showToast(api.lastErrorMessage?.() || 'Could not start oxDNA job', 'error')
        return
      }
      showToast(oxdnaTargetLabel(job) ? `Submission to ${oxdnaTargetLabel(job)} requested` : 'oxDNA run started', 'ok')
      await _fetchJobs()
    })
  }
  runBtn?.addEventListener('click', () => {
    const action = _runControl().action
    if (action === RUN_ACTION.STOP) return _stopSelected()
    if (action === RUN_ACTION.RESUME || (action === RUN_ACTION.SUBMIT && isResumable(_selectedJob()))) return _resumeSelected()
    return _startSelected()
  })
  // Pre-seed the wizard's mode from the currently selected job: continuing a
  // completed relaxation is the common case once one exists (NAMD parity). The
  // mode toggle inside the wizard stays live/overridable regardless.
  newBtn?.addEventListener('click', () => {
    const sel = _selectedJob()
    if (sel && seedReady(sel)) return void _wizard.open('production', { parentJobId: sel.job_id })
    void _wizard.open('relax')
  })

  // ── Launch ─────────────────────────────────────────────────────────────────
  async function _launchRelax(wizardPayload = null) {
    if (_launching || !_available) return null
    const selectedBackend = wizardPayload?.backend || backendSel?.value || 'CUDA'
    const selectedDevice = wizardPayload?.device || deviceInput?.value || '0'
    _launching = true
    runBtn.disabled = true
    _setStatus('Preparing oxDNA job…', _C.accent)
    _updateButtons(_selectedJob())
    const body = {
      ...(wizardPayload || {}),
      backend:            selectedBackend,
      device:             selectedDevice,
      salt_concentration: wizardPayload?.salt_concentration ?? parseFloat(saltInput?.value || '0.5'),
      mc_steps:           wizardPayload?.mc_steps ?? parseInt(mcStepsInput?.value || '1000', 10),
      md_relax_steps:     wizardPayload?.md_relax_steps ?? parseInt(mdStepsInput?.value || '1000000', 10),
      equil_steps:        wizardPayload?.equil_steps ?? parseInt(equilStepsInput?.value || '100000', 10),
      min_bp_retained:    wizardPayload?.min_bp_retained ?? parseFloat(bpGateInput?.value || '0.5'),
      // Prepare first for every target; the selected job owns explicit submission.
      autostart:          false,
      design_source_path: _currentPartPath(),
    }
    // Relax-on-a-surface: a structure relaxed free settles differently than one
    // bound to a surface, so relaxation carries the hard surface + anchors too —
    // but NOT the electric field (a field-relaxed structure isn't how it'd settle).
    const el = getRunElements?.() || {}
    if (el.surface?.enabled) {
      body.surface = {
        dir: el.surface.dir, offset_nm: el.surface.offsetNm,
        position_nm: el.surface.positionNm, stiff: el.surface.stiff,
      }
      // Capture strands are built into the relaxed system (they must be present through
      // relax to hybridise the origami) — sent only alongside an enabled hard surface.
      if (el.surfaceStrands?.enabled) body.surface_strands = el.surfaceStrands
    }
    if (el.anchors?.length) body.anchors = el.anchors
    if (el.surfaceAnchors?.length) body.surface_anchors = el.surfaceAnchors
    const submodelBox = submodel?.capture('oxdna')
    if (submodelBox !== undefined) body.submodel = { box: submodelBox }
    try {
      const fc = await api.estimateOxdnaDisk(body)
      if (!(await confirmDiskSpaceOk(fc))) {
        _launching = false
        runBtn.disabled = false
        _setStatus('', _C.muted)
        _updateButtons(_selectedJob())
        return null
      }
    } catch { /* forecast is best-effort — never block a launch on it */ }
    const job = await api.createOxdnaJob(body).catch(() => null)
    _launching = false
    _updateButtons(_selectedJob())
    if (job?.job_id) {
      if (job.error) { _setStatus(job.error, _C.err); await _fetchJobs() }
      requirePreparedOxdnaJob(job)
      await submodel?.created('oxdna', job.job_id, submodelBox)
      _selectedId = job.job_id
      showToast(`oxDNA job created — ${oxdnaTargetLabel(job) ? 'press Submit to ' + oxdnaTargetLabel(job) : 'press Run'} when ready`, 'ok')
      _setStatus('Job prepared. Submit or run when ready.', _C.ok)
      await _fetchJobs()
    } else {
      const detail = api.lastErrorMessage?.()
      if (isUndefinedSequenceError(detail)) {
        // Design has undefined bases — block with a clear warning popup rather
        // than a quiet inline status line.
        showSequenceWarningModal({ message: detail })
        _setStatus('Relaxation blocked — finish assigning sequences', _C.err)
      } else {
        _setStatus(detail || 'Failed to start relaxation (see console)', _C.err)
      }
      throw new Error(detail || 'Failed to create relaxation job')
    }
    // Wizard contract: a truthy saved record closes the modal; null keeps it
    // open so the user can correct a failed/cancelled submission. Do not discard
    // the successfully-created job after updating the panel.
    return job?.job_id ? job : null
  }

  const _wizard = initOxdnaJobWizard({
    api: {
      fetchHardware: () => api.optimizeMdHardware('0'),
    getOxdnaResourcePreview: body => api.getOxdnaResourcePreview(body),
      getOxdnaAvailable: () => api.oxdnaAvailable(),
      getOxdnaJob: id => api.getOxdnaJob(id),
      fetchAvailability: opts => api.getClusterAvailability(opts),
      getSlurmPreview: body => api.getSlurmPreview(body),
      getRunpodJobPreview: body => api.getRunpodJobPreview(body),
      getRunpodVolumes: () => api.getRunpodVolumes(),
      setRunpodVolume: id => api.setRunpodVolume(id),
      fsApi: api,
    },
    getInitialValues: () => ({
      dna_strand_count: getCurrentDesign?.()?.strands?.length,
      protein_present: Boolean(getCurrentDesign?.()?.protein_attachments?.some(a => a.visible !== false)
        || getCurrentDesign?.()?.nanoparticles?.some(p => p.oxdna_fixed_core)),
      cpd_present: Boolean(getCurrentDesign?.()?.photoproduct_junctions?.length),
      fixed_core_present: Boolean(getCurrentDesign?.()?.nanoparticles?.some(p => p.oxdna_fixed_core)),
      backend: backendSel?.value || 'CUDA', device: deviceInput?.value || '0', interaction_type: 'DNA2',
      salt_concentration: parseFloat(saltInput?.value || '0.5'),
      mc_steps: parseInt(mcStepsInput?.value || '1000', 10),
      md_relax_steps: parseInt(mdStepsInput?.value || '1000000', 10),
      equil_steps: parseInt(equilStepsInput?.value || '100000', 10),
      min_bp_retained: parseFloat(bpGateInput?.value || '0.5'),
    }),
    getInitialTarget: () => _currentRunTarget(),
    onTargetChange: selection => syncWizardClusterSelection(selection, { prefix: 'oxdna' }),
    launch: payload => _launchRelax(payload),
    spawnProduction: (parentJobId, payload) => _launchProduction(parentJobId, payload),
    getJobs: () => _jobs,
    getParentLabels: () => {
      const ctx = _rowCtx()
      // Use the exact displayed numbering; retain labels for eligible parents
      // outside the current list filter as well.
      const rows = [
        ...buildJobListModel(_jobs, ctx).rows,
        ...buildJobListModel(_visibleJobs(), ctx).rows,
      ]
      return new Map(rows.map(row => [row.jobId, row.label]))
    },
    getPartPath: () => _currentPartPath(),
    estimateRunSize: (steps, stepsPerFrame, parentJobId) =>
      trajectoryFrameEstimate(steps, stepsPerFrame, parentJobId
        ? _jobs.find(j => j.job_id === parentJobId)?.n_nucleotides
        : store.getState().currentGeometry?.length),
    // The wizard's "Continue from" parent is independent of whatever's selected in the
    // main list — re-sync the shared Anchors/Electric-field/Hard-surface/PEG panels to
    // it (same as clicking that row) so _launchProduction's getRunElements() reflects
    // the ACTUAL chosen parent, not stale/unrelated list-selection state.
    onParentChange: (parentJobId) => {
      const parent = _jobs.find(j => j.job_id === parentJobId)
      if (parent) _applyRunControls(parent)
    },
    updateJob: async (jobId, payload) => {
      try { await _jobSettings.flush(jobId) } catch {
        showToast('Save the surface/anchor settings before editing the protocol.', 'error')
        return null
      }
      const current = _jobs.find(job => job.job_id === jobId)
      if (!current) return null
      const saved = await api.updateOxdnaJobSettings(jobId, {
        ...(current.run_config || {}),
        ...payload,
        ...(!current.parent_job_id && (current.run_config?.kind || 'relax') === 'relax'
          && _controlsJobId === jobId && getRunElements
          ? relaxationElementsSettings(getRunElements()) : {}),
        seed: current.random_seed ?? current.run_config?.seed,
        autostart: false,
        design_source_path: current.design_source_path || _currentPartPath(),
      }).catch(() => null)
      if (!saved?.job_id) {
        showToast(api.lastErrorMessage?.() || 'Could not save oxDNA job settings', 'error')
        return null
      }
      await _fetchJobs()
      await _selectJob(jobId, { confirmTrajUnload: false })
      showToast('oxDNA job settings saved', 'ok')
      window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed'))
      return saved
    },
  })

  // ── List ─────────────────────────────────────────────────────────────────
  // The canonical row/list model + renderer live in jobs_panel_model.js /
  // jobs_panel_render.js (U3) — oxDNA is the reference the shared model was lifted
  // from (correct parent/child indent, list index, status icons, [AR]/archive/
  // stale markers). `_rowCtx()` supplies the oxDNA-specific data + callbacks; the
  // list-signature short-circuit still guards against spinner-restart churn.
  function _rowCtx() {
    // Relax numbering runs over the FULL job set, not the visible slice, so hiding
    // other designs (or archived runs) never renumbers the rows that stay.
    const relaxNo = relaxIndexMap(_jobs)
    return {
      engine: 'oxdna',
      thermalNumbers: thermalRunNumbers(_jobs),
      selectedId: _selectedId,
      selectedThermalStage: thermalSelection.stageFor(_selectedId),
      hierarchical: true,
      displayName: (job) => relaxRowLabel(job, relaxNo.get(job.job_id)),
      childLabel: runRowLabel,
      childTitle: runChildTitle,
      productionState,
      isActive: jobIsActive,
      isStale: (job) => jobOutOfDate(job) && !_autorefineRunning,
      staleClass: 'oxdna-job-stale-warn',   // stable hook for the AF-26 staleness e2e
      staleTitle: jobStalenessTitle,
      tags: (job) => _arJobIds.has(job.job_id)
        ? [{ text: '[AR]', color: '#e3b341', title: 'Created by Autorefine skips/loops' }] : [],
      archived: (job) => !!job.archived,
      archivePath: (job) => job.archive_path || '',
      sizeBytes: (job) => job.size_bytes ?? null,
      formatTime: formatJobTime,
      formatSize: formatBytes,
      rowSig: (j) => `${j.job_id}:${j.status}:${j.error || ""}:${productionState(j)}:${runIndicatorTags(j)}:${j.out_of_date ? 1 : 0}:${JSON.stringify(j.input_design_origin)}:${j.archived ? 1 : 0}:${j.storage_available}:${j.size_bytes ?? ''}`,
      colors: { dim: _C.dim, warn: _C.warn },
    }
  }

  function _renderList() {
    if (!listEl) return
    const jobs = _visibleJobs()
    const ctx = _rowCtx()
    const sig = jobListSignature(jobs, ctx)
    if (sig === _listSig && listEl.childElementCount > 0) return
    _listSig = sig
    renderJobList(listEl, buildJobListModel(jobs, ctx), {
      onClick: (jobId) => {
        if (jobId === _selectedId && !_lammpsMode && !thermalSelection.stageFor(jobId)) _deselectJob()
        else _selectJob(jobId, { confirmTrajUnload: true })
      },
      onWarning: (jobId) => {
        const job = _jobs.find(j => j.job_id === jobId)
        if (job) void restoreSubmittedDesign({ job, rollFn: api.rollOxdnaJobDesign, refetch: _fetchJobs })
      },
      onContextMenu: (jobId, event) => _openJobRowMenu(jobId, event),
      onThermalSelect: (jobId, thermalStage) => _selectJob(jobId, { confirmTrajUnload: true, thermalStage }),
      emptyText: 'No oxDNA jobs for this design yet.',
      dimColor: _C.dim,
      legendState: _legend,
    })
  }

  window.addEventListener('nadoc:sim-job-creation', ({ detail }) => {
    if (detail.removeJobId) _jobs = _jobs.filter(j => j.job_id !== detail.removeJobId)
    if (detail.node?.engine === 'oxdna') {
      if (detail.node.creating) {
        const source = _jobs.find(j => j.job_id === detail.node.copy_source_id)
        Object.assign(detail.node, {
          design_source_path: _currentPartPath(),
          design_name: source?.design_name || detail.node.design_name,
          prep_params: source?.prep_params || detail.node.prep_params,
          run_config: source?.run_config || detail.node.run_config,
          execution_target: source?.execution_target || detail.node.execution_target,
        })
      }
      _jobs = [detail.node, ..._jobs.filter(j => j.job_id !== detail.node.job_id)]
    }
  })

  async function _copyJob(jobId) {
    const result = await api.copyOxdnaJob(jobId).catch(() => null)
    const copied = result?.job
    if (!copied?.job_id) {
      showToast(api.lastErrorMessage?.() || 'Could not copy oxDNA job', 'error')
      return null
    }
    showToast(`oxDNA job copied with new seed ${result.seed}`, 'ok')
    await _fetchJobs()
    await _selectJob(copied.job_id, { confirmTrajUnload: true })
    window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed'))
    return copied
  }

  function _openJobRowMenu(jobId, event) {
    const job = _jobs.find(item => item.job_id === jobId)
    if (!job) return
    event.preventDefault()
    const editable = oxdnaJobEditable(job)
    createContextMenu({
      x: event.clientX, y: event.clientY,
      items: [
        { type: 'header', label: `${job.design_name || 'job'} · ${formatJobTime(job.created_at)}` },
        { label: editable ? 'Edit…' : 'View settings…',
          onClick: () => (editable ? _wizard.openEditable(job) : _wizard.openReadOnly(job)) },
        ...umbrellaResultActions(job),
        { type: 'separator' },
        { label: 'Copy job (new seed)', onClick: () => { void _copyJob(jobId) } },
      ],
    })
  }

  // Select a job by id and render its ordinary detail. Only a running selection may
  // update the visualization controls or follow the live display; historical rows
  // are observational and leave the existing visualization state intact.
  const pendingSelections = new Map()
  let selectionEpoch = 0
  function _selectJob(jobId, options = {}) {
    // A second selection dispatch can arrive while the first is awaiting the
    // unload dialog. Share the whole operation, including cancellation, so one
    // user action cannot stack confirmations or unload the trajectory twice.
    if (pendingSelections.has(jobId)) return pendingSelections.get(jobId)
    const pending = _performSelectJob(jobId, options).finally(() => pendingSelections.delete(jobId))
    pendingSelections.set(jobId, pending)
    return pending
  }

  async function _performSelectJob(jobId, { confirmTrajUnload = false, thermalStage = null } = {}) {
    const job = _jobs.find(j => j.job_id === jobId)
    if (!job) return false
    if (_selectedId && _selectedId !== jobId) {
      _runElementsChanged()
      try { if (_jobSettings.hasPending(_selectedId)) await _jobSettings.flush(_selectedId) } catch {
        showToast('Could not save field/surface/anchor settings. Retry before switching jobs.', 'error')
        return false
      }
    }
    if (_lammpsMode) {   // leaving LAMMPS-viz mode → tear down its overlay, re-enable oxDNA gating
      lammpsDisplay?.stopAndRestore()
      _lammpsMode = false; _lammpsNode = null
      if (detailEl) detailEl.style.display = ''
    }
    // A loaded trajectory belongs to the job it was loaded from, so it stays on
    // screen until the user closes the session (leaves the tab / switches design)
    // or picks a DIFFERENT job here.  Switching jobs unloads it; on an explicit
    // list click, confirm first so the trajectory isn't lost by accident.
    // Gate on `_trajJobId` (who the frames belong to), NOT on `_selectedId` — those
    // differ after a deselect, and re-selecting the job whose trajectory is already up
    // must not prompt to unload the very frames it is about to show again.
    const trajLoaded = trajToggle?.checked || oxdnaDisplay?.mode() === 'trajectory'
    if (trajLoaded && _trajJobId && jobId !== _trajJobId) {
      if (confirmTrajUnload) {
        const ok = await showConfirm({
          title: 'Unload trajectory?', vr: true,
          message: 'Viewing a different job will unload the trajectory currently on '
            + 'screen. Continue?',
          confirmLabel: 'Continue',
          cancelLabel: 'Cancel',
        })
        if (!ok) return false   // keep the current selection + its trajectory
      }
      _setTrajOff()
    }
    if (_selectedId !== jobId && (_trajBusy || (trajToggle?.checked && !_trajJobId))) _setTrajOff()
    const controlsChanged = _controlsJobId !== jobId || _controlsSignature !== _settingsSignature(_jobSettings.overlay(job))
    if (!thermalSelection.set(job, thermalStage)) return false
    _selectedId = jobId
    const target = job.execution_target === 'alpine' ? job.cluster_name || 'alpine' : job.execution_target || 'local'
    for (const radio of runTargetRadios) radio.checked = radio.value === target
    _syncTargetPane()
    paintClusterSelection({ target, partition: job.partition, walltime: job.resources?.walltime || job.requested_resources?.walltime, slurmJobId: job.slurm_job_id }, { prefix: 'oxdna' })
    void submodel?.select('oxdna', job.creating ? null : jobId)
    const epoch = ++selectionEpoch
    if (controlsChanged && selectionUpdatesVisualization(job)) _applyRunControls(_jobSettings.overlay(job))
    // Accept the selection using the job already in the list. Disk-backed progress
    // and visualization reads must not delay highlighting or the Run controls.
    _progress = null
    _renderList()
    _renderDetail(job)
    void _loadSelectionDetail(job, epoch).catch(() => {
      if (_selectedId === jobId && selectionEpoch === epoch) {
        showToast('Could not refresh job details. Select the job again to retry.', 'error')
      }
    })
    return true
  }

  async function _loadSelectionDetail(job, epoch) {
    const jobId = job.job_id
    const progress = job.creating ? null : await api.getOxdnaProgress(jobId).catch(() => null)
    if (_selectedId !== jobId || selectionEpoch !== epoch) return
    _progress = progress
    _renderList()
    _renderDetail(job)
    // If the "OxDNA display" toggle is on, follow it to the newly-selected job
    // (re-deform the model to THIS job's relaxed positions, not the old one's).
    if (!job.creating && selectionUpdatesVisualization(job) && displayToggle?.checked
        && oxdnaDisplay?.mode() !== 'rmsf' && oxdnaDisplay?.mode() !== 'trajectory') {
      _lastFrameIndex = null
      await _refreshDisplay()
    }
    _base.schedulePoll()
    return true
  }

  // Clicking the ALREADY-selected row deselects it.  Deliberately NON-destructive: no
  // _setTrajOff / _allDisplaysOff / _clearRunCards, so a loaded trajectory, an RMSF or
  // deviation/strain map, the relaxed-display overlay and the run cards' E-field arrow all
  // stay exactly as they are — the data belongs to the job it was loaded from and survives
  // until the user picks a DIFFERENT job (which unloads it, with the usual confirm), leaves
  // the tab, or switches design.  `nadoc:oxdna-job-selected` is NOT fired either: its
  // listeners tear things down (a running Live session stops, the export card rebuilds) and
  // deselecting is not a job switch.  The viz radios lock (no job → no per-job action) but
  // "Off" never disables, so any lingering overlay can still be taken down.
  function _deselectJob() {
    selectionEpoch++
    _selectedId = null
    void submodel?.select('oxdna', null)
    _progress = null
    _hideDetail()
    _renderList()
    _updateButtons(null)
    _base.schedulePoll()
  }

  // Repopulate the panel's own relaxation/production inputs AND the external
  // Hard-surface / Anchors / E-field cards with the conditions this job ran with,
  // for a running selection. Fired only on an explicit row click (never on a status
  // poll, which would clobber the user mid-edit).
  function _applyRunControls(job) {
    _controlsJobId = job?.job_id ?? null
    _controlsSignature = _settingsSignature(job)
    const cfg = runConfigForJob(job)
    torque.apply(job, torqueEditable(job))
    if (cfg.advanced) {
      const a = cfg.advanced
      if (backendSel && a.backend) backendSel.value = a.backend
      if (deviceInput && a.device != null) { deviceInput.value = a.device; deviceInput.dataset.userSet = '1' }
      if (saltInput && a.salt != null) saltInput.value = String(a.salt)
      if (mcStepsInput && a.mcSteps != null) mcStepsInput.value = String(a.mcSteps)
      if (mdStepsInput && a.mdSteps != null) mdStepsInput.value = String(a.mdSteps)
      if (equilStepsInput && a.equilSteps != null) equilStepsInput.value = String(a.equilSteps)
      if (bpGateInput && a.bpGate != null) bpGateInput.value = String(a.bpGate)
    }
    // Alignment is disallowed for surface jobs — the backend forces it off (a Kabsch
    // superpose onto the design pose makes the relaxed structure look like it clips through
    // the surface). Reflect that in the toggle so the user isn't misled.
    const hasSurface = !!(cfg.surface || cfg.surfaceStrands)
    if (alignToggle) {
      const hasTorque = !!job?.run_config?.torsion
      alignToggle.disabled = hasSurface || hasTorque
      if (hasSurface || hasTorque) alignToggle.checked = false
      alignToggle.title = hasTorque ? 'Torque playback preserves rotation in the simulation frame.' : hasSurface
        ? 'Off for surface jobs — aligning to the design pose would look like the structure clips through the surface.'
        : ''
    }
    _applyingRunControls = true
    try { applyRunConfig?.(cfg, job) } finally { _applyingRunControls = false }
  }

  // No job selected → clear the run cards so the E-field arrow (and surface /
  // anchor glow) don't linger from a previously-selected field run.  The arrow is
  // only shown when a field has been applied to the *current* job.
  function _clearRunCards() {
    _controlsJobId = null
    _controlsSignature = null
    torque.apply(null, false)
    if (alignToggle) { alignToggle.disabled = false; alignToggle.title = '' }
    applyRunConfig?.({ advanced: null, field: null, surface: null, surfaceStrands: null, anchors: [] }, null)
  }

  // Reset every relaxation INPUT back to its index.html default — used
  // when a design is closed or a different one is opened, so the panel doesn't
  // carry the previous design's (or last-selected job's) settings.  Also clears
  // the run cards (field/surface/anchors) and drops the device "user set" flag so
  // the recommended device re-applies.
  function _resetControlsToDefaults() {
    resetControlsToDefaults([
      backendSel, deviceInput, saltInput, mcStepsInput, mdStepsInput,
      equilStepsInput, bpGateInput,
    ])
    if (deviceInput) delete deviceInput.dataset.userSet
    _clearRunCards()
    _checkAvailable()   // re-apply the recommended device into the now-default field
  }

  // ── Detail ─────────────────────────────────────────────────────────────────
  // Hide the detail block AND clear the now-relocated loading bar + health card
  // (they live outside #oxdna-jobs-detail, so detail's display:none can't hide them).
  function _hideDetail() {
    if (detailEl) detailEl.style.display = 'none'
    if (progressEl) progressEl.innerHTML = ''
    if (healthEl) healthEl.innerHTML = ''
  }

  function _renderDetail(job) {
    if (!detailEl) return
    detailEl.style.display = ''

    if (detailStatus) {
      const ls = jobListStatus(job)
      detailStatus.textContent = job.status === 'running'
        ? detailStatusText(job, _progress)
        : ls.label
      detailStatus.style.color = ls.color
    }

    // The primary run control (▶ Relax ⇄ ■ Stop ⇄ ↻ Resume) covers relaxation start/
    // stop + resume for the selected job; the detail Stop is kept only for the PRODUCTION
    // phase (which the Relax control doesn't own). Archive/Delete live in the section-level
    // #simulate-job-actions (visibility/label handled there).
    if (stopBtn)  stopBtn.style.display  = isProductionRunning(job) ? '' : 'none'

    _updateButtons(job)

    if (errorEl) {
      errorEl.style.display = job.error ? '' : 'none'
      errorEl.textContent = job.error || ''
    }
    // "View error log" appears whenever the job (or any stage) failed — even if
    // job.error is blank — so the user can always reach the raw oxDNA output.
    if (errorLogBtn) errorLogBtn.style.display = jobHasFailure(job) ? '' : 'none'

    _renderProgress(job)
    _renderTimeline(job)
    _renderHealth(job)
    _emitJobSelected(job)   // let the E-field section re-evaluate its Run button
  }

  // Notify the E-field setup section that the selected job (or its status)
  // changed, so its "Run field" button enables the moment a completed relaxed
  // job is selected — without the user having to hover the button.
  //
  // EDGE-TRIGGERED (identity + status, not every render).  `_renderDetail` runs on
  // every 1.5 s poll tick, and the export card rebuilds its timeline off this event
  // — which costs a composite-trajectory frame count over the whole job lineage.
  // Firing it unconditionally meant a multi-hundred-MB re-scan every poll for the
  // life of a run.  Deselection (no job) always fires: its signature is empty.
  let _lastSelSig = null
  function _emitJobSelected(job = null) {
    const sig = jobSelectionSignature(job)
    if (sig && sig === _lastSelSig) return
    _lastSelSig = sig
    window.dispatchEvent(new CustomEvent('nadoc:oxdna-job-selected'))
  }

  // Fetch the detailed failure log and show it in a scrollable popup with a copy
  // button. Used by the "View error log" button on a failed job.
  async function _showErrorLog(jobId) {
    if (!jobId) return
    let text
    try {
      text = errorLogText(await api.getOxdnaErrorLog(jobId))
    } catch (e) {
      text = `Could not load the error log.\n${e?.message || e}`
    }
    const pre = el('pre', {
      text,
      attrs: { style:
        'white-space:pre-wrap;word-break:break-word;font-family:monospace;' +
        'font-size:12px;line-height:1.45;margin:0;max-height:55vh;overflow:auto;' +
        'background:#0d1117;color:#c9d1d9;padding:10px;border-radius:4px' },
    })
    const modal = createModal({
      title: 'oxDNA error log',
      size: 'lg',
      body: pre,
      actions: [
        createButton({
          label: 'Copy', size: 'sm', onClick: async () => {
            try { await navigator.clipboard.writeText(text); showToast('Error log copied') }
            catch { showToast('Copy failed', { severity: 'error' }) }
          },
        }),
        createButton({ label: 'Close', size: 'sm', variant: 'primary', onClick: () => modal.close() }),
      ],
    })
    modal.open()
  }

  function _renderProgress(job) {
    if (!progressEl) return
    const idx = job.current_stage_idx
    const cur = job.stages?.[idx]
    let barPct = formatProgress(job, _progress).pct
    let label = ''
    // During a production OR electric-field run, show steps completed out of total.
    if (job.status === 'running' && (cur?.kind === 'production' || cur?.kind === 'field')) {
      const frac = _progress?.stage_fraction ?? 0
      barPct = Math.round(frac * 100)
      const done = Math.round(frac * (cur.steps || 0))
      const noun = cur.kind === 'field' ? 'Field' : 'Production'
      label = `${noun}: ${done.toLocaleString()} / ${(cur.steps || 0).toLocaleString()} steps`
    }
    // Flag a resumed run so the reset bar reads as "continuing", not "restarted".
    const note = resumeNote(job)
    if (note) label = label ? `${note} · ${label}` : note
    // Estimated time to completion (current run — relax or production).
    const eta = job.status === 'running' ? formatEta(_progress?.eta_seconds) : ''
    if (eta) label = label ? `${label} · ETA ~${eta}` : `ETA ~${eta}`
    const color = job.status === 'failed' ? _C.err : job.status === 'completed' ? _C.ok : _C.accent
    progressEl.innerHTML =
      `<div style="height:7px;background:#222;border-radius:4px;overflow:hidden">` +
      `<div style="height:100%;width:${barPct}%;background:${color};transition:width .3s"></div></div>` +
      (label ? `<div style="font-size:10px;color:${_C.dim};margin-top:2px">${label}</div>` : '')
  }

  function _renderTimeline(job) {
    if (!timelineEl) return
    const color = { done: _C.ok, failed: _C.err, running: _C.warn, pending: _C.dim }
    timelineEl.innerHTML = ''
    for (const c of stageChips(job)) {
      const chip = document.createElement('span')
      chip.style.cssText = `display:inline-flex;align-items:center;gap:3px;margin-right:10px;font-size:11px;color:${color[c.status] || _C.dim}`
      chip.innerHTML = `<span>${c.glyph}</span><span>${c.kind}</span>`
      timelineEl.appendChild(chip)
    }
  }

  function _renderHealth(job) {
    if (!healthEl) return
    const h = healthForDisplay(job, _progress)
    const cards = [
      ['Base pairs', h?.bp_retained_fraction != null ? `${Math.round(h.bp_retained_fraction * 100)}%` : '—',
        h && h.bp_retained_fraction != null && h.bp_retained_fraction < 0.8 ? _C.warn : _C.ok],
      ['Pot. energy', h?.potential_energy != null ? h.potential_energy.toFixed(3) : '—', _C.text],
      ['Max clash', h?.max_backbone_clash != null ? `${h.max_backbone_clash.toFixed(2)} nm` : '—',
        h && h.max_backbone_clash != null && h.max_backbone_clash > 1.5 ? _C.warn : _C.text],
      ['Speed', h?.steps_per_s != null ? `${Math.round(h.steps_per_s)} st/s` : '—', _C.dim],
    ]
    healthEl.innerHTML = ''
    healthEl.style.cssText = 'display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-top:6px'
    for (const [label, val, col] of cards) {
      const c = document.createElement('div')
      c.style.cssText = 'background:#1c1c1c;border-radius:4px;padding:4px 6px'
      c.innerHTML = `<div style="font-size:9px;color:${_C.dim}">${label}</div>` +
                    `<div style="font-size:13px;color:${col}">${val}</div>`
      healthEl.appendChild(c)
    }
  }

  // ── Production (enabled only after a relaxation completes — mirrors MD) ─────
  // Central button-state: Relax + Production grey out while a production run is
  // active; Show RMSD unlocks only after a production stage completes.
  // Toggle a leading spinner on a launch button without restarting its animation
  // every poll (rebuild only on a state change, tracked via dataset.spinning).
  function _setBtnSpinner(btn, active, idleLabel, busyLabel = idleLabel) {
    if (active) {
      if (btn.dataset.spinning !== '1' || btn.textContent.trim() !== busyLabel) {
        btn.textContent = ''
        btn.append(makeSpinner(_C.warn, 10), document.createTextNode(' ' + busyLabel))
        btn.dataset.spinning = '1'
      }
    } else if (btn.dataset.spinning !== '0') {
      btn.textContent = idleLabel
      btn.dataset.spinning = '0'
    }
  }

  function _updateButtons(job) {
    torque.refresh(job, torqueEditable(job))
    if (job?.execution_target === 'alpine' && job.slurm_job_id) {
      paintClusterSelection({ target: job.cluster_name || 'alpine', partition: job.partition,
        gresType: job.requested_resources?.gres_type,
        walltime: job.resources?.walltime, slurmJobId: job.slurm_job_id }, { prefix: 'oxdna' })
    }
    const ps = productionState(job)
    const prodRunning = job?.status === 'running' && ps === 'running'
    // Production is allowed whenever the job is completed — the first run starts
    // from the relaxed structure, later runs CONTINUE from the previous run's
    // last frame (each is its own stage).
    const prodResume = isProductionResumable(job)
    const prodReady = job?.status === 'completed' || prodResume
    const hasRun = productionRunCount(job) > 0
    // A live session owns the one bead overlay — lock the relaxed-display / flex /
    // trajectory toggles while it runs so a click can't fight it (the user must
    // Stop Live first).  Cleared the moment Live stops (the live-change events
    // re-run _updateButtons).
    const liveOn = !!oxdnaLive?.isOn?.()

    // Run — the primary CONTEXT control: ▶ Run ⇄ ■ Stop ⇄ ↻ Resume (Phase C).
    // Label + action come from the selected job's state; a spinner shows only while a
    // fresh launch is in flight. Covers BOTH relaxation and production — the single
    // Run button starts, stops, or resumes whichever job is selected, regardless of
    // kind (Full Sim's own button is gone; production is created via the wizard).
    if (runBtn) {
      const rc = _runControl()
      if (_runActionLabel) {
        _setBtnSpinner(runBtn, true, _runActionLabel, _runActionLabel)
      } else if (_launching || rc.spinner) {
        _setBtnSpinner(runBtn, true, rc.label, rc.spinner ? rc.label : 'Starting…')
      } else {
        runBtn.dataset.spinning = '0'          // drop any spinner state, then set the label
        runBtn.textContent = rc.label
      }
      const canStart = canStartJob(job)
      const remoteRestart = ((job?.execution_target === 'alpine' && job.slurm_job_id) || job?.remote_state?.submission_uncertain) &&
        [RUN_ACTION.RUN, RUN_ACTION.RESUME, RUN_ACTION.SUBMIT].includes(rc.action)
      runBtn.disabled = !!_runActionLabel || rc.disabled || !_available || _launching || remoteRestart ||
        ([RUN_ACTION.RUN, RUN_ACTION.SUBMIT].includes(rc.action) && (!canStart && !isResumable(job) || prodRunning))
      runBtn.title = job?.remote_state?.submission_uncertain ? 'Check the remote allocation before retrying; submission outcome is uncertain.'
        : remoteRestart ? 'Use Copy job (new seed) to start another cluster run.' : ''
      runBtn.dataset.runAction = rc.action
    }
    if (depositionBtn) {
      const el = getRunElements?.() || {}
      const saved = _jobSettings.overlay(job)?.run_config || {}
      depositionBtn.checked = saved.surface_deposition ?? saved.kind === 'surface_deposition'
      const editable = oxdnaJobEditable(job) && !!job?.parent_job_id &&
        ['run', 'surface_deposition'].includes(saved.kind)
      const ready = !!el.surface?.enabled && !!el.surfaceAnchors?.length
      depositionBtn.disabled = !editable || (!depositionBtn.checked && !ready)
      const hint = job?.status === 'completed'
        ? 'To deposit again from this job’s final frame, click + New job, create a continuation, then enable Surface deposition on the new job.'
        : !editable ? 'Select a new, unstarted continuation from a completed oxDNA job (relaxation, production, or deposition).'
        : !ready ? 'Enable Hard surface and add Surface Anchors.'
        : 'Apply surface deposition to this job, then press Run.'
      depositionBtn.title = hint
      const status = document.getElementById('oxdna-surface-deposition-status')
      if (status) status.textContent = hint
    }
    _updateAutorefineButton()   // gate by lattice + availability + in-flight autorefine

    const submissionStatus = oxdnaSubmissionStatus(job)
    if (submissionStatus) _setProdStatus(submissionStatus, job.error ? _C.err : _C.dim)
    else if (prodRunning) _setProdStatus('Production running…', _C.warn)
    else if (ps === 'failed') _setProdStatus('Production failed.', _C.err)
    else if (prodResume) _setProdStatus(`Production ${job.status} — press Resume Run to continue.`, _C.dim)
    else if (job?.status === 'queued') _setProdStatus('Prepared — press Run to start.', _C.dim)
    else if (job?.status === 'completed' && hasRun)
      _setProdStatus(`Production complete (${productionRunCount(job)} run${productionRunCount(job) > 1 ? 's' : ''}). "+ New job" to continue from the last frame.`, _C.ok)
    else _setProdStatus(prodReady ? 'Job complete — "+ New job" to continue from its final frame.' : '', _C.dim)

    // In LAMMPS-viz mode the viz radios are owned by selectLammpsJob (gated on the LAMMPS
    // run's own viewability) — skip the oxDNA sampling/trajectory gates below so a poll
    // can't re-disable them.
    if (_lammpsMode) return
    if (gateStorageVisualization(job, [displayToggle, flexToggle, autorefineDevToggle, strainToggle, strainMetricSel, strainAggregationSel, trajToggle])) return

    // Flexibility map (RMSF) — unlocks as soon as a production run has STARTED
    // (done OR running).  A mid-run map is preliminary; the confidence readout
    // warns the user not to trust a short run.
    if (flexToggle && !_flexBusy) {
      // Flex map pools production OR field trajectories → gate on samplingState.
      // Locked while a live session is running (shared overlay).
      const ok = !liveOn && (samplingState(job) === 'done' || samplingState(job) === 'running')
      flexToggle.disabled = !ok
      const lab = flexToggle.closest('label')
      if (lab) {
        lab.style.opacity = ok ? '1' : '0.5'
        lab.style.cursor = ok ? 'pointer' : 'not-allowed'
        lab.title = liveOn ? 'Stop Live to use the flexibility map' : ''
      }
      if (!ok && !liveOn && flexStatus && oxdnaDisplay?.mode() !== 'rmsf') {
        _setFlexStatus('Waiting for a production or field run', _C.dim)
      }
    }

    // Deviation map — same gate as the flexibility map (any job with sampling).
    if (autorefineDevToggle && !_devBusy) {
      const ok = !liveOn && (samplingState(job) === 'done' || samplingState(job) === 'running')
      autorefineDevToggle.disabled = !ok
      const lab = autorefineDevToggle.closest('label')
      if (lab) {
        lab.style.opacity = ok ? '1' : '0.5'
        lab.style.cursor = ok ? 'pointer' : 'not-allowed'
        lab.title = ok ? 'Mean structure of this job, recoloured green→red by per-base deviation from design.'
          : (liveOn ? 'Stop Live to use the deviation map' : 'Select a job with a production run.')
      }
    }

    // Strain map — same gate again (any job with sampling), plus: no LAMMPS support
    // (the LAMMPS controller has no strain endpoint), so it stays locked in that mode.
    if (strainToggle && !_strainBusy) {
      const ok = !liveOn && !_lammpsMode
        && (samplingState(job) === 'done' || samplingState(job) === 'running')
      strainToggle.disabled = !ok
      if (strainMetricSel) strainMetricSel.disabled = !ok
      if (strainAggregationSel) strainAggregationSel.disabled = !ok
      const lab = strainToggle.closest('label')
      if (lab) {
        lab.style.opacity = ok ? '1' : '0.5'
        lab.style.cursor = ok ? 'pointer' : 'not-allowed'
        lab.title = ok ? 'Mean structure of this job, false-coloured by local strain: blue = compressed, white = relaxed, red = stretched.'
          : (_lammpsMode ? 'Strain maps are oxDNA-only (not available for a LAMMPS run)'
            : liveOn ? 'Stop Live to use the strain map' : 'Select a job with a production run.')
      }
    }

    // Use as NAMD seed — only once the relaxation has completed.
    if (seedBtn && !_seeding) {
      const ok = seedReady(job)
      seedBtn.disabled = !ok
      seedBtn.style.cursor = ok ? 'pointer' : 'not-allowed'
      seedBtn.style.background = ok ? '#21262d' : '#122117'
      seedBtn.style.color = ok ? '#c9d1d9' : '#484f58'
    }

    // Trajectory setup unlocks once frames are available; Live owns the same overlay.
    if (!_trajBusy) {
      const ok = !liveOn && thermalSelection.hasTrajectory(job, hasTrajectory)
      for (const t of [trajToggle]) {
        if (!t) continue
        t.disabled = !ok
        const lab = t.closest('label')
        if (lab) {
          // Stash the markup's explanatory tooltip once — the live-session lock
          // overwrites `title`, and without this the sparse-vs-full explanation
          // would be lost the first time a live session starts and stops.
          if (lab.dataset.baseTitle === undefined) lab.dataset.baseTitle = lab.title || ''
          lab.style.opacity = ok ? '1' : '0.5'
          lab.style.cursor = ok ? 'pointer' : 'not-allowed'
          lab.title = liveOn ? 'Stop Live to view a trajectory' : lab.dataset.baseTitle
        }
      }
    }

    // OxDNA display (relaxed positions) — available once a job is selected, EXCEPT
    // while a live session owns the overlay, when it is locked too.  With no job
    // selected only "Off" is selectable (the card is always visible now).
    if (displayToggle) {
      const ok = !liveOn && !!job
      displayToggle.disabled = !ok
      const lab = displayToggle.closest('label')
      if (lab) {
        lab.style.opacity = ok ? '1' : '0.5'
        lab.style.cursor = ok ? 'pointer' : 'not-allowed'
        lab.title = liveOn ? 'Stop Live to use the OxDNA display'
          : (!job ? 'Select an oxDNA job first' : '')
      }
    }
    // Nothing selectable but "Off"? keep "Off" checked so the group shows a selection.
    _syncVizOffRadio()
  }
  function _setProdStatus(text, color = _C.dim) {
    if (prodStatus) { prodStatus.textContent = text; prodStatus.style.color = color }
  }
  function _selectedJob() { return _jobs.find(j => j.job_id === _selectedId) || null }

  // Stale-design guard: if the selected job's design changed since it was relaxed,
  // running live/production would resolve current selections against the job's frozen
  // topology and crash.  Offer to non-destructively ROLL the feature log back to the
  // relaxation stage (later edits kept — a persistent toast lets the user return), or
  // cancel.  Returns true to proceed, false to abort.  Shared by production + Live.
  // `job` defaults to the current selection (Live/deposition always act on it); a
  // production launch from the wizard passes its own "Continue from" parent, which
  // may differ from whatever row happens to be selected in the list.
  function _ensureJobCurrent(actionLabel, job = _selectedJob()) {
    return ensureJobCurrent({
      job,
      rollFn: api.rollOxdnaJobDesign,
      refetch: _fetchJobs,
      isStale: () => jobOutOfDate(job),
      actionLabel,
    })
  }

  // Launches a production run branched from `parentJobId` (a completed relaxation),
  // via the wizard's production mode. Ported from the removed "Full Sim" button —
  // same staleness/concurrency/capture-strand/disk-estimate safeguards, same
  // api.appendOxdnaRun call — but the child is created queued (backend no longer
  // auto-starts it); the single Run button starts it. Returns the created child job
  // (truthy) to close the wizard, or null to keep it open for correction.
  async function _launchProduction(parentJobId, wizardPayload) {
    // The wizard may remain open across edits/loadout switches; list polling
    // is not an authoritative submission-time check.
    const parent = await api.getOxdnaJob(parentJobId)
    if (!parent) {
      throw new Error(api.lastErrorMessage?.() || 'Select a completed oxDNA job to continue from')
    }
    if (!(await _ensureJobCurrent('a production run', parent))) return null
    // Creation prepares inputs only; concurrency checks belong to Run/Submit.
    const steps = Number(wizardPayload?.steps) || 5_000_000
    const stepsPerFrame = Number(wizardPayload?.steps_per_frame) || 10_000

    // Compose the run from the independently-enabled elements (field / surface /
    // anchors).  Each is optional — with none enabled this is a plain production.
    const el = getRunElements?.() || {}
    const body = { steps, steps_per_frame: stepsPerFrame,
      ...(wizardPayload?.dna_concentration_uM != null ? {dna_concentration_uM:wizardPayload.dna_concentration_uM} : {}) }
    if (wizardPayload?.checkpoint_stage) body.checkpoint_stage = wizardPayload.checkpoint_stage
    if (wizardPayload?.backend) body.backend = wizardPayload.backend
    if (wizardPayload?.vmmc_melting) body.vmmc_melting = structuredClone(wizardPayload.vmmc_melting)
    if (wizardPayload?.thermal_ramp) body.thermal_ramp = structuredClone(wizardPayload.thermal_ramp)
    if (wizardPayload?.stage_overrides) body.stage_overrides = wizardPayload.stage_overrides
    if (el.field?.enabled && el.field.field_pN > 0) {
      body.field = { field_pN: el.field.field_pN, dir: el.field.dir }
    }
    if (el.surface?.enabled) {
      body.surface = {
        dir: el.surface.dir, offset_nm: el.surface.offsetNm,
        position_nm: el.surface.positionNm, stiff: el.surface.stiff,
      }
    }
    if (el.anchors?.length) body.anchors = el.anchors
    if (el.surfaceAnchors?.length) body.surface_anchors = el.surfaceAnchors
    // Capture strands can only be INHERITED from the relaxed parent (they are built
    // into the system before relaxation so the origami hybridises to them as it
    // settles). Refuse rather than launch a run that quietly has none.
    const capPlan = captureStrandRunPlan(parent, el.surfaceStrands)
    if (capPlan.mode === 'unbuilt') {
      await showConfirm({
        title: 'This relaxation has no capture strands',
        message:
          'Surface capture strands are built into the system before relaxation, so the '
          + 'origami can hybridise to them while it settles — a production run branches '
          + 'off the relaxed structure and can only inherit them.\n\n'
          + 'The selected relaxation was built without them. Start a NEW relaxation with '
          + '"Add surface strands" enabled, then run from that.',
        confirmLabel: 'OK',
        cancelLabel: '',
      })
      _setProdStatus('Run cancelled — relax with capture strands first.', _C.err)
      return null
    }
    if (capPlan.mode === 'inherit') {
      // Intent, not a build request: the backend re-pins the inherited beads and
      // rejects the run if the parent turns out not to have any. `subjectToField` is a
      // production-time force decision, so the LIVE card wins over the parent's value.
      body.surface_strands = {
        enabled: true,
        subjectToField: el.surfaceStrands.subjectToField !== false,
      }
    }
    // A field with no anchors drifts the whole structure (COM drift) — the E-field
    // card shows a warning notice, but the run is allowed (no longer blocked here).

    const submodelBox = body.torsion ? undefined : submodel?.capture('oxdna')
    if (submodelBox !== undefined) body.submodel = { box: submodelBox }
    try {
      const fc = await api.estimateOxdnaRunDisk(parentJobId, { steps, steps_per_frame: stepsPerFrame, ...(body.submodel ? { submodel: body.submodel } : {}) })
      if (!(await confirmDiskSpaceOk(fc))) return null
    } catch { /* forecast is best-effort — never block a launch on it */ }

    const what = [body.torsion && 'torsion test', body.field && 'field', body.surface && 'surface',
      productionRunAnchors(el).length && 'anchors',
      body.surface_strands && `${capPlan.nBeads} capture beads`].filter(Boolean).join(' + ') || 'production'
    _setProdStatus(`Creating run (${what})…`, _C.accent)
    // The consolidated run branches a CHILD job from the relaxed parent, created
    // queued — the wizard autoselects it and the single Run button starts it.
    const r = await api.appendOxdnaRun(parentJobId, body)
    if (r && r.job_id) {
      requirePreparedOxdnaJob(r)
      await submodel?.created('oxdna', r.job_id, submodelBox)
      showToast(`oxDNA run created — ${oxdnaTargetLabel(r) ? 'press Submit to ' + oxdnaTargetLabel(r) : 'press Run'} when ready`, 'ok')
      _setProdStatus(`Run created (${what}) — ${oxdnaTargetLabel(r) ? "submit when ready" : "press Run to start it"}.`, _C.ok)
      _selectedId = r.job_id
      await _fetchJobs()
      await _selectJob(r.job_id)
      return r
    }
    const message = api.lastErrorMessage?.() || 'Failed to create run'
    _setProdStatus(message, _C.err)
    throw new Error(message)
  }

  depositionBtn?.addEventListener('change', () => {
    _runElementsChanged()
    _updateButtons(_selectedJob())
  })

  exportBtn?.addEventListener('click', async () => {
    exportBtn.disabled = true
    const prev = exportBtn.textContent
    exportBtn.textContent = 'Preparing ZIP…'
    const ok = await api.exportOxdna()
    exportBtn.textContent = ok ? 'ZIP downloaded' : 'Export failed — see console'
    setTimeout(() => { exportBtn.textContent = prev; exportBtn.disabled = false }, 2000)
  })

  // ── Flexibility map (production avg structure recoloured by per-base RMSF) ───
  // Like the trajectory status, the flex line shows its base summary OR a "building…"
  // notice while a heavy (atomistic/surface) reconstruction of the AVERAGE structure is
  // in flight (those take several seconds each — without this the panel looks frozen).
  function _setFlexStatus(text, color = _C.dim) {
    _flexBaseText = text; _flexBaseColor = color; _renderFlexStatus()
  }
  function _renderFlexStatus() {
    if (!flexStatus) return
    if (_heavyBuildKind && oxdnaDisplay?.mode() === 'rmsf') {
      const what = _heavyBuildKind === 'surface' ? 'surface' : 'atomistic'
      flexStatus.textContent = `⏳ Building ${what} average structure… (heavy — a few seconds)`
      flexStatus.style.color = _C.accent
    } else {
      flexStatus.textContent = _flexBaseText
      flexStatus.style.color = _flexBaseColor
    }
  }
  function _setFlexBar(state) {
    // state: 'computing' (indeterminate stripe) | 'done' | 'off'
    if (!flexBar) return
    if (state === 'computing') {
      flexBar.style.display = ''
      flexBar.innerHTML =
        `<div style="position:relative;height:6px;border-radius:4px;overflow:hidden;background:#222">` +
        `<div style="position:absolute;top:0;height:100%;width:35%;background:${_C.accent};` +
        `animation:gromacs-indeterminate 1.1s linear infinite"></div></div>`
    } else if (state === 'done') {
      flexBar.style.display = ''
      flexBar.innerHTML = `<span style="color:${_C.ok};font-size:11px">✓ Flexibility map ready</span>`
    } else {
      flexBar.style.display = 'none'
      flexBar.innerHTML = ''
    }
  }
  function _setFlexLegend(min, max) {
    if (!flexLegend) return
    if (min == null || max == null) { flexLegend.style.display = 'none'; flexLegend.innerHTML = ''; return }
    flexLegend.style.display = ''
    // viridis ramp: dark-purple (rigid) → yellow (flexible)
    flexLegend.innerHTML =
      `<div style="display:flex;align-items:center;gap:5px;font-size:9px;color:${_C.dim};margin-top:3px">` +
      `<span>${min.toFixed(2)} nm</span>` +
      `<span style="flex:1;height:7px;border-radius:3px;background:linear-gradient(90deg,#440154,#3b528b,#21918c,#5dc863,#fde725)"></span>` +
      `<span>${max.toFixed(2)} nm</span></div>` +
      `<div style="font-size:9px;color:${_C.dim}">rigid → flexible (RMSF)</div>`
  }
  function _setFlexOff() {
    oxdnaDisplay?.cancelPendingLoad?.()
    if (oxdnaDisplay?.mode() === 'rmsf') oxdnaDisplay.stopAndRestore()
    if (flexToggle) flexToggle.checked = false
    _flexScale.hide()
    _setFlexBar('off')
    _setFlexLegend(null, null)
    _setFlexStatus('Off', _C.dim)
    _syncVizOffRadio()
  }
  async function _refreshFlex() {
    if (!_selectedId || !oxdnaDisplay) return
    _flexBusy = true
    _setFlexStatus('Computing average structure + RMSF…', _C.accent)
    _setFlexBar('computing')
    const r = await oxdnaDisplay.displayRmsf(
      _selectedId, { align: alignToggle ? alignToggle.checked : true })
    _flexBusy = false
    if (r.ok) {
      _setFlexBar('done')
      _setFlexLegend(r.min, r.max)
      _flexScale.show({ title: 'RMSF (nm)', min: r.min, max: r.max, mapType: 'flex',
        onRecolor: (lo, hi, cmap) => oxdnaDisplay?.recolorRmsf?.(lo, hi, cmap) })
      const conf = flexConfidenceText(r)
      _setFlexStatus(`Avg structure · ${r.n} bases · ${conf.text}`,
                     conf.preliminary ? _C.warn : _C.ok)
    } else {
      _setFlexBar('off')
      _setFlexLegend(null, null)
      _setFlexStatus(r.reason === 'waiting for production' ? 'Waiting for production'
                                                          : (r.reason || 'no data'), _C.warn)
      if (flexToggle) flexToggle.checked = false
    }
    _updateButtons(_selectedJob())
  }
  flexToggle?.addEventListener('change', async () => {
    if (_lammpsMode) { _lammpsViz('flex'); return }
    if (flexToggle.checked) {
      if (!_selectedId) { flexToggle.checked = false; showToast('Select an oxDNA job first', 'warn'); _syncVizOffRadio(); return }
      const ss = samplingState(_selectedJob())
      if (ss !== 'done' && ss !== 'running') {
        flexToggle.checked = false; _setFlexStatus('Waiting for a production or field run', _C.warn); _syncVizOffRadio(); return
      }
      oxdnaLive?.stop()   // mutually exclusive with the live overlay
      // Tear down by ACTIVE mode (radios already cleared the peer checkboxes).
      if (oxdnaDisplay?.mode() === 'relaxed') _setDisplayOff()
      if (oxdnaDisplay?.mode() === 'trajectory') _setTrajOff()
      if (oxdnaDisplay?.mode() === 'deviation') _setDeviationOff()
      if (oxdnaDisplay?.mode() === 'strain') _setStrainOff()
      await _refreshFlex()
    } else {
      _setFlexOff()
    }
  })

  // ── View trajectory (scrub composite relaxation + all production runs) ──────
  function _setTrajStatusEl(text, color = _C.dim) {
    if (trajStatus) { trajStatus.textContent = text; trajStatus.style.color = color }
  }
  // Status line shows the trajectory summary, OR a "building…" notice while a heavy
  // (atomistic/surface) frame reconstruction is in flight (those take several seconds
  // each — without this the panel looks frozen). _heavyBuildKind is set by the
  // oxdna-heavy-status event the display controller fires around each rebuild.
  function _setTrajStatus(text, color = _C.ok) { _trajBaseText = text; _trajBaseColor = color; _renderTrajStatus() }
  function _renderTrajStatus() {
    if (_trajPrep) {
      _setTrajStatusEl(
        `⏳ Preparing playback… building frame ${_trajPrep.done}/${_trajPrep.total} ` +
        `(heavy reps build once, then play smoothly)`, _C.accent)
    } else if (_heavyBuildKind && oxdnaDisplay?.mode() === 'trajectory') {
      const what = _heavyBuildKind === 'surface' ? 'surface' : 'atomistic'
      _setTrajStatusEl(`⏳ Building ${what} frame… (heavy — a few seconds; coarse caches as you scrub)`, _C.accent)
    } else {
      _setTrajStatusEl(_trajBaseText, _trajBaseColor)
    }
  }
  /** @param {{keepCache?: boolean}} [opts] — `keepCache` restores the design display but
   *  KEEPS the downloaded trajectory and its frame bakes (`suspendToDesign`), so coming
   *  back is instant. Use it when the user did not ask to drop the job, only to stop
   *  looking at it (leaving the tab). An explicit toggle-off still frees the memory. */
  function _setTrajOff({ keepCache = false } = {}) {
    trajPlayer.stop()
    trajPlayer.setPreparing(null)
    trajPlayer.setLoading(null)
    _trajBusy = false
    _trajJobId = null
    oxdnaDisplay?.cancelPendingLoad?.()
    if (oxdnaDisplay?.mode() === 'trajectory') {
      if (keepCache && typeof oxdnaDisplay.suspendToDesign === 'function') {
        oxdnaDisplay.suspendToDesign()
      } else {
        oxdnaDisplay.stopAndRestore()
      }
    }
    if (trajToggle) trajToggle.checked = false
    if (trajControls) trajControls.style.display = 'none'
    _heavyBuildKind = null
    _trajPrep = null
    // Scrubbing re-aimed the field arrow per stage; on toggle-off restore the
    // selected job's own field (its arrow is shown whenever a field run is selected).
    _trajStages = []
    _lastTrajField = undefined
    onTrajectoryField?.(runConfigForJob(_selectedJob()).field ?? null)
    _setTrajStatus('', _C.dim)
    _syncVizOffRadio()
  }
  // Heavy reconstruction in/out → flip the building notice. The display controller
  // fires this around every atomistic/surface rebuild in ANY mode; _renderTraj/Flex
  // each gate on their own mode so only the active overlay's status line reacts.
  window.addEventListener('nadoc:oxdna-heavy-status', (e) => {
    const d = e.detail || {}
    _heavyBuildKind = d.building ? d.kind : null
    _renderTrajStatus()
    _renderFlexStatus()
  })
  window.addEventListener('nadoc:oxdna-trajectory-transfer', (e) => {
    const d = e.detail || {}
    if (!_trajBusy || d.jobId !== _selectedId || !(d.total > 0)) return
    trajPlayer.setLoading({ done: d.loaded, total: d.total, phase: 'transferring' })
    _setTrajStatus(`Transferring and decoding trajectory… ${Math.round(100 * d.loaded / d.total)}%`, _C.accent)
  })
  // Both scopes use the explicit frame interval chosen before Load.
  async function _refreshTraj(scope = 'job', interval = 1, isCurrent = () => true) {
    if (storageUnavailable(_selectedJob())) return
    if (!_selectedId || !oxdnaDisplay) return
    if (scope === 'job') scope = thermalSelection.scope(_selectedJob(), scope)
    const full = scope !== 'lineage'
    if ((!Number.isSafeInteger(interval) || interval < 1 || interval > 100_000_000)) {
      showToast('Frame interval must be a positive whole number.', 'warn')
      return
    }
    _trajBusy = true
    trajPlayer.pause()
    trajPlayer.setPreparing({ done: 0, total: 1 })
    const phaseLabels = {
      align: 'Read & align frames',
      aligning: 'Read & align frames',
      preprocessing: 'Preprocess trajectory',
      pack: 'Pack display frames',
      packing: 'Pack display frames',
      download: 'Download trajectory',
      transferring: 'Download trajectory',
      decode: 'Decode trajectory',
      'surface-strands': 'Load simulated surface strands',
      display: 'Apply first frame',
    }
    const showProgress = (p) => {
      if (!p || !isCurrent()) return
      const label = phaseLabels[p.phase] || 'Prepare trajectory'
      trajPlayer.setLoading({ ...p, label })
      const pct = p.total ? Math.round((100 * p.done) / p.total) : 0
      const amount = p.phase === 'download' && p.total
        ? `${formatBytes(p.done)} / ${formatBytes(p.total)}`
        : (p.total ? `${p.done}/${p.total}` : 'starting')
      _setTrajStatus(`${label}… ${p.total ? `${pct}% · ` : ''}${amount}`, _C.accent)
    }
    trajPlayer.setLoading({ reset: true, phase: 'align', done: 0, total: 0,
                            label: phaseLabels.align })
    _setTrajStatus(full ? 'Loading trajectory frames…'
                        : 'Loading trajectory…', _C.accent)
    // Poll the backend build for accurate frames-processed progress (the align pass
    // over a large structure runs for seconds) and render it into the status line.
    const jobId = _selectedId
    let sawBackendProgress = false
    const poll = setInterval(async () => {
      if (!_trajBusy || !isCurrent()) return
      const p = await api.getOxdnaTrajectoryProgress(jobId).catch(() => null)
      if (_trajBusy && isCurrent() && p?.active) {
        sawBackendProgress = true
        showProgress(p)
      } else if (_trajBusy && isCurrent() && sawBackendProgress && p && !p.active) {
        showProgress({ done: 0, total: 0, phase: 'transferring' })
      }
    }, 250)
    let r
    try {
      r = await oxdnaDisplay.loadTrajectory(
        _selectedId, alignToggle ? alignToggle.checked : true, scope, interval,
        showProgress)
    } catch (error) {
      r = { ok: false, reason: error.message || 'Could not load trajectory' }
    } finally {
      clearInterval(poll)
    }
    if (!isCurrent()) return
    if (r.ok) {
      _trajJobId = jobId   // the loaded frames belong to THIS job (see _selectJob's unload gate)
      if (trajControls) trajControls.style.display = ''
      trajPlayer.setTrajectory(r.n_frames, r.markers)
      // Drive the E-field arrow from the per-stage field descriptors: reset the
      // memo, then aim it at frame 0's stage (relaxation → arrow hidden).
      _trajStages = r.stages || []
      _lastTrajField = undefined
      _applyTrajField(0)
      const nProd = (r.stages || []).filter(s => s.kind === 'production').length
      const summary = full
        ? `${r.n_frames} loaded frames · every ${interval} saved frame${interval === 1 ? '' : 's'} · this job only`
        : `${r.n_frames} loaded frames · every ${interval} saved frame${interval === 1 ? '' : 's'} · job chain (${nProd} production run${nProd === 1 ? '' : 's'})`
      const prepared = await trajPlayer.prepare()
      if (!isCurrent()) return
      _setTrajStatus(prepared ? summary : 'Playback preparation incomplete — retry Play', prepared ? _C.ok : _C.warn)
    } else {
      if (trajControls) trajControls.style.display = 'none'
      _setTrajStatus(r.reason || 'no trajectory', _C.warn)
    }
    _trajBusy = false
    trajPlayer.setPreparing(null)
    trajPlayer.setLoading(null)
    _updateButtons(_selectedJob())
  }
  vizOptions = initOxdnaVisualizationOptions({
    getJobId: () => _selectedId,
    getMetadata: (id, scope, signal) => api.getOxdnaTrajectoryMeta(id, scope, 1, signal),
    reset: () => {
      oxdnaLive?.stop()
      if (_lammpsMode) void _lammpsViz('off')
      else if (oxdnaDisplay?.mode() || _displayLoading || _flexBusy || _strainBusy || _devBusy) _allDisplaysOff()
      _setTrajOff()
    },
    abort: () => _setTrajOff(),
    load: (scope, interval, current) => _lammpsMode ? _lammpsViz('traj', current) : _refreshTraj(scope, interval, current),
    onError: message => _setTrajStatus(message, _C.warn),
    supportsSampling: () => !_lammpsMode,
  })

  // ── Use as NAMD seed (Phase 2 — feed relaxed coords into a NAMD MD run) ─────
  function _setSeedStatus(text, color = _C.dim) {
    if (seedStatus) { seedStatus.textContent = text; seedStatus.style.color = color }
  }
  seedBtn?.addEventListener('click', async () => {
    if (!_selectedId || seedBtn.disabled || _seeding) return
    const src = _selectedJob()
    _seeding = true
    seedBtn.disabled = true
    _setSeedStatus('Creating NAMD draft…', _C.accent)
    // Create a DRAFT (deferred solvation): the job appears in the NAMD list unstarted
    // so the user can set advanced options, then press "Relax from oxDNA" to solvate
    // from these relaxed coordinates + run.
    const job = await api.createMdJob({
      oxdna_job_id: _selectedId,
      design_source_path: src?.design_source_path || _currentPartPath(),
      draft: true,
      autostart: true,   // remembered on the draft → "Relax from oxDNA" runs it (standard relax)
    })
    _seeding = false
    if (job?.job_id && job.status !== 'failed') {
      _setSeedStatus('NAMD draft created — set options + "Relax from oxDNA" in the NAMD tab.', _C.ok)
      showToast('NAMD draft created — configure it, then Relax from oxDNA', 'ok')
      // Surface the new NAMD job. The engine panels are tab-fronted now, so main.js
      // switches the Simulate selector to the NAMD tab on this event. (The old
      // `_revealMdPanel` collapsed THIS panel — hiding every oxDNA card — and clicked
      // an `md-jobs-panel-heading` that no longer exists.) The MD panel also listens
      // and fetches+selects the new job; sim-jobs-changed wakes the master list.
      window.dispatchEvent(new CustomEvent('nadoc:md-job-created', { detail: { jobId: job.job_id } }))
      window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed'))
    } else {
      const detail = job?.error || api.lastErrorMessage?.()
      _setSeedStatus(detail || 'Failed to create NAMD seed (see console)', _C.err)
    }
    _updateButtons(_selectedJob())
  })

  // ── Detail actions ───────────────────────────────────────────────────────
  // Production-phase Stop takes a beat to register on the backend — busy-guard it so a
  // spam of clicks fires the request once, with an immediate spinner + gray-out.
  stopBtn?.addEventListener('click', () => runExclusive(stopBtn, async () => {
    if (!_selectedId) return
    await api.stopOxdnaJob(_selectedId)
    await _fetchJobs()
  }, { label: 'Stopping…' }))
  errorLogBtn?.addEventListener('click', () => { _showErrorLog(_selectedId) })

  // Delete the selected oxDNA job (cascades to its descendant subtree — warn with the
  // count). Invoked by the consolidated #simulate-job-actions Delete button (the master
  // card dispatches here on the selected node). Returns true if the delete went through.
  async function deleteSelected({ onDeleting = () => {} } = {}) {
    if (!_selectedId) return false
    const deletingId = _selectedId
    const job = _selectedJob()
    const subtree = new Set([deletingId, ...descendantIds(_jobs, deletingId)])
    for (const remoteJob of _jobs.filter(j => subtree.has(j.job_id) && j.execution_target === 'alpine' && j.status === 'queued')) {
      const status = await (remoteJob.cluster_name === 'delta' ? api.getDeltaStatus() : api.getClusterStatus()).catch(() => null)
      if (status?.state !== 'connected') {
        window.alert(`Connect to ${remoteJob.cluster_name === 'delta' ? 'Delta' : 'Alpine'} before deleting a queued job or its parent so it can be cancelled. Then try Delete again.`)
        return false
      }
    }
    const nChildren = job ? descendantIds(_jobs, deletingId).size : 0
    const { title, message, confirmLabel } = deleteConfirmMessage(job, nChildren)
    const ok = await showConfirm({ title, message, danger: true, confirmLabel })
    if (!ok) return false
    onDeleting([...subtree])
    const r = await api.deleteOxdnaJob(deletingId)
    if (!r) {
      window.alert(api.lastErrorMessage() || 'Job deletion failed. The job has been kept.')
      return false
    }
    const deletedIds = Array.isArray(r?.deleted) ? r.deleted : [deletingId]
    const active = oxdnaDisplay?.activeJobId()
    if (active && deletedIds.includes(active)) _allDisplaysOff()
    if (_selectedId === deletingId) {
      _selectedId = null
      void submodel?.select('oxdna', null)
      _hideDetail()
      _updateButtons(null)
      _clearRunCards()   // drop the E-field arrow / anchor glow of the deleted job
      _emitJobSelected()
    }
    _fetchJobs()
    return true
  }

  // Archive / unarchive the selected job. `onProgress` receives the byte-move progress
  // (the master card renders it); dispatched from #simulate-job-actions.
  async function archiveSelected({ onProgress = () => {} } = {}) {
    if (!_selectedId) return
    const job = _selectedJob()
    if (!job) return
    try {
      await _archive.changeDirectory(job, { onProgress })
    } finally {
      await _fetchJobs()
    }
  }

  // ── OxDNA display toggle ───────────────────────────────────────────────────
  async function _refreshDisplay() {
    if (storageUnavailable(_selectedJob())) return
    if (!_selectedId || !oxdnaDisplay) return
    const jobId = _selectedId
    const request = ++_displayRequest
    const align = alignToggle ? alignToggle.checked : true
    _displayLoading = true
    _renderDisplayStatus()
    let r
    try { r = await oxdnaDisplay.displayJob(jobId, align) }
    catch (error) { r = { ok: false, reason: error.message || 'Could not load frame' } }
    if (request !== _displayRequest || jobId !== _selectedId || !displayToggle?.checked) return
    _displayLoading = false
    if (r.reason === 'superseded') {
      _displayBaseText = ''
      _renderDisplayStatus()
      return
    }
    if (r.reason === 'no relaxed frame yet') r.reason = 'Waiting for first frame'
    const frame = align ? '' : ', own frame'
    _displayBaseText = r.ok ? `Showing ${r.stage === 'Starting structure' ? 'starting' : 'relaxed'} positions (${r.stage || ''}, ${r.n} nt${frame})` : (r.reason || 'no data')
    if (r.ok && r.notes?.length) _displayBaseText += ' · ' + r.notes.join(' ')
    _displayBaseColor = r.ok ? _C.ok : _C.warn
    // Mark the frame we're now showing so the live-follow poll only re-fetches
    // when the sim writes a newer one.
    _lastFrameIndex = _progress?.frame_index ?? null
    _renderDisplayStatus()
  }

  // Render the display-status line: the base "Showing relaxed positions …" text,
  // plus a "next frame ~Xs" countdown while the selected job is still running (the
  // relaxed display follows the run, refreshing each time the sim writes a frame).
  function _renderDisplayStatus() {
    if (_displayLoading) {
      if (displayStatus && displayStatus.dataset.loading !== '1') {
        displayStatus.replaceChildren(makeSpinner(_C.accent, 10), document.createTextNode(' Loading…'))
        displayStatus.dataset.loading = '1'
        displayStatus.setAttribute('role', 'status')
        displayStatus.setAttribute('aria-busy', 'true')
      }
      return
    }
    if (displayStatus) { displayStatus.dataset.loading = '0'; displayStatus.setAttribute('aria-busy', 'false') }
    let text = _displayBaseText
    let color = _displayBaseColor
    if (displayToggle?.checked && oxdnaDisplay?.mode() === 'relaxed'
        && _selectedJob()?.status === 'running') {
      const eta = formatEta(_progress?.next_frame_eta_seconds)
      text = `${text || 'Following live'} · next frame ${eta ? `~${eta}` : '…'}`
      color = _C.accent
    }
    _setDisplayStatus(text, color)
  }
  // Re-fetch whichever visualization is active whenever alignment changes.
  alignToggle?.addEventListener('change', async () => {
    if (_lammpsMode) {
      const kind = displayToggle?.checked ? 'display' : flexToggle?.checked ? 'flex'
        : autorefineDevToggle?.checked ? 'deviation' : trajToggle?.checked ? 'traj' : null
      if (kind === 'traj') vizOptions?.invalidate()
      else if (kind) await _lammpsViz(kind)
      return
    }
    if (displayToggle?.checked) await _refreshDisplay()
    else if (flexToggle?.checked) await _refreshFlex()
    else if (autorefineDevToggle?.checked) await _refreshDeviation()
    else if (strainToggle?.checked) await _refreshStrain()
    else if (trajToggle?.checked) vizOptions?.invalidate()
  })
  function _setDisplayOff() {
    ++_displayRequest
    _displayLoading = false
    if (displayStatus) { displayStatus.dataset.loading = '0'; displayStatus.setAttribute('aria-busy', 'false') }
    // Always restore (and bump the controller's epoch) so an in-flight relaxed
    // fetch from the live-follow poll / a job switch can't re-apply positions
    // after we've turned the display off.  Only ever called for the relaxed
    // overlay (flex/traj are mutually exclusive), so this never kills those.
    oxdnaDisplay?.stopAndRestore()
    if (displayToggle) displayToggle.checked = false
    _lastFrameIndex = null
    _displayBaseText = ''
    _setDisplayStatus('Display off', _C.dim)
    _syncVizOffRadio()
  }
  // Turn off whichever overlay is active (relaxed display / flexibility map /
  // trajectory player) — they share the one bead overlay.
  function _allDisplaysOff({ keepCache = false } = {}) {
    if (oxdnaDisplay?.mode() === 'rmsf') _setFlexOff()
    else if (oxdnaDisplay?.mode() === 'trajectory' || _trajJobId || _trajBusy) _setTrajOff({ keepCache })
    else if (oxdnaDisplay?.mode() === 'deviation') _setDeviationOff()
    else if (oxdnaDisplay?.mode() === 'strain') _setStrainOff()
    else _setDisplayOff()
    // Defensive: ensure every checkbox is cleared and the renderer restored.
    trajPlayer.stop()
    if (oxdnaDisplay?.isActive()) {
      if (keepCache && typeof oxdnaDisplay.suspendToDesign === 'function') oxdnaDisplay.suspendToDesign()
      else oxdnaDisplay.stopAndRestore()
    }
    if (displayToggle) displayToggle.checked = false
    if (flexToggle) flexToggle.checked = false
    if (trajToggle) trajToggle.checked = false
    if (autorefineDevToggle) autorefineDevToggle.checked = false
    if (strainToggle) strainToggle.checked = false
    if (trajControls) trajControls.style.display = 'none'
    vizOptions?.sync()
  }
  displayToggle?.addEventListener('change', async () => {
    if (_lammpsMode) { _lammpsViz('display'); return }
    if (displayToggle.checked) {
      if (!_selectedId) { displayToggle.checked = false; showToast('Select an oxDNA job first', 'warn'); _syncVizOffRadio(); return }
      oxdnaLive?.stop()   // mutually exclusive with the live overlay
      // Radios auto-uncheck the prior view BEFORE this handler fires, so the peer
      // toggles' `.checked` is already false — tear down by the ACTIVE overlay MODE
      // instead, or the flex/deviation legend (and bar/status) lingers on the switch.
      if (oxdnaDisplay?.mode() === 'rmsf') _setFlexOff()
      if (oxdnaDisplay?.mode() === 'trajectory') _setTrajOff()
      if (oxdnaDisplay?.mode() === 'deviation') _setDeviationOff()
      if (oxdnaDisplay?.mode() === 'strain') _setStrainOff()
      await _refreshDisplay()
    } else {
      _setDisplayOff()
    }
  })

  // "Off" radio: turn off whichever overlay is active (native positions).  The
  // browser already unchecked the active view; _allDisplaysOff tears every overlay
  // down and restores the renderer (idempotent).
  // Use click, not change: if a superseded/failed transition has already checked Off
  // while leaving scene ownership behind, clicking the already-checked radio emits no
  // change event. Off is an idempotent ACTION as well as a radio value — every click must
  // force teardown and restore native positions.
  vizOffRadio?.addEventListener('click', () => {
    if (_lammpsMode) { _lammpsViz('off'); return }
    _allDisplaysOff()
    vizOffRadio.checked = true   // _allDisplaysOff's teardowns leave this set; keep it explicit
  })

  // ── LAMMPS viz (a CPU-fallback run shown in THIS card via the LAMMPS controller) ──
  // Same 4 mutually-exclusive views as oxDNA (radio group), driven by `lammpsDisplay`.
  // Only ONE radio fires `change` per switch, so each call clears the prior overlay then
  // shows the selected view. No field arrows / heavy-rep (LAMMPS is coarse-grained only).
  async function _lammpsViz(kind, isCurrent = () => true) {
    lammpsDisplay?.stopAndRestore()
    trajPlayer.stop()
    if (trajControls) trajControls.style.display = 'none'
    _flexScale.hide()
    const id = _selectedId
    if (kind === 'off' || !id || !lammpsDisplay) { _syncVizOffRadio(); return }
    if (kind === 'display') {
      const phases = new Map()
      const onProgress = progress => {
        phases.set(progress.phase, progress)
        renderLammpsDisplayProgress(displayStatus, phases)
      }
      const r = await lammpsDisplay.displayJob(
        id, alignToggle ? alignToggle.checked : true, onProgress,
      )
      _setDisplayStatus(r.ok ? `Showing the final structure (${r.n} beads)` : (r.reason || 'not ready'),
                        r.ok ? _C.ok : _C.warn)
    } else if (kind === 'flex') {
      const phases = new Map()
      const onProgress = progress => {
        phases.set(progress.phase, progress)
        renderLammpsDisplayProgress(flexStatus, phases)
      }
      const r = await lammpsDisplay.displayRmsf(
        id, alignToggle ? alignToggle.checked : true, onProgress,
      )
      if (r.ok) {
        _setFlexStatus(`Avg structure · RMSF ${_fmtNm(r.min)} → ${_fmtNm(r.max)} · ${r.nFrames ?? '?'} frames`, _C.ok)
        _flexScale.show({ title: 'RMSF (nm)', min: r.min, max: r.max, mapType: 'flex',
          onRecolor: (lo, hi, cmap) => lammpsDisplay.recolorRmsf(lo, hi, cmap) })
      } else { _setFlexStatus(r.reason || 'not ready', _C.warn); if (flexToggle) flexToggle.checked = false; _syncVizOffRadio() }
    } else if (kind === 'deviation') {
      const phases = new Map()
      const onProgress = progress => {
        phases.set(progress.phase, progress)
        renderLammpsDisplayProgress(autorefineDevStatus, phases)
      }
      const r = await lammpsDisplay.displayDeviation(
        id, alignToggle ? alignToggle.checked : true, onProgress,
      )
      if (r.ok) {
        _setDevStatus(`Mean vs design — ${_fmtNm(r.min)} (green) → ${_fmtNm(r.max)} (red), mean ${_fmtNm(r.mean)}`, '#3fb950')
        _flexScale.show({ title: 'Deviation (nm)', min: r.min, max: r.max, mapType: 'deviation',
          onRecolor: (lo, hi, cmap) => lammpsDisplay.recolorDeviation(lo, hi, cmap) })
      } else { _setDevStatus(r.reason || 'not ready', _C.warn); if (autorefineDevToggle) autorefineDevToggle.checked = false; _syncVizOffRadio() }
    } else if (kind === 'traj') {
      const phases = new Map()
      const onProgress = progress => {
        phases.set(progress.phase, progress)
        renderLammpsDisplayProgress(trajStatus, phases)
      }
      const r = await lammpsDisplay.loadTrajectory(
        id, alignToggle ? alignToggle.checked : true, onProgress,
      )
      if (!isCurrent()) return
      if (r.ok) { if (trajControls) trajControls.style.display = ''; trajPlayer.setTrajectory(r.n_frames, r.markers)
        _setTrajStatus(`${r.n_frames} frames — play or scrub`, _C.ok) }
      else { _setTrajStatus(r.reason || 'no trajectory', _C.warn); if (trajToggle) trajToggle.checked = false; _syncVizOffRadio() }
    }
  }

  // Entry point (called by the unified list when a LAMMPS [L] run is selected): switch this
  // card into LAMMPS-viz mode. Reuses the oxDNA viz card DOM; the oxDNA handlers stand down.
  function selectLammpsJob(node) {
    if (!node) return
    if (!_lammpsMode && oxdnaDisplay?.isActive?.()) _allDisplaysOff()   // clear any oxDNA overlay
    _lammpsMode = true
    _lammpsNode = node
    _selectedId = node.job_id
    lammpsDisplay?.stopAndRestore()
    trajPlayer.stop()
    if (trajControls) trajControls.style.display = 'none'
    if (detailEl) detailEl.style.display = 'none'   // oxDNA stage detail doesn't apply to a LAMMPS run
    const viewable = !!node.viewable
    for (const t of [displayToggle, flexToggle, autorefineDevToggle, trajToggle]) {
      if (!t) continue
      t.checked = false
      t.disabled = !viewable
      const lab = t.closest('label')
      if (lab) { lab.style.opacity = viewable ? '1' : '0.5'; lab.style.cursor = viewable ? 'pointer' : 'not-allowed' }
    }
    // The strain map is oxDNA-only (the LAMMPS controller has no strain endpoint) —
    // stays locked for the whole LAMMPS session regardless of `viewable`.
    if (strainToggle) {
      strainToggle.checked = false
      strainToggle.disabled = true
      if (strainMetricSel) strainMetricSel.disabled = true
      if (strainAggregationSel) strainAggregationSel.disabled = true
      const lab = strainToggle.closest('label')
      if (lab) {
        lab.style.opacity = '0.5'; lab.style.cursor = 'not-allowed'
        lab.title = 'Strain maps are oxDNA-only (not available for a LAMMPS run)'
      }
    }
    if (vizOffRadio) vizOffRadio.checked = true
    _setDisplayStatus(viewable ? '' : 'Run still in progress — viz unlocks when it finishes.', _C.dim)
  }

  // ── Live mode took over the bead overlay → drop our relaxed/flex/traj overlay ─
  // The live controller dispatches this before applying its first frame, so the
  // shared bead overlay isn't fought over (Live and the job-display overlays are
  // mutually exclusive).  We also clear + LOCK the three display toggles for the
  // duration of the live session so a click can't create a conflict.
  window.addEventListener('nadoc:oxdna-live-start', () => {
    if (oxdnaDisplay?.isActive()) _allDisplaysOff()
    _updateButtons(_selectedJob())   // disable display / flex / traj toggles
  })
  // Live stopped → re-enable the toggles (subject to their normal job-state gating).
  window.addEventListener('nadoc:oxdna-live-stop', () => {
    _updateButtons(_selectedJob())
  })

  // ── Pause display when leaving the Dynamics tab ───────────────────────────
  // …except for the view-only tabs (Photo), which exist to render whatever is on
  // screen: a relaxed frame, a scrubbed trajectory frame, an RMSF/deviation
  // colouring. Tearing the display down there would photograph the un-simulated
  // design. Polling still stops off-Dynamics — the overlay is already drawn.
  // See display_tab_policy.js.
  window.addEventListener('nadoc:left-tab-change', (e) => {
    const tab = e.detail?.activeTab
    if (!e.detail?.navigationOnly && shouldTearDownDisplays(tab)) {
      // keepCache: leaving the tab is not "I'm done with this job". Dropping `_traj`
      // here costs a full re-download on return — 1 GB / minutes on a production run —
      // and the Animations tab's authoring preview drives this same controller, so a
      // trip to Feature Log would otherwise bin the trajectory the user is scrubbing.
      if (oxdnaDisplay?.isActive()) _allDisplaysOff({ keepCache: true })
    }
    if (sidebarPanelVisible(e.detail, 'dynamics')) {
      if (_base.isOpen()) _onOpen()
    } else {
      _base.clearPoll()
    }
  })

  // ── Design changed (edit OR feature-log seek) → re-evaluate out-of-date ────
  // Only known jobs for this part can change freshness. Discovery belongs to
  // panel opens, document switches and explicit job actions, never geometry edits.
  let _designChangeRefreshTimer = null
  window.addEventListener('nadoc:design-changed', event => {
    _designFreshnessEpoch++
    // A design edit makes a re-run no longer redundant; drop any live deviation/strain
    // overlay (neither matches the edited design any more).  The DATA stays available
    // for the job (a historical result) — the toggles re-enable on re-selection.
    _autorefineCleanForDesign = false
    if (oxdnaDisplay?.mode() === 'deviation') _setDeviationOff()
    if (oxdnaDisplay?.mode() === 'strain') _setStrainOff()
    _metricsCard?.refresh()      // cached twist/curve/bp graphs no longer match the edited design
    // Staleness is historical UI metadata, not part of applying the selected
    // Feature Log state. Coalesce rapid scrubs and let the scene paint first.
    clearTimeout(_designChangeRefreshTimer)
    const freshness = event.detail?.simulation_freshness?.oxdna
    if (freshness) {
      _jobs = _jobs.map(job => freshness[job.job_id] ? { ...job, ...freshness[job.job_id] } : job)
      _renderList()
      _updateButtons(_selectedJob())
      return
    }
    const path = _currentPartPath()
    if (!_base.isOpen() || !filterJobsForPart(_jobs, path, false).length) return
    _designChangeRefreshTimer = setTimeout(() => {
      if (_base.isOpen() && path === _currentPartPath()) void _fetchJobs()
    }, 150)
  })

  // ── Design switched/opened → re-filter the list to the new design ─────────
  // Without this the list keeps showing the previous design's jobs (and the
  // selection/display belong to the old design).  Mirrors md_jobs_panel.
  window.addEventListener('nadoc:workspace-path-change', () => {
    // Document reset may already have discarded the renderer's trajectory.
    // Still reset the player and checked controls belonging to that document.
    _allDisplaysOff()
    _selectedId = null
    void submodel?.select('oxdna', null)
    _hideDetail()
    _resetControlsToDefaults()   // drop the previous design's relaxation/run settings
    _updateButtons(null)
    _emitJobSelected()
    if (!_base.isOpen()) _renderList()   // re-filter cached jobs to the new path
    else _fetchJobs()                    // fresh fetch + re-filter
  })

  // Graphs & Metrics card — a child module reading the panel's job selection.
  const _metricsCard = initOxdnaMetricsCard({
    getSelectedJob: _selectedJob,
    getJobs: () => _jobs,
  })

  // Export-trajectory card — pick a composite frame range → multi-frame PDB (ChimeraX) or
  // oxDNA .top+.dat (oxView). Reads the panel's selection + job list directly (like the metrics
  // card); it self-rebuilds on the `nadoc:oxdna-job-selected` event this panel already fires.
  initOxdnaExportCard({
    getSelectedJob: _selectedJob,
    getJobs: () => _jobs,
    runConfig: runConfigForJob,
    getTrajectoryMeta: api.getOxdnaTrajectoryMeta,
    onExport: ({ jobId, lo, hi, format }) => api.exportOxdnaTrajectory(jobId, { lo, hi, format }),
    getExportProgress: api.getOxdnaExportProgress,
  })

  // Cross-engine Shape Comparison was archived on 2026-08-27. Its standalone
  // implementation and tests remain in shape_compare_card.js for possible revival.

  // initial availability probe (cheap) so the status line is populated.
  _checkAvailable()
  _base.initCollapsed(true)   // apply persisted collapse; fires _onOpen if starting open

  return {
    refresh: _fetchJobs, getSelectedJob: _selectedJob, ensureJobCurrent: _ensureJobCurrent,
    refreshControls: () => _updateButtons(_selectedJob()),
    onRunElementsChanged: _runElementsChanged,
    restoreSubmittedDesign: async (jobId) => {
      const job = _jobs.find(j => j.job_id === jobId)
      return job ? restoreSubmittedDesign({ job, rollFn: api.rollOxdnaJobDesign, refetch: _fetchJobs }) : false
    },
    // Start a new oxDNA relaxation (the front-door "Relax" action) — used by the unified
    // Simulate master card's context Run button when nothing / an oxDNA job is selected,
    // so the GPU-busy dialog + disk forecast + sequence guard all stay in one place.
    launchRelax: _launchRelax,
    // Session-only set of job ids created by an Autorefine run → the [AR] tag; the master
    // card reads this to tag those rows in the unified list (it can't come from the backend).
    autorefineJobIds: () => _arJobIds,
    // Select a job in this panel's list (highlight the row + populate every card) exactly
    // as a row click does. Refetches first if the job isn't in the list yet (a job the
    // poll hasn't picked up).
    getSelectedThermalStage: () => thermalSelection.stageFor(_selectedId),
    getSelectedProgress: jobId => jobId === _selectedId ? _progress : null,
    selectJob: async (jobId, { thermalStage = null } = {}) => {
      if (!jobId) return
      if (!_jobs.find((j) => j.job_id === jobId)) await _fetchJobs()
      return _selectJob(jobId, { confirmTrajUnload: true, thermalStage })
    },
    copyJob: _copyJob,
    openJobSettings: async (jobId) => {
      if (!_jobs.find(job => job.job_id === jobId)) await _fetchJobs()
      const cached = _jobs.find(item => item.job_id === jobId)
      const job = await Promise.resolve(api.getOxdnaJob?.(jobId)).catch(() => null) || cached
      if (job) (oxdnaJobEditable(job) ? _wizard.openEditable(job) : _wizard.openReadOnly(job))
    },
    canEditJob: (jobId) => oxdnaJobEditable(_jobs.find(job => job.job_id === jobId)),
    // Show a LAMMPS (CPU-fallback) run in this same viz card — same oxDNA2 bead model, so the
    // same display/RMSF/deviation/trajectory tools apply (driven by the LAMMPS controller).
    selectLammpsJob,
    // Drop the selection without unloading anything (the unified Simulate list routes its own
    // click-the-selected-row-to-deselect here).
    deselectJob: _deselectJob,
    // Consolidated Archive/Delete (the section-level #simulate-job-actions dispatches to the
    // selected node's engine panel; both operate on this panel's currently-selected job).
    deleteSelected, archiveSelected,
  }
}
