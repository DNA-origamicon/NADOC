import { beforeEach, describe, expect, it, vi } from 'vitest'
import { clearDom } from '../test-helpers/factory_dom.js'
import { showActivityToast, dismissToast, showPersistentToast, showToast } from './toast.js'

describe('persistent loading toast', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    dismissToast()
    vi.runAllTimers()
    clearDom()
  })

  it('keeps independent activity visible until its operation finishes', () => {
    const finish = showActivityToast('Building surface STL…')
    showPersistentToast('Another task')
    dismissToast()
    vi.advanceTimersByTime(60000)
    const bar = document.querySelector('[role=progressbar]')
    expect(bar.getAttribute('aria-label')).toBe('Building surface STL…')
    expect(bar.hasAttribute('aria-valuenow')).toBe(false)
    expect(document.querySelector('.nadoc-spinner')).not.toBeNull()
    finish()
    vi.advanceTimersByTime(200)
    expect(document.querySelector('.toast')).toBeNull()
  })

  it('shows an accessible animated spinner until dismissed', () => {
    showPersistentToast('Generating PDB…', { loading: true })
    const toast = document.querySelector('.toast')
    expect(toast?.textContent).toContain('Generating PDB…')
    expect(toast?.querySelector('.nadoc-spinner')).not.toBeNull()
    expect(toast?.getAttribute('role')).toBe('status')

    dismissToast()
    vi.advanceTimersByTime(200)
    expect(document.querySelector('.toast')).toBeNull()
  })

  it('announces ordinary notifications and errors through live regions', () => {
    showToast('Saved')
    showToast('Save failed', { severity: 'error' })
    const [status, alert] = document.querySelectorAll('.toast')
    expect(status.getAttribute('role')).toBe('status')
    expect(status.getAttribute('aria-live')).toBe('polite')
    expect(alert.getAttribute('role')).toBe('alert')
    expect(alert.getAttribute('aria-live')).toBe('assertive')
  })

  it('replaces the action when an existing persistent toast is repurposed', () => {
    const oldAction = vi.fn()
    const returnToLatest = vi.fn()
    showPersistentToast('Working…', {
      loading: true,
      action: { label: 'Cancel', onClick: oldAction },
    })

    showPersistentToast('Design rolled back.', {
      action: { label: '↩ Return to latest', onClick: returnToLatest },
    })

    const toast = document.querySelector('.toast')
    const buttons = [...toast.querySelectorAll('button')]
    const action = buttons.find((button) => button.getAttribute('aria-label') !== 'Dismiss')
    expect(action?.textContent).toBe('↩ Return to latest')

    action?.click()
    expect(returnToLatest).toHaveBeenCalledOnce()
    expect(oldAction).not.toHaveBeenCalled()
  })

  it('emits a synchronous caller trace for the atomistic loading diagnostic', () => {
    const calls = []
    window.__nadocAtomisticLoadingProbeCount = 1
    window.addEventListener('nadoc:atomistic-loading-toast-call', event => calls.push(event.detail), {
      once: true,
    })

    showPersistentToast('Loading atomistic model…', {
      diagnostic: { owner: 'unit-test-owner' },
    })

    expect(calls).toHaveLength(1)
    expect(calls[0].diagnostic).toEqual({ owner: 'unit-test-owner' })
    expect(calls[0].stack).toContain('showPersistentToast')
    window.__nadocAtomisticLoadingProbeCount = 0
  })
})

describe('notification protocol', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    clearDom()
  })

  it('keeps each warning and error until its own X, regardless of activity or action', () => {
    const action = vi.fn()
    showToast('Warning', 'warn')
    showToast('Failure', { type: 'error', duration: 1, action: { label: 'Retry', onClick: action } })
    showPersistentToast('Another failure', { severity: 'error' })
    showPersistentToast('Loading…')
    dismissToast()
    vi.advanceTimersByTime(60000)
    const error = document.querySelector('.toast--error')
    error.click()
    error.querySelector('.btn').click()
    expect(action).toHaveBeenCalledOnce()
    expect(document.querySelectorAll('.toast--error')).toHaveLength(2)
    expect(document.querySelectorAll('.toast-countdown')).toHaveLength(0)
    document.querySelector('.toast--warning [aria-label="Dismiss"]').click()
    vi.advanceTimersByTime(300)
    expect(document.querySelectorAll('.toast')).toHaveLength(2)
  })

  it('copies the complete error without controls and stays open', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    try {
      showToast('Failed\nfull details', 'error')
      document.querySelector('[aria-label="Copy error"]').click()
      await vi.advanceTimersByTimeAsync(5000)
      expect(writeText).toHaveBeenCalledWith('Failed\nfull details')
      expect(document.querySelector('.toast--error')).not.toBeNull()
    } finally { vi.unstubAllGlobals() }
  })

  it('uses the same duration for the bar and timer, allowing early click dismissal', () => {
    showToast('Saved', { severity: 'success', duration: 5000 })
    showToast('Hint', 1000)
    expect(document.querySelector('.toast-countdown').style.animationDuration).toBe('5000ms')
    document.querySelector('.toast-message').click()
    vi.advanceTimersByTime(999)
    expect(document.querySelectorAll('.toast')).toHaveLength(1)
    vi.advanceTimersByTime(250)
    expect(document.querySelector('.toast')).toBeNull()
  })
})
