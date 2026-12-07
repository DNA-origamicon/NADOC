import { describe, it, expect, vi } from 'vitest'
import { createDesignRefreshQueue } from './design_refresh_queue.js'

const deferred = () => { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b }); return { promise, resolve, reject } }

describe('sibling refresh queue', () => {
  it('keeps one geometry read active and combines edits arriving during it', async () => {
    const gate = deferred(), entered = deferred()
    const deps = { getDesign: vi.fn(), getGeometry: vi.fn().mockImplementationOnce(() => { entered.resolve(); return gate.promise }), setReloading: vi.fn() }
    const queue = createDesignRefreshQueue(deps)
    const first = queue.request({ changed_helix_ids: ['a'] })
    await entered.promise
    const second = queue.request({ changed_helix_ids: ['b'] })
    const third = queue.request({ changed_helix_ids: ['c', 'b'] })
    expect(deps.getGeometry).toHaveBeenCalledTimes(1)
    expect(deps.getDesign).toHaveBeenCalledTimes(1)
    gate.resolve(); await Promise.all([first, second, third])
    expect(deps.getGeometry.mock.calls).toEqual([[['a']], [['b', 'c']]])
    expect(deps.setReloading.mock.calls).toEqual([[true], [false]])
  })

  it('skips superseded geometry while retaining full invalidation and metadata updates', async () => {
    const gate = deferred()
    const deps = { getDesign: vi.fn().mockReturnValueOnce(gate.promise), getGeometry: vi.fn(), setReloading: vi.fn() }
    const queue = createDesignRefreshQueue(deps)
    const first = queue.request({})
    queue.request({ geometry_unchanged: true })
    queue.request({ changed_helix_ids: ['b'] })
    gate.resolve(); await first
    expect(deps.getDesign).toHaveBeenCalledTimes(2)
    expect(deps.getGeometry.mock.calls).toEqual([[null]])
  })

  it('releases suppression after a failed read and accepts a later retry', async () => {
    const deps = { getDesign: vi.fn().mockRejectedValueOnce(new Error('offline')), getGeometry: vi.fn(), setReloading: vi.fn() }
    const queue = createDesignRefreshQueue(deps)
    await expect(queue.request({})).rejects.toThrow('offline')
    await queue.request({ geometry_unchanged: true })
    expect(deps.setReloading.mock.calls).toEqual([[true], [false], [true], [false]])
    expect(deps.getGeometry).not.toHaveBeenCalled()
  })

  it('does not start queued work after disposal', async () => {
    const gate = deferred()
    const deps = { getDesign: vi.fn().mockReturnValue(gate.promise), getGeometry: vi.fn(), setReloading: vi.fn() }
    const queue = createDesignRefreshQueue(deps)
    const first = queue.request({})
    queue.request({}); queue.dispose(); gate.resolve(); await first
    expect(deps.getDesign).toHaveBeenCalledTimes(1)
    expect(deps.getGeometry).not.toHaveBeenCalled()
    expect(deps.setReloading).toHaveBeenLastCalledWith(false)
  })
})
