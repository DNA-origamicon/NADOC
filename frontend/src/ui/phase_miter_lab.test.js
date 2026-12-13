// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { createPhaseMiterLab } from './phase_miter_lab.js'
import { createCornerPopup } from './corner_popup.js'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  document.body.replaceChildren()
})

it('keeps the diagnostic out of the usual Corner popup', () => {
  vi.stubGlobal('__PHASE_MITER_REVIEW__', false)
  const p = createCornerPopup({ onCancel: vi.fn() })
  p.open()
  expect(document.body.textContent).not.toContain('Review 8×8')
  expect(document.querySelector('#corner-method option[value=phase]').textContent).toBe('Phase-Aware Miter')
  expect(document.querySelector('iframe')).toBeNull()
  p.dispose()
})

it('releases ordinary selection before opening an opaque sandbox and drops it on close', () => {
  const fields = document.createElement('div')
  const onCancel = vi.fn()
  const lab = createPhaseMiterLab(fields, onCancel)
  const button = fields.querySelector('button')
  lab.setEditing(true)
  button.click()
  lab.setEditing(false)
  lab.setBusy(true)
  button.click()
  expect(onCancel).not.toHaveBeenCalled()
  lab.setBusy(false)
  const proto = HTMLDialogElement.prototype
  const modal = proto.showModal
  try {
    proto.showModal = function () { this.open = true }
    button.click()
    expect(onCancel).toHaveBeenCalledOnce()
    const frame = document.querySelector('dialog iframe')
    expect(frame.getAttribute('sandbox')).toBe('allow-scripts')
    expect(frame.getAttribute('src')).toBe('/__phase-miter/')
    frame.closest('dialog').dispatchEvent(new Event('close'))
    expect(document.querySelector('iframe')).toBeNull()
    lab.dispose()
    expect(fields.childElementCount).toBe(0)
  } finally {
    if (modal) proto.showModal = modal
    else delete proto.showModal
  }
})
