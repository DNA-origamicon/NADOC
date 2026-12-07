import { createModal } from './primitives/modal.js'
import { createButton } from './primitives/button.js'
import { el } from './primitives/dom.js'
import { createCornerPhaseViewer } from '../scene/corner_phase_viewer.js'
import { phaseTransition } from './corner_phase_math.js'
import './corner_phase_help.css'

let active = null
async function loadJson(url, signal) {
  const response = await fetch(url, { signal })
  if (!response.ok) { const error = await response.json(); throw new Error(error.detail || response.statusText) }
  return response.json()
}
export function showCornerPhaseHelp({ fetchJson = loadJson, viewerFactory = createCornerPhaseViewer } = {}) {
  if (active?.isOpen()) return active
  const focus = document.activeElement
  const body = el('div', { className: 'corner-phase-body' })
  body.innerHTML = `
    <p class="corner-phase-note">Corner in its bundle · duplex guides surround the verified terminal and inserted bases. Cyan: forward; orange: reverse; gray: previous case; green: C1′ displacement. Morphing is an unsolved visual aid.</p>
    <div class="corner-phase-controls">
      <label>Cross-section <select data-field="model"><option value="hc-6hb">HC 6HB · bundle</option><option value="square-2x3">Square 2×3 · bundle window</option><option value="hc-small">HC 6HB · seam only</option><option value="hc-large">HC 14HB</option><option value="square-small">Square 4HB</option><option value="square-large">Square 16HB</option></select></label>
      <label>Angle <select data-field="angle"></select></label>
      <label>Bend direction <select data-field="direction"></select></label>
      <label>Helix pair <select data-field="pair"><option value="all">All pairs</option></select></label>
      <label>Arm length <select data-field="radius"><option value="8">8 bp</option><option value="16" selected>16 bp</option><option value="32">32 bp</option><option value="10000">Whole arms</option></select></label>
      <label><input type="checkbox" data-field="context" checked> Duplex context</label>
      <label><input type="checkbox" data-field="ghost" checked> Previous case + motion</label>
      <button type="button" class="btn" data-action="fit">Fit case</button>
      <button type="button" class="btn" data-action="track">Fit all bp</button>
    </div>
    <div class="corner-phase-status" role="status" data-status>Loading verified results…</div>
    <div class="corner-phase-scene"></div>
    <p class="corner-phase-note" data-hover>Hover over an atom for its base and helix label.</p>
    <div class="corner-phase-controls corner-phase-transport">
      <button class="btn" type="button" data-action="previous">Previous bp</button>
      <button class="btn" type="button" data-action="play">Play</button>
      <button class="btn" type="button" data-action="next">Next bp</button>
      <label>bp case <input type="range" data-field="frame" min="0" max="0" value="0" step="0.01"></label>
      <label>Seconds / bp <select data-field="speed"><option value="1">1</option><option value="2" selected>2</option><option value="4">4</option></select></label>
    </div>
    <div class="corner-phase-controls"><label>Transition <input data-field="blend" type="range" min="0" max="1" step="0.01" value="1"></label><span data-fraction>Saved solution</span></div>
    <p class="corner-phase-note">Drag to orbit · scroll to zoom. Fixed donor world frame across bp cases; correspondence follows terminal/insert roles and arm depth from each tip, not persistent nucleotide identity. Duplex guides follow saved C1′ coordinates; rungs are base-pair guides, not covalent bonds. Only unchanged atom topology is morphed. Topology changes switch directly to the saved geometry. Intermediate positions are visual aids, not solved or clash-checked paths.</p>
    <p class="corner-phase-note">A/B diagnostic — not an authored design or approved production geometry. Joint refitting of the remaining 18 two-solution classes is deferred future development.</p>`
  const sceneHost = body.querySelector('.corner-phase-scene')
  sceneHost.before(body.querySelector('.corner-phase-transport'), body.querySelector('[data-field=blend]').closest('.corner-phase-controls'))
  const field = name => body.querySelector(`[data-field="${name}"]`)
  const button = name => body.querySelector(`[data-action="${name}"]`)
  const status = body.querySelector('[data-status]')
  let viewer, catalog, data, index = 0, closed = false, playing = false, raf = null, last = null, fraction = 1, request = 0
  let controller = new AbortController()
  const modal = createModal({ title: 'Corner solutions · bp transitions (experimental)', size: 'xl', className: 'corner-phase-modal', body,
    actions: [createButton({ label: 'Close', onClick: () => modal.close() })],
    onClose() { closed = true; controller.abort(); pause(); viewer?.dispose(); active = null; if (focus?.isConnected) focus.focus() },
  })
  active = modal; modal.open()
  function pause() { playing = false; last = null; if (raf !== null) cancelAnimationFrame(raf); raf = null; button('play').textContent = 'Play' }
  function enabled(value) {
    for (const name of ['previous', 'next', 'play', 'fit', 'track']) button(name).disabled = !value
    for (const name of ['frame', 'blend', 'pair']) field(name).disabled = !value
  }
  const viewOptions = () => ({ context: field('context').checked, radius: Number(field('radius').value) })
  function draw() {
    if (!data || closed) return
    const frame = data.frames[index], previous = index > 0 ? data.frames[index - 1] : null
    const transitions = phaseTransition(previous, frame, field('pair').value)
    viewer.show(transitions, fraction, field('ghost').checked, viewOptions())
    field('frame').value = String(index > 0 ? index - 1 + fraction : 0); field('blend').value = String(fraction)
    field('blend').disabled = !transitions.some(t => t.compatible)
    const boundaries = transitions.filter(t => t.before && !t.compatible).length
    const distances = transitions.filter(t => t.max !== null).map(t => t.max)
    const variants = transitions.filter(t => t.next.alternatives > 1).length
    status.textContent = `bp ${previous ? `${previous.bp} → ` : ''}${frame.bp} · phase ${frame.phase}/${frame.period - 1} · case ${index + 1}/${data.frames.length}. ` +
      (distances.length ? `Largest corresponding atom displacement: ${Math.max(...distances).toFixed(3)} nm. ` : '') +
      (boundaries ? `${boundaries} topology/missing-step boundary: exact saved geometry, no morph. ` : '') +
      (variants ? `${variants} displayed pair(s) use a context-specific alternative. ` : '') + (data.context_note || '')
    body.querySelector('[data-fraction]').textContent = fraction === 1 ? 'Saved solution' : `Visual transition ${Math.round(fraction * 100)}% (unsolved)`
    button('previous').disabled = index === 0; button('next').disabled = index === data.frames.length - 1
  }
  function fitCase() { if (!data) return; viewer.fit(data.frames.slice(Math.max(0, index - 1), index + 1), field('pair').value, viewOptions()) }
  function selectFrame(next) { pause(); index = Math.max(0, Math.min(data.frames.length - 1, next)); fraction = 1; draw() }
  function tick(now) {
    if (!playing || closed || !data) return
    if (last !== null) fraction += Math.min(now - last, 100) / (Number(field('speed').value) * 1000)
    last = now
    if (fraction >= 1.3) {
      if (index === data.frames.length - 1) { fraction = 1; pause(); draw(); return }
      index++; fraction = 0
    }
    const raw = fraction; fraction = Math.min(1, fraction); draw(); fraction = raw
    raf = requestAnimationFrame(tick)
  }
  function options(select, values, old) {
    select.replaceChildren(...values.map(v => { const option = document.createElement('option'); option.value = String(v); option.textContent = `${v}°`; return option }))
    if (values.includes(Number(old))) select.value = String(Number(old))
  }
  function choices() {
    const rows = catalog.datasets.filter(d => `${d.family}-${d.size}` === field('model').value)
    options(field('angle'), [...new Set(rows.map(d => d.angle))].sort((a, b) => a - b), field('angle').value || 90)
    options(field('direction'), [...new Set(rows.filter(d => d.angle === Number(field('angle').value)).map(d => d.direction))], field('direction').value)
  }
  async function load() {
    pause(); enabled(false); data = null; viewer.show([], 1, false); const token = ++request
    controller.abort(); controller = new AbortController()
    status.classList.remove('corner-phase-error'); status.textContent = 'Loading saved phase cases…'
    const row = catalog.datasets.find(d => `${d.family}-${d.size}` === field('model').value && d.angle === Number(field('angle').value) && d.direction === Number(field('direction').value))
    try {
      if (!row) throw new Error('No recorded results for this selection')
      const result = await fetchJson(`/api/help/corner-phases/dataset/${row.id}`, controller.signal)
      if (closed || token !== request) return
      if (!result.frames?.length) throw new Error('This dataset contains no bp cases')
      data = result; index = 0; fraction = 1
      field('frame').max = String(data.frames.length - 1)
      const pairs = [...new Set(data.frames.flatMap(f => f.seams.map(s => s.labels.join('/'))))]
      field('pair').replaceChildren(...['all', ...pairs].map(p => { const o = document.createElement('option'); o.value = p; o.textContent = p === 'all' ? 'All pairs' : `Helices ${p}`; return o }))
      enabled(true); viewer.fit(data.frames, field('pair').value, viewOptions()); draw()
    } catch (e) { if (closed || token !== request || e.name === 'AbortError') return; status.textContent = e.message; status.classList.add('corner-phase-error') }
  }
  button('previous').onclick = () => selectFrame(index - 1)
  button('next').onclick = () => selectFrame(index + 1)
  button('play').onclick = () => {
    if (playing) { fraction = Math.min(1, fraction); pause(); draw(); return }
    if (index === data.frames.length - 1) index = 0
    if (index === 0) index = Math.min(1, data.frames.length - 1)
    viewer.fit(data.frames, field('pair').value, viewOptions())
    fraction = 0; playing = true; last = null; button('play').textContent = 'Pause'; raf = requestAnimationFrame(tick)
  }
  button('fit').onclick = fitCase
  button('track').onclick = () => viewer.fit(data.frames, field('pair').value, viewOptions())
  field('frame').oninput = () => {
    pause(); const position = Number(field('frame').value); index = Math.ceil(position)
    fraction = index === 0 ? 1 : position - index + 1; draw()
  }
  for (const name of ['radius', 'context']) field(name).onchange = () => { fitCase(); draw() }
  field('blend').oninput = () => { pause(); fraction = Number(field('blend').value); draw() }
  field('ghost').onchange = draw
  field('pair').onchange = () => { fitCase(); draw() }
  for (const name of ['model', 'angle', 'direction']) field(name).onchange = () => { choices(); load() }
  enabled(false)
  ;(async () => {
    try {
      viewer = viewerFactory(body.querySelector('.corner-phase-scene'), text => { body.querySelector('[data-hover]').textContent = text })
      catalog = await fetchJson('/api/help/corner-phases/catalog', controller.signal)
      if (closed) return
      choices(); await load()
    } catch (e) { if (!closed) { status.textContent = e.message; status.classList.add('corner-phase-error') } }
  })()
  return modal
}
