import { setDisclosureIcon } from './primitives/disclosure.js'
import { initSolverClusterCard, remoteSolverStatus } from './solver_cluster_card.js'
/**
 * SNUPI FEM jobs panel — launch + monitor a native SNUPI shape prediction on the
 * currently-loaded design.  Sibling of cando_jobs_panel.js: SNUPI is the SAME in-process
 * FEM (scipy — no GPU, no external simulator), run with the anisotropic SNUPI material
 * law (validated ≥ CanDo vs MD at $0), so there is no availability gate and no seed
 * handoff.  Two run modes:
 *
 *   • "Coarse" → the LINEAR solve (fast, interactive preview).
 *   • "Fine"   → the geometrically-NONLINEAR corotational solve (~1 min).
 *
 * REST-poll based (no WebSocket), exactly like the CanDo/mrDNA/oxDNA panels: while a job
 * is queued/running the panel polls GET /snupi/jobs + /snupi/jobs/{id}/progress.
 *
 * The predicted shape is Physical-layer / display-only.  A completed job exposes four
 * mutually-exclusive display modes via the snupiDisplay dep: Predicted shape (deform),
 * Flexibility map (RMSF), Deviation from design (RMSD), and CanDo-style cylinders.
 *
 * Advanced knobs: Load steps + Compute RMSF (as CanDo) plus a MATERIAL selector — SNUPI
 * (anisotropic + couplings + compliant crossovers) vs CanDo (isotropic baseline, for an
 * in-tab A/B comparison against the same solver).
 *
 * Factory: initSnupiJobsPanel({ snupiDisplay, getWorkspacePath, getSelection }) →
 * { refresh, getSelectedJob, selectJob, deleteSelected }.  All cohesive logic lives here
 * (module-first law); main.js only imports + inits + does thin wiring.
 */

import { store } from '../state/store.js'
import { initJobsPanelBase } from './jobs_panel_base.js'
import { selectionUpdatesVisualization } from './visualization_selection_policy.js'
import { showToast } from './toast.js'
import { filterJobsForPart } from './md_jobs_panel.js'
import { buildJobListModel, jobListSignature } from './jobs_panel_model.js'
import { renderJobList } from './jobs_panel_render.js'
import { formatJobTime } from '../scene/trajectory_range.js'
import { confirmNoConcurrentJob } from './job_activity.js'
import { initSnupiMetricsCard } from './snupi_metrics_card.js'
import { initForcesCard } from './forces_card.js'
import { initOxdnaAnchorsSetup } from './oxdna_anchors_setup.js'
import * as api from '../api/client.js'
import { renderSnupiDynamicsTimeline } from './snupi_stage_timeline.js'

const POLL_MS = 1500
export const SNUPI_LAUNCH_RESOURCE = Object.freeze({ usesGpu: false })

const _C = { ok: '#5cb85c', warn: '#e0a800', err: '#d9534f', accent: '#4a9eff', dim: '#8a8a8a' }

const SNUPI_DISPLAY_PHASE_LABELS = {
  'display-data': 'Load predicted positions', snapshot: 'Build snapshot geometry',
  'display-download': 'Download predicted positions',
  'display-decode': 'Decode predicted positions',
  'compact-view': 'Prepare bounded result view', 'compact-download': 'Download compact result',
  'trajectory-frame': 'Download trajectory frame',
  rmsf: 'Load flexibility values', deviation: 'Compute deviation map',
  cylinders: 'Build CanDo cylinders', trajectory: 'Load thermal trajectory',
  transform: 'Transform display data', 'render-snapshot': 'Build snapshot scene',
  'reuse-scene': 'Reuse matching live scene', apply: 'Apply visualization',
  error: 'Visualization failed',
}

/** Render retained, labelled progress rows for a SNUPI visualization selection. */
export function renderSnupiDisplayProgress(el, phases) {
  if (!el) return
  el.replaceChildren()
  for (const [phase, p] of phases) {
    const row = document.createElement('div')
    row.dataset.snupiDisplayPhase = phase
    row.style.marginTop = el.childElementCount ? '4px' : '0'
    const track = document.createElement('div')
    track.style.cssText = 'height:4px;background:#21262d;border-radius:3px;overflow:hidden'
    const fill = document.createElement('div')
    fill.style.cssText = 'height:100%;background:#4a9eff;transition:width .15s'
    const pct = p.total ? Math.max(0, Math.min(100, (100 * p.done) / p.total)) : 0
    fill.style.width = `${pct}%`
    track.appendChild(fill)
    const label = document.createElement('div')
    label.style.cssText = 'margin-top:3px;color:#8b949e;font-size:10px'
    const count = p.total ? `${Math.min(p.done, p.total)} of ${p.total}` : 'working…'
    label.textContent = `${SNUPI_DISPLAY_PHASE_LABELS[phase] || phase} · ${count}`
    row.append(track, label)
    el.appendChild(row)
  }
}

// ── Pure helpers (unit-tested) ────────────────────────────────────────────────

