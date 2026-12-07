// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { createMockStore } from '../test-helpers/mock_store.js'
import { createSelectionController } from '../scene/selection_controller.js'
import { initCornerTool } from './corner_tool.js'

let tool
afterEach(() => { tool?.dispose(); vi.useRealTimers(); document.body.replaceChildren() })
function setup(options = {}) {
  vi.useFakeTimers()
  document.body.innerHTML = '<button id="menu-tools-corner">Corner</button>'
  const design = { id: 'part', lattice_type: 'SQUARE', helices: [{ id: 'h', bp_start: 0, length_bp: 168 }],
    cluster_transforms: [{ id: 'c', name: 'Bundle', helix_ids: ['h'] }] }
  const store = createMockStore({ currentDesign: design })
  const selection = createSelectionController({ store })
  const preview = { guide: vi.fn(), full: vi.fn(), clear: vi.fn(), dispose: vi.fn() }
  const requests = []
  const calculate = vi.fn((source, parameters, options) => {
    requests.push({ source, parameters, ...options })
    return new Promise((resolve, reject) => { Object.assign(requests.at(-1), { resolve, reject }) })
  })
  const commit = vi.fn(async () => {}), showToast = vi.fn()
  tool = initCornerTool({ store, selectionManager: { clearSelection: selection.clear, setSelectionLevel: selection.setLevel },
    makePreview: () => preview, designRenderer: {}, showToast, calculate, commit,
    capture: () => ({ docId: 'doc', expected_design_id: 'part', expected_revision: 3 }),
    holdSaves: () => null, ...options })
  return { store, selection, preview, requests, commit, showToast }
}
async function selected(d) {
  document.getElementById('menu-tools-corner').click()
  expect(d.store.getState().selection.level).toBe('cluster')
  d.selection.replace([{ kind: 'cluster', id: 'c' }])
  await Promise.resolve(); await vi.advanceTimersByTimeAsync(100)
  expect(d.store.getState().selection.level).toBe('default')
}
it('requires the source part owner instead of using a stale part behind an assembly', () => {
  const d = setup()
  d.store.setState({ assemblyActive: true })
  document.getElementById('menu-tools-corner').click()
  expect(d.requests).toHaveLength(0)
  expect(document.getElementById('corner-panel').style.display).toBe('none')
  expect(d.showToast.mock.calls[0][0]).toMatch(/source part/)
})
it('picks a cluster, shows cylinder then Full preview and commits the frozen source', async () => {
  const d = setup(); await selected(d)
  const request = d.requests[0]
  expect(request.parameters).toEqual({ cluster_id: 'c', position_bp: 84, angle_deg: 90, direction_deg: 0 })
  request.onEvent({ type: 'guide', guide: { cuts: [] } })
  expect(d.preview.guide).toHaveBeenCalledWith({ cuts: [] })
  request.onEvent({ type: 'progress', percent: 50, stage: 'Calculating seams', remaining_seconds: .4 })
  expect(document.querySelector('[role=status]').textContent).toContain('50%')
  request.onEvent({ type: 'ready', preview_token: 'prepared-corner', candidate: { geometry: 'full' } })
  expect(d.preview.full).toHaveBeenCalledWith({ geometry: 'full' })
  document.querySelector('.def-btn.primary').click()
  await Promise.resolve()
  expect(d.commit).toHaveBeenCalledWith(request.source, request.parameters, 'prepared-corner', expect.objectContaining({ onProgress: expect.any(Function) }))
  expect(request.signal.aborted).toBe(true)
})
it('aborts stale previews, ignores late Full results, and releases everything on document change', async () => {
  const d = setup(); await selected(d)
  const stale = d.requests[0]
  const field = document.getElementById('corner-angleDeg')
  field.value = '75'; field.dispatchEvent(new Event('input'))
  expect(stale.signal.aborted).toBe(true)
  stale.onEvent({ type: 'ready', preview_token: 'prepared-corner', candidate: {} })
  expect(d.preview.full).not.toHaveBeenCalled()
  expect(document.querySelector('.def-btn.primary').disabled).toBe(false)
  await vi.advanceTimersByTimeAsync(100)
  expect(d.requests[1].parameters.angle_deg).toBe(75)
  d.store.setState({ currentDesign: { id: 'other' } })
  expect(d.requests[1].signal.aborted).toBe(true)
  expect(d.preview.clear).toHaveBeenCalled()
})

