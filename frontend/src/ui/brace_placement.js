import { BDNA_RISE_PER_BP, SQUARE_HELIX_SPACING, HONEYCOMB_ROW_PITCH } from '../constants.js'

// Every horizontal guide represents a registration accepted by the same
// section matcher used in Phase-Aware Join. Final fitting still checks both ends.
export function createBracePlacement(root, load, move) {
  root.innerHTML = `<legend></legend>
    <p class="tool-help" data-hint role="status"></p>
    <div data-map hidden>
      <svg tabindex="0" role="group" aria-label="Face placement. Left and right move by one bp. Up and down change lattice position."
        viewBox="0 0 300 124" preserveAspectRatio="none">
        <g data-guides></g>
        <rect data-footprint rx="3"/>
        <circle r="3.5" />
      </svg>
      <div class="def-row"><label for="brace-lane">Across face</label>
        <select id="brace-lane"></select>
      </div>
      <output></output>
    </div>`
  const q = (s) => root.querySelector(s)
  const svg = q('svg')
  const select = q('select')
  let current, controller, pointer
  const close = () => {
    controller?.abort()
    current = pointer = null
    root.hidden = true
  }
  const clamp = (v, min, max) => Math.max(min, Math.min(max, v))
  const label = (v, unit) => (v > 0 ? '+' : '') + Number(v.toFixed(4)) + ' ' +
    (unit === 'layers' && Math.abs(v) === 1 ? 'layer' : unit)
  const xAt = (bp) => {
    const { min, max } = current
    return min === max ? 150 : 16 + (268 * (bp - min)) / (max - min)
  }
  function draw() {
    const { index, lanes, bp, min, max, unit, auto } = current
    const lane = lanes[index]
    const x = xAt(bp)
    const y = row(index)
    const pitch = unit === 'layers' ? SQUARE_HELIX_SPACING : HONEYCOMB_ROW_PITCH
    const width = clamp((268 * lane.span * pitch / BDNA_RISE_PER_BP) / (max - min + 1), 14, 32)
    const height = clamp((104 * lane.width) / (lanes.length + lane.width - 1), 10, 26)
    const rect = q('rect')
    for (const [k,v] of Object.entries({x:x-width/2,y:y-height/2,width,height})) rect.setAttribute(k,v)
    q('circle').setAttribute('cx', x)
    q('circle').setAttribute('cy', y)
    select.value = auto ? '' : String(index)
    q('output').textContent = bp + ' bp  ·  ' + label(lane.offset, unit) + (auto ? ' (Auto)' : '')
  }
  function row(i) {
    const { lanes } = current
    return lanes.length === 1 ? 62 : 108 - (92 * i) / (lanes.length - 1)
  }
  function set(bp, index, auto = false) {
    const { lanes, min, max, end, field } = current
    index = clamp(Math.round(index), 0, lanes.length - 1)
    bp = clamp(Math.round(bp), min, max)
    if (!auto) {
      const candidates = lanes[index].ranges.map(([a,b]) => clamp(bp,a,b))
      const ahead = candidates.filter(v => (v - current.bp) * (bp - current.bp) > 0)
      const options = index === current.index && pointer == null && ahead.length ? ahead : candidates
      bp = options.reduce((best,v) => Math.abs(v-bp) < Math.abs(best-bp) ? v : best)
    }
    if (current.bp === bp && current.index === index && current.auto === auto) return
    Object.assign(current, { bp, index, auto })
    draw()
    move(end, bp, field, auto ? null : lanes[index].offset)
  }
  function drag(e) {
    if (!current || pointer !== e.pointerId) return
    const r = svg.getBoundingClientRect()
    const { min, max, lanes } = current
    const x = ((e.clientX - r.left) * 300 / r.width - 16) / 268
    const y = (108 - (e.clientY - r.top) * 124 / r.height) / 92
    set(min + x * (max - min), y * (lanes.length - 1))
  }
  svg.onpointerdown = (e) => {
    if (!current || e.button !== 0) return
    pointer = e.pointerId
    svg.setPointerCapture(pointer)
    svg.focus({ preventScroll: true })
    drag(e)
  }
  svg.onpointermove = drag
  svg.onlostpointercapture = svg.onpointercancel = svg.onpointerup = () => { pointer = null }
  svg.onkeydown = (e) => {
    if (!current) return
    const step = { ArrowLeft:[-1,0], ArrowRight:[1,0], ArrowUp:[0,1], ArrowDown:[0,-1] }[e.key]
    if (!step) return
    e.preventDefault()
    e.stopPropagation()
    set(current.bp + step[0], current.index + step[1])
  }
  select.onchange = () => {
    if (current) set(current.bp, select.value === '' ? current.defaultIndex : +select.value, select.value === '')
  }
  async function open(end, site, min, max, resolved) {
    close()
    controller = new AbortController()
    const { signal } = controller
    root.hidden = false
    q('[data-map]').hidden = true
    select.replaceChildren()
    q('legend').textContent = 'Face ' + (end + 1) + ' · Phase-Aware Join'
    q('[data-hint]').textContent = 'Checking lattice positions…'
    try {
      const { lanes, field } = await load(end, signal)
      if (signal.aborted) return
      const unit = field === 'lateral_layer' ? 'layers' : 'nm'
      const nearest = (v) => lanes.reduce((best,l,i) =>
        Math.abs(l.offset - v) < Math.abs(lanes[best].offset - v) ? i : best, 0)
      const defaultIndex = nearest(0)
      const auto = site[field] == null
      const index = nearest(site[field] ?? resolved ?? 0)
      current = { end, lanes, field, index, defaultIndex, auto, bp:site.attachment_bp, min, max, unit }
      select.replaceChildren(new Option('Auto',''), ...lanes.map((l,i) => new Option(label(l.offset,unit),String(i))))
      q('[data-guides]').innerHTML = lanes.flatMap((l,i) => l.ranges.map(([a,b]) =>
        `<line x1="${xAt(a)}" x2="${xAt(b)}" y1="${row(i)}" y2="${row(i)}"/>`)).join('')
      q('[data-hint]').textContent = 'Drag or use arrow keys. Left to right covers ' + min + '–' + max +
        ' bp. Each row is a matching lattice position.'
      q('[data-map]').hidden = false
      draw()
      svg.focus({ preventScroll:true })
    } catch (e) {
      if (!signal.aborted) q('[data-hint]').textContent = e.message
    }
  }
  return { open, close, sync(end,bp,offset) {
    if (current?.end !== end) return
    current.bp = bp
    const i = current.lanes.findIndex(l => l.offset === offset)
    if (i >= 0 && current.auto) current.index = i
    draw()
  } }
}
