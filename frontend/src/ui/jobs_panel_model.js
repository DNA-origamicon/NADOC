import { thermalRunNumbers, thermalRunSteps, thermalRunSignature } from './oxdna_thermal_job.js'
/**
 * jobs_panel_model.js — the CANONICAL job-list row model (U3, "unified panel"
 * track). PURE, no DOM, no I/O — trivially unit-testable and shared verbatim by
 * every engine's jobs panel.
 *
 * The oxDNA jobs panel is the reference: correct parent/child indent, status
 * icons, list index, naming conventions. Historically each engine's panel
 * re-implemented its own row rendering (mrDNA/cando/lammps were flat lists with
 * ad-hoc markup, only oxDNA/md had the tree). This module lifts oxDNA's row/list
 * SHAPE into an engine-agnostic model so every panel converges to it: a panel
 * supplies a small `ctx` of per-engine data + pure callbacks (display name,
 * child label, status flags, tag list) and gets back the same row descriptors
 * oxDNA produces today. `jobs_panel_render.js` turns a model into the canonical
 * DOM; `jobs_panel_model.test.js` pins it byte-for-byte against the old oxDNA
 * `_jobRow`/`_renderList`.
 *
 * ctx fields (all optional except `engine`):
 *   engine          engine key for statusKeyFor ('oxdna'|'mrdna'|…)
 *   selectedId      currently-selected job id (drives the row highlight)
 *   hierarchical    true → parent/child tree via flattenJobTree; false → flat list
 *   collapsedIds    Set of collapsed parent ids (hierarchical only)
 *   displayName(job)        → root-row label
 *   childLabel(job, index)  → child-row label (hierarchical only)
 *   childTitle(job)         → child-row hover title (hierarchical only)
 *   productionState(job)    → oxDNA production sub-state for statusKeyFor (else null)
 *   isActive(job)           → spinner vs static glyph (default: queued/preparing/running)
 *   isStale(job)            → ⚠ marker
 *   staleClass, staleTitle  → ⚠ marker className + hover title
 *   tags(job)               → [{ text, color, title }] leading tags (e.g. [AR])
 *   archived(job)           → 📦 marker (default: job.archived)
 *   archivePath(job)        → archive location for the 📦 title
 *   sizeBytes(job)          → on-disk size (default: job.size_bytes)
 *   formatTime(ts)          → timestamp string
 *   formatSize(bytes)       → size string
 *   rowSig(job)             → per-row render signature (drives the poll short-circuit)
 *   rowAction(job)          → optional trailing per-row control {text, title?, styleText}
 *                            or null (e.g. LAMMPS's inline Stop button); oxDNA/mrDNA/
 *                            cando omit it → null → no button (oxDNA parity preserved)
 *   chevron                 → truthy → every row gets a leading expand/collapse chevron
 *                            span (empty spacer for leaves, ▸/▾ for parents), toggling
 *                            the tree; absent → no span (NAMD only; oxDNA parity preserved)
 *   postLabelMarkers(job,{childCount,collapsed}) → [{ text, title?, css? }] spans rendered
 *                            after the label, before the timestamp (e.g. NAMD's collapsed-
 *                            ensemble summary + oxDNA/mrDNA-seeded + Alpine badges); default []
 *   symbolOverride(job)     → { glyph, color?, title?, dataset? } to REPLACE the
 *                            spinner/badge status symbol (e.g. NAMD's ⧗ remote-queued
 *                            hourglass with a live-refresh dataset), or null
 *   colors                  → { dim, warn } row colors
 *   indentBase, indentStep  → child indent px (default 6 + depth*14, oxDNA's values)
 */

import { flattenJobTree } from './job_tree.js'
import { statusKeyFor } from './job_status_symbol.js'

const _DEFAULT_ACTIVE = (job) => ['queued', 'preparing', 'running'].includes(job?.status)
const _DEFAULT_COLORS = { dim: '#8a8a8a', warn: '#e0a800' }

