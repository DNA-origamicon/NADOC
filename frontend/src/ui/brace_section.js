import { Matrix4 } from 'three'
import { boundsInRect } from '../scene/rectangle_selection.js'
import { honeycombCellWorldPos, squareCellWorldPos, isForwardCell } from '../scene/slice_plane/lattice_math.js'
import { BDNA_RISE_PER_BP, SQUARE_HELIX_SPACING, HONEYCOMB_COL_PITCH, HONEYCOMB_ROW_PITCH } from '../constants.js'

const position = (lattice) => (lattice === 'HONEYCOMB' ? honeycombCellWorldPos : squareCellWorldPos)

// While a footprint is incomplete, keep painting in the last registered frame.
// These cylinders are display-only and never carry a preview token.
export function paintedCylinders(pose, cells, lattice) {
  const matrix = new Matrix4().fromArray(pose.stock_matrix)
  const project = position(lattice)
  const cylinders = pose.cylinders.filter(([role]) => role === 0)
  for (const [r, c] of cells) {
    const point = (z) => project(r, c, 'XY', z).applyMatrix4(matrix).toArray()
    cylinders.push([1, point(0), point(pose.stock_bp * BDNA_RISE_PER_BP)])
  }
  return { cylinders, backbones: [] }
}

// Popup view of the Extrude / Sweep lattice, independent of the viewport camera.
export function createBraceSection(root, onEdit) {
  root.innerHTML = `<legend>Cross-section</legend>
    <div class="brace-paint-bar">
      <button type="button" data-mode="paint" class="def-btn">Paint</button>
      <button type="button" data-mode="box" class="def-btn">Box</button>
      <button type="button" data-fit class="def-btn">Fit</button>
      <button type="button" data-clear class="def-btn">Clear</button>
    </div>
    <canvas tabindex="0" aria-label="Brace lattice" aria-describedby="brace-paint-help"></canvas>
    <p id="brace-paint-help" class="tool-help"></p>
    <button type="button" data-restore class="def-btn"></button>`
  const q = (s) => root.querySelector(s)
  const canvas = q('canvas')
  let selected,
    lattice,
    seed,
    drag,
    hover,
    box = false
  let scale,
    cx,
    cy,
    visible = []
  const size = () => {
    const rect = canvas.getBoundingClientRect()
    return { w: rect.width || 260, h: rect.height || 230 }
  }
  function fit() {
    const { w, h } = size()
    const points = [...selected.values()].map(([r, c]) => position(lattice)(r, c, 'XY', 0))
    let minX = Infinity,
      minY = Infinity,
      maxX = -Infinity,
      maxY = -Infinity
    for (const p of points.length ? points : [{ x: 0, y: 0 }]) {
      minX = Math.min(minX, p.x)
      minY = Math.min(minY, p.y)
      maxX = Math.max(maxX, p.x)
      maxY = Math.max(maxY, p.y)
    }
    cx = (minX + maxX) / 2
    cy = (minY + maxY) / 2
    scale = Math.min(16, w / (maxX - minX + 9), h / (maxY - minY + 9))
    draw()
  }
  function draw() {
    if (root.hidden || !selected) return
    const { w, h } = size()
    const ratio = window.devicePixelRatio || 1
    const ctx = canvas.getContext('2d')
    canvas.width = Math.round(w * ratio)
    canvas.height = Math.round(h * ratio)
    ctx.scale(ratio, ratio)
    const honey = lattice === 'HONEYCOMB'
    const dx = honey ? HONEYCOMB_COL_PITCH : SQUARE_HELIX_SPACING
    const dy = honey ? HONEYCOMB_ROW_PITCH : SQUARE_HELIX_SPACING
    const radius = scale * 0.97
    visible = []
    function circle(r, c) {
      const p = position(lattice)(r, c, 'XY', 0)
      const x = w / 2 + (p.x - cx) * scale
      const y = h / 2 - (p.y - cy) * scale
      const key = r + ',' + c
      const marked = selected.has(key)
      const color = isForwardCell(r, c) ? '#29b6f6' : '#ef5350'
      visible.push({ x, y, key, r, c })
      ctx.beginPath()
      ctx.arc(x, y, radius, 0, Math.PI * 2)
      ctx.fillStyle = marked ? '#58a6ff99' : color + '15'
      if (hover === key || drag?.hits?.has(key)) ctx.fillStyle = '#ffffff66'
      ctx.fill()
      ctx.lineWidth = marked ? 2 : 1
      ctx.strokeStyle = color
      ctx.stroke()
    }
    // At an overview zoom draw only the occupied sites, avoiding work
    // proportional to the area of a sparse footprint.
    if (scale < 1) {
      for (const [r, c] of selected.values()) circle(r, c)
    } else {
      for (let r = Math.floor((cy - h / 2 / scale) / dy) - 1; r <= (cy + h / 2 / scale) / dy + 1; r++)
        for (let c = Math.floor((cx - w / 2 / scale) / dx) - 1; c <= (cx + w / 2 / scale) / dx + 1; c++)
          circle(r, c)
    }
    if (drag?.hits) {
      ctx.strokeStyle = '#74b9ff'
      ctx.setLineDash(drag.x > drag.end.x ? [4, 3] : [])
      ctx.strokeRect(drag.x, drag.y, drag.end.x - drag.x, drag.end.y - drag.y)
    }
  }
  function mode(value) {
    box = value
    for (const b of root.querySelectorAll('[data-mode]'))
      b.setAttribute('aria-pressed', String((b.dataset.mode === 'box') === box))
    q('#brace-paint-help').textContent = box
      ? 'Drag right to enclose or left to touch. Tab for paint.'
      : 'Click to toggle. Drag to add. Tab for box. Scroll to zoom, middle-drag to pan.'
  }
  const emit = () => {
    draw()
    onEdit([...selected.values()])
  }
  function set(cells) {
    selected = new Map(cells.map((c) => [c.join(','), c]))
    drag = hover = null
    fit()
  }
  function point(e) {
    const rect = canvas.getBoundingClientRect()
    const x = e.clientX - rect.left,
      y = e.clientY - rect.top
    return { x, y, cell: visible.find((v) => Math.hypot(v.x - x, v.y - y) <= scale * 1.1) }
  }
  function add(cell) {
    if (!cell || selected.has(cell.key)) return false
    selected.set(cell.key, [cell.r, cell.c])
    return true
  }
  function move(e) {
    const p = point(e)
    hover = p.cell?.key
    if (!drag || drag.id !== e.pointerId) return draw()
    const { x, y } = drag
    if (drag.pan) {
      cx = drag.cx - (p.x - x) / scale
      cy = drag.cy + (p.y - y) / scale
      return draw()
    }
    drag.moved ||= Math.hypot(x - p.x, y - p.y) > 4
    if (!drag.moved) return draw()
    if (box) {
      const rect = { x1: Math.min(x, p.x), y1: Math.min(y, p.y), x2: Math.max(x, p.x), y2: Math.max(y, p.y) }
      const r = scale * 0.97
      drag.end = p
      drag.hits = new Set(
        visible
          .filter((v) => boundsInRect({ x1: v.x - r, y1: v.y - r, x2: v.x + r, y2: v.y + r }, rect, p.x < x))
          .map((v) => v.key)
      )
    } else {
      const start = drag.last ?? drag
      const count = Math.ceil(Math.hypot(p.x - start.x, p.y - start.y) / Math.max(1, scale))
      let changed = false
      for (let i = 0; i <= count; i++) {
        const f = count ? i / count : 1
        const a = start.x + (p.x - start.x) * f,
          b = start.y + (p.y - start.y) * f
        changed = add(visible.find((v) => Math.hypot(v.x - a, v.y - b) <= scale * 1.1)) || changed
      }
      drag.last = p
      if (changed) return emit()
    }
    draw()
  }
  canvas.onpointerdown = (e) => {
    if (drag || e.button > 2) return
    e.preventDefault()
    canvas.focus({ preventScroll: true })
    canvas.setPointerCapture?.(e.pointerId)
    drag = { ...point(e), cx, cy, id: e.pointerId, pan: e.button === 1, addOnly: e.button === 2 }
  }
  canvas.onpointermove = move
  canvas.onpointerup = (e) => {
    if (!drag || e.pointerId !== drag.id) return
    move(e)
    const old = drag
    drag = null
    if (old.pan) return
    if (old.hits) {
      for (const cell of visible) if (old.hits.has(cell.key)) add(cell)
    } else if (!old.moved && old.cell) {
      if (!add(old.cell) && !old.addOnly) selected.delete(old.cell.key)
    } else return draw()
    emit()
  }
  canvas.onpointercancel = canvas.onlostpointercapture = () => {
    drag = null
    draw()
  }
  canvas.onpointerleave = () => {
    hover = null
    draw()
  }
  canvas.oncontextmenu = (e) => e.preventDefault()
  canvas.onwheel = (e) => {
    e.preventDefault()
    if (drag) return
    const { w, h } = size(),
      { x, y } = point(e)
    const next = Math.min(40, Math.max(Math.min(scale, 1), scale * Math.exp(-e.deltaY * 0.002)))
    cx += (x - w / 2) * (1 / scale - 1 / next)
    cy -= (y - h / 2) * (1 / scale - 1 / next)
    scale = next
    draw()
  }
  canvas.onkeydown = (e) => {
    if (e.key !== 'Tab' || e.shiftKey || e.metaKey || e.ctrlKey || e.altKey) return
    e.preventDefault()
    if (!drag && !e.repeat) mode(!box)
  }
  q('[data-mode="box"]').onclick = () => {
    mode(true)
    canvas.focus()
  }
  q('[data-mode="paint"]').onclick = () => {
    mode(false)
    canvas.focus()
  }
  q('[data-clear]').onclick = () => {
    selected.clear()
    emit()
  }
  q('[data-fit]').onclick = fit
  q('[data-restore]').onclick = () => {
    set(seed.cells)
    emit()
  }
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(draw).observe(canvas)
  return {
    open(cells, original, type) {
      seed = original
      lattice = type
      q('[data-restore]').textContent = 'Restore Face ' + (seed.source + 1) + ' · ' + seed.cells.length + ' sites'
      mode(false)
      set(cells)
      canvas.focus({ preventScroll: true })
    },
  }
}