/** Overall progress % string for a job + progress payload. */
export function formatProgress(job, progress) {
  if (!job) return ''
  if (job.status === 'completed') return '100%'
  if (['failed', 'stopped'].includes(job.status)) return ''
  const f = progress?.overall
  if (typeof f === 'number' && f > 0) return `${Math.round(f * 100)}%`
  if (job.status === 'running') return '…'
  return ''
}

/** Display name for a job: source-path stem, else the recorded design name. */
export function jobDisplayName(job) {
  if (!job) return ''
  const src = job.design_source_path
  if (src) {
    const stem = String(src).split('/').pop().replace(/\.[^.]+$/, '')
    if (stem) return stem
  }
  return job.design_name || 'design'
}

/** Is the job in an in-progress state (spinner / keep-polling)? */
export function snupiJobIsActive(job) {
  return ['queued', 'preparing', 'running'].includes(job?.status)
}

/**
 * Should a new FEM launch be blocked (pure; unit-tested)?  True while a launch is
 * mid-flight (``launching``) or ANY SNUPI FEM job is still active — the FEM runs
 * in-process, so ``confirmNoConcurrentJob`` (which only knows MD/oxDNA jobs) can't gate
 * it.  Enforces one-solve-at-a-time and swallows Coarse/Fine double-clicks.
 */
export function launchBlocked(launching, jobs, selectedJob) {
  if (launching) return true
  if (Array.isArray(jobs) && jobs.some(snupiJobIsActive)) return true
  return snupiJobIsActive(selectedJob)
}

/**
 * The SNUPI job a Stop button would act on: the one in flight, if any.
 *
 * The Stop button is visible only when this returns an active job. It targets the active job, not the
 * selected one: a freshly-launched run is what you want to stop, even if you have since clicked an
 * older completed run in the list.
 */
export function runningJob(jobs) {
  return (Array.isArray(jobs) ? jobs : []).find(snupiJobIsActive) || null
}

/** The E-field + anchor conditions a selected job ran with, for repopulating the cards on select
 *  (the SNUPI analog of oxDNA's `runConfigForJob`). SNUPI stores both directly on the job (asdict),
 *  not nested in a run_config, so this just normalizes them: `field` → the {field_pN, dir} object or
 *  null (→ the E-field card disables), `anchors` → the descriptor array or [] (→ the card clears). */
export function snupiRunConfig(job) {
  return {
    field: job?.field ?? null,
    anchors: Array.isArray(job?.anchors) ? job.anchors : [],
  }
}

/** Human name for the material law of a job. */
export function materialLabel(job) {
  return job?.material === 'cando' ? 'CanDo (isotropic)' : 'SNUPI'
}

/**
 * Which Advanced-card options are live, given the current ticks — and WHY not, when they aren't.
 *
 * The dependencies are real physics constraints the backend enforces with a 400, not styling:
 *  • Free ssDNA tails exist ONLY inside the Langevin engine. They never enter the static stiffness
 *    or the NMA (a floppy tail's near-zero eigenvalues would flood the 200-mode RMSF basis), so a
 *    Coarse/Fine static run cannot have them — and they are a SNUPI-material extension, so the
 *    isotropic CanDo baseline cannot either.
 *  • Hydrodynamics is a property of the dynamics friction, so it needs dynamics too.
 *  • Tails + hydrodynamics REQUIRE the coarse blob model: the exact per-bp friction is single-radius
 *    and cannot carry an ssDNA bead's smaller radius. So "Exact" is not offerable in that combination.
 *
 * Returned flags drive both the disabled state and the tooltip, so a box can never sit ticked while
 * being silently dropped from the request.
 */
export function advancedGuards({ dynamics = false, hydrodynamics = false, tails = false,
                                 material = 'snupi' } = {}) {
  const tailsReason = !dynamics
    ? 'Needs Langevin dynamics — free ssDNA tails exist only in the dynamics engine (never in the static solve or the NMA).'
    : material === 'cando'
      ? 'SNUPI material only — the CanDo isotropic baseline has no ssDNA chain model.'
      : null
  return {
    tailsDisabled: tailsReason !== null,
    tailsReason,
    hydroDisabled: !dynamics,
    hydroReason: dynamics ? null : 'Needs Langevin dynamics — hydrodynamic friction is a dynamics property.',
    coarseDisabled: !(dynamics && hydrodynamics),
    // Tails carry their own (smaller) hydrodynamic bead radius, which only the blob model can express.
    exactDisabled: dynamics && hydrodynamics && tails && material === 'snupi',
  }
}

/** Human name for the solver mode of a job. */
export function solverLabel(job) {
  if (job?.dynamics) {
    // Free ssDNA tails (overhangs/toeholds/dangling ends) simulated as explicit chains — a NADOC
    // extension beyond published SNUPI, so the label says so rather than letting it pass as SNUPI.
    const tails = job?.tails ? ' + ssDNA tails' : ''
    if (!job?.hydrodynamics) return `Dynamics (Langevin)${tails}`
    // Name the coarse-graining: a coarse run APPROXIMATES the RPY kinetics (1 bead per k bp), so it
    // must not read as the exact per-bp friction.
    return job?.hydro_coarse_bp
      ? `Dynamics (RPY, 1 bead/${job.hydro_coarse_bp} bp)${tails}`
      : `Dynamics (RPY, exact)${tails}`
  }
  return job?.nonlinear ? 'Fine (nonlinear)' : 'Coarse (linear)'
}

