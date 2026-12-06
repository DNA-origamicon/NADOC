import { afterEach, expect, it, vi } from 'vitest'
vi.mock('../ui/op_progress.js', () => ({ showOpProgress: vi.fn(), hideOpProgress: vi.fn(), setOpProgressLabel: vi.fn() }))
vi.mock('../shared/connection_monitor.js', () => ({ notifyRequestSuccess: vi.fn(), notifyRequestFailure: vi.fn(), pokeProbe: vi.fn() }))
import { store } from '../state/store.js'
import { _syncFromDesignResponse, currentRevisionWatermark, patchStrand, resetRevisionWatermark } from './client.js'

afterEach(() => { vi.unstubAllGlobals(); resetRevisionWatermark() })
it.each([4, 3])('only acknowledges a contiguous name-only edit (previous revision %s)', async previous => {
  resetRevisionWatermark()
  const design = { id: 'part', strands: [{ id: 's', name: 'old', domains: [] }], helices: [], overhangs: [], feature_log: [] }
  await _syncFromDesignResponse({ design, revision: 4 }, { skipGeometry: true, transient: true })
  const geometry = [{ helix_id: 'h', position: [1, 2, 3] }]
  store.setState({ currentGeometry: geometry })
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, headers: new Headers(), json: async () => ({ design_id: 'part', previous_revision: previous, revision: 5, geometry_unchanged: true }) })))
  await patchStrand('s', { name: 'new' })
  expect(currentRevisionWatermark()).toBe(previous === 4 ? 5 : 4)
  expect(store.getState().currentGeometry).toBe(geometry)
})