it('edits a recorded Corner by feature identity without selecting or creating another corner', async () => {
  const d = setup()
  const entry = { id: 'feature-1', feature_type: 'snapshot', op_kind: 'corner',
    params: { _proof_version: 1, operation_id: 'corner-op', cluster_id: 'c',
      position_bp: 56, angle_deg: 75, direction_deg: 30 } }
  d.store.setState({ currentDesign: { ...d.store.getState().currentDesign, feature_log: [entry] } })
  tool.openEdit(entry)
  expect(document.querySelector('.tool-popup__header h2').textContent).toBe('Edit Corner')
  expect(document.getElementById('corner-angleDeg').value).toBe('75')
  expect([...document.querySelectorAll('button')].find(node => node.textContent === 'Change selection').hidden).toBe(true)
  await vi.advanceTimersByTimeAsync(100)
  const request = d.requests[0]
  expect(request.source.featureId).toBe('feature-1')
  expect(request.parameters).toEqual({ cluster_id: 'c', position_bp: 56, angle_deg: 75, direction_deg: 30 })
  request.onEvent({ type: 'ready', preview_token: 'prepared-corner', candidate: {} })
  let complete
  d.commit.mockImplementation(() => new Promise(resolve => { complete = resolve }))
  document.querySelector('.def-btn.primary').click()
  expect(document.querySelector('fieldset').disabled).toBe(true)
  expect(d.commit).toHaveBeenCalledWith(request.source, request.parameters, 'prepared-corner', expect.objectContaining({ onProgress: expect.any(Function) }))
  d.store.setState({ currentDesign: { id: 'other' } })
  expect(document.getElementById('corner-panel').style.display).toBe('none')
  complete(); await Promise.resolve()
  expect(document.getElementById('corner-panel').style.display).toBe('none')
})

it('invalidates the completed result when a parameter changes and applies only its replacement', async () => {
  const d = setup(); await selected(d)
  d.requests[0].onEvent({ type: 'ready', preview_token: 'old', candidate: {} })
  const field = document.getElementById('corner-angleDeg')
  field.value = '75'; field.dispatchEvent(new Event('input'))
  document.querySelector('.def-btn.primary').click()
  expect(d.commit).not.toHaveBeenCalled()
  await vi.advanceTimersByTimeAsync(100)
  d.requests[1].onEvent({ type: 'ready', preview_token: 'replacement', candidate: {} })
  d.requests[1].resolve()
  document.querySelector('.def-btn.primary').click()
  await Promise.resolve()
  expect(d.commit).toHaveBeenCalledWith(d.requests[1].source,
    { cluster_id: 'c', position_bp: 84, angle_deg: 75, direction_deg: 0 }, 'replacement', expect.objectContaining({ onProgress: expect.any(Function) }))
})

it('drains an in-flight save before capturing the source and releases the save hold on close', async () => {
  let saved
  const release = vi.fn()
  const holdSaves = vi.fn(() => ({ ready: new Promise(resolve => { saved = resolve }), release }))
  const d = setup({ holdSaves })
  document.getElementById('menu-tools-corner').click()
  expect(d.requests).toHaveLength(0)
  // The acknowledgement can replace the frontend model while the hold drains.
  d.store.setState({ currentDesign: { ...d.store.getState().currentDesign } })
  saved(); await Promise.resolve()
  expect(d.store.getState().selection.level).toBe('cluster')
  d.selection.replace([{ kind: 'cluster', id: 'c' }])
  await Promise.resolve(); await vi.advanceTimersByTimeAsync(100)
  expect(d.requests).toHaveLength(1)
  tool.cancel()
  expect(release).toHaveBeenCalledOnce()
})
it('releases a pending save hold on document reset and ignores its late completion', async () => {
  let saved
  const release = vi.fn()
  const d = setup({ holdSaves: () => ({ ready: new Promise(resolve => { saved = resolve }), release }) })
  document.getElementById('menu-tools-corner').click()
  window.dispatchEvent(new Event('nadoc:document-reset'))
  saved(); await Promise.resolve(); await vi.advanceTimersByTimeAsync(100)
  expect(release).toHaveBeenCalledOnce()
  expect(d.requests).toHaveLength(0)
  expect(document.getElementById('corner-panel').style.display).toBe('none')
})

