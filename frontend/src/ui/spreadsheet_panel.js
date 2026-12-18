import { setDisclosureIcon } from './primitives/disclosure.js'

const TAB_HEIGHT = 28

/** Shared by the 3D and cadnano sheets. Only the bare splitter owns a drag. */
export function initSpreadsheetPanel(panel, { storageKey, reservedHeight, onOpen }) {
  const edge = document.getElementById('sheet-edge')
  const button = document.getElementById('sheet-toggle')
  const clamp = h => Math.max(TAB_HEIGHT + 60, Math.min(h, window.innerHeight - reservedHeight))
  let open = false
  let height = 200
  let drag = null
  try {
    open = localStorage.getItem(`${storageKey}_open`) === 'true'
    const saved = Number(localStorage.getItem(`${storageKey}_height`))
    if (Number.isFinite(saved) && saved > 0) height = saved
  } catch { /* Storage is optional. */ }

  function save(key, value) {
    try { localStorage.setItem(`${storageKey}_${key}`, String(value)) } catch { /* Session only. */ }
  }

  function render() {
    height = clamp(height)
    panel.style.height = open ? `${height}px` : '0'
    button?.setAttribute('aria-expanded', String(open))
    setDisclosureIcon(button, open)
  }

  function toggle() {
    open = !open
    render()
    save('open', open)
    if (open) onOpen()
  }

  button?.addEventListener('click', event => {
    event.stopPropagation()
    toggle()
  })

  edge?.addEventListener('pointerdown', event => {
    // Capturing a press on the nested SVG redirects its eventual click to
    // the splitter, bypassing the button's native click handler.
    if (drag || event.button !== 0 || button?.contains(event.target)) return
    edge.setPointerCapture(event.pointerId)
    drag = { id: event.pointerId, y: event.clientY, height: open ? height : 0, cursor: document.body.style.cursor }
    document.body.style.cursor = 'ns-resize'
  })

  edge?.addEventListener('pointermove', event => {
    if (!drag || drag.id !== event.pointerId) return
    const next = drag.height + drag.y - event.clientY
    if (next <= 10 && open) return toggle()
    if (!open && next <= TAB_HEIGHT + 30) return
    height = clamp(next)
    if (!open) toggle()
    else panel.style.height = `${height}px`
    save('height', height)
  })

  function endDrag(event) {
    if (!drag || drag.id !== event.pointerId) return
    document.body.style.cursor = drag.cursor
    drag = null
  }
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) {
    edge?.addEventListener(type, endDrag)
  }

  render()
  return { toggle, get isOpen() { return open } }
}