/**
 * Fine detail for a long-running dynamics solve: the GJF step counter, the measured step rate, and
 * the divergence-retry attempt. Rendered as a second line under the status.
 *
 * The step counter is the load-bearing bit — a multi-minute origami solve otherwise gives you no way
 * to tell a grinding run from a wedged one. The retry note explains the one case where the step count
 * legitimately goes BACKWARDS: on divergence the integrator halves dt and restarts the whole
 * trajectory (a 2×/4× wall-clock hit that used to be completely silent).
 */
export function solveDetailText(progress) {
  if (!progress) return ''
  const bits = []
  const { step, n_steps: nSteps, steps_per_s: rate, attempt } = progress
  if (typeof step === 'number' && nSteps) {
    bits.push(`step ${step.toLocaleString()}/${nSteps.toLocaleString()}`)
  }
  if (rate) bits.push(`${Math.round(rate).toLocaleString()} steps/s`)
  if (attempt) bits.push(`restart ${attempt} (dt halved — diverged)`)
  return bits.length ? `\n${bits.join(' · ')}` : ''
}

/** Human status line for the detail block. */
export function detailStatusText(job, progress) {
  if (["alpine", "runpod"].includes(job?.execution_target) && job.status !== "completed") return `${remoteSolverStatus(job)}${job.error ? ` · ${job.error}` : ""}`
  if (!job) return ''
  switch (job.status) {
    case 'queued':    return 'Queued — preparing to solve.'
    case 'preparing': return 'Writing the design snapshot…'
    case 'running': {
      const pct = formatProgress(job, progress)
      const eta = progress?.eta_seconds
      const etaStr = (typeof eta === 'number' && eta > 0) ? ` · ~${Math.ceil(eta)}s left` : ''
      // The worker names its phase for dynamics jobs. Building the hydrodynamic friction is a real,
      // slow, step-less phase — say so, or the bar looks stuck at 10% for no visible reason.
      const phase = progress?.phase ? ` · ${progress.phase}` : ''
      const head = `Solving ${materialLabel(job)} FEM — ${solverLabel(job)} ${pct}${etaStr}${phase}`
      return `${head}${solveDetailText(progress)}`
    }
    case 'completed': {
      const s = job.sim_seconds ? ` in ${job.sim_seconds}s` : ''
      const n = job.n_nodes ? ` · ${job.n_nodes} bp nodes` : ''
      return `Predicted (${materialLabel(job)}, ${solverLabel(job)})${s}${n}.`
    }
    case 'stopped': return 'Stopped.'
    case 'failed':  return `Failed: ${job.error || 'see error log'}`
    default:        return job.status || ''
  }
}

/** Timeline glyph for the job's single solver stage. */
export function stageChip(job) {
  const glyph = (st) => st === 'done' ? '●' : st === 'failed' ? '✗' : st === 'running' ? '◐' : '○'
  const stages = job?.stages?.length ? job.stages : [{ name: job?.nonlinear ? 'nonlinear' : 'linear', status: undefined }]
  return stages.map((s) => `${glyph(s.status)} ${s.name}`).join('  ')
}

/**
 * Completed-job summary HTML (material / solver / RMSF range).  Pure (unit-tested);
 * returns an HTML string the panel drops into the summary div, or '' when there's
 * nothing to show (job not completed).
 */
export function formatSummary(job) {
  if (!job || job.status !== 'completed') return ''
  const bits = [`<b>${materialLabel(job)}</b> · ${solverLabel(job)} solve`]
  if (job.n_nodes) bits.push(`${job.n_nodes} bp nodes`)
  if (typeof job.rmsf_min_nm === 'number' && typeof job.rmsf_max_nm === 'number') {
    bits.push(`RMSF ${job.rmsf_min_nm.toFixed(2)}–${job.rmsf_max_nm.toFixed(2)} nm`)
  }
  return bits.join(' · ')
}

// ── Factory ───────────────────────────────────────────────────────────────────

