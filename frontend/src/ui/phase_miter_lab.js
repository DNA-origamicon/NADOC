/** Development only. The isolated launcher serves the diagnostic under this
 * fixed URL. No editor capabilities or current document pass into the frame. */
export function createPhaseMiterLab(fields, cancelCorner, selection = () => null) {
  const button = document.createElement('button')
  button.type = 'button'
  button.className = 'btn btn--sm'
  button.textContent = 'Review 8×8 bridges…'
  const dialog = document.createElement('dialog')
  dialog.setAttribute('aria-label', 'Phase-Aware Miter')
  dialog.style.cssText = 'width:min(1180px,96vw);height:min(880px,94vh);margin:auto;padding:0;border:0;border-radius:12px;overflow:hidden;background:#f5f6f2'
  const close = document.createElement('button')
  close.type = 'button'
  close.textContent = 'Close'
  close.style.cssText = 'position:absolute;right:16px;top:14px;z-index:1;border:1px solid #aabbb9;border-radius:5px;padding:6px 12px;background:white;color:#173541;cursor:pointer'
  close.addEventListener('click', () => dialog.close())
  dialog.append(close)
  dialog.addEventListener('close', () => {
    dialog.querySelector('iframe')?.remove()
    dialog.remove()
  })
  button.addEventListener('click', () => {
    if (button.disabled || button.hidden || dialog.open) return
    const request = selection()
    const valid = request && request.turn >= 5 && request.turn <= 150 && request.turn % 5 === 0 &&
      Number.isInteger(request.offset) && request.offset >= 0 && request.offset <= 31
    cancelCorner()
    const frame = document.createElement('iframe')
    frame.title = 'Phase-Aware Miter · isolated 8×8 benchmark'
    frame.style.cssText = 'width:100%;height:100%;border:none'
    frame.setAttribute('sandbox', 'allow-scripts')
    frame.referrerPolicy = 'no-referrer'
    frame.src = '/__phase-miter/' + (valid ? '#' + new URLSearchParams(request) : '')
    dialog.append(frame)
    document.body.append(dialog)
    dialog.showModal()
  })
  fields.append(button)
  let editing = false, active = true
  return {
    setBusy(value) { button.disabled = value },
    setEditing(value) { editing = value; button.hidden = editing || !active },
    setActive(value) { active = value; button.hidden = editing || !active },
    dispose() { dialog.remove(); button.remove() },
  }
}
