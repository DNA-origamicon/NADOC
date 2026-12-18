// Measure the actual drawing area: both editors have resizable/collapsible
// sidebars and neither sidebar's configured width describes every layout.
const panels = '#left-panel, #left-tab-strip, #right-panel, #right-tab-strip'
let stack
let observer
function place() {
  if (!stack) return
  const area = document.querySelector('#canvas-area, #pathview-container')
  const rect = area?.getBoundingClientRect()
  const margin = 12
  const available = Math.max(0, window.innerWidth - 2 * margin)
  let right = Math.min(window.innerWidth, rect?.right || window.innerWidth)
  let left = Math.max(0, rect?.left || 0)
  // At tablet widths the sidebars overlay the canvas instead of shrinking it.
  for (const panel of document.querySelectorAll(panels)) {
    const bounds = panel.getBoundingClientRect()
    if (!bounds.width || !bounds.height) continue
    if (panel.id.startsWith('left')) left = Math.max(left, bounds.right)
    else right = Math.min(right, bounds.left)
  }
  const inset = Math.min(margin, Math.max(0, (right - left - 240) / 2))
  const width = Math.min(available, 360, Math.max(240, right - left - 2 * inset))
  const top = Math.max(0, rect?.top || 0) + margin
  Object.assign(stack.style, {
    width: width + 'px',
    right: Math.max(margin, Math.min(window.innerWidth - right + inset, window.innerWidth - width - margin)) + 'px',
    top: top + 'px',
    maxHeight: Math.max(0, window.innerHeight - top - margin) + 'px',
  })
}

function release() {
  observer?.disconnect()
  window.removeEventListener('resize', place)
  stack?.remove()
  stack = null
}

export function mountToast(el) {
  if (!stack?.isConnected) {
    release()
    stack = document.createElement('div')
    stack.className = 'toast-stack'
    document.body.append(stack)
    const area = document.querySelector('#canvas-area, #pathview-container')
    if (area && window.ResizeObserver) {
      observer = new ResizeObserver(place)
      observer.observe(area)
      for (const panel of document.querySelectorAll(panels)) observer.observe(panel)
    }
    window.addEventListener('resize', place)
  }
  place()
  stack.append(el)
  stack.scrollTop = stack.scrollHeight
}

export function unmountToast(el) {
  el.remove()
  if (!stack?.childElementCount) release()
}
