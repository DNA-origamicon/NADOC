// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { createMockStore } from '../test-helpers/mock_store.js'
import { initCornerBackground } from './corner_background.js'
let tool
const corner = { id: 'p', feature_log: [{ op_kind: 'corner' }] }
afterEach(() => { tool?.dispose(); vi.useRealTimers(); document.body.replaceChildren() })
function setup() {
  vi.useFakeTimers()
  const canvas = document.createElement('div'); canvas.id = 'canvas-area'; document.body.append(canvas)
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
  const status = document.querySelector('[role=status]')
  expect(status).toBeNull()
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
it('offers retry for calculation failure', async () => {
  const d = setup()
  await vi.advanceTimersByTimeAsync(500)
  reply(d.requests[0], 'issues', { corner_background: { status: 'issues', version: 'error', retryable: true } })
  await vi.advanceTimersByTimeAsync(1)
  expect(document.querySelector('.nadoc-spinner')).toBeNull()
  expect(document.querySelector('summary').textContent).toBe('Geometry calculation failed')
  expect(document.querySelector('[role=alert] [aria-label="Copy error"]')).not.toBeNull()
  const retry = document.querySelector('[aria-label=Retry]')
  retry.click()
  expect(retry.disabled).toBe(true)
  expect(document.querySelector('[role=alert]')).not.toBeNull()
  expect(d.requests[1].url).toContain('retry=true')
  expect(document.querySelector('[role=status]')).toBeNull()
})

it('keeps actual validation failures available through the compact review disclosure', async () => {
  const d = setup()
  await vi.advanceTimersByTimeAsync(500)
  d.requests[0].resolve({ ok: true, json: async () => ({ source_revision: 4,
    corner_background: { status: 'issues', version: 'issue-v1', detail: 'One ring piercing remains at Helix 4 bp 72.' } }) })
  await vi.advanceTimersByTimeAsync(1)
  expect(document.querySelector('summary').title).toBe('One ring piercing remains at Helix 4 bp 72.')
  expect(document.querySelector('details p').textContent).toBe('One ring piercing remains at Helix 4 bp 72.')
  expect(document.querySelector('[aria-label=Retry]')).toBeNull()
  document.querySelector('[aria-label=Dismiss]').click()
  expect(document.querySelector('.toast')).toBeNull()
})

it('finishes native angle-only completion without a warning, retry or more polling', async () => {
  const d = setup()
  await vi.advanceTimersByTimeAsync(500)
  reply(d.requests[0], 'complete', { nucleotides: ['native'],
    corner_background: { status: 'complete', version: 'native-complete', retryable: false,
      detail: 'Bond-angle deviations retained as diagnostics.', screen: { bridge_angles_pass: false } } })
  await vi.advanceTimersByTimeAsync(2000)
  expect(document.querySelector('[role=status]')).toBeNull()
  expect(d.requests).toHaveLength(1)
  expect(d.sync).toHaveBeenCalledWith(expect.objectContaining({ nucleotides: ['native'] }), { transient: true })
})

it('delivers background completion for End to side Join history', async () => {
  const d = setup()
  const joined = { id: 'join', feature_log: [{ op_kind: 'cluster-join', params: { method: 'end_to_side' } }] }
  d.store.setState({ currentDesign: joined })
  await vi.advanceTimersByTimeAsync(500)
  expect(d.requests[0].url).toContain('expected_design_id=join')
  reply(d.requests[0], 'validated', { nucleotides: ['preserved-corner'] })
  await vi.advanceTimersByTimeAsync(1)
  expect(d.sync).toHaveBeenCalledWith(expect.objectContaining({ nucleotides: ['preserved-corner'] }), { transient: true })
  expect(d.store.getState().currentDesign).toBe(joined)
  expect(document.querySelector('[role=status]')).toBeNull()
  d.store.setState({ currentDesign: { id: 'simple', feature_log: [{ op_kind: 'cluster-join', params: { method: 'flexible' } }] } })
  await vi.advanceTimersByTimeAsync(500)
  expect(d.requests).toHaveLength(1)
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

it('completes extension display silently without Corner history', async () => {
  const d = setup()
  const design = { id: 'extensions', feature_log: [], extensions: [{ sequence: 'AC' }] }
  d.store.setState({ currentDesign: design })
  await vi.advanceTimersByTimeAsync(500)
  expect(d.requests[0].url).toContain('expected_design_id=extensions')
  reply(d.requests[0], 'complete', { nucleotides: [3] })
  await vi.advanceTimersByTimeAsync(1000)
  expect(d.sync).toHaveBeenCalledWith(expect.objectContaining({ nucleotides: [3] }), { transient: true })
  expect(d.store.getState().currentDesign).toBe(design)
  expect(document.querySelector('[role=status]')).toBeNull()
  expect(d.requests).toHaveLength(1)
})