export function initSnupiJobsPanel({ snupiDisplay = null, getWorkspacePath = null, getSelection = null } = {}) {
  const $ = (id) => document.getElementById(id)
  const panel = $('snupi-jobs-panel')
  const heading = $('snupi-jobs-heading')
  const body = $('snupi-jobs-body')
  if (!panel || !body) return { refresh: () => {}, getSelectedJob: () => null, selectJob: () => {}, deleteSelected: () => false }

  const arrow = $('snupi-jobs-arrow')
  const coarseBtn = $('snupi-jobs-coarse-btn')
  const fineBtn = $('snupi-jobs-fine-btn')
  const advToggle = $('snupi-jobs-adv-toggle')
  const advArrow = $('snupi-jobs-adv-arrow')
  const advBody = $('snupi-jobs-adv-body')
  const displayToggle = $('snupi-display-toggle')
  const displayArrow = $('snupi-display-arrow')
  const displayCard = $('snupi-display-card')
  const stepsInput = $('snupi-jobs-n-steps')
  const rmsfInput = $('snupi-jobs-with-rmsf')
  const materialSelect = $('snupi-jobs-material')
  const dynamicsInput = $('snupi-jobs-dynamics')
  const hydroInput = $('snupi-jobs-hydrodynamics')
  const hydroCoarseInput = $('snupi-jobs-hydro-coarse')
  const tailsInput = $('snupi-jobs-tails')
  const showAll = $('snupi-jobs-show-all')
  const listEl = $('snupi-jobs-list')
  const detail = $('snupi-jobs-detail')
  const detailStatus = $('snupi-jobs-detail-status')
  const timeline = $('snupi-jobs-timeline')
  const summaryEl = $('snupi-jobs-summary')
  const detailError = $('snupi-jobs-detail-error')
  const stopBtn = $('snupi-jobs-stop-btn')
  const displayStatus = $('snupi-jobs-display-status')
  const modeRadios = () => Array.from(panel.querySelectorAll('.snupi-display-mode'))
  const checkedMode = () => modeRadios().find((r) => r.checked)?.value || 'off'
  const setMode = (value) => modeRadios().forEach((r) => { r.checked = r.value === value })

  let _jobs = []
  let _selectedId = null
  let _progress = null
  let _launching = false   // re-entrancy guard
  let _listSig = null
  const _legend = { el: null }

  const _selectedJob = () => _jobs.find((j) => j.job_id === _selectedId) || null

  // Canonical job-list model + renderer (converges to the oxDNA look). SNUPI jobs are flat
  // (no parent/child tree); the Coarse/Fine solver mode rides the leading-tag slot.
  function _rowCtx() {
    return {
      engine: 'snupi',
      selectedId: _selectedId,
      hierarchical: false,
      displayName: jobDisplayName,
      isActive: snupiJobIsActive,
      formatTime: formatJobTime,
      tags: (job) => [{
        text: job.nonlinear ? 'Fine' : 'Coarse', color: _C.dim,
        title: `${materialLabel(job)} · ${job.nonlinear ? 'Fine (nonlinear)' : 'Coarse (linear)'}`,
      }],
      rowSig: (j) => `${j.job_id}:${j.status}:${j.nonlinear ? 1 : 0}:${j.material || 'snupi'}`,
      colors: { dim: _C.dim, warn: _C.warn },
    }
  }

  // Graphs & Metrics card — a child module reading the panel's job selection.
  const _clusterCard = initSolverClusterCard({ mount: document.getElementById("snupi-cluster-card"), engine: "snupi", onChange: () => _updateLaunchButtons() })

  const _metricsCard = initSnupiMetricsCard({ getSelectedJob: _selectedJob })

  // Anchors + Electric-field cards — mimics of the oxDNA panel's, feeding the FEM solve
  // (C1/C2). The anchors card shares the exact oxDNA scope resolver (parameterised ids);
  // the field card is numeric-only (no in-scene gizmo, like CanDo).
  const _anchorsCard = initOxdnaAnchorsSetup({
    engine: 'snupi',
    getSelection: () => (getSelection ? getSelection() : null),
    ids: {
      toggle: 'snupi-anchors-toggle', arrow: 'snupi-anchors-arrow', body: 'snupi-anchors-body',
      add: 'snupi-anchors-add', clear: 'snupi-anchors-clear', list: 'snupi-anchors-list',
      status: 'snupi-anchors-status', glow: 'snupi-anchors-glow',
    },
  })
  const _efieldCard = initForcesCard({
    engine: 'snupi',
    getAnchorCount: () => _anchorsCard?.getAnchors?.()?.length || 0,
  })

  // ── Shared scaffold: collapse + advanced drawer + poll loop ────────────────────
  const _base = initJobsPanelBase({
    deferUntilVisible: true,
    section: 'snupi-jobs-panel',
    els: { heading, body, arrow, advToggle, advArrow, advBody },
    pollMs: POLL_MS,
    collapsible: false,   // engine header is a static label; Simulate owns the collapse
    hasActive: () => _hasActiveJob(),
    tick: () => _fetchJobs(),
    onOpen: () => _onOpen(),
  })
  // Display card (the mutually-exclusive viz-mode radios) — collapsible, starts open.
  if (displayToggle) {
    displayToggle.addEventListener('click', () => {
      const hidden = displayCard.style.display === 'none'
      displayCard.style.display = hidden ? '' : 'none'
      if (displayArrow) setDisclosureIcon(displayArrow, hidden)
    })
  }

  // ── Advanced-card guards ──────────────────────────────────────────────────────
  // A dependent option is disabled AND unticked when its prerequisite is off, so the card can never
  // show a ticked box whose flag the request drops (the failure mode this replaces: ticking "Free
  // ssDNA tails" without dynamics looked armed, then ran an ordinary static solve with no tails and
  // no error). The backend rejects the same combinations with a 400 — this just stops you getting
  // there. See advancedGuards() for why each dependency exists.
  function _syncAdvancedGuards() {
    const g = advancedGuards({
      dynamics:      !!dynamicsInput?.checked,
      hydrodynamics: !!hydroInput?.checked,
      tails:         !!tailsInput?.checked,
      material:      materialSelect?.value === 'cando' ? 'cando' : 'snupi',
    })
    const gate = (input, disabled, reason) => {
      if (!input) return
      if (disabled) input.checked = false      // never leave a dropped flag looking armed
      input.disabled = disabled
      const label = input.closest('label')
      if (label) {
        label.style.opacity = disabled ? '0.45' : '1'
        if (reason) label.dataset.guardReason = reason
        else delete label.dataset.guardReason
      }
      input.title = reason || ''
    }
    gate(tailsInput, g.tailsDisabled, g.tailsReason)
    gate(hydroInput, g.hydroDisabled, g.hydroReason)

    if (hydroCoarseInput) {
      hydroCoarseInput.disabled = g.coarseDisabled
      const exact = Array.from(hydroCoarseInput.options).find((o) => o.value === '')
      if (exact) {
        exact.disabled = g.exactDisabled
        // Tails need a blob radius the exact per-bp friction cannot express — fall back to the
        // calibrated default rather than letting a doomed combination be submitted.
        if (g.exactDisabled && hydroCoarseInput.value === '') hydroCoarseInput.value = '8'
      }
      const label = hydroCoarseInput.closest('label')
      if (label) label.style.opacity = g.coarseDisabled ? '0.45' : '1'
    }
  }

  for (const el of [dynamicsInput, hydroInput, tailsInput, materialSelect]) {
    el?.addEventListener('change', _syncAdvancedGuards)
  }
  _syncAdvancedGuards()

  // ── Run (Coarse = linear preview; Fine = nonlinear corotational) ──────────────
  function _updateLaunchButtons() {
    const busy = launchBlocked(_launching, _jobs, _selectedJob())
    for (const btn of [coarseBtn, fineBtn]) {
      if (!btn) continue
      btn.disabled = busy
      btn.style.cursor = busy ? 'not-allowed' : 'pointer'
      btn.style.opacity = busy ? '0.5' : '1'
    }
    _syncStopBtn()
  }

  /** Only expose Stop while this document has an active SNUPI job. */
  function _syncStopBtn() {
    if (!stopBtn) return
    const active = !!runningJob(_jobs)
    stopBtn.disabled = !active
    const row = document.getElementById('snupi-stop-row')
    if (row) row.style.display = active ? 'flex' : 'none'
  }

  async function _launch(nonlinear) {
    if (launchBlocked(_launching, _jobs, _selectedJob())) return
    _launching = true
    _updateLaunchButtons()
    let optimisticId = null
    try {
      // SNUPI is a CPU FEM solve. Treating it as the guard's default GPU job made
      // a running oxDNA/NAMD job intercept Coarse/Fine clicks with an irrelevant
      // GPU-contention prompt, so no SNUPI request was submitted unless that hidden
      // prompt was explicitly accepted.
      if (!_clusterCard.isRemote() && !(await confirmNoConcurrentJob(SNUPI_LAUNCH_RESOURCE))) return
      const anchors = _anchorsCard.getAnchors()
      const fieldSpec = _efieldCard.getFieldSpec()
      const fieldOn = _efieldCard.isEnabled()
      const mat = materialSelect?.value === 'cando' ? 'cando' : 'snupi'
      const dynamicsOn = dynamicsInput ? !!dynamicsInput.checked : false
      const body_ = {
        nonlinear,
        n_steps:   Math.max(1, parseInt(stepsInput?.value, 10) || 20),
        with_rmsf: rmsfInput ? !!rmsfInput.checked : true,
        material:  mat,
        dynamics:      dynamicsOn,
        // Free ssDNA tails exist only inside the Langevin engine (never in the static solve / NMA),
        // so a ticked box without dynamics is not a request we can honour — don't send it.
        tails:         dynamicsOn && !!tailsInput?.checked,
        hydrodynamics: hydroInput ? !!hydroInput.checked : false,
        // '' = exact (1 bead/bp). The exact friction is dense O(N²) — the backend refuses (413) if it
        // would not fit, rather than let the OOM killer take the machine.
        hydro_coarse_bp: parseInt(hydroCoarseInput?.value, 10) || null,
        autostart: true,
        design_source_path: getWorkspacePath?.() || null,
        anchors: anchors.length ? anchors : null,
        field:   fieldOn ? { field_pN: fieldSpec.field_pN, dir: fieldSpec.dir } : null,
      }
      const execution = await _clusterCard.prepareLaunch(body_)
      if (!execution) return
      Object.assign(body_, execution)
      optimisticId = `snupi-launch-${Date.now()}`
      window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed', { detail: {
        select: true,
        node: {
          engine: 'snupi', job_id: optimisticId, status: 'preparing',
          nonlinear, design_name: 'SNUPI', design_source_path: getWorkspacePath?.() || null,
          progress_fraction: 0, phase: 'Creating job',
          stages: [{ name: nonlinear ? 'nonlinear' : 'linear', status: 'preparing' }],
        },
      } }))
      const job = await api.createSnupiJob(body_)
      if (!job) {
        window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed', {
          detail: { removeJobId: optimisticId },
        }))
        optimisticId = null
        showToast(api.lastErrorMessage() || 'Failed to start SNUPI FEM prediction', { severity: 'error' })
        return
      }
      _selectedId = job.job_id
      window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed', { detail: {
        removeJobId: optimisticId, node: { ...job, engine: 'snupi' }, select: true,
      } }))
      optimisticId = null
      await _fetchJobs()
    } catch (error) {
      showToast(error.message || 'Failed to start SNUPI FEM prediction', { severity: 'error' })
    } finally {
      if (optimisticId) {
        window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed', {
          detail: { removeJobId: optimisticId },
        }))
      }
      _launching = false
      _updateLaunchButtons()
    }
  }
  coarseBtn?.addEventListener('click', () => _launch(false))
  fineBtn?.addEventListener('click', () => _launch(true))

  // ── Jobs list + poll ────────────────────────────────────────────────────────
  async function _fetchJobs() {
    const all = await api.listSnupiJobs()
    if (!Array.isArray(all)) return
    const selectedBefore = _selectedJob()
    _jobs = filterJobsForPart(all, getWorkspacePath?.() || null, showAll?.checked)
    // Assembly launches historically have design_source_path=null because the
    // editor's part workspace path is intentionally unset in assembly mode. A job
    // selected by the unified card is still authoritative by id; retain it across
    // polls even though the part-path filter cannot classify it.
    if (selectedBefore && !_jobs.some(job => job.job_id === selectedBefore.job_id)) {
      _jobs.unshift(selectedBefore)
    }
    _renderList()
    _updateLaunchButtons()
    if (_selectedId) {
      _progress = await api.getSnupiProgress(_selectedId)
      const job = _selectedJob()
      // Live-follow: re-apply the active display mode when a running job completes.
      if (job && job.status === 'completed' && snupiDisplay?.deformActive?.()
          && snupiDisplay.deformJobId?.() === _selectedId) {
        await snupiDisplay.refresh?.()
      }
      _renderDetail()
    }
    _notifyIfJobsChanged()
    _base.schedulePoll()
  }

  // Wake the master job list + progress bar (simulate_jobs.js) whenever THIS panel's job
  // set/statuses change — the idle-wake contract (the master self-polls only while it
  // already holds an active node).
  let _prevJobsSig = null
  function _notifyIfJobsChanged() {
    const sig = _jobs.map(j => `${j.job_id}:${j.status}`).sort().join('|')
    if (_prevJobsSig !== null && sig !== _prevJobsSig) {
      window.dispatchEvent(new CustomEvent('nadoc:sim-jobs-changed'))
    }
    _prevJobsSig = sig
  }

  function _hasActiveJob() {
    return launchBlocked(false, _jobs, _selectedJob())
  }

  function _renderList() {
    if (!listEl) return
    const ctx = _rowCtx()
    const sig = jobListSignature(_jobs, ctx)
    if (sig === _listSig && listEl.childElementCount > 0) return
    _listSig = sig
    renderJobList(listEl, buildJobListModel(_jobs, ctx), {
      onClick: (jobId) => (jobId === _selectedId ? _deselectJob() : _selectJob(jobId)),
      emptyText: 'No SNUPI FEM jobs for this design yet.',
      dimColor: _C.dim,
      legendState: _legend,
    })
  }

  let _displayChosen = false
  async function _selectJob(jobId) {
    const request = ++_displayRequest
    _displayLoading = false
    if (snupiDisplay?.deformJobId?.() !== jobId) snupiDisplay?.stopDeform?.()
    _metricsCard?.refresh()
    _selectedId = jobId
    const progress = await api.getSnupiProgress(jobId)
    if (request !== _displayRequest || _selectedId !== jobId) return
    _progress = progress
    if (selectionUpdatesVisualization(_selectedJob())) _applyRunConfig(_selectedJob())
    _renderList()
    _renderDetail()
    if (!_displayChosen && _selectedJob()?.status === 'completed' && checkedMode() === 'off') setMode('cando')
    if (selectionUpdatesVisualization(_selectedJob())) await _retargetDisplayToSelection()
    _base.schedulePoll()
  }

  /** Clicking the ALREADY-selected row deselects it: the highlight + detail clear, but the
   *  overlay stays on screen and snupiDisplay keeps its loaded data (deselecting never
   *  discards cached visualization — only selecting a DIFFERENT job retargets it, via
   *  `_retargetDisplayToSelection`, deliberately not called here). */
  function _deselectJob() {
    _displayRequest++; _displayLoading = false
    snupiDisplay?.cancelPending?.()
    _metricsCard?.refresh()
    _selectedId = null
    _progress = null
    _renderList()
    _renderDetail()
    _base.schedulePoll()
  }

  /** Repopulate E-field + Anchors from a running selection. The shared selection policy keeps
   *  these visualization inputs stable for deselection and historical job inspection. */
  function _applyRunConfig(job) {
    if (!job) return
    const cfg = snupiRunConfig(job)
    _efieldCard?.applyConfig?.(cfg.field)
    _anchorsCard?.applyConfig?.(cfg.anchors)
  }

  /** When a display mode is active and the user selects a DIFFERENT job, retarget the
   *  active mode to the newly-selected job. */
  async function _retargetDisplayToSelection() {
    if (!snupiDisplay || checkedMode() === 'off') return
    if (snupiDisplay.deformJobId?.() === _selectedId) return
    const mode = checkedMode()
    const job = _selectedJob()
    const canShow = mode !== 'off' && job?.status === 'completed'
      && (mode !== 'flex' || !!job?.rmsf_max_nm)
    if (!canShow) {
      snupiDisplay.stopDeform?.(); setMode('off'); _syncDisplayStatus()
      return
    }
    await _onModeChange()
  }

  function _renderDetail() {
    const job = _selectedJob()
    _clusterCard.showJob(job)
    _syncDisplayModes()
    if (!detail) return
    if (!job) { detail.style.display = 'none'; _syncDisplayStatus(); return }
    detail.style.display = ''
    if (detailStatus) detailStatus.textContent = detailStatusText(job, _progress)
    if (timeline && !renderSnupiDynamicsTimeline(timeline, { ...job, ..._progress, status: job.status })) timeline.textContent = stageChip(job)
    if (summaryEl) {
      const html = formatSummary(job)
      summaryEl.style.display = html ? '' : 'none'
      summaryEl.innerHTML = html
    }
    // NO progress bar here: the one bar lives in the unified Jobs card, fed by the live
    // `progress_fraction` this engine stamps on running jobs. See index.html.
    if (detailError) {
      detailError.style.display = job.status === 'failed' ? '' : 'none'
      detailError.textContent = job.status === 'failed' ? (job.error || 'Solve failed.') : ''
    }
    _syncStopBtn()
    _syncDisplayStatus()
    _metricsCard?.sync()
  }

  /** Gate the always-visible Display card's radios: enabled only for a completed job. */
  function _syncDisplayModes() {
    const job = _selectedJob()
    const ready = job?.status === 'completed'
    // Deselecting leaves the previous job's overlay up (cached, not cleared), so "Off"
    // stays clickable with nothing selected — otherwise it could only be taken down by
    // re-selecting the job first.
    const overlayUp = !!snupiDisplay?.deformActive?.()
    modeRadios().forEach((r) => {
      if (r.value === 'off') { r.disabled = !snupiDisplay || (!ready && !overlayUp); return }
      const needsRmsf = r.value === 'flex'
      const needsTraj = r.value === 'trajectory'   // only dynamics jobs cache a trajectory
      r.disabled = !ready || !snupiDisplay || (needsRmsf && !job?.rmsf_max_nm) || (needsTraj && !job?.dynamics)
    })
  }

  /** Readout under the radios: the active mode + its scalar range / RMSD. */
  let _displayLoading = false
  const _displayLoadPhases = new Map()
  function _showDisplayProgress(p) {
    if (!p || !displayStatus) return
    if (p.reset) _displayLoadPhases.clear()
    if (p.phase) _displayLoadPhases.set(p.phase, {
      done: Math.max(0, Number(p.done) || 0), total: Math.max(0, Number(p.total) || 0),
    })
    renderSnupiDisplayProgress(displayStatus, _displayLoadPhases)
  }
  function _syncDisplayStatus() {
    if (!displayStatus || _displayLoading) return
    _displayLoadPhases.clear()
    const mode = snupiDisplay?.mode?.()
    if (!mode) { displayStatus.textContent = ''; return }
    const s = snupiDisplay?.lastStats?.()
    if (mode === 'flex' && s?.kind === 'flex') {
      displayStatus.textContent = `Flexibility (RMSF) ${s.min.toFixed(2)}–${s.max.toFixed(2)} nm`
    } else if (mode === 'deviation' && s?.kind === 'deviation') {
      displayStatus.textContent =
        `Deviation from design — RMSD ${s.rmsd.toFixed(2)} nm (max ${s.max.toFixed(2)} nm)`
    } else if (mode === 'cando' && s?.kind === 'cando') {
      displayStatus.textContent =
        `Coarse FEM output — ${s.helices} helix tubes, ${s.joints} crossover joints`
    } else {
      displayStatus.textContent = mode === 'trajectory' ? `Thermal trajectory · ${s?.frames || 0} frames` : 'Showing predicted shape.'
    }
    if (s?.large) displayStatus.textContent += ` · ${s.representation}`
  }

  // ── Control buttons ───────────────────────────────────────────────────────────
  if (stopBtn) {
    stopBtn.addEventListener('click', async () => {
      // Stop the job that is actually IN FLIGHT, not merely the selected one — you may have clicked
      // an older completed run in the list while the new one is still solving.
      const job = runningJob(_jobs)
      if (!job) return
      await api.stopSnupiJob(job.job_id)
      await _fetchJobs()
    })
  }
  // Delete the selected SNUPI job. Invoked by the consolidated #simulate-job-actions
  // Delete button (dispatched by the master card on the selected node).
  async function deleteSelected({ onDeleting = () => {} } = {}) {
    if (!_selectedId) return false
    const deletingId = _selectedId
    onDeleting([deletingId])
    const r = await api.deleteSnupiJob(deletingId)
    if (r?.ok) {
      if (!_selectedId || _selectedId === deletingId) _stopDisplays()
      if (_selectedId === deletingId) _deselectJob()
      await _fetchJobs()
      return true
    }
    showToast(api.lastErrorMessage() || 'Delete failed', { severity: 'error' })
    return false
  }

  // ── Display-mode radios (Off / Predicted shape / Flexibility / Deviation / CanDo) ──
  const _MODE_FNS = { deform: 'showDeform', flex: 'showFlex', deviation: 'showDeviation', cando: 'showCandoStyle', trajectory: 'showTrajectory' }
  let _displayRequest = 0
  async function _onModeChange() {
    const request = ++_displayRequest
    _displayLoading = false
    const selected = _selectedId
    if (!snupiDisplay) { setMode('off'); return }
    const mode = checkedMode()
    // The controller cancels playback and pending loads when beginning a new mode.
    if (mode === 'off') { snupiDisplay.stopDeform?.(); _syncDisplayStatus(); return }
    if (!_selectedId) { setMode('off'); return }
    _displayLoading = true
    _showDisplayProgress({ reset: true })
    let r
    try {
      r = await snupiDisplay[_MODE_FNS[mode]]?.(
        _selectedId, p => { if (request === _displayRequest) _showDisplayProgress(p) },
        { reuseLiveGeometry: !store.getState().assemblyActive && _selectedJob()?.out_of_date === false,
          nNucleotides: _selectedJob()?.n_nucleotides },
      )
    } catch (err) {
      r = { ok: false, reason: err?.message || 'load failed' }
    }
    if (request !== _displayRequest || selected !== _selectedId || checkedMode() !== mode) return
    _displayLoading = false
    if (!r?.ok) {
      setMode('off'); snupiDisplay.stopDeform?.()
      _showDisplayProgress({ phase: 'error', done: 1, total: 1 })
      showToast(r?.reason || (mode === 'flex' ? 'RMSF not available for this job'
        : 'Predicted positions not ready'), { severity: 'warn' })
      return
    }
    _syncDisplayStatus()
  }
  modeRadios().forEach((r) => r.addEventListener('change', () => { _displayChosen = true; _onModeChange() }))
  if (showAll) showAll.addEventListener('change', _fetchJobs)

  // ── Cross-panel coordination ──────────────────────────────────────────────────
  function _stopDisplays() {
    _displayRequest++; _displayLoading = false
    snupiDisplay?.stopAndRestore?.()
    setMode('off')
    _syncDisplayStatus()
    _metricsCard?.refresh()
  }
  window.addEventListener('nadoc:left-tab-change', (e) => {
    if (e.detail?.from === 'dynamics') _stopDisplays()
  })
  window.addEventListener('nadoc:simulation-engine', e => {
    if (e.detail?.engine !== 'snupi' && (_displayLoading || snupiDisplay?.deformActive?.())) _stopDisplays()
  })
  window.addEventListener('nadoc:design-changed', () => { _stopDisplays() })
  window.addEventListener('nadoc:workspace-path-change', () => { _stopDisplays(); _selectedId = null; if (_base.isOpen()) _fetchJobs() })

  // ── Open ──────────────────────────────────────────────────────────────────────
  function _onOpen() {
    _fetchJobs()
  }

  _base.initCollapsed(true)

  // selectJob: highlight + populate this panel's detail as a row click does — used by
  // the unified Simulate list to route a SNUPI node's selection here.
  async function selectJob(jobId) {
    if (!jobId) return
    if (!_jobs.find((j) => j.job_id === jobId)) {
      const job = await api.getSnupiJob(jobId)
      if (job) _jobs.unshift(job)
      else await _fetchJobs()
    }
    return _selectJob(jobId)
  }
  return { refresh: _fetchJobs, getSelectedJob: _selectedJob, selectJob, deleteSelected,
           // Drop the selection without touching the display (the unified Simulate list
           // routes its own click-the-selected-row-to-deselect here).
           deselectJob: _deselectJob, dispose: () => _clusterCard.dispose() }
}
