import { createBraceSweep } from './brace_sweep.js'
import { createBracePlacement } from './brace_placement.js'
import { closureWarning } from './scaffold_closure.js'
import { braceStyles, braceHosts, attachmentLocation, braceCatalog } from './brace_styles.js'
import { createToolPopup } from './tool_popup.js'
import { joinFaceSteps } from './join_end_side_options.js'
import { createBraceSection, paintedCylinders } from './brace_section.js'
import { createJoinFacePicker, previewJoinCluster } from '../scene/join_face_picker.js'
import { phaseJoinDrag } from '../scene/phase_join_drag.js'
import { createBraceControls } from './brace_controls.js'
import { createCornerPreview } from '../scene/corner_preview.js'
import { clusterJoinNativeSignature } from '../scene/cluster_join_document.js'
import { expectPartResponse } from '../shared/part_sync.js'

const stages = ['side-cluster', 'side-face', 'end-cluster', 'end-face']
const faceName = (f) =>
  f?.label ?? { 'row-': 'Side 1', 'column+': 'Side 2', 'row+': 'Side 3', 'column-': 'Side 4' }[f?.id] ?? f?.id

// Translate in even steps so the parity and stagger of every site survive.
export function braceFootprint(design, sites) {
  const axes = new Map(design.helices.map((h) => [h.id, h.grid_pos]))
  const patterns = sites.map((site) =>
    design.cluster_transforms.find((c) => c.id === site.cluster_id)?.helix_ids.map((id) => axes.get(id))
  )
  if (patterns.some((p) => !p?.length || p.some((c) => !c)))
    throw new Error('Both arms need native lattice sites.')
  const source = patterns[0].length <= patterns[1].length ? 0 : 1
  const cells = patterns[source]
  const shift = [0, 1].map((i) => {
    const values = cells.map((c) => c[i])
    return Math.round((Math.min(...values) + Math.max(...values)) / 4) * 2
  })
  return { source, cells: cells.map(([r, c]) => [r - shift[0], c - shift[1]]) }
}

