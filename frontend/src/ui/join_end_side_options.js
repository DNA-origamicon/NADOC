import { bindJoinAngle, phaseAngleRange } from './join_angle.js'

/** Compact staged face selection, shared by mouse and keyboard controls. */
export function createEndSideOptions({ onPick, onStage, onParameters }) {
  const root = document.createElement('fieldset')
  root.className = 'tool-section join-end-side'; root.hidden = true
  root.innerHTML = `<legend>End to side</legend>
    <ol class="join-face-steps" aria-label="Join selection steps">
      <li><button type="button" class="def-btn" data-stage="side-cluster">1 · Crossbar<span data-side-name>Choose cluster</span></button></li>
      <li><button type="button" class="def-btn" data-stage="side-face">2 · Side face<span data-side-face>Choose side</span></button></li>
      <li><button type="button" class="def-btn" data-stage="end-cluster">3 · Stem<span data-end-name>Choose cluster</span></button></li>
      <li><button type="button" class="def-btn" data-stage="end-face">4 · End face<span data-end-face>Choose end</span></button></li>
    </ol>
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
      <div class="def-row" data-rotation-row><label>Rotation</label><div class="join-quarter-turns" role="group" aria-label="End rotation"><button type="button" class="def-btn" data-auto-roll hidden>Auto</button>${[0,1,2,3].map(i => `<button type="button" class="def-btn" data-turn="${i}" aria-pressed="false">${i*90}°</button>`).join('')}</div><select id="join-rotation-deg" aria-label="End rotation in degrees" hidden>${Array.from({length:12},(_,i)=>`<option value="${i*30}">${i*30}°</option>`).join('')}</select></div>
      <p class="tool-help" data-rotation-help></p>
      <div class="def-row join-arrangement-row" data-arrangement-row hidden><label for="join-arrangement">Arrangement</label><select id="join-arrangement" aria-label="Corner arrangement"></select></div>
      <p class="tool-help" data-arrangement-state aria-live="polite" hidden></p>
      <p class="tool-help" data-arrangement-help hidden>Slice numbers run from the selected side inward, and from left to right across the end. Left/right lists show side → end pairs. Polarity compatibility is preliminary; native checks validate the selected arrangement.</p>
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
  q('#join-arrangement').onchange = event => onParameters({arrangement_id:event.target.value})
  q('#join-attachment-bp').oninput = event => onParameters({ attachment_bp: event.target.value === '' ? NaN : Number(event.target.value) })
  const renderAngle = bindJoinAngle(root, onParameters)
  q('[data-center]').onclick = () => onParameters({ attachment_bp: state.faceCatalog.find(c => c.cluster_id === state.first?.cluster_id)?.midpoint_bp })
  q('[data-auto-roll]').onclick = () => onParameters({ autoRoll: true, rotation_deg: null })
  for (const b of root.querySelectorAll('[data-turn]')) b.onclick = () => onParameters({ quarter_turns: Number(b.dataset.turn), rotation_deg: null, ...(state.params.phaseAware ? {autoRoll:false} : {}) })
  q('#join-rotation-deg').onchange = event => onParameters({rotation_deg:Number(event.target.value), quarter_turns:0})
  return { root, render(value) {
    state = value; const { arrangementSearch = {}, arrangements = [], method, faceStage, faceCatalog = [], first, second, params, applying, loading, needsResync } = value
    root.hidden = method !== 'end_to_side'; if (root.hidden) return
    const phase = params?.phaseAware
    q('[data-rotation-row] label').textContent = phase ? 'Stem roll' : 'Rotation'
    const auto = q('[data-auto-roll]')
    auto.hidden = !phase
    auto.disabled = loading || applying || needsResync || !second?.face_id
    auto.setAttribute('aria-pressed', String(!!params.autoRoll))
    const arrangementSelect=q('#join-arrangement')
    q('[data-arrangement-row]').hidden = phase || faceStage !== 'review'
    q('[data-arrangement-help]').hidden = phase || faceStage !== 'review'
    const chosen=arrangements.find(a=>a.id===params.arrangement_id)
    q('[data-arrangement-state]').hidden = phase || faceStage !== 'review' || !chosen
    q('[data-arrangement-state]').textContent = chosen ? `${chosen.label} · ${chosen.validation}` : ''
    q('[data-arrangement-help]').textContent = 'Left/right lists show side → end slice pairs. All three outer cross-sections are preserved. Native checks validate the selected arrangement.' + (arrangementSearch.truncated ? ' Search limit reached; this list is not exhaustive.' : '')
    arrangementSelect.replaceChildren(...(arrangements.length ? arrangements.map((a,i)=>new Option(`${i+1} · ${a.validation}`,a.id)) : [new Option(arrangementSearch.ready ? 'No compatible arrangements' : 'Finding arrangements…','')]))
    arrangementSelect.value=params.arrangement_id??''
    arrangementSelect.disabled=applying || loading || needsResync || !arrangements.length
    const blocked = applying || loading || needsResync
    const host = faceCatalog.find(c => c.cluster_id === first?.cluster_id), stem = faceCatalog.find(c => c.cluster_id === second?.cluster_id)
    const faceLabel = id => host?.faces?.find(f=>f.id===id)?.label ?? ({'row-':'Side 1', 'column+':'Side 2', 'row+':'Side 3', 'column-':'Side 4', start:'Start end', end:'Finish end'})[id] ?? 'Choose face'
    const honeycomb = (host ?? faceCatalog[0])?.lattice_type === 'HONEYCOMB'
    q('.join-quarter-turns').hidden = honeycomb && !phase
    q('#join-rotation-deg').hidden = !honeycomb || phase
    q('#join-rotation-deg').disabled = blocked || !second?.face_id
    q('#join-rotation-deg').value = String(params.rotation_deg ?? params.quarter_turns*90)
    q('[data-rotation-help]').textContent = phase
      ? honeycomb
        ? 'Each half-layer selects one plane. Auto matches the stem ports at 0° or 180°. At 90° and 270° the two stem ends have the same polarity.'
        : 'Rotate the stem about its own axis. Auto selects the first compatible quarter-turn. Narrower stems align to the nearest matching ports.'
      : `Rotate about the selected end. ${honeycomb ? 'Honeycomb uses 30° rotation steps and 0.5 depth steps. Each half-layer is one plane of helix centers. Width alignment and scaffold direction must match on both arms.' : 'Square lattices use 90° rotation steps and whole-layer depth.'} Remaining helices receive short routed connections.`
    q('[data-side-name]').textContent = host?.name || 'Choose cluster'
    q('[data-end-name]').textContent = stem?.name || 'Choose cluster'
    q('[data-side-face]').textContent = faceLabel(first?.face_id)
    q('[data-end-face]').textContent = faceLabel(second?.face_id)
    for (const b of root.querySelectorAll('[data-stage]')) {
      b.setAttribute('aria-label', b.textContent)
      b.setAttribute('aria-current', String(b.dataset.stage === faceStage))
      b.disabled = blocked || (b.dataset.stage === 'side-face' && !first) || (b.dataset.stage === 'end-cluster' && !first?.face_id) || (b.dataset.stage === 'end-face' && !second)
    }
    q('[data-face-hint]').textContent = ({'side-cluster':'Click the cluster that will receive the join.', 'side-face':'Click a lateral face of the highlighted hull.', 'end-cluster':'Click the cluster whose end will move.', 'end-face':'Click an end cap of the highlighted hull.', review:'Review the placed end and native Corner preview.'})[faceStage]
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
    renderAngle(params, blocked || !second?.face_id, phase ? phaseAngleRange(faceCatalog, second, params, first) : undefined)
    for (const b of root.querySelectorAll('[data-turn]')) { b.disabled = blocked || !second?.face_id; b.setAttribute('aria-pressed', String(!params.autoRoll && Number(b.dataset.turn) === params.quarter_turns)) }
  } }
}
