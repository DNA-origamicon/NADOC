// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { createMockStore } from '../test-helpers/mock_store.js'
import { initCornerBackground } from './corner_background.js'
let tool
const corner = { id: 'p', feature_log: [{ op_kind: 'corner' }] }
afterEach(() => { tool?.dispose(); vi.useRealTimers(); document.body.replaceChildren() })
function setup() {
  vi.useFakeTimers()
  const store = createMockStore({ currentDesign: null })
  const requests = [], sync = vi.fn()
  const fetchImpl = vi.fn((url, options) => new Promise(resolve => requests.push({ url, options, resolve })))
  tool = initCornerBackground({ store, getDocId: () => 'doc', revision: () => 4, headers: () => ({}), sync, fetchImpl })
  store.setState({ currentDesign: corner })
  return { store, requests, sync }
}
const reply = (request, status, extra = {}) => request.resolve({ ok: true, json: async () => ({ source_revision: 4,
  corner_background: { status, version: status }, ...extra }) })
it('keeps editing enabled and applies only derived completion', async () => {
  const d = setup()
  expect(document.querySelector('[role=status]').textContent).toContain('keep editing')
  await vi.advanceTimersByTimeAsync(500)
  reply(d.requests[0], 'checking', { nucleotides: [1] })
  await vi.advanceTimersByTimeAsync(500)
  expect(d.sync).toHaveBeenCalledWith(expect.objectContaining({ nucleotides: [1] }), { transient: true })
  expect(d.store.getState().currentDesign).toBe(corner)
  reply(d.requests[1], 'validated', { nucleotides: [2] })
  await vi.advanceTimersByTimeAsync(1)
  expect(document.querySelector('[role=status]')).toBeNull()
})
it('discards late geometry after edits, undo and assembly transitions', async () => {
  const d = setup()
  await vi.advanceTimersByTimeAsync(500)
  d.store.setState({ currentDesign: { ...corner, name: 'edited' } })
  expect(d.requests[0].options.signal.aborted).toBe(true)
  reply(d.requests[0], 'validated', { nucleotides: ['obsolete'] })
  await vi.advanceTimersByTimeAsync(500)
  expect(d.sync).not.toHaveBeenCalled()
  d.store.setState({ assemblyActive: true })
  reply(d.requests[1], 'validated', { nucleotides: ['obsolete'] })
  await vi.advanceTimersByTimeAsync(1)
  expect(d.sync).not.toHaveBeenCalled()
  expect(document.querySelector('[role=status]')).toBeNull()
  d.store.setState({ assemblyActive: false, currentDesign: { id: 'p', feature_log: [] } })
  expect(document.querySelector('[role=status]')).toBeNull()
})
it('shows review failure with an explicit retry', async () => {
  const d = setup()
  await vi.advanceTimersByTimeAsync(500)
  reply(d.requests[0], 'issues')
  await vi.advanceTimersByTimeAsync(1)
  expect(document.querySelector('.nadoc-spinner')).toBeNull()
  document.querySelector('button').click()
  expect(d.requests[1].url).toContain('retry=true')
})

it('defers display replacement while an interactive geometry preview is active', async () => {
  const d = setup()
  d.store.setState({ deformToolActive: true })
  await vi.advanceTimersByTimeAsync(500)
  reply(d.requests[0], 'validated', { nucleotides: ['checked'] })
  await vi.advanceTimersByTimeAsync(500)
  expect(d.sync).not.toHaveBeenCalled()
  expect(d.requests[1].url).not.toContain('known_version')
  d.store.setState({ deformToolActive: false })
  reply(d.requests[1], 'validated', { nucleotides: ['checked'] })
  await vi.advanceTimersByTimeAsync(1)
  expect(d.sync).toHaveBeenCalledOnce()
})
