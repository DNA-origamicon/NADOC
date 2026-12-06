import { afterEach, expect, it, vi } from 'vitest'
vi.mock('../ui/op_progress.js', () => ({ showOpProgress: vi.fn(), hideOpProgress: vi.fn(), setOpProgressLabel: vi.fn() }))
vi.mock('../shared/connection_monitor.js', () => ({ notifyRequestSuccess: vi.fn(), notifyRequestFailure: vi.fn(), pokeProbe: vi.fn() }))
import { showOpProgress } from '../ui/op_progress.js'
import { listLibraryFiles, libraryDiskUsage } from './client.js'

afterEach(() => { vi.clearAllMocks(); vi.unstubAllGlobals(); vi.useRealTimers() })
it.each([listLibraryFiles, libraryDiskUsage])('keeps a slow Library refresh out of the global working dialog', async request => {
  vi.useFakeTimers()
  let complete
  vi.stubGlobal('fetch', vi.fn(() => new Promise(resolve => { complete = resolve })))
  const pending = request()
  await vi.advanceTimersByTimeAsync(130000)
  const blocked = showOpProgress.mock.calls.length
  complete({ ok: true, status: 200, headers: new Headers(), json: async () => [] })
  await pending
  expect(blocked).toBe(0)
})