/** Evidence labels are independent from run completion, health and run guards. */
function inputFreshnessMarker(job) {
  const evidence = job?.input_freshness
  if (!evidence || typeof evidence !== 'object') return null
  if (evidence.status === 'stale' && evidence.reasons?.includes('preparation_options_changed')) return {
    text: 'Preparation settings changed',
    title: 'Job preparation settings differ from the recorded package settings. The saved result is retained.',
  }
  if (evidence.reasons?.includes('saved_inputs_unavailable')) return {
    text: 'Saved inputs unavailable',
    title: 'Files recorded in the preparation receipt are missing or unreadable.',
  }
  // Matching states and absence of historical evidence are not problems.
  return null
}

/**
 * Pure: one job → a canonical row descriptor. `pos` carries the tree position
 * ({ depth, index, listIndex }) computed by buildJobListModel.
 */
export function buildJobRowModel(job, ctx, { depth = 0, index = 0, listIndex = 0, childCount = 0 } = {}) {
  const isChild = depth > 0
  const colors = ctx.colors || _DEFAULT_COLORS
  const collapsed = !!(ctx.collapsedIds && ctx.collapsedIds.has(job.job_id))
  const prodState = ctx.productionState ? ctx.productionState(job) : null
  // engineOf lets a MIXED list (the unified Simulate list) resolve each row's engine
  // per-node; single-engine panels omit it and fall back to the ctx-wide engine.
  const engine = ctx.engineOf ? ctx.engineOf(job) : ctx.engine
  const thermalSteps = engine === 'oxdna' ? thermalRunSteps(job) : null
  const transferState = job.execution_target === 'alpine' ? job.download_status?.state : null
  const transferring = ['queued', 'downloading', 'processing'].includes(transferState)
  const statusKey = transferring ? `download-${transferState}` : statusKeyFor(engine, job.status, thermalSteps ? null : prodState)
  const isActive = ctx.isActive ? !!ctx.isActive(job) : _DEFAULT_ACTIVE(job)
  const archived = ctx.archived ? !!ctx.archived(job) : !!job?.archived
  const sizeBytes = ctx.sizeBytes ? ctx.sizeBytes(job) : (job?.size_bytes ?? null)
  const archivePath = archived ? (ctx.archivePath ? ctx.archivePath(job) : (job?.archive_path || '')) : ''
  const thermalNumber = ctx.thermalNumbers?.get(job.job_id) ?? (index || listIndex || 1)
  const thermalLabel = thermalSteps ? ctx.childLabel?.(job, thermalNumber) || '' : ''
  const label = thermalSteps ? (/^(?:Tm )?Run \d+/.test(thermalLabel)
    ? thermalLabel.replace(/^(?:Tm )?Run \d+/, `Tm Run ${thermalNumber}`) : `Tm Run ${thermalNumber}`) : isChild && ctx.childLabel
    ? ctx.childLabel(job, index)
    : (ctx.displayName ? ctx.displayName(job, { depth, index, listIndex }) : '')
  const indentBase = ctx.indentBase ?? 6
  const indentStep = ctx.indentStep ?? 14
  return {
    jobId: job.job_id,
    ...(thermalSteps ? { thermalSteps, thermalNumber, thermalSelectedStage: ctx.selectedThermalStage } : {}),
    depth,
    indentPx: depth ? indentBase + depth * indentStep : 0,
    selected: job.job_id === ctx.selectedId,
    statusKey,
    isActive: transferring ? transferState !== 'queued' : isActive || !!thermalSteps && job.status === 'queued',
    indexLabel: isChild || ctx.showIndex === false
      || (typeof ctx.showIndex === 'function' && !ctx.showIndex(job)) ? '' : `[${listIndex}]`,
    label: job.restart_snapshot ? `${label} · interrupted attempt${job.live_metrics?.step && job.live_metrics?.timestep_fs ? ` (${(job.live_metrics.step * job.live_metrics.timestep_fs / 1e6).toFixed(2)} ns)` : ''}` : label,
    restartEvents: job.restart_events || [],
    clusterName: job.cluster_name || 'alpine',
    restartHistoryOnly: !!job.restart_snapshot,
    title: isChild && ctx.childTitle ? ctx.childTitle(job) : null,
    progressFraction: transferring ? null : Number.isFinite(job.progress_fraction) ? job.progress_fraction : null,
    timeStr: ctx.formatTime ? ctx.formatTime(job.created_at) : '',
    sizeStr: ctx.sizeLabel
      ? ctx.sizeLabel(job, sizeBytes)
      : (sizeBytes && ctx.formatSize ? ctx.formatSize(sizeBytes) : ''),
    archived,
    archivePath,
    storageUnavailable: job?.storage_available === false,
    inputFreshness: inputFreshnessMarker(job),
    stale: ctx.isStale ? !!ctx.isStale(job) : false,
    staleClass: ctx.staleClass || null,
    // staleTitle may be a static string (shared by all rows) or a per-job function
    // (e.g. NAMD's ⚠ carries a design-changed message OR a GPU-decision message).
    staleTitle: typeof ctx.staleTitle === 'function'
      ? (ctx.staleTitle(job) || '')
      : (ctx.staleTitle || ''),
    tags: ctx.tags ? (ctx.tags(job) || []) : [],
    action: ctx.rowAction ? (ctx.rowAction(job) || null) : null,
    chevron: ctx.chevron
      ? {
          childCount,
          collapsed,
          title: childCount > 0
            ? (collapsed ? `Expand ${childCount} child job${childCount === 1 ? '' : 's'}` : 'Collapse')
            : '',
        }
      : null,
    postLabelMarkers: ctx.postLabelMarkers ? (ctx.postLabelMarkers(job, { childCount, collapsed }) || []) : [],
    symbolOverride: ctx.symbolOverride ? (ctx.symbolOverride(job) || null) : null,
    compactColumns: typeof ctx.compactColumns === 'function'
      ? !!ctx.compactColumns(job) : !!ctx.compactColumns,
    colors,
  }
}

