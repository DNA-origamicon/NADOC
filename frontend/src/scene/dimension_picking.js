/** Pixel-space picking of visible dimension labels, rails and guide segments. */
function segmentDistance(p, a, b) {
  const dx = b.x-a.x, dy = b.y-a.y, length = dx*dx+dy*dy
  const t = length ? Math.max(0, Math.min(1, ((p.x-a.x)*dx+(p.y-a.y)*dy)/length)) : 0
  return Math.hypot(p.x-a.x-t*dx, p.y-a.y-t*dy)
}
export function pickDimension(rows, point, radius = 6) {
  let best = null, distance = Infinity
  for (const row of rows) {
    if (Math.abs(point.x-row.label.x) <= row.labelWidth/2 && Math.abs(point.y-row.label.y) <= row.labelHeight/2) return row.id
    const a = {x: row.railA, y: row.railY}, b = {x: row.railB, y: row.railY}
    const d = Math.min(segmentDistance(point, a, b), segmentDistance(point, row.a, a), segmentDistance(point, b, row.b))
    if (d <= radius && d < distance) { best = row.id; distance = d }
  }
  return best
}

export function bindDimensionPicking(canvas, hit, select) {
  let press = null, suppressClick = false
  const stop = event => { event.preventDefault(); event.stopImmediatePropagation() }
  function down(event) {
    suppressClick = false
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
    const id = hit(event)
    if (id == null) return
    press = {id, pointerId: event.pointerId, x: event.clientX, y: event.clientY, moved: false}
    canvas.setPointerCapture?.(event.pointerId)
    stop(event)
  }
  function move(event) {
    if (!press || event.pointerId !== press.pointerId) return
    if (Math.hypot(event.clientX-press.x, event.clientY-press.y) > 5) press.moved = true
    stop(event)
  }
  function up(event) {
    if (!press || event.pointerId !== press.pointerId) return
    const pending = press; press = null; suppressClick = true
    canvas.releasePointerCapture?.(event.pointerId)
    stop(event)
    if (!pending.moved && Math.hypot(event.clientX-pending.x, event.clientY-pending.y) <= 5) select(pending.id)
  }
  function cancel() { press = null }
  function click(event) { if (suppressClick) { suppressClick = false; stop(event) } }
  const handlers = {pointerdown: down, pointermove: move, pointerup: up, pointercancel: cancel, lostpointercapture: cancel, click}
  for (const [type, fn] of Object.entries(handlers)) canvas.addEventListener(type, fn, true)
  return () => { cancel(); for (const [type, fn] of Object.entries(handlers)) canvas.removeEventListener(type, fn, true) }
}
