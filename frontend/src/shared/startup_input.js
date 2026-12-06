export const isStartupShortcut = event =>
  (event.ctrlKey || event.metaKey) && !event.altKey && ['k', 'n', 'o', 's'].includes(event.key.toLowerCase())

// Entry-module input protection, before the asynchronous welcome UI exists.
// Replay one explicit action into the installed welcome/editor handlers.
export function bufferStartupInput(doc = document) {
  let pending = null
  const key = event => {
    if (!isStartupShortcut(event)) return
    event.preventDefault(); event.stopImmediatePropagation()
    if (pending) return
    const { key, code, ctrlKey, metaKey, shiftKey, altKey } = event
    pending = () => doc.dispatchEvent(new KeyboardEvent('keydown', { key, code, ctrlKey, metaKey, shiftKey, altKey, bubbles: true }))
  }
  const click = event => {
    const target = event.target.closest?.('#menu-bar .dropdown-item')
    if (!target) return
    event.preventDefault(); event.stopImmediatePropagation()
    pending ??= () => { if (target.isConnected) target.click() }
  }
  doc.addEventListener('keydown', key, true)
  doc.addEventListener('click', click, true)
  return () => {
    doc.removeEventListener('keydown', key, true)
    doc.removeEventListener('click', click, true)
    const action = pending; pending = null
    action?.()
  }
}