export function initBraceTool({
  store,
  api,
  scene,
  canvas,
  getCamera, getControls, addFrameCallback, removeFrameCallback,
  getLiveRoot,
  getHelixCtrl,
  selectionManager,
  prepare,
  getDocId,
  showToast,
  deferSceneDraws,
}) {
  const buttons = [
    document.querySelector('#menu-tools-brace'),
    document.querySelector('#view-tools [data-key="brace"]'),
  ].filter(Boolean)
  const panel = document.createElement('div')
  panel.id = 'brace-panel'
  panel.className = 'panel-section'
  panel.style.display = 'none'
  panel.innerHTML = `<h2>Brace</h2>
    <div class="join-panel-body">
    ${braceStyles}
    <div data-fixed-mode>
      <label><input type="checkbox" id="brace-keep-fixed"> Keep clusters fixed</label>
      <p class="tool-help" hidden>Auto sweep leaves each face along its normal. Adjust either station or edit the path.</p>
    </div>
    <fieldset class="tool-section" data-faces><legend>Attachment sites</legend>
      ${joinFaceSteps(true)}
      <div class="def-row" data-select><label for="brace-choice">Select</label><select id="brace-choice"></select></div>
    </fieldset>
    <div data-review hidden>
      <button type="button" class="def-btn" data-repick>Change faces</button>
      <button type="button" class="def-btn" data-edit-section>Edit cross-section</button>
    </div>
    <div data-sweep hidden></div>
    <fieldset class="tool-section" data-section hidden></fieldset>
    <fieldset class="tool-section" data-positions><legend>Attachment stations</legend>
      <div class="brace-stations">
      <span></span><span>bp</span><span>Depth (layers)</span><span></span>
      ${[0, 1]
        .map(
          (i) => `<label for="brace-bp-${i}">Face ${i + 1}</label>
        <input id="brace-bp-${i}" type="number" step="1" required aria-describedby="brace-status">
        <input id="brace-depth-${i}" type="number" placeholder="Auto">
        <button class="def-btn" type="button" data-center="${i}">Center</button>`
        )
        .join('')}
      </div>
      <div class="brace-face-actions">
        ${[0,1].map(i => `<button type="button" class="def-btn" data-place="${i}" aria-expanded="false" aria-controls="brace-placement">Adjust face ${i+1}<small>Auto</small></button>`).join('')}
      </div>
    </fieldset>
    <fieldset class="tool-section" id="brace-placement" hidden></fieldset>
    <fieldset class="tool-section" data-geometry hidden></fieldset>
    <p class="tool-help" id="brace-status" role="status"></p></div>
    <div class="def-btn-row join-panel-footer"><button class="def-btn" data-back>Cancel</button>
      <button id="brace-next" class="def-btn primary" disabled>Apply Brace</button></div>`
  const q = (s) => panel.querySelector(s)
  const popup = createToolPopup({ panel, title: 'Brace', onClose: close, panelDisplay: 'flex' })
  const geometry = createBraceControls(q('[data-geometry]'), changed)
  const sweep = createBraceSweep(q('[data-sweep]'), scene,
    { canvas, getCamera, getControls, addFrameCallback, removeFrameCallback }, () => schedule(180))
  const painter = createBraceSection(q('[data-section]'), editCells)
  const preview = createCornerPreview({ scene, getLiveRoot })
  const picker = createJoinFacePicker({
    scene,
    canvas,
    getCamera,
    getState: () => (editing ? { ...store.getState(), currentDesign: source } : store.getState()),
    onPick: pick,
    includePoint: true,
  })
  const status = q('#brace-status'),
    next = q('#brace-next'),
    choice = q('#brace-choice')
  let active = false,
    applying = false,
    epoch = 0,
    controller,
    timer,
    pin,
    catalog,
    stage,
    step,
    sites,
    cells,
    seed,
    pending
  let oldLevel, priorCells, pose, style, editing, source, selectable
  const action = () => (editing ? 'Update Brace' : 'Apply Brace')
  async function loadFaces(signal) {
    if (!editing) return api.getClusterJoinFaces({ signal })
    const ctx = await api.getClusterJoinEdit(editing, { signal })
    if (!ctx || ctx.feature_id !== editing || ctx.inputs?.method !== 'brace')
      throw new Error('The original Brace inputs are unavailable. Reopen the feature.')
    return { ...ctx.faces, revision: ctx.revision, design_id: ctx.design_id, inputs: ctx.inputs }
  }
  const keep = q('#brace-keep-fixed')
  let otherPath
  const fixed = () => keep.checked || connected || sites?.some((site) =>
    site && catalog.find((c) => c.cluster_id === site.cluster_id)?.brace_fixed)
  keep.onchange = () => {
    if (!active || applying) return
    const previous = sweep.parameters().sweep_path
    sweep.reset(otherPath)
    otherPath = previous
    pose = null
    preview.clear()
    stopPlacement()
    geometry.setFixed(fixed())
    positions()
    if (step === 2) schedule(0)
    else selectStage(stage)
  }
  function parameters() {
    return { ...geometry.parameters(sites), ...(keep.checked ? { keep_clusters_fixed: true } : {}) }
  }
  function updateStyle() {
    connected = style === 'A'
    for (const button of panel.querySelectorAll('[data-style]')) {
      const type = button.dataset.style
      button.setAttribute('aria-pressed', String(type === style))
      button.disabled = applying || !braceHosts(catalog, pairs, type).length
    }
    q('[data-stage="side-cluster"]').firstChild.textContent = connected ? '1 · Arm 1' : '1 · Fixed'
    q('[data-stage="end-cluster"]').firstChild.textContent = connected ? '3 · Arm 2' : fixed() ? '3 · Fixed' : '3 · Moving'
    q('[data-positions] legend').textContent = connected ? 'Offsets from apex' : 'Attachment locations'
  }
  function chooseStyle(type) {
    if (!active || applying || type === style) return
    style = type
    sites = [null, null]
    cells = []
    seed = null
    updateStyle()
    geometry.reset(fixed())
    pickAgain()
  }
  for (const b of panel.querySelectorAll('[data-style]')) b.onclick = () => chooseStyle(b.dataset.style)

  let revisionFrame
  let pairs, connected, styledCtrl, motionFlight, queuedMotion
  function syncSelection() {
    selectionManager.clearToolClusterPreview?.()
    canvas.style.cursor = ''
    const ctrl = getHelixCtrl?.()
    if (styledCtrl && styledCtrl !== ctrl) styledCtrl.setTemporaryCylinderHelices?.([])
    styledCtrl = ctrl
    const ids = new Set(active && !editing && step === 0 ? sites.map((s) => s?.cluster_id) : [])
    const clusters = store.getState().currentDesign?.cluster_transforms ?? []
    ctrl?.setTemporaryCylinderHelices?.(clusters.filter((c) => ids.has(c.id)).flatMap((c) => c.helix_ids))
  }
  const current = () => active && pin.doc === getDocId() && pin.id === store.getState().currentDesign?.id
  const arm = (i) => catalog.find((c) => c.cluster_id === sites[i]?.cluster_id)
  const depths = [0, 1].map((i) => q('#brace-depth-' + i))
  const locations = [0, 1].map((i) => q('#brace-bp-' + i))
  const depthsValid = () => depths.every((input) => input.validity.valid)
  const placeButtons = [...panel.querySelectorAll('[data-place]')]
  let placing = null
  let resolved = []
  const placement = createBracePlacement(q('#brace-placement'), async (i, signal) => {
    const request = {
      method: 'brace', ...parameters(), cells, placement_end: i,
      expected_design_id: pin.id, expected_revision: pin.revision,
    }
    const result = await api.previewClusterJoin(request, { signal, featureId: editing })
    if (!current() || result?.design_id !== pin.id || result.revision !== pin.revision)
      throw new Error('Part changed. Reopen Brace.')
    if (!result.valid || !result.lanes?.length)
      throw new Error(result.errors?.join(' ') || 'No matching face locations.')
    return result
  }, (i, bp, field, offset) => {
    if (applying || placing !== i) return
    if (offset == null) delete sites[i][field]
    else sites[i][field] = offset
    sites[i].attachment_bp = bp
    locations[i].value = attachmentLocation(arm(i), connected).display(bp)
    describe(i)
    changed()
  })
  function describe(i) {
    const site = sites[i]
    const value = site?.lateral_layer ?? site?.lateral_nm
    placeButtons[i].querySelector('small').textContent = value == null ? 'Auto' :
      Number(value.toFixed(4)) + (site.lateral_nm != null ? ' nm' : Math.abs(value) === 1 ? ' layer' : ' layers')
  }
  function stopPlacement() {
    placement.close()
    placing = null
    for (const b of placeButtons) b.setAttribute('aria-expanded', 'false')
  }
  function togglePlacement(i) {
    const closing = placing === i
    stopPlacement()
    if (closing || applying || !ready()) return
    placing = i
    placeButtons[i].setAttribute('aria-expanded', 'true')
    const loc = attachmentLocation(arm(i), connected)
    const bounds = [loc.station(loc.min), loc.station(loc.max)]
    placement.open(i, sites[i], Math.min(...bounds), Math.max(...bounds), resolved[i])
  }
  function updateLimits(result) {
    if (result?.rotations) {
      resolved = result.rotations.map(r => r.lateral_offset)
      if (placing != null) placement.sync(placing, sites[placing].attachment_bp, resolved[placing])
    }
    const errors = geometry.limits([arm(0), arm(1)], sites, cells, result?.rotations)
    locations.forEach((input, i) => {
      const invalid = !input.validity.valid || errors.includes(i) || result?.invalid_locations?.includes(i)
      input.setAttribute('aria-invalid', String(!!invalid))
    })
  }
  function inputError() {
    for (const input of locations) {
      const role = input.labels[0].textContent
      if (+input.min > +input.max) return role + ' needs at least 24 bp on each side of the attachment.'
      if (!input.validity.valid)
        return (
          role +
          (connected ? ' offset' : ' location') +
          ' must be a whole number from ' +
          input.min +
          ' to ' +
          input.max +
          ' bp.'
        )
    }
    if (!depthsValid())
      return arm(0).depth_step === 0.5
        ? 'Use depths of 0.5 layer or more in half-layer steps. Clear for Auto.'
        : 'Use 0 or positive whole layers for depth. Clear for Auto.'
    if (!geometry.azimuthsValid()) return 'Enter azimuths between −180° and 180°.'
    if (!geometry.valid())
      return locations.some((input) => input.getAttribute('aria-invalid') === 'true')
        ? 'Move the highlighted attachment inward or adjust its angle.'
        : 'Use the indicated angle ranges and at least 33 whole bp, or Auto.'
  }
  const ready = () =>
    depthsValid() &&
    locations.every((input) => input.validity.valid) &&
    sites.every(
      (s, i) =>
        s?.side_face &&
        Number.isInteger(s.attachment_bp) &&
        s.attachment_bp >= arm(i).min_bp &&
        s.attachment_bp <= arm(i).max_bp
    )
  function invalidate(keepDisplay = false) {
    epoch++
    queuedMotion = null
    status.removeAttribute('data-error')
    if (revisionFrame != null) cancelAnimationFrame(revisionFrame)
    revisionFrame = null
    clearTimeout(timer)
    controller?.abort()
    pending = null
    if (!keepDisplay) preview.clear()
    next.disabled = true
  }
  function positions() {
    updateStyle()
    q('.brace-styles').hidden = step === 1
    q('[data-fixed-mode]').hidden = step === 1
    q('[data-fixed-mode] p').hidden = !keep.checked
    keep.disabled = applying
    const complete = step === 2
    q('[data-positions]').hidden = !complete
    q('[data-review]').hidden = !complete
    q('[data-repick]').disabled = q('[data-edit-section]').disabled = applying
    geometry.show(complete, applying)
    sweep.show(complete, applying)
    for (let i = 0; i < 2; i++) {
      const place = placeButtons[i]
      place.disabled = applying || !complete
      describe(i)
      const host = arm(i),
        input = locations[i]
      const role = connected ? 'Arm ' + (i + 1) : keep.checked ? 'Face ' + (i + 1) : i && !fixed() ? 'Moving' : 'Fixed'
      const center = q('[data-center="' + i + '"]')
      const depth = depths[i]
      input.disabled = depth.disabled = center.disabled = applying || !host
      center.title = 'Center the attachment on ' + role
      depth.setAttribute('aria-label', role + ' depth (layers)')
      depth.step = String(host?.depth_step ?? 1)
      depth.min = depth.step === '1' ? '0' : depth.step
      depth.value = sites[i]?.corner_depth ?? ''
      depth.title =
        (host?.depth_step === 0.5
          ? 'Each half layer adds one honeycomb plane per flank.'
          : 'Enter whole layers per flank or 0 for residual staples and scaffold splices.') + ' Clear for Auto.'
      if (host) {
        const location = attachmentLocation(host, connected)
        input.min = location.min
        input.max = location.max
        const value = location.display(sites[i].attachment_bp)
        input.value = Number.isFinite(value) ? value : ''
        input.title = connected
          ? 'Distance from the apex along ' + host.name + ' in bp'
          : 'Absolute bp position on ' + host.name
        input.title += ' · ' + location.min + '–' + location.max + ' bp'
      } else input.value = ''
      q('label[for="brace-bp-' + i + '"]').textContent = role
    }
  }
  function selectStage(k) {
    if (!active || applying) return
    invalidate()
    stage = k
    syncSelection()
    const i = k < 2 ? 0 : 1,
      host = arm(i)
    const isFace = k % 2 === 1
    selectable = isFace ? catalog : braceHosts(catalog, pairs, style, sites[1 - i]?.cluster_id)
    const options = isFace ? host.faces.filter((f) => f.kind === 'side') : selectable
    q('[data-select]').hidden = k === 4
    choice.replaceChildren(
      new Option('Choose in viewport or here…', ''),
      ...options.map((item) => {
        const option = new Option(isFace ? faceName(item) : item.name, isFace ? item.id : item.cluster_id)
        option.disabled = item.eligible === false
        option.title = item.reason ?? ''
        return option
      })
    )
    for (const [j, id] of stages.entries()) {
      const b = q('[data-stage="' + id + '"]'),
        a = arm(Math.floor(j / 2))
      const site = sites[Math.floor(j / 2)]
      b.setAttribute('aria-current', String(j === stage))
      b.disabled = j % 2 ? !a : j === 2 && !sites[0]?.side_face
      b.querySelector('span').textContent =
        j % 2
          ? (faceName(a?.faces.find((f) => f.id === site?.side_face)) ?? 'Choose side')
          : (a?.name ?? 'Choose cluster')
    }
    selectionManager.setSelectionLevel(k < 4 && !isFace ? 'cluster' : 'default')
    picker.configure(
      selectable,
      k === 4 ? 'review' : isFace ? 'side-face' : 'side-cluster',
      isFace ? host.cluster_id : null,
      sites[1 - i]?.cluster_id
    )
    positions()
    next.disabled = true
    if (k === 4) return review()
    if (editing) {
      const hidden = new Set(source.visibility_state?.hidden_cluster_ids)
      const cylinders = catalog
        .filter((c) => !hidden.has(c.cluster_id))
        .flatMap((c) => (c.display_frame?.axes ?? []).map((a) => [0, a.start, a.end]))
      preview.installDisplay(phaseJoinDrag({ cylinders, backbones: [] }))
    }
    status.textContent = isFace
      ? 'Choose the attachment side.'
      : k === 0
        ? !style
          ? 'Choose a style or pick the first cluster.'
          : connected
            ? 'Pick the first corner arm.'
            : 'Pick the fixed cluster.'
        : connected
          ? 'Pick the other arm of this corner.'
          : fixed() ? 'Pick the other fixed host.' : 'Pick the moving cluster.'
    next.textContent = ready() ? 'Return to preview' : action()
    next.disabled = !ready()
  }
  function pick(id, face, point, station) {
    if (stage >= 4 || !active || applying) return
    const i = stage < 2 ? 0 : 1
    const c = selectable.find((c) => c.cluster_id === id && c.eligible)
    if (!c || id === sites[1 - i]?.cluster_id) return
    if (face) {
      if (sites[i]?.cluster_id !== id || !c.faces.some((f) => f.kind === 'side' && f.id === face)) return
      if (sites[i].side_face !== face) {
        delete sites[i].lateral_layer
        delete sites[i].lateral_nm
      }
      sites[i].side_face = face
      if (station != null) sites[i].attachment_bp = station
      else if (point) {
        const center = c.faces.find((f) => f.id === face).center
        const shift = c.display_frame.axis.reduce((sum, v, k) => sum + v * (point[k] - center[k]), 0)
        const bp = Math.round((c.min_bp + c.max_bp) / 2 + shift / c.display_frame.rise)
        sites[i].attachment_bp = Math.min(c.max_bp, Math.max(c.min_bp, bp))
      }
    } else {
      sites[i] = { cluster_id: id, attachment_bp: c.midpoint_bp }
      seed = null
      style = pairs.some((pair) => pair.includes(id)) ? 'A' : 'H'
      updateStyle()
      geometry.reset(fixed())
    }
    selectStage(sites.every((s) => s?.side_face) ? 4 : stage + 1)
  }
  function view(value) {
    stopPlacement()
    resolved = []
    invalidate(value !== 0)
    step = value
    picker.clear()
    syncSelection()
    q('[data-faces]').hidden = step !== 0
    q('[data-section]').hidden = step !== 1
    q('[data-back]').textContent = step === 1 ? 'Discard' : 'Cancel'
    next.textContent = step === 1 ? 'Done' : action()
    popup.setTitle(step === 1 ? 'Brace · Edit cross-section' : editing ? 'Edit Brace' : 'Brace')
    positions()
    q('.join-panel-body').scrollTop = 0
  }
  function review() {
    if (!seed) {
      seed = braceFootprint(source, sites)
      cells = seed.cells.map((c) => [...c])
    }
    view(2)
    stage = 4
    selectionManager.setSelectionLevel('default')
    schedule(0, true)
  }
  function pickAgain() {
    view(0)
    pose = null
    selectStage(sites[1]?.side_face ? 3 : 0)
  }
  function editCells(value) {
    if (!active || step !== 1) return
    cells = value
    invalidate(true)
    next.disabled = !cells.length
    status.textContent = cells.length + ' occupied sites · ' + arm(0).lattice_type.toLowerCase()
    if (pose && !keep.checked) preview.installDisplay(phaseJoinDrag(paintedCylinders(pose, cells, arm(0).lattice_type)))
    else preview.clear()
    if (!cells.length) {
      status.textContent = 'Select at least one site.'
      return
    }
    if (ready() && geometry.valid()) showMotion()
  }
  function editSection() {
    if (!active || applying || step !== 2) return
    priorCells = cells
    view(1)
    painter.open(cells, seed, arm(0).lattice_type)
    editCells(cells)
  }
  function changed(mode) {
    if (!active || applying || step !== 2) return
    if (mode === 'roll') stopPlacement()
    schedule(mode === 'release' ? 0 : 180, mode !== 'release')
  }
  // Coalesce rapid input into one request in flight plus the latest pose.
  // Transient cylinders never enable Apply or enter the feature log.
  function showMotion() {
    const version = epoch
    if (motionFlight) {
      queuedMotion = version
      return
    }
    const request = {
      method: 'brace',
      ...parameters(),
      drag_preview: true,
      cells,
      expected_design_id: pin.id,
      expected_revision: pin.revision,
    }
    motionFlight = new AbortController()
    api
      .previewClusterJoin(request, { signal: motionFlight.signal, featureId: editing })
      .then((result) => {
        if (!current() || epoch !== version || pending || applying) return
        if (result?.revision !== pin.revision || result.design_id !== pin.id) return
        geometry.screen(result.rotations)
        if (step === 2) updateLimits(result)
        if (!result.valid || !result.provisional) {
          if (step === 1) {
            status.setAttribute('data-error', '')
            status.textContent = cells.length + ' sites · ' + (result.errors?.join(' ') || 'Incomplete footprint.')
          }
          return
        }
        pose = result
        geometry.resolved(result.stock_bp)
        preview.installDisplay(phaseJoinDrag(result))
        if (step === 1) status.textContent = cells.length + ' sites · Both joins pass 5′–3′ screening.'
      })
      .catch(() => {
        if (current() && epoch === version && step === 1)
          status.textContent = 'Could not check this cross-section. Done retries the fit.'
      })
      .finally(() => {
        motionFlight = null
        if (queuedMotion === epoch && current() && !pending) {
          queuedMotion = null
          showMotion()
        }
      })
  }
  function schedule(delay = 100, motion = false) {
    invalidate(motion || delay === 0)
    updateLimits()
    if (!ready() || !geometry.valid()) {
      preview.clear()
      status.setAttribute('data-error', '')
      status.textContent = inputError() ?? 'Enter a valid station on each host.'
      return
    }
    if (!sweep.valid()) {
      status.textContent = 'Enter finite XYZ offsets for each sweep point.'
      return
    }
    if (motion && !sweep.parameters().sweep_path) showMotion()
    const version = epoch
    status.textContent = 'Fitting both joins…'
    timer = setTimeout(async () => {
      controller = new AbortController()
      try {
        // A save can advance the revision while leaving the native inputs
        // unchanged. Rebind the faces before fitting, never reuse an old token.
        if (api.currentRevisionWatermark?.() > pin.revision) {
          const faces = await loadFaces(controller.signal)
          if (!current() || version !== epoch) return
          if (
            faces?.design_id !== pin.id ||
            !Number.isSafeInteger(faces.revision) ||
            faces.revision < api.currentRevisionWatermark() ||
            clusterJoinNativeSignature(store.getState().currentDesign) !== pin.signature ||
            !sites.every((s) =>
              faces.clusters.some(
                (c) => c.cluster_id === s.cluster_id && c.eligible && c.faces.some((f) => f.id === s.side_face)
              )
            )
          ) {
            throw new Error('Part changed. Reopen Brace.')
          }
          catalog = braceCatalog(faces.clusters)
          pin.revision = faces.revision
        }
        const request = {
          method: 'brace',
          ...parameters(),
          ...sweep.parameters(),
          cells,
          expected_design_id: pin.id,
          expected_revision: pin.revision,
        }
        const result = await api.previewClusterJoin(request, { signal: controller.signal, featureId: editing })
        if (!current() || version !== epoch) return
        if (api.currentRevisionWatermark?.() > pin.revision) return schedule()
        geometry.screen(result?.rotations)
        updateLimits(result)
        if (!result?.valid || !result.preview_token) {
          sweep.fitted(result?.sweep_frame)
          const message = result?.errors?.join(' ') || store.getState().lastError?.message || 'Preview failed.'
          const turns = result?.rotations?.map(r => r.azimuth_deg ?? 0) ?? []
          const hint = fixed() && turns.some(Boolean)
            ? ' Azimuth ' + turns.map(v => Number(v.toFixed(3)) + '°').join(' / ')
            : ''
          throw new Error(message + hint)
        }
        if (!geometry.valid()) throw new Error(inputError())
        if (result.design_id !== pin.id || result.revision !== pin.revision)
          throw new Error('Part changed. Reopen Brace.')
        preview.full(result.native_preview, { colorRegions: true, joinBridges: result.bridges })
        geometry.resolved(result.stock_bp)
        sweep.fitted(result.sweep_frame)
        pending = { ...request, preview_token: result.preview_token }
        const ends = result.ends.map((e) => Number(e.intersection_angle_deg.toFixed(1)) + '°').join(' / ')
        const depths = result.ends.map((e) => e.corner_depth).join(' / ')
        const residual = result.ends.map((e) => e.residual_staples ?? 0)
        const nicks = result.nicks.length
        status.textContent = [
          result.case === 'A' ? 'A · Fixed apex' : result.case === 'F' ? 'Fixed hosts' : 'H · Separate beams',
          ends,
          ...(result.ends.some(e => e.azimuth_deg)
            ? ['Azimuth ' + result.ends.map(e => Number((e.azimuth_deg ?? 0).toFixed(3)) + '°').join(' / ')]
            : []),
          ...(result.ends.some(e => e.station_offset_nm)
            ? ['Station shift ' + result.ends.map(e => (e.station_offset_nm ?? 0).toFixed(4)).join(' / ') + ' nm']
            : []),
          'Depth ' + depths,
          result.stock_bp + ' bp stock',
          ...(result.sweep_frame?.arc_nm ? [(keep.checked && !request.sweep_path ? 'Auto sweep ' : 'Sweep ') + result.sweep_frame.arc_nm.toFixed(2) + ' nm'] : []),
          ...(result.sweep_frame?.clearance_nm != null ? ['Nominal brace clearance ' + result.sweep_frame.clearance_nm.toFixed(2) + ' nm'] : []),
          cells.length + ' sites',
          'Both joins pass 5′–3′',
          ...(residual.some(Boolean) ? ['Forced staple links ' + residual.join(' / ')] : []),
          ...(result.curved_bonds ? [
            'Revolute tangent fit · O3′–P ' + result.curved_bonds.min_nm.toFixed(3) + '–' +
            result.curved_bonds.max_nm.toFixed(3) + ' nm (target 0.1607 nm) · review before use',
          ] : []),
          ...(nicks ? [nicks + ' staple midpoint nick' + (nicks === 1 ? '' : 's')] : []),
        ].join(' · ')
        const warning = closureWarning(result.circular_scaffolds?.length)
        if (warning) status.append(' · ', warning)
        watchPreview()
      } catch (e) {
        if (current() && version === epoch) {
          epoch++
          preview.clear()
          status.setAttribute('data-error', '')
          status.textContent = e.message
        }
      }
    }, delay)
  }
  // A save acknowledgement can advance the API watermark independently
  // of the store. Check it before showing Apply and while the preview is up.
  function watchPreview() {
    revisionFrame = requestAnimationFrame(() => {
      revisionFrame = null
      if (!pending || applying || !current()) return
      if (api.currentRevisionWatermark?.() > pin.revision) return schedule(0)
      next.disabled = false
      watchPreview()
    })
  }
  async function apply() {
    if (!current() || applying || !pending) return
    if (api.currentRevisionWatermark?.() > pin.revision) return schedule(0)
    applying = true
    stopPlacement()
    positions()
    q('[data-back]').disabled = next.disabled = true
    status.textContent = 'Applying both joins…'
    const done = expectPartResponse(pin.doc, pin.id, pin.revision + 1)
    const release = deferSceneDraws?.()
    try {
      const response = await api.applyClusterJoin(pending, editing)
      if (!current()) return
      if (!response)
        throw new Error(store.getState().lastError?.message || 'Brace failed. Check the current revision.')
      const accepted = await api._syncFromDesignResponse(response)
      if (accepted === false || accepted === null)
        throw new Error('Brace was committed. Reload the part to refresh it.')
      showToast(editing ? 'Brace updated.' : 'Brace created. Undo restores both hosts.')
      applying = false
      close()
    } catch (e) {
      invalidate()
      status.textContent = e.message
    } finally {
      applying = false
      if (active) positions()
      q('[data-back]').disabled = false
      release?.()
      done()
      if (!current()) close()
    }
  }
  async function open(entry = null) {
    if (active && !entry) return close()
    if (active && !close()) return false
    editing = entry?.id
    const { currentDesign: d, assemblyActive, featureSeekPending } = store.getState()
    if (
      !d ||
      assemblyActive ||
      featureSeekPending ||
      (d.feature_log_cursor !== -1 && d.feature_log_cursor != null) ||
      d.feature_log_sub_cursor != null
    ) {
      showToast('Open a part at its latest history position to create a brace.', { severity: 'warning' })
      return
    }
    const version = ++epoch
    pin = { doc: getDocId(), id: d.id, signature: clusterJoinNativeSignature(d) }
    oldLevel = selectionManager.getSelectionLevel()
    active = true
    try {
      await prepare()
      if (!current() || version !== epoch) return
      controller = new AbortController()
      const faces = await loadFaces(controller.signal)
      if (!current() || version !== epoch) return
      if (faces?.design_id !== pin.id || !Number.isSafeInteger(faces.revision))
        throw new Error('Could not load the current faces.')
      catalog = braceCatalog(faces.clusters)
      pairs = faces.brace_pairs ?? []
      source = editing ? faces.brace_source : d
      const available = ['H', 'A'].filter((type) => braceHosts(catalog, pairs, type).length)
      style = available.length === 1 ? available[0] : null
      if (editing)
        style = pairs.some((pair) => faces.inputs.sites.every((site) => pair.includes(site.cluster_id)))
          ? 'A'
          : 'H'
      updateStyle()
      keep.checked = !!faces.inputs?.keep_clusters_fixed
      otherPath = undefined
      geometry.reset(keep.checked || connected || faces.inputs?.sites.some((s) => catalog.find((c) => c.cluster_id === s.cluster_id)?.brace_fixed), faces.inputs)
      if (!available.length) throw new Error('Select two beams, a Revolute and beam, or a Phase-Aware Miter.')
      pin.revision = faces.revision
      sites = editing ? faces.inputs.sites.map(({ angle_deg, azimuth_deg, quarter_turns, ...site }) => site) : [null, null]
      seed = editing ? braceFootprint(source, sites) : null
      cells = editing ? faces.inputs.cells : []
      sweep.reset(faces.inputs?.sweep_path)
      store.setState({ braceActive: true })
      for (const b of buttons) b.setAttribute('aria-pressed', 'true')
      popup.setAvoidCanvas(true)
      popup.show()
      if (editing) return review()
      pickAgain()
      // Move focus out of Tools so its dropdown cannot cover a cluster.
      choice.focus({ preventScroll: true })
    } catch (e) {
      if (version === epoch) {
        close()
        showToast(e.message, { severity: 'error' })
      }
    }
  }
  function close() {
    if (applying) return false
    if (!active) return true
    active = false
    sweep.reset()
    stopPlacement()
    motionFlight?.abort()
    syncSelection()
    invalidate()
    picker.clear()
    pose = priorCells = source = editing = null
    selectionManager.setSelectionLevel(oldLevel)
    popup.hide()
    store.setState({ braceActive: false })
    for (const b of buttons) b.setAttribute('aria-pressed', 'false')
    canvas.style.cursor = ''
    return true
  }
  next.onclick = () => {
    if (!applying) step === 2 ? apply() : review()
  }
  q('[data-back]').onclick = () => {
    if (step !== 1) return close()
    cells = priorCells
    review()
  }
  q('[data-repick]').onclick = pickAgain
  q('[data-edit-section]').onclick = editSection
  for (const [i, id] of stages.entries()) q('[data-stage="' + id + '"]').onclick = () => selectStage(i)
  choice.onchange = () => {
    if (choice.value) stage % 2 ? pick(sites[stage < 2 ? 0 : 1].cluster_id, choice.value) : pick(choice.value)
  }
  for (let i = 0; i < 2; i++) {
    placeButtons[i].onclick = () => togglePlacement(i)
    const input = locations[i]
    const depth = depths[i]
    depth.oninput = () => {
      stopPlacement()
      sites[i].corner_depth = depth.value === '' ? null : depth.valueAsNumber
      changed()
    }
    input.oninput = () => {
      sites[i].attachment_bp = attachmentLocation(arm(i), connected).station(input.valueAsNumber)
      if (!input.validity.valid) stopPlacement()
      else placement.sync(i, sites[i].attachment_bp)
      changed()
    }
    q('[data-center="' + i + '"]').onclick = () => {
      input.value = attachmentLocation(arm(i), connected).display(arm(i).midpoint_bp)
      input.oninput()
    }
  }
  for (const b of buttons) b.addEventListener('click', () => open())
  document.addEventListener(
    'keydown',
    (e) => {
      if (active && e.key === 'Escape') {
        if (placing != null) stopPlacement()
        else if (step === 1) q('[data-back]').click()
        else close()
      }
    },
    true
  )
  document.addEventListener(
    'click',
    (e) => {
      if (
        active &&
        e.target.closest?.('[id^="menu-tools-"],#view-tools .sf-btn') &&
        !buttons.some((b) => b.contains(e.target))
      )
        close()
    },
    true
  )
  function snapCluster(e) {
    return previewJoinCluster(e, selectionManager, selectable, source, sites[stage === 0 ? 1 : 0]?.cluster_id)
  }
  canvas.addEventListener('pointerleave', () => {
    if (!active) return
    selectionManager.clearToolClusterPreview?.()
    canvas.style.cursor = ''
  })
  canvas.addEventListener(
    'pointermove',
    (e) => {
      if (!active || step !== 0 || stage >= 4 || e.buttons || !store.getState().braceActive) return
      if (stage % 2 || editing) picker.hover(e)
      else canvas.style.cursor = snapCluster(e) ? 'crosshair' : ''
    },
    true
  )
  canvas.addEventListener(
    'pointerdown',
    (e) => {
      if (!active || step !== 0 || stage >= 4 || e.button || !store.getState().braceActive) return
      const id = stage % 2 || editing ? null : snapCluster(e)
      if (id) pick(id)
      if (id || ((stage % 2 || editing) && picker.pick(e))) {
        e.preventDefault()
        e.stopImmediatePropagation()
      }
    },
    true
  )
  store.subscribe((s, old) => {
    if (
      active &&
      !applying &&
      (!current() ||
        s.assemblyActive ||
        (s.joinActive && !old.joinActive) ||
        (s.currentDesign !== old.currentDesign && clusterJoinNativeSignature(s.currentDesign) !== pin.signature))
    )
      return close()
    if (active && step === 0 && s.braceActive && sites && s.currentGeometry !== old.currentGeometry)
      syncSelection()
    if (active && !applying && pending && api.currentRevisionWatermark?.() > pin.revision) schedule()
  })
  return { close, open, openEdit: (entry) => open(entry) }
}
