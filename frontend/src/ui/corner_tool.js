import { miterLimits } from './phase_miter_limits.js'
import { phaseMiterGuide, miterPeriod } from './phase_miter_guide.js'
import { createCornerPopup } from './corner_popup.js'
import { beginClusterSelection } from './tool_cluster_selection.js'
import { createCornerAnchor } from '../scene/corner_anchor.js'
import { createCornerPreview } from '../scene/corner_preview.js'
import { captureCornerSource, previewCorner, applyCorner, previewPhaseMiter, applyPhaseMiter } from '../api/corner.js'
import { holdFeatureEditSaves } from '../api/client.js'
import { isNativeCornerFeature } from './corner_parameters.js'

/** One source-bound Corner interaction, from cluster pick through preview/apply. */
export function initCornerTool({ store, selectionManager, scene, designRenderer, showToast,
  canvas, getRenderCamera, addFrameCallback, removeFrameCallback,
  beginPreview, setDesignVisible, makePopup = createCornerPopup, makePreview = createCornerPreview,
  capture = captureCornerSource, calculate = previewCorner, commit = applyCorner,
  calculatePhase = previewPhaseMiter, commitPhase = applyPhaseMiter,
  pick = beginClusterSelection, debounceMs = 80, holdSaves = holdFeatureEditSaves,
}) {
  let picker = null, source = null, sourceDesign = null, cluster = null, values = null
  let frame = null, guideSource = null, assignment = null
  let controller = null, timer = null, generation = 0, ready = false, applying = false, opened = false
  let previewToken = null, saveHold = null, committing = false, lastProgress = null
  let display = null
  const anchor = canvas && createCornerAnchor({ canvas, getRenderCamera, addFrameCallback,
    removeFrameCallback, avoid: () => popup.root })
  const preview = makePreview({ scene, colorRegions: true, setDesignVisible, anchor,
    getPositionBp: () => values.positionBp, getLiveRoot: () => designRenderer.getDisplayGeometry()?.root })
  const popup = makePopup({ onChange: change, onInvalid: invalidate, onSelect: select,
    onCancel: cancel, onApply: apply })
  function invalidate(pending = false) {
    if (frame != null) cancelAnimationFrame(frame)
    frame = null; assignment = null
    popup.score?.()
    generation++; ready = false; previewToken = null; lastProgress = null; clearTimeout(timer); timer = null
    controller?.abort(); controller = null
    if (pending === true && preview.pending) preview.pending()
    else preview.clear()
  }
  function cancel({ force = false } = {}) {
    if (applying && !force) return
    if (!committing) applying = false
    invalidate(); picker?.cancel(); picker = null; opened = false
    guideSource = null
    source = null; sourceDesign = null; cluster = null; popup.hide(); popup.setBusy(false)
    saveHold?.release(); saveHold = null
    const previous = display
    display = null
    previous?.release().catch(error => showToast(error.message, { severity: 'error' }))
  }
  function afterSaves(begin) {
    const initial = store.getState().currentDesign, epoch = generation
    sourceDesign = null
    const proceed = () => {
      if (epoch !== generation || !opened) return
      const current = store.getState().currentDesign
      if (!current || current.id !== initial?.id) { cancel(); return }
      sourceDesign = current
      begin()
    }
    try {
      saveHold ??= holdSaves?.()
      display ??= beginPreview?.()
      if (saveHold || display) {
        popup.calculating(null, saveHold ? 'Waiting for the current save…' : 'Preparing cylinder preview…')
        const saved = saveHold && display ? saveHold.ready.then(() => {
          if (epoch === generation && opened) popup.calculating(null, 'Preparing cylinder preview…')
        }) : saveHold?.ready
        const ready = display ? Promise.all([saved, display.ready]).then(([, ok]) => {
          if (ok === false) throw Error('Cylinder preview is unavailable in this view.')
        }) : saveHold.ready
        ready.then(proceed).catch(error => {
          if (epoch === generation && opened) { cancel(); showToast(error.message, { severity: 'error' }) }
        })
      } else proceed()
    } catch (error) { cancel(); showToast(error.message, { severity: 'error' }) }
  }
  function select() {
    if (applying) return
    const method = opened ? popup.method() : undefined
    invalidate()
    picker?.cancel()
    popup.setEditing(false)
    popup.open(method)
    opened = true
    source = null; cluster = null; guideSource = null
    afterSaves(() => {
      popup.guide('Click a cluster in the 3D view to enable Corner settings.')
      picker = pick({ store, selectionManager, onCancelled: cancel, onSelected: selected => {
        if (!opened) return
        cluster = selected; sourceDesign = store.getState().currentDesign; source = capture(sourceDesign)
        const helices = sourceDesign.helices.filter(h => selected.helix_ids.includes(h.id))
        const lo = Math.max(...helices.map(h => h.bp_start ?? 0))
        const hi = Math.min(...helices.map(h => (h.bp_start ?? 0) + h.length_bp - 1))
        values = { positionBp: Math.round((lo + hi) / 2), angleDeg: 90, directionDeg: 0 }
        if (popup.method?.() === 'phase') {
          values.method = 'phase'
          const limit = miterLimits(sourceDesign, values.positionBp)
          if (limit && limit.max < 90) values.angleDeg = Math.max(5, 5 * Math.floor(limit.max / 5))
        }
        popup.selected(selected.name || 'Selected cluster', sourceDesign.lattice_type, values, sourceDesign)
        change(values)
      } })
    })
  }
  function parameters() {
    return { cluster_id: cluster.id, position_bp: values.positionBp,
      angle_deg: values.angleDeg, direction_deg: values.directionDeg }
  }
  function phasePreview(next, epoch) {
    const message = `${next.angleDeg}°${next.directionDeg ? ` toward ${next.directionDeg}°` : ''} · offset ${next.positionBp % miterPeriod(sourceDesign.lattice_type)} bp`
    const current = () => opened && epoch === generation
    popup.guide('Preparing miter guide…')
    // An edit starts from the recorded input axes returned by the first proof.
    // Never trim the already split live helices a second time.
    const input = source.featureId ? guideSource : sourceDesign
    let guide
    const deformed = sourceDesign.deformations?.length
    if (deformed) {
      preview.clear()
      popup.guide(message, 'Preparing Full preview in the local bend and twist frame…')
    } else if (input) frame = requestAnimationFrame(() => {
      frame = null
      if (!current() || ready) return
      try {
        guide = phaseMiterGuide(input, source.featureId ? input.cluster_transforms[0] : cluster, next)
        preview.guide(guide)
        if (!guide.trim && !guide.continuous && !source.featureId) {
          clearTimeout(timer)
          const reason = sourceDesign.lattice_type === 'HONEYCOMB'
            ? (guide.span > 8 ? 'Honeycomb supports up to eight rows.'
              : 'Select a straight honeycomb grid with the original phases, or use Routed Corner.')
            : guide.span > 16 ? 'This footprint spans more than 16 rows.'
            : guide.span > 8 ? 'For deeper TT bundles, use 5° at offset 1, 90° at offset 0 or 150° at offset 15.'
            : 'Select a straight square grid with the original phases, or use Routed Corner.'
          popup.guide(message, `Guide only. ${reason}`)
        } else popup.guide(message, 'Preparing Full preview…')
      } catch (error) {
        clearTimeout(timer)
        preview.clear()
        popup.error(error.message)
      }
    })
    else popup.calculating(null, 'Replaying Corner and later features…')
    timer = setTimeout(async () => {
      if (!current()) return
      controller = new AbortController()
      try {
        const result = await calculatePhase(source, parameters(), { signal: controller.signal })
        if (!current()) return
        if (!result.preview_token || !result.assignment) throw Error('Reopen Corner to refresh the preview.')
        if (result.guide_source) {
          guideSource = result.guide_source
          popup.guideInput?.(guideSource)
        }
        // A fast response can arrive before the first animation frame.
        if (!guide && (input || guideSource)) {
          const axes = input ?? guideSource
          guide = phaseMiterGuide(axes, source.featureId ? axes.cluster_transforms[0] : cluster, next, result.plane_pose)
          if (!result.plane_pose) preview.guide(guide)
        }
        if (result.plane_pose) preview.full(result.candidate, { planeGuide: guide })
        else preview.full(result.candidate)
        assignment = result.assignment
        previewToken = result.preview_token
        ready = true
        const label = result.unassigned ? 'unassigned (TT)' : assignment === 'adaptive' ? 'sequence fit' : assignment
        const trim = result.trim ?? guide?.trim
        const count = trim?.reduce((sum, lane) => sum + lane.scaffold + lane.staple, 0)
        const copies = trim?.reduce((sum, lane) => sum + [lane.scaffold, lane.staple]
          .filter(n => n === lane.fixed + lane.moving).length, 0)
        const info = result.legacy_open ? 'This legacy miter leaves both strands open.'
          : result.legacy_scaffold_open ? 'This legacy miter connects staples only.'
          : 'Apply connects the scaffold and staples across the miter.'
        popup.guide(`Full preview · ${message} · ${label}` + (trim ? ` · ${count} unpaired bases` : ''),
          (result.rigid_span ? `The corner stays rigid from bp ${result.rigid_span.join(' to ')}. Bend and twist angles are distributed over the remaining length. ` : '') +
          (result.contact_advisory ? 'Possible contacts in this fit. ' : '') +
          `${info} Check clashes and piercing with the viewport toggle.` +
          (copies ? ` ${copies} terminal ${copies === 1 ? 'base is' : 'bases are'} copied onto both halves.` : ''), true)
      } catch (error) {
        if (current() && error.name !== 'AbortError') popup.error(error.message)
      }
    }, debounceMs)
  }
  function change(next) {
    invalidate(true); values = next
    if (!source || !cluster) return
    if (next.method === 'phase') {
      phasePreview(next, generation)
      return
    }
    popup.score?.({ pending: true, coverage: 'Checking exact lookup coverage…', routing: 'Checking native routing…', geometry: 'Library placement and geometry checks pending…', geometry_pending: true })
    popup.calculating(null, 'Preparing cylinder preview…')
    const epoch = generation
    timer = setTimeout(async () => {
      controller = new AbortController()
      try {
        await calculate(source, parameters(), { signal: controller.signal, onEvent: event => {
          if (epoch !== generation || !opened) return
          if (event.type === 'score') {
            popup.score?.(event.score)
            if (ready && !applying && event.score.geometry_pending === false) {
              popup.ready(event.score.geometry_valid === true ? 'Corner geometry checks passed.'
                : event.score.geometry_valid === false ? 'Corner geometry unresolved. See score details; Apply uses the normal solver.'
                  : 'Corner shape ready. Preview checks unavailable; Apply uses the normal solver.')
            }
          }
          if (event.type === 'placement' && !applying) {
            preview.full(event.candidate)
            popup.score?.(event.score)
          }
          if (event.type === 'guide') preview.guide(event.guide)
          if (event.type === 'progress') {
            const eta = event.remaining_seconds
            lastProgress = { ...event, message: `${event.stage}${Number.isFinite(eta) && eta > .1 ? ` · ~${eta.toFixed(1)} s remaining` : ''}` }
            showPreparation()
          }
          if (event.type === 'ready') {
            if (!event.preview_token) throw new Error('Corner preview has no prepared result. Reopen the tool.')
            // Apply will build the live scene; avoid constructing it twice.
            if (!applying) preview.full(event.candidate)
            previewToken = event.preview_token; ready = true
            popup.score?.({ pending: true, coverage: 'Checking exact lookup coverage…',
              routing: 'Passed native preview routing checks.', motif: 'Checking donor consistency…',
              geometry: 'Checking library placement and whole-model geometry…', geometry_pending: true })
            popup.ready('Corner shape ready. Geometry checks are running in the background.')
            // Async validation must never hold up an already requested Apply.
            if (applying) void finishApply()
          }
        } })
        if (epoch === generation && opened && applying && ready) await finishApply()
      } catch (error) {
        if (epoch !== generation || error.name === 'AbortError') return
        applying = false; ready = false; preview.clear(); popup.setBusy(false); popup.error(error.message); popup.score?.({ routing: error.message, coverage: 'Unavailable for these inputs.', geometry: 'Not assessed.' })
      }
    }, debounceMs)
  }
  function showPreparation() {
    if (!lastProgress) return
    const percent = applying && Number.isFinite(lastProgress.percent) ? .8 * lastProgress.percent : lastProgress.percent
    popup.calculating(percent, lastProgress.message, lastProgress.detail || '')
  }
  async function apply() {
    if (applying || !source || !cluster) return
    const phase = values?.method === 'phase'
    if (phase !== (popup.method?.() === 'phase') || (phase && (!ready || !assignment))) return
    if (store.getState().currentDesign !== sourceDesign) { cancel(); return }
    applying = true; popup.setBusy(true)
    if (ready) await finishApply()
    else showPreparation()
    // Otherwise the live preparation stream continues in this popup and commits
    // only its matching, completed result. Repeated Apply clicks cannot enqueue.
  }
  async function finishApply() {
    if (committing || !applying || !ready) return
    const epoch = generation
    committing = true
    controller?.abort() // Lookup advice is optional once the prepared result is applied.
    const phase = values.method === 'phase'
    popup.calculating(80, 'Applying Corner',
      phase ? 'Updating the design from the Full preview.' : 'Placement checking will continue in the background.')
    try {
      if (phase) await commitPhase(source, { ...parameters(), assignment, preview_token: previewToken })
      else await commit(source, parameters(), previewToken, { onProgress: event => {
        if (epoch === generation && opened) popup.calculating(80 + .2 * event.percent, event.stage, event.detail)
      } })
      applying = false; if (epoch === generation) cancel()
    } catch (error) {
      applying = false
      if (epoch !== generation) return
      ready = false; preview.clear(); popup.setBusy(false); popup.error(error.message); popup.score?.({ routing: error.message, coverage: 'Unavailable for these inputs.', geometry: 'Not assessed.' })
    } finally { committing = false }
  }
  function open() {
    if (applying) return
    if (store.getState().assemblyActive) {
      // Corner changes the source part's strand graph. An instance selection
      // cannot choose shared-source versus independent-part ownership for it.
      showToast('Corner changes part topology. Open the source part from the library to edit it.', { severity: 'info' }); return
    }
    if (!store.getState().currentDesign?.helices?.length) {
      showToast('Load a DNA part before creating a Corner.', { severity: 'error' }); return
    }
    select()
  }
  function openEdit(entry) {
    if (applying) return
    if (!isNativeCornerFeature(entry)) { showToast('Select a recorded Corner feature to edit.', { severity: 'error' }); return }
    cancel()
    if (!store.getState().currentDesign?.feature_log?.some(row => row.id === entry.id)) return
    opened = true; popup.open(entry.op_kind === 'phase-miter' ? 'phase' : 'standard'); popup.setEditing(true)
    afterSaves(() => {
      const current = sourceDesign.feature_log?.find(row => row.id === entry.id)
      if (!isNativeCornerFeature(current)) { cancel(); return }
      source = { ...capture(sourceDesign), featureId: current.id }
      cluster = sourceDesign.cluster_transforms?.find(row => row.id === current.params.cluster_id)
        ?? { id: current.params.cluster_id, name: 'Recorded Corner target' }
      values = { positionBp: current.params.position_bp, angleDeg: current.params.angle_deg, directionDeg: current.params.direction_deg }
      if (current.op_kind === 'phase-miter') values.method = 'phase'
      popup.selected(cluster.name || 'Recorded Corner target', sourceDesign.lattice_type, values)
      change(values)
    })
  }

  const unsubscribe = store.subscribe(next => {
    if (opened && !applying && sourceDesign && next.currentDesign !== sourceDesign) cancel()
    else if (opened && sourceDesign && next.currentDesign?.id !== sourceDesign.id) cancel({ force: true })
  })
  const button = document.getElementById('menu-tools-corner')
  button?.addEventListener('click', open)
  function escape(event) { if (opened && event.key === 'Escape') { event.preventDefault(); cancel() } }
  document.addEventListener('keydown', escape)
  const reset = () => cancel({ force: true })
  window.addEventListener('nadoc:document-reset', reset)
  return { open, openEdit, cancel, dispose() {
    applying = false; cancel(); unsubscribe(); button?.removeEventListener('click', open)
    document.removeEventListener('keydown', escape); window.removeEventListener('nadoc:document-reset', reset)
    popup.dispose(); preview.dispose()
  } }
}
