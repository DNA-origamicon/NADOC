import { afterEach, expect, it, vi } from 'vitest'
import { initAssemblyPartUpdates, attachPartDraft } from './assembly_part_updates.js'
import { nativeContent, partDraftKey } from './assembly_part_drafts.js'
vi.mock('../shared/doc_id.js', () => ({ getDocId: () => 'parent' }))
const controllers = []
afterEach(() => { controllers.splice(0).forEach(c => c.dispose()); vi.useRealTimers(); vi.restoreAllMocks(); document.body.innerHTML = '' })
function fixture() {
  document.body.innerHTML = '<div id="canvas-area"></div>'
  const record = { key: 'draft', assemblyDoc: 'parent', assemblyId: 'assembly', instanceId: 'part', name: 'Part', baseContent: 'old', content: 'new' }
  const records = new Map([[record.key, record]])
  const storage = { list: async () => [...records.values()], change: async (key, fn) => { records.set(key, fn(records.get(key))) } }
  const state = { assemblyActive: true, currentAssembly: { id: 'assembly', instances: [{ id: 'part' }, { id: 'second' }] } }
  const deps = { storage, store: { getState: () => state, subscribe: () => () => {} }, api: { _request: vi.fn(async () => ({})) }, refresh: { requestRefresh: vi.fn(), flush: vi.fn() }, showToast: vi.fn(), broadcast: { emit: vi.fn() } }
  const controller = initAssemblyPartUpdates(deps); controllers.push(controller)
  return { record, records, deps, state, controller }
}
it('normalizes full native JSON and scopes draft identity to the assembly incarnation', () => {
  expect(nativeContent('{ "feature_log": [1] }')).toBe('{"feature_log":[1]}')
  expect(partDraftKey(null, 'a', 'i')).not.toBe(partDraftKey(null, 'b', 'i'))
})
it('updates only this assembly, once, retaining later draft edits and rebuilding once', async () => {
  const { records, record, deps, controller } = fixture()
  records.set('other', { ...record, key: 'other', assemblyId: 'other' })
  deps.api._request.mockImplementation(async () => { records.set('draft', { ...record, content: 'newer' }); return {} })
  await controller.update()
  expect(deps.api._request).toHaveBeenCalledOnce()
  expect(deps.api._request.mock.calls[0][2]).toMatchObject({ expected_content: 'old', expected_assembly_id: 'assembly', content: 'new' })
  expect(records.get('draft')).toMatchObject({ baseContent: 'new', content: 'newer' })
  expect(deps.refresh.flush).toHaveBeenCalledOnce()
})
it('retains failed updates for retry and leaves clean drafts alone', async () => {
  const { records, deps, controller } = fixture()
  deps.api._request.mockResolvedValue(null)
  await controller.update()
  expect(records.get('draft').baseContent).toBe('old')
  expect(deps.showToast).toHaveBeenCalledOnce()
  records.get('draft').content = 'old'
  await controller.update()
  expect(deps.api._request).toHaveBeenCalledOnce()
})
it('applies a saved draft when its tab closes, not when it reloads or becomes hidden', async () => {
  vi.useFakeTimers()
  const { deps } = fixture()
  const source = { closed: false }
  window.dispatchEvent(new MessageEvent('message', { origin: location.origin, source, data: { type: 'nadoc-part-editor', assemblyDoc: 'parent', key: 'draft' } }))
  await vi.advanceTimersByTimeAsync(2000)
  expect(deps.api._request).not.toHaveBeenCalled()
  source.closed = true
  await vi.advanceTimersByTimeAsync(1000)
  expect(deps.api._request).toHaveBeenCalledOnce()
  await vi.advanceTimersByTimeAsync(1000)
  expect(deps.api._request).toHaveBeenCalledOnce()
})
it('hides the control in parts and context mode', () => {
  const { state, controller, deps } = fixture()
  state.assemblyActive = false
  return controller.update().then(() => expect(deps.api._request).not.toHaveBeenCalled())
})
it('autosave preserves the last applied baseline rather than resetting it to the opening source', async () => {
  let current = { baseContent: 'applied' }
  const context = { key: 'draft', baseContent: 'opened' }
  const save = attachPartDraft({ context, storage: { change: async (_, fn) => { current = fn(current) } }, broadcast: { onMessage: () => () => {} } })
  await save('{ "feature_log": [1,2] }')
  expect(current).toMatchObject({ baseContent: 'applied', content: '{"feature_log":[1,2]}' })
})

it('applies every pending occurrence and refreshes them together', async () => {
  const { records, record, deps, controller } = fixture()
  records.set('second', { ...record, key: 'second', instanceId: 'second' })
  await controller.update()
  expect(deps.api._request).toHaveBeenCalledTimes(2)
  expect(deps.refresh.requestRefresh).toHaveBeenCalledWith(['part', 'second'], 'Update all parts')
  expect(deps.refresh.flush).toHaveBeenCalledOnce()
})

it('shows only pending changes in this assembly, then hides after application', async () => {
  const { records, record, controller } = fixture()
  const button = document.getElementById('assembly-update-all-parts')
  records.clear()
  window.dispatchEvent(new Event('focus'))
  await Promise.resolve()
  expect(button.hidden).toBe(true)
  records.set('other', { ...record, assemblyId: 'other' })
  records.set('removed', { ...record, instanceId: 'removed' })
  records.set('draft', { ...record, content: 'old' })
  window.dispatchEvent(new Event('focus'))
  await Promise.resolve()
  expect(button.hidden).toBe(true)
  records.set('draft', record)
  window.dispatchEvent(new Event('focus'))
  await Promise.resolve()
  expect(button.hidden).toBe(false)
  records.delete('removed'); records.delete('other')
  await controller.update()
  expect(button.hidden).toBe(true)
})