it('Apply during preparation freezes inputs, follows stages and commits exactly once when ready', async () => {
  const d = setup(); await selected(d)
  const request = d.requests[0]
  const button = document.querySelector('.def-btn.primary')
  expect(button.disabled).toBe(false)
  button.click(); button.click()
  expect(document.querySelector('fieldset').disabled).toBe(true)
  expect(d.commit).not.toHaveBeenCalled()
  request.onEvent({ type: 'progress', percent: 40, stage: 'Fitting geometry', detail: 'No complete cached placement' })
  expect(document.querySelector('progress').value).toBe(32)
  expect(document.querySelector('[data-ref=corner-progress-detail]').textContent).toContain('No complete cached')
  let finish
  d.commit.mockImplementation((...args) => {
    args[3].onProgress({ percent: 75, stage: 'Updating visualization', detail: 'Prepared result reused' })
    return new Promise(resolve => { finish = resolve })
  })
  request.onEvent({ type: 'ready', preview_token: 'complete', candidate: {} })
  expect(d.commit).toHaveBeenCalledOnce()
  request.resolve(); await Promise.resolve()
  expect(d.commit).toHaveBeenCalledOnce()
  expect(document.querySelector('progress').value).toBe(95)
  expect(document.querySelector('[role=status]').textContent).toContain('Updating visualization')
  finish(); await Promise.resolve(); await Promise.resolve()
  expect(document.getElementById('corner-panel').style.display).toBe('none')
})

it('document reset while Apply waits prevents a late ready result from committing', async () => {
  const d = setup(); await selected(d)
  document.querySelector('.def-btn.primary').click()
  window.dispatchEvent(new Event('nadoc:document-reset'))
  d.requests[0].onEvent({ type: 'ready', preview_token: 'late', candidate: {} })
  d.requests[0].resolve(); await Promise.resolve()
  expect(d.commit).not.toHaveBeenCalled()
  tool.open()
  expect(document.getElementById('corner-panel').style.display).not.toBe('none')
})

it('a failed preparation after Apply restores editable inputs and never commits', async () => {
  const d = setup(); await selected(d)
  document.querySelector('.def-btn.primary').click()
  d.requests[0].reject(new Error('Corner search failed'))
  await Promise.resolve(); await Promise.resolve()
  expect(d.commit).not.toHaveBeenCalled()
  expect(document.querySelector('[role=status]').textContent).toBe('Corner search failed')
  expect(document.querySelector('fieldset').disabled).toBe(false)
  expect(document.querySelector('.def-btn.primary').disabled).toBe(true)
  const field = document.getElementById('corner-angleDeg')
  field.value = '75'; field.dispatchEvent(new Event('input'))
  expect(document.querySelector('.def-btn.primary').disabled).toBe(false)
})

it('discards stale scores and applies without waiting for lookup advice to finish', async () => {
  const d = setup(); await selected(d)
  const stale = d.requests[0]
  stale.onEvent({ type: 'score', score: { value: 100, coverage: '4/4 pairs' } })
  expect(document.querySelector('.corner-score').textContent).toBe('Score: 100%')
  const field = document.getElementById('corner-positionBp')
  field.value = '85'; field.dispatchEvent(new Event('input'))
  expect(document.querySelector('.corner-score').textContent).toBe('Score: —')
  stale.onEvent({ type: 'score', score: { value: 100 } })
  expect(document.querySelector('.corner-score').textContent).toBe('Score: —')
  await vi.advanceTimersByTimeAsync(100)
  document.querySelector('.def-btn.primary').click()
  const request = d.requests[1]
  request.onEvent({ type: 'ready', preview_token: 'ready-before-score', candidate: {} })
  // The stream promise deliberately remains unresolved (advice still pending).
  await Promise.resolve()
  expect(d.commit).toHaveBeenCalledOnce()
  expect(request.signal.aborted).toBe(true)
})

it('displays async library placement but ignores geometry from superseded or closed previews', async () => {
  const d = setup(); await selected(d)
  const request = d.requests[0]
  request.onEvent({ type: 'ready', preview_token: 'first', candidate: { phase: 'native' } })
  request.onEvent({ type: 'placement', candidate: { phase: 'library' }, score: { value: 100 } })
  expect(d.preview.full).toHaveBeenLastCalledWith({ phase: 'library' })
  const field = document.getElementById('corner-positionBp')
  field.value = '85'; field.dispatchEvent(new Event('input'))
  request.onEvent({ type: 'placement', candidate: { phase: 'stale' } })
  expect(d.preview.full).toHaveBeenCalledTimes(2)
  await vi.advanceTimersByTimeAsync(100)
  tool.cancel()
  d.requests[1].onEvent({ type: 'placement', candidate: { phase: 'closed' } })
  expect(d.preview.full).toHaveBeenCalledTimes(2)
})

it('shows unresolved validation even when lookup coverage is 100 percent', async () => {
  const d = setup(); await selected(d)
  const request = d.requests[0]
  request.onEvent({ type: 'ready', preview_token: 'pending', candidate: {} })
  request.onEvent({ type: 'score', score: { value: 100, geometry_pending: false, geometry_valid: false } })
  expect(document.querySelector('[role=status]').textContent).toContain('geometry unresolved')
  expect(document.querySelector('.def-btn.primary').disabled).toBe(false)
})
