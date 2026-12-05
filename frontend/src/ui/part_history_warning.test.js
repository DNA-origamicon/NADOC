// @vitest-environment jsdom
import { it, expect, vi } from 'vitest'
import { initPartHistoryWarnings, HISTORY_WARNING } from './part_history_warning.js'
const flush = () => new Promise(resolve => setTimeout(resolve, 0))
function fixture(api) {
  document.body.innerHTML = '<div id="feature-log-panel-heading"></div><div id="assembly-instance-list"><div data-instance-id="a"></div><div data-instance-id="b"></div></div>'
  let state = {}, listener
  const store = { getState: () => state, subscribe: fn => { listener = fn; return () => {} } }
  const view = initPartHistoryWarnings({ store, api })
  return { view, set: next => { state = next; listener(next) } }
}
it('warns for unsupported parts, clears on close, ignores obsolete support responses', async () => {
  let resolve
  const api = { getPartHistorySupport: vi.fn().mockResolvedValueOnce({ unsupported: true }).mockImplementationOnce(() => new Promise(done => { resolve = done })) }
  const h = fixture(api)
  h.set({ currentDesign: { id: 'old' } }); await flush()
  const badge = document.querySelector('.part-history-warning')
  expect(badge.hidden).toBe(false); expect(badge.title).toBe(HISTORY_WARNING)
  h.set({ currentDesign: { id: 'next' } }); h.set({ currentDesign: null })
  resolve({ unsupported: true }); await flush()
  expect(badge.hidden).toBe(true)
  h.view.dispose()
})
it('deduplicates repeated sources and restores badges after row rebuilds', async () => {
  const api = { getPartHistorySupport: vi.fn().mockResolvedValue({ unsupported: true }) }
  const h = fixture(api)
  h.set({ assemblyActive: true, currentAssembly: { instances: [{ id: 'a', geometrySourceKey: 'same' }, { id: 'b', geometrySourceKey: 'same' }] } }); await flush()
  expect(api.getPartHistorySupport).toHaveBeenCalledTimes(1)
  expect(document.querySelectorAll('#assembly-instance-list .part-history-warning')).toHaveLength(2)
  h.set({ assemblyActive: true, currentAssembly: { instances: [{ id: 'a', geometrySourceKey: 'same', representation: 'full' }, { id: 'b', geometrySourceKey: 'same' }] } }); await flush()
  expect(api.getPartHistorySupport).toHaveBeenCalledTimes(1)
  document.querySelector('[data-instance-id="a"]').innerHTML = 'Rebuilt'
  await flush()
  expect(document.querySelectorAll('#assembly-instance-list .part-history-warning')).toHaveLength(2)
  h.view.dispose()
})
