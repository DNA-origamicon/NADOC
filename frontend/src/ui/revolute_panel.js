import { createRevoluteHistoryEditor } from '../app/revolute_history_editor.js'
import { createCrossSectionWorkflow, CROSS_SECTION_HELP } from './cross_section_workflow.js'
import { createToolPopup } from './tool_popup.js'
import { resolveExtrudeSourcePlane } from './extrude_source_plane.js'
import { createRevolutePreview } from '../scene/revolute_preview.js'
import './revolute_panel.css'

export function initRevolutePanel({ store, api, slicePlane, scene, extrudePanel, expandedSpacing, showToast,
  getDocId = () => null, beginAuthoringDisplay, canvas, getCamera, getControls }) {
  const panel = document.createElement('div')
  panel.id = 'revolute-panel'; panel.className = 'panel-section'; panel.style.display = 'none'
  panel.innerHTML = `<h2>Revolute</h2><div class="revolute-fields"><p id="revolute-step" role="status"></p>
    <div id="revolute-section"><p class="tool-help">${CROSS_SECTION_HELP}</p>
    <fieldset class="tool-section"><legend>Cross-section</legend>
    <div class="def-row"><label for="revolute-plane">Plane</label><select id="revolute-plane"><option>XY</option><option>XZ</option><option>YZ</option></select></div>
    <div class="def-row"><label for="revolute-strands">Strands</label><select id="revolute-strands"><option value="both">Both</option><option value="scaffold">Scaffold</option><option value="staples">Staples</option></select></div>
    <p class="tool-help" id="revolute-count"></p></fieldset></div>
    <fieldset id="revolute-parameters" class="tool-section" hidden><legend>Revolution</legend>
    <div class="def-row"><label for="revolute-radius">Radius (nm)</label><input id="revolute-radius" type="number" min="0.01" max="10000" step="any" value="30"></div>
    <div class="def-row"><label for="revolute-degrees">Degrees</label><input id="revolute-degrees" type="number" min="0.01" max="360" step="any" value="360"></div>
    <p class="tool-help">Radius is measured at the cross-section center. 360° creates a full revolution.</p>
    <p id="revolute-workflow-help" class="tool-help">Use Autoscaffold, Autostaple and Add Loops/Skips afterward. Full rings use Route for Polymerization for seam staples.</p></fieldset>
    <p id="revolute-status" class="tool-help" role="status"></p>
    <details id="revolute-report" hidden><summary>Routing feasibility</summary><div id="revolute-report-content"></div></details></div>
    <div class="def-btn-row"><button id="revolute-cancel" class="def-btn">Cancel</button><button id="revolute-apply" class="def-btn primary">Next</button></div>`
  const el = id => panel.querySelector(`#revolute-${id}`)
  const preview = createRevolutePreview(scene)
  const popup = createToolPopup({ panel, title: 'Revolute', onClose: hide, panelDisplay: 'flex' })
  const workflow = createCrossSectionWorkflow({ slicePlane, getCamera, getControls, canvas, popup,
    beginAuthoringDisplay, getPreviewBounds: preview.bounds })
  let active = false, busy = false, step = 1, cells = [], epoch = 0, timer = null, pin = {}, seed, previousPreview = true
  let editSession = null
  const history = createRevoluteHistoryEditor({ api, store, slicePlane, openPanel: openEdit, closePanel: hide, showToast })
  const body = () => ({ cells, plane: el('plane').value, radius_nm: Number(el('radius').value), degrees: Number(el('degrees').value),
    strand_filter: el('strands').value, history_seed: seed, ...pin })
  function hide() {
    if (!active || busy) return
    active = false; epoch++; clearTimeout(timer)
    preview.clear(); workflow.close(); popup.hide(); slicePlane.hide()
    slicePlane.setPreviewEnabled(previousPreview); slicePlane.setExtrudeUiOpen(false)
    const editing = editSession; editSession = null; editing?.close()
  }
  function showPicker() {
    slicePlane.show(el('plane').value, 0, false, false, { latticeType: store.getState().currentDesign.lattice_type, newBundle: true })
    slicePlane.setSelectedCells(cells)
  }
  function setStep(value) {
    step = value; epoch++; clearTimeout(timer); preview.clear()
    el('section').hidden = step !== 1; el('parameters').hidden = step !== 2
    el('step').textContent = step === 1 ? 'Step 1/2 · Select cross-section' : 'Step 2/2 · Set radius and degrees'
    el('cancel').textContent = step === 1 ? 'Cancel' : 'Previous'
    el('apply').textContent = step === 1 ? 'Next' : editSession ? 'Save' : 'Revolve'
    workflow.setStep(step)
    if (step === 1) { const saved = cells; showPicker(); cells = saved; slicePlane.setSelectedCells(saved) }
    else slicePlane.setAuthoringStage?.('length')
    schedule()
  }
  function schedule() {
    if (!active || busy) return
    epoch++; clearTimeout(timer)
    el('count').textContent = `${cells.length} cells selected`
    el('apply').disabled = !cells.length || step === 2
    el('status').textContent = cells.length ? '' : 'Select at least one lattice cell.'
    el('report').hidden = true
    if (step === 2 && cells.length) { preview.clear(); timer = setTimeout(refresh, 120) }
  }
  async function refresh() {
    const version = epoch
    const request = body(); delete request.expected_revision
    try {
      if (!el('radius').checkValidity() || !el('degrees').checkValidity()) throw new Error('Enter a positive radius and an angle up to 360°.')
      const result = await (editSession ? editSession.preview(request) : api.previewRevolute(request))
      if (!active || version !== epoch) return
      if (!result) throw new Error(store.getState().lastError?.message ?? 'Revolute preview failed')
      pin.expected_revision = result.revision
      preview.update(result.helix_paths_nm); workflow.refit()
      const extent = result.repeat_span_bp
        ? `${result.repeat_span_bp} bp ${request.degrees === 360 ? 'repeat' : 'routed span'}`
        : `${result.length_bp} bp per helix`
      el('status').textContent = `${extent} · Realized radius ${result.realized_radius_nm.toFixed(2)} nm`
      const report = result.feasibility
      if (report) {
        el('report').hidden = false
        el('report-content').replaceChildren()
        for (const message of [...report.errors, ...report.warnings]) {
          const p = document.createElement('p'); p.textContent = message; el('report-content').append(p)
        }
        const list = document.createElement('ul')
        for (const row of report.helices) {
          const li = document.createElement('li')
          li.textContent = `Helix ${row.helix_label}: ${row.target_bp} bp contour; Δ ${row.required_delta_bp >= 0 ? '+' : ''}${row.required_delta_bp} bp; applied ${row.applied_delta_bp}; residual ${row.residual_bp}; ${row.available_sites} available sites`
          list.append(li)
        }
        el('report-content').append(list)
        for (const seam of report.seam_measurements ?? []) {
          const p = document.createElement('p')
          p.textContent = `Helix ${seam.helix_label ?? 'unresolved'} seam: next-frame gap ${seam.next_frame_distance_nm.toFixed(3)} nm; tangent ${seam.tangent_gap_deg.toFixed(2)}°; phase ${seam.phase_error_deg == null ? 'unresolved' : seam.phase_error_deg.toFixed(2) + '°'}`
          el('report-content').append(p)
        }
        for (const gap of report.crossover_gaps ?? []) {
          const p = document.createElement('p')
          p.textContent = `Helix ${gap.helix_label}: ${gap.count} connection sites; largest gap ${gap.max_gap_bp.toFixed(1)} bp (${gap.max_gap_degrees.toFixed(1)}°)`
          el('report-content').append(p)
        }
        if (report.bond_review) {
          const p = document.createElement('p'), g = report.bond_review.geometry
          p.textContent = `Backbone review: ${g.complete ? 'complete' : 'incomplete'}; ${g.long_all} bonds above ${g.threshold_nm} nm; ${g.long_interhelix} at interhelix junctions.`
          el('report-content').append(p)
          for (const edge of (g.worst_edges ?? []).filter(edge => edge.distance_nm > g.threshold_nm)) {
            const detail = document.createElement('p')
            detail.textContent = `Helix ${edge.from.helix_label} bp ${edge.from.bp} → Helix ${edge.to.helix_label} bp ${edge.to.bp}: ${edge.distance_nm.toFixed(3)} nm`
            el('report-content').append(detail)
          }
        }
        el('status').textContent += ` · ${report.status.replaceAll('_', ' ')}`
        if (report.errors.length) el('report').open = true
      }
      el('apply').disabled = !!report?.errors.length
    } catch (error) { if (active && version === epoch) { el('status').textContent = error.message; el('apply').disabled = true } }
  }
  function openEdit(params, handlers) {
    editSession = handlers
    el('workflow-help').textContent = 'Saving updates the later scaffold, staple, loop/skip and sequencing operations. Incompatible edits leave the design unchanged.'
    expandedSpacing?.forceOff?.()
    previousPreview = slicePlane.isPreviewEnabled?.() ?? true
    slicePlane.setPreviewEnabled(false); slicePlane.setExtrudeUiOpen(false)
    cells = structuredClone(params.cells); seed = params.history_seed; pin = {}
    el('plane').value = params.plane ?? 'XY'
    el('radius').value = params.radius_nm; el('degrees').value = params.degrees
    el('strands').value = params.strand_filter ?? 'both'
    active = true; step = 2
    showPicker(); popup.show(); setStep(2)
  }
  function activate() {
    if (busy) return
    const state = store.getState()
    if (state.assemblyActive) {
      const instance = state.currentAssembly?.instances?.find(i => i.id === state.activeInstanceId)
      if (!instance) { showToast?.('Select the assembly part that will own the Revolute.', { severity: 'warning' }); return }
      const doc = getDocId(), query = new URLSearchParams({ 'part-instance': instance.id, doc: `pe-${doc ?? 'default'}-${instance.id}` })
      if (doc) query.set('assembly-doc', doc)
      window.open(`/?${query}`, `nadoc-part-${instance.id}`)
      showToast?.('Create the Revolute in the part editor, then save it back to the assembly.'); return
    }
    if (!state.currentDesign) { showToast?.('Create or open a part before revolving.', { severity: 'warning' }); return }
    if ((state.currentDesign.feature_log_cursor ?? -1) !== -1 || state.currentDesign.feature_log_sub_cursor != null || state.featureSeekPending) {
      showToast?.('Return to the latest history position before creating a Revolute.', { severity: 'warning' }); return
    }
    hide(); extrudePanel.hide(); expandedSpacing?.forceOff?.()
    previousPreview = slicePlane.isPreviewEnabled?.() ?? true
    slicePlane.setPreviewEnabled(false); slicePlane.setExtrudeUiOpen(false)
    active = true; cells = []; pin = { expected_design_id: state.currentDesign.id }; seed = crypto.randomUUID()
    el('plane').value = resolveExtrudeSourcePlane(state.currentDesign, state.currentPlane).plane
    el('workflow-help').textContent = 'Use Autoscaffold, Autostaple and Add Loops/Skips afterward. Full rings use Route for Polymerization for seam staples.'
    el('radius').value = '30'; el('degrees').value = '360'; el('strands').value = 'both'
    popup.show(); setStep(1)
  }
  el('apply').addEventListener('click', async () => {
    if (!active || busy || el('apply').disabled) return
    if (step === 1) { setStep(2); return }
    busy = true; el('apply').disabled = true
    for (const control of panel.querySelectorAll('input, select')) control.disabled = true
    el('status').textContent = editSession ? 'Rebuilding Revolute and subsequent features…' : 'Creating Revolute…'
    try {
      const result = await (editSession ? editSession.save(body()) : api.createRevolute(body()))
      if (!result) throw new Error(store.getState().lastError?.message ?? 'Revolute failed')
      busy = false; hide()
    } catch (error) { el('status').textContent = `${error.message} Change a parameter to refresh the preview.` }
    finally {
      busy = false
      for (const control of panel.querySelectorAll('input, select')) control.disabled = false
      if (active) el('apply').disabled = true
    }
  })
  el('cancel').addEventListener('click', () => { if (!busy) { if (step === 2) setStep(1); else hide() } })
  el('plane').addEventListener('change', () => { cells = []; showPicker(); schedule() })
  for (const id of ['radius', 'degrees', 'strands']) el(id).addEventListener('input', schedule)
  const unsubscribeSelection = slicePlane.subscribeSelection(selected => { if (active && step === 1) { cells = selected.map(c => [...c]); schedule() } })
  const unsubscribe = store.subscribe((state, previous) => {
    if (!active || busy) return
    if (editSession) { history.changed(); return }
    if (state.currentDesign?.id !== previous.currentDesign?.id || state.assemblyActive !== previous.assemblyActive) hide()
    else if (state.currentDesign !== previous.currentDesign) schedule()
  })
  const escape = event => { if (event.key === 'Escape') hide() }
  const otherTool = event => {
    if (!active || !event.target.closest('[id^=menu-tools-]') || event.target.id === 'menu-tools-revolute') return
    if (busy) { event.preventDefault(); event.stopImmediatePropagation(); return }
    hide()
  }
  const menu = document.getElementById('menu-tools-revolute')
  menu?.addEventListener('click', activate); window.addEventListener('keydown', escape); document.addEventListener('click', otherTool, true)
  return { activate, hide, edit(entry, index) { if (busy) return false; hide(); extrudePanel.hide(); return history.open(entry, index) }, isActive: () => active, dispose() {
    hide(); history.dispose(); unsubscribe?.(); unsubscribeSelection?.(); preview.dispose(); workflow.dispose(); popup.dispose()
    menu?.removeEventListener('click', activate); window.removeEventListener('keydown', escape); document.removeEventListener('click', otherTool, true)
  } }
}
