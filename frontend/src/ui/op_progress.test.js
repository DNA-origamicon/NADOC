import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { mountIds, clearDom } from '../test-helpers/factory_dom.js'

let showOpProgress, hideOpProgress, buildOpProgressReport, formatElapsed

function mount() {
  return mountIds({
    'op-progress': 'div',
    'op-progress-header': 'div',
    'op-progress-label': 'div',
    'op-progress-meta': 'div',
    'op-progress-track': 'div',
    'op-progress-fill': 'div',
    'op-progress-cancel': 'button',
    'op-progress-copy': 'button',
  })
}

describe('op_progress elapsed + copy details', () => {
  beforeEach(async () => {
    clearDom(); vi.useFakeTimers()
    // The module caches its DOM refs and ref-count; take a fresh instance per test.
    vi.resetModules()
    ;({ showOpProgress, hideOpProgress, buildOpProgressReport, formatElapsed } = await import('./op_progress.js'))
  })
  afterEach(() => { vi.useRealTimers() })

  it('ends Full Autostaple even when another request owns the top popup', async () => {
    mount()
    const { runAutostapleCommand } = await import('./region_autostaple.js')
    let other
    await runAutostapleCommand({
      design: { helices: [{ id: 'h' }] },
      chooseMethod: async () => 'standard',
      autostaple: async () => {
        other = showOpProgress('Loading Design Geometry', '')
        return { full_autostaple: {} }
      },
      showProgress: showOpProgress, hideProgress: hideOpProgress, toast: vi.fn(),
    })
    expect(buildOpProgressReport()).not.toContain('Full autostaple')
    expect(buildOpProgressReport()).toContain('Loading Design Geometry')
    hideOpProgress(other)
    expect(buildOpProgressReport()).toContain('Active operations: 0')
  })

  it.each([true, false])('releases only Add Loops/Skips progress on success or failure (success=%s)', async success => {
    mount()
    const { runLoopSkipUpdate } = await import('./loop_skip_history.js')
    const release = vi.fn(), toast = vi.fn()
    let other
    await runLoopSkipUpdate({
      apply: async () => {
        other = showOpProgress('Loading Design Geometry', '')
        if (!success) throw new Error('Failed to refresh')
        return {}
      },
      showProgress: showOpProgress, hideProgress: hideOpProgress, deferSceneDraws: () => release, toast,
    })
    expect(release).toHaveBeenCalledOnce()
    expect(toast.mock.calls[0][0]).toContain(success ? 'Loops/skips added' : 'Failed to refresh')
    expect(buildOpProgressReport()).not.toContain('Add Loops/Skips')
    expect(buildOpProgressReport()).toContain('Loading Design Geometry')
    hideOpProgress(other)
    expect(buildOpProgressReport()).toContain('Active operations: 0')
  })

  it('formats durations', () => {
    expect(formatElapsed(4200)).toBe('4.2s')
    expect(formatElapsed(65000)).toBe('1m 05s')
    expect(formatElapsed(3720000)).toBe('1h 02m')
  })

  it('shows process detail and a ticking elapsed time', () => {
    const els = mount()
    const t = showOpProgress('Auto Break', '', { detail: 'POST /design/auto-break (request #7)' })
    expect(els['op-progress-meta'].textContent).toContain('POST /design/auto-break (request #7)')
    expect(els['op-progress-meta'].textContent).toContain('elapsed 0.0s')
    vi.advanceTimersByTime(3000)
    expect(els['op-progress-meta'].textContent).toContain('elapsed 3.0s')
    hideOpProgress(t)
    expect(els['op-progress-meta'].textContent).toBe('')
  })

  it('honours startedAt from before the popup appeared', () => {
    const els = mount()
    const t = showOpProgress('Slow', '', { startedAt: performance.now() - 5000 })
    expect(els['op-progress-meta'].textContent).toContain('elapsed 5.0s')
    hideOpProgress(t)
  })

  it('report lists every active operation and releases by token', () => {
    mount()
    const a = showOpProgress('Op A', 'first', { detail: 'GET /a' })
    const b = showOpProgress('Op B', 'second', { detail: 'GET /b' })
    const report = buildOpProgressReport()
    expect(report).toContain('Active operations: 2')
    expect(report).toContain('Operation: Op A')
    expect(report).toContain('Status: second')
    expect(report).toContain('Process: GET /b')
    hideOpProgress(a)   // out of order: B must remain
    const after = buildOpProgressReport()
    expect(after).toContain('Active operations: 1')
    expect(after).toContain('Operation: Op B')
    hideOpProgress(b)
  })

  it('copy button writes the report to the clipboard', async () => {
    const els = mount()
    const writeText = vi.fn().mockResolvedValue()
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    const t = showOpProgress('Auto Break', 'Running', { detail: 'POST /design/auto-break' })
    els['op-progress-copy'].click()
    await vi.advanceTimersByTimeAsync(0)
    expect(writeText).toHaveBeenCalledOnce()
    expect(writeText.mock.calls[0][0]).toContain('Process: POST /design/auto-break')
    expect(els['op-progress-copy'].textContent).toBe('Copied')
    hideOpProgress(t)
    vi.unstubAllGlobals()
  })
})