/**
 * Pure: the full ordered list model. Roots ordered by most-recent subtree activity
 * (a fresh child run floats its parent up — flattenJobTree); children in run order.
 * Flat engines (hierarchical=false) have no children, so subtree recency == created_at
 * and rows number [1..N] newest-first. Returns { empty, rows:[rowModel] }.
 */
export function buildJobListModel(jobs, ctx) {
  ctx = { ...ctx, thermalNumbers: ctx.thermalNumbers || thermalRunNumbers(jobs) }
  const sorted = (jobs || []).slice().sort((a, b) => (b.created_at || 0) - (a.created_at || 0))
  if (!sorted.length) return { empty: true, rows: [] }
  const rows = []
  if (ctx.hierarchical) {
    let rootNo = 0
    for (const { job, depth, index, childCount } of flattenJobTree(sorted, { collapsedIds: ctx.collapsedIds || null })) {
      if (depth === 0) rootNo += 1
      rows.push(buildJobRowModel(job, ctx, { depth, index, listIndex: rootNo, childCount }))
    }
  } else {
    sorted.forEach((job, i) => rows.push(buildJobRowModel(job, ctx, { depth: 0, index: 0, listIndex: i + 1 })))
  }
  return { empty: false, rows }
}

/**
 * Pure: the render signature of what the list actually shows (id + status +
 * per-engine row fields + selection). A running job's health/progress changing
 * must NOT re-render the list, or the row spinners restart every poll. Sorted
 * newest-first to match buildJobListModel.
 */
export function jobListSignature(jobs, ctx) {
  const sorted = (jobs || []).slice().sort((a, b) => (b.created_at || 0) - (a.created_at || 0))
  const per = ctx.rowSig || ((j) => `${j.job_id}:${j.status}`)
  return sorted.map(j => per(j) + thermalRunSignature(j) + JSON.stringify(j.restart_events || [])
    + (j.execution_target === 'alpine' ? `:transfer=${j.download_status?.state ?? ''}` : '')
    + JSON.stringify(inputFreshnessMarker(j))).join(',') + `|sel=${ctx.selectedId ?? ''}${ctx.selectedThermalStage ? `:thermal=${ctx.selectedThermalStage}` : ''}`
}

/**
 * Pure: canonical run-button enablement. A run is offered when the engine is
 * available, nothing is mid-launch, and no per-engine blocking job state applies
 * (a job already running, a stale prerequisite). Every panel's predicate is a
 * specialization of this — `blocked` is the per-engine part.
 */
export function runButtonEnabled({ available = false, launching = false, blocked = false } = {}) {
  return !!available && !launching && !blocked
}
