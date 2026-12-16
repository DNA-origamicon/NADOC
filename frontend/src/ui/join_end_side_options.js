import { bindJoinAngle, phaseAngleRange } from './join_angle.js'

export function joinFaceSteps(brace = false) {
  return `<ol class="join-face-steps" aria-label="${brace ? 'Brace' : 'Join'} selection steps">
      <li><button type="button" class="def-btn" data-stage="side-cluster">1 · ${brace ? 'Fixed' : 'Crossbar'}<span data-side-name>Choose cluster</span></button></li>
      <li><button type="button" class="def-btn" data-stage="side-face">2 · Side face<span data-side-face>Choose side</span></button></li>
      <li><button type="button" class="def-btn" data-stage="end-cluster">3 · ${brace ? 'Second' : 'Stem'}<span data-end-name>Choose cluster</span></button></li>
      <li><button type="button" class="def-btn" data-stage="end-face">4 · ${brace ? 'Side face' : 'End face'}<span data-end-face>Choose ${brace ? 'side' : 'end'}</span></button></li>
    </ol>`
}

/** Compact staged face selection, shared by mouse and keyboard controls. */
export function createEndSideOptions({ onPick, onStage, onParameters }) {
  const root = document.createElement('fieldset')
  root.className = 'tool-section join-end-side'; root.hidden = true
  root.innerHTML = `<legend>End to side</legend>
    ${joinFaceSteps()}
    <p class="tool-picking-hint" data-face-hint></p>
    <p class="tool-help">End arrows point 5′ → 3′ along the scaffold. Unknown or mixed directions have no arrow.</p>
    <div class="def-row" data-choice-row><label for="join-face-choice">Select</label><select id="join-face-choice" aria-label="Join cluster or face"></select></div>
    <div class="join-interface-options">
      <div class="def-row"><label for="join-attachment-bp">Attachment</label><input id="join-attachment-bp" type="number" step="1" aria-label="Attachment bp"><span class="unit">bp</span><button type="button" class="def-btn" data-center>Center</button></div>
      <div class="join-angle" title="Angle from the forward crossbar axis to the outward stem. Red marks unsupported angles.">
        <div class="def-row">
          <label for="join-intersection-angle">Beam angle</label>
          <div class="join-angle-track"><input type="range" id="join-angle-slider" aria-label="Beam angle slider" aria-describedby="join-angle-limit" value="90"></div>
          <input type="number" id="join-intersection-angle" aria-label="Beam intersection angle" aria-describedby="join-angle-limit" value="90"><span class="unit">°</span>
        </div>
        <div id="join-angle-limit"></div>
      </div>
      <div class="join-angle" title="Rotate around the forward crossbar axis at the attachment. The selected face is 0°. Each pair must still close.">
        <div class="def-row">
          <label for="join-azimuth">Azimuth</label>
          <input type="range" id="join-azimuth-slider" aria-label="Azimuth slider" min="-180" max="180" step="0.1" value="0">
          <input type="number" id="join-azimuth" aria-label="Join azimuth" min="-180" max="180" step="any" value="0"><span class="unit">°</span>
        </div>
        <div class="join-azimuth-hint">0° follows the selected face</div>
      </div>
      <div class="def-row" data-rotation-row><label>Stem roll</label><div class="join-quarter-turns" role="group" aria-label="End rotation"><button type="button" class="def-btn" data-auto-roll>Auto</button>${[0,1,2,3].map(i => `<button type="button" class="def-btn" data-turn="${i}" aria-pressed="false">${i*90}°</button>`).join('')}</div></div>
      <p class="tool-help" data-rotation-help></p>
    </div>`
  let state = null
  const q = selector => root.querySelector(selector)
  for (const b of root.querySelectorAll('[data-stage]')) b.onclick = () => onStage(b.dataset.stage)
  q('#join-face-choice').onchange = event => {
    if (!event.target.value) return
    const stage = state.faceStage
    onPick(stage.endsWith('cluster') ? event.target.value : (stage === 'side-face' ? state.first : state.second)?.cluster_id,
      stage.endsWith('cluster') ? null : event.target.value)
  }
  q('#join-attachment-bp').oninput = event => onParameters({ attachment_bp: event.target.value === '' ? NaN : Number(event.target.value) })
  const renderAngle = bindJoinAngle(root, onParameters)
  const azimuth = q('#join-azimuth'), slider = q('#join-azimuth-slider')
  function syncAzimuth(value) {
    const valid = Number.isFinite(value) && Math.abs(value) <= 180
    azimuth.setAttribute('aria-invalid', String(!valid))
    if (valid) slider.value = String(value)
  }
  azimuth.oninput = () => {
    syncAzimuth(azimuth.valueAsNumber)
    onParameters({azimuth_deg: azimuth.valueAsNumber})
  }
  slider.oninput = () => {
    azimuth.value = slider.value
    syncAzimuth(slider.valueAsNumber)
    onParameters({azimuth_deg: slider.valueAsNumber}, 'drag')
  }
  slider.onchange = () => onParameters({azimuth_deg: slider.valueAsNumber}, 'release')
  q('[data-center]').onclick = () => onParameters({ attachment_bp: state.faceCatalog.find(c => c.cluster_id === state.first?.cluster_id)?.midpoint_bp })
  q('[data-auto-roll]').onclick = () => onParameters({ autoRoll: true })
  for (const b of root.querySelectorAll('[data-turn]')) b.onclick = () => onParameters({ quarter_turns: Number(b.dataset.turn), autoRoll: false })
  return { root, render(value) {
    state = value; const { method, faceStage, faceCatalog = [], first, second, params, applying, loading, needsResync } = value
    root.hidden = method !== 'phase_join'; if (root.hidden) return
    const auto = q('[data-auto-roll]')
    auto.disabled = loading || applying || needsResync || !second?.face_id
    auto.setAttribute('aria-pressed', String(!!params.autoRoll))
    const blocked = applying || loading || needsResync
    const host = faceCatalog.find(c => c.cluster_id === first?.cluster_id), stem = faceCatalog.find(c => c.cluster_id === second?.cluster_id)
    const faceLabel = id => host?.faces?.find(f=>f.id===id)?.label ?? ({'row-':'Side 1', 'column+':'Side 2', 'row+':'Side 3', 'column-':'Side 4', start:'Start end', end:'Finish end'})[id] ?? 'Choose face'
    const honeycomb = (host ?? faceCatalog[0])?.lattice_type === 'HONEYCOMB'
    q('[data-rotation-help]').textContent = honeycomb
        ? 'Each half-layer selects one plane. Auto matches the stem ports at 0° or 180°. At 90° and 270° the two stem ends have the same polarity.'
        : 'Rotate the stem about its own axis. Auto selects the first compatible quarter-turn. Narrower stems align to the nearest matching ports.'
    q('[data-side-name]').textContent = host?.name || 'Choose cluster'
    q('[data-end-name]').textContent = stem?.name || 'Choose cluster'
    q('[data-side-face]').textContent = faceLabel(first?.face_id)
    q('[data-end-face]').textContent = faceLabel(second?.face_id)
    for (const b of root.querySelectorAll('[data-stage]')) {
      b.setAttribute('aria-label', b.textContent)
      b.setAttribute('aria-current', String(b.dataset.stage === faceStage))
      b.disabled = blocked || (b.dataset.stage === 'side-face' && !first) || (b.dataset.stage === 'end-cluster' && !first?.face_id) || (b.dataset.stage === 'end-face' && !second)
    }
    q('[data-face-hint]').textContent = ({'side-cluster':'Click the cluster that will receive the join.', 'side-face':'Click a lateral face of the highlighted hull.', 'end-cluster':'Click the cluster whose end will move.', 'end-face':'Click an end cap of the highlighted hull.', review:'Review the stem placement and Join preview.'})[faceStage]
    const select = q('#join-face-choice')
    q('[data-choice-row]').hidden = faceStage === 'review'
    const choices = faceStage.endsWith('cluster') ? faceCatalog.filter(c => faceStage !== 'end-cluster' || c.cluster_id !== first?.cluster_id).map(c => ({id:c.cluster_id, label:c.name, disabled:!c.eligible, reason:c.reason})) :
      (faceStage === 'side-face' ? host : stem)?.faces?.filter(f => f.kind === (faceStage === 'side-face' ? 'side' : 'end')).map(f => ({id:f.id,label:faceLabel(f.id)})) ?? []
    select.replaceChildren(new Option('Choose in viewport or here…', ''), ...choices.map(c => { const o = new Option(c.label, c.id); o.disabled = c.disabled; o.title = c.reason || ''; return o }))
    select.disabled = blocked
    const input = q('#join-attachment-bp'); input.min = host?.min_bp ?? 0; input.max = host?.max_bp ?? 0
    if (document.activeElement !== input) input.value = Number.isFinite(params.attachment_bp) ? params.attachment_bp : ''
    input.disabled = blocked || !host
    q('[data-center]').disabled = blocked || !host
    const degrees = params.azimuth_deg ?? 0
    azimuth.disabled = slider.disabled = blocked || !second?.face_id
    if (document.activeElement !== azimuth) azimuth.value = Number.isFinite(degrees) ? String(degrees) : ''
    syncAzimuth(degrees)
    renderAngle(params, blocked || !second?.face_id, phaseAngleRange(faceCatalog, second, params, first))
    for (const b of root.querySelectorAll('[data-turn]')) { b.disabled = blocked || !second?.face_id; b.setAttribute('aria-pressed', String(!params.autoRoll && Number(b.dataset.turn) === params.quarter_turns)) }
  } }
}
