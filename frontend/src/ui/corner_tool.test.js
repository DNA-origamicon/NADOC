// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { createMockStore } from '../test-helpers/mock_store.js'
import { createSelectionController } from '../scene/selection_controller.js'
import { initCornerTool } from './corner_tool.js'
import { createAssetSaveCoordination } from '../api/asset_save_coordination.js'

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
function chooseRouted() {
  const method = document.getElementById('corner-method')
  method.value = 'standard'
  method.dispatchEvent(new Event('change'))
}
async function selected(d, phase = false) {
  document.getElementById('menu-tools-corner').click()
  if (!phase) chooseRouted()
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

it('clears save and preview progress when ready to pick a cluster with no saves in flight', async () => {
  const saves = createAssetSaveCoordination()
  let displayed
  const d = setup({ holdSaves: saves.hold, beginPreview: () => ({
    ready: new Promise(resolve => { displayed = resolve }), release: vi.fn(async () => {}),
  }) })
  tool.open()
  const status = document.querySelector('#corner-panel [role=status]')
  await vi.advanceTimersByTimeAsync(0)
  expect(status.textContent).toContain('Preparing cylinder preview')
  displayed(true)
  await vi.advanceTimersByTimeAsync(0)
  expect(d.store.getState().selection.level).toBe('cluster')
  expect(status.textContent).toContain('Click a cluster')
  expect(document.querySelector('#corner-panel progress').hidden).toBe(true)
  expect(document.querySelector('#corner-panel fieldset').disabled).toBe(true)
  chooseRouted()
  d.selection.replace([{ kind: 'cluster', id: 'c' }])
  await Promise.resolve()
  expect(document.querySelector('#corner-panel fieldset').disabled).toBe(false)
  expect(status.textContent).not.toContain('Click a cluster')
})
it('drains an in-flight save before capturing the source and releases the save hold on close', async () => {
  let saved
  const release = vi.fn()
  const holdSaves = vi.fn(() => ({ ready: new Promise(resolve => { saved = resolve }), release }))
  const d = setup({ holdSaves })
  document.getElementById('menu-tools-corner').click()
  const status = document.querySelector('#corner-panel [role=status]')
  expect(status.textContent).toContain('Waiting for the current save')
  expect(d.requests).toHaveLength(0)
  // The acknowledgement can replace the frontend model while the hold drains.
  d.store.setState({ currentDesign: { ...d.store.getState().currentDesign } })
  saved(); await Promise.resolve()
  expect(status.textContent).toContain('Click a cluster')
  chooseRouted()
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

it('coalesces local miter updates and discards the previous standard result', async () => {
  const d = setup()
  Object.assign(d.store.getState().currentDesign.helices[0], {
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 56 },
  })
  await selected(d)
  const method = document.getElementById('corner-method')
  method.value = 'phase'
  method.dispatchEvent(new Event('change'))
  const slider = document.getElementById('corner-angle-slider')
  for (const angle of [10, 55, 105]) {
    slider.value = String(angle)
    slider.dispatchEvent(new Event('input'))
  }
  await vi.advanceTimersByTimeAsync(100)
  expect(d.requests[0].signal.aborted).toBe(true)
  expect(d.requests).toHaveLength(1)
  expect(d.preview.guide).toHaveBeenCalledTimes(1)
  expect(document.querySelector('#corner-panel [role=status]').textContent).toContain('105°')
  d.requests[0].onEvent({ type: 'ready', preview_token: 'stale', candidate: {} })
  expect(d.preview.full).not.toHaveBeenCalled()
  expect(document.querySelector('.def-btn.primary').disabled).toBe(true)
  method.value = 'standard'
  method.dispatchEvent(new Event('change'))
  await vi.advanceTimersByTimeAsync(100)
  expect(d.requests[1].parameters.angle_deg).toBe(105)
})

it('defaults to the phase guide then Full and commits only the last prepared preview', async () => {
  const commitPhase = vi.fn(async () => {})
  const calculatePhase = vi.fn(async (_, params) => ({ assignment: 'CG', preview_token: 'token-' + params.position_bp, candidate: params }))
  vi.stubGlobal('__PHASE_MITER_CUTS__', Buffer.from(new Uint8Array(960 * 64).fill(3)).toString('base64'))
  try {
    const d = setup({ calculatePhase, commitPhase })
    const design = d.store.getState().currentDesign
    design.helices = Array.from({ length: 64 }, (_, i) => {
      const r = i >> 3, c = i % 8, odd = (r + c) % 2
      return { id: String(i), grid_pos: [r, c], bp_start: 0, length_bp: 513,
        axis_start: { x: c * 2.25, y: r * 2.25, z: 0 }, axis_end: { x: c * 2.25, y: r * 2.25, z: 171.342 },
        direction: odd ? 'REVERSE' : 'FORWARD', twist_per_bp_rad: 3 * Math.PI / 16,
        phase_offset: odd ? 4.777838827334477 : 5.301437602932776 }
    })
    design.cluster_transforms[0].helix_ids = design.helices.map(h => h.id)
    await selected(d, true)
    expect(d.preview.full).toHaveBeenCalledTimes(1)
    const button = document.querySelector('#corner-panel .def-btn.primary')
    expect(button.disabled).toBe(false)
    expect(document.getElementById('corner-panel').textContent).toContain('Apply connects the scaffold and staples across the miter')
    const bp = document.getElementById('corner-positionBp')
    for (const value of [1, 287]) {
      bp.value = String(value)
      bp.dispatchEvent(new Event('input'))
      expect(button.disabled).toBe(true)
      await vi.advanceTimersByTimeAsync(100)
      expect(button.disabled).toBe(value === 1)
    }
    expect(calculatePhase).toHaveBeenCalledTimes(2)
    expect(d.preview.full).toHaveBeenLastCalledWith(expect.objectContaining({ position_bp: 287 }))
    button.click()
    button.click()
    await vi.advanceTimersByTimeAsync(0)
    expect(commitPhase).toHaveBeenCalledTimes(1)
    expect(commitPhase).toHaveBeenCalledWith(expect.objectContaining({ expected_revision: 3 }),
      { cluster_id: 'c', position_bp: 287, direction_deg: 0, angle_deg: 90, assignment: 'CG', preview_token: 'token-287' })
    expect(d.commit).not.toHaveBeenCalled()
  } finally { vi.unstubAllGlobals() }
})


it('edits phase history using its original feature ID and drops obsolete Full results', async () => {
  const pending = []
  const calculatePhase = vi.fn((source, params, options) => new Promise(resolve => {
    pending.push({ source, params, resolve, signal: options.signal })
  }))
  const commitPhase = vi.fn(async () => {})
  const d = setup({ calculatePhase, commitPhase })
  const entry = { id: 'miter-id', feature_type: 'snapshot', op_kind: 'phase-miter',
    params: { _proof_version: 2, operation_id: 'miter-op', cluster_id: 'c',
      position_bp: 48, angle_deg: 75, direction_deg: 0 } }
  d.store.setState({ currentDesign: { ...d.store.getState().currentDesign, feature_log: [entry] } })
  tool.openEdit(entry)
  await vi.advanceTimersByTimeAsync(100)
  expect(pending[0].source.featureId).toBe(entry.id)
  const slider = document.getElementById('corner-angle-slider')
  slider.value = '80'
  slider.dispatchEvent(new Event('input'))
  await vi.advanceTimersByTimeAsync(100)
  expect(pending[0].signal.aborted).toBe(true)
  pending[1].resolve({ assignment: 'TT', preview_token: 'new', candidate: { angle: 80 } })
  pending[0].resolve({ assignment: 'TT', preview_token: 'old', candidate: { angle: 75 } })
  await vi.advanceTimersByTimeAsync(0)
  expect(d.preview.full).toHaveBeenCalledTimes(1)
  expect(d.preview.full).toHaveBeenCalledWith({ angle: 80 })
  document.querySelector('.def-btn.primary').click()
  expect(commitPhase).toHaveBeenCalledWith(pending[1].source,
    expect.objectContaining({ angle_deg: 80, preview_token: 'new' }))
})

it.each([[3, 0], [5, 45], [5, 45.37]])('uses the honeycomb repeat when editing a version %i Phase-Aware Miter', async (version, direction) => {
  const calculatePhase = vi.fn(async () => ({ assignment: 'TT', preview_token: 'hc-edit',
    trim: [{ fixed: 2, moving: 1, scaffold: 2, staple: 3 }],
    candidate: { representation: 'native-full-v1' } }))
  const d = setup({ calculatePhase })
  const entry = { id: 'hc', feature_type: 'snapshot', op_kind: 'phase-miter',
    params: { _proof_version: version, operation_id: 'hc-op', cluster_id: 'c',
      position_bp: 326, angle_deg: 150, direction_deg: direction } }
  d.store.setState({ currentDesign: { ...d.store.getState().currentDesign,
    lattice_type: 'HONEYCOMB', feature_log: [entry] } })
  tool.openEdit(entry)
  await vi.advanceTimersByTimeAsync(100)
  const turn = direction ? `150° toward ${direction}°` : '150°'
  expect(document.querySelector('#corner-panel [role=status]').textContent).toContain(turn + ' · offset 11 bp')
  expect(document.querySelector('#corner-panel').textContent).toContain('1 terminal base is copied')
  expect(document.querySelector('#corner-direction-slider').value).toBe(String(direction))
  expect(document.querySelector('#corner-positionBp').step).toBe('7')
  expect(d.preview.full).toHaveBeenCalledWith({ representation: 'native-full-v1' })
  expect(document.querySelector('.def-btn.primary').disabled).toBe(false)
})

it('clamps the phase slider, blocks typed overflow and sends exact fractional turns', async () => {
  const calculatePhase = vi.fn(async (_, params) => ({ assignment: 'TT', preview_token: 'ok', candidate: params }))
  const d = setup({ calculatePhase })
  const part = d.store.getState().currentDesign
  part.lattice_type = 'HONEYCOMB'
  part.helices = [[0, 0], [7, 0]].map(([r, c], i) => ({
    id: String(i), grid_pos: [r, c], bp_start: 0, length_bp: 673,
    axis_start: { x: 0, y: r * 3.375 + i * 1.125, z: 0 },
    axis_end: { x: 0, y: r * 3.375 + i * 1.125, z: 673 * .334 },
  }))
  part.cluster_transforms[0].helix_ids = ['0', '1']
  await selected(d, true)
  const slider = document.getElementById('corner-angle-slider')
  const input = (id, value) => {
    const element = document.getElementById('corner-' + id)
    element.value = String(value)
    element.dispatchEvent(new Event('input'))
  }
  expect(slider.max).toBe('154.48')
  input('angle-slider', 177)
  expect(slider.value).toBe('154.48')
  input('angleDeg', 152.375)
  await vi.advanceTimersByTimeAsync(100)
  expect(calculatePhase.mock.calls.at(-1)[1].angle_deg).toBe(152.375)
  expect(document.querySelector('.def-btn.primary').disabled).toBe(false)
  input('positionBp', 100)
  expect(slider.max).toBe('106.92')
  expect(document.querySelector('.def-btn.primary').disabled).toBe(true)
  expect(document.querySelector('#corner-panel [role=status]').textContent).toContain('106.92')
  chooseRouted()
  expect(slider.max).toBe('179')
  expect(document.getElementById('corner-angle-limit').hidden).toBe(true)
})

it('holds the same preview session across selection and releases it once on Apply', async () => {
  const release = vi.fn(async () => {})
  const beginPreview = vi.fn(() => ({ ready: Promise.resolve(), release }))
  const d = setup({ beginPreview })
  tool.open()
  await vi.advanceTimersByTimeAsync(0)
  tool.open()
  await vi.advanceTimersByTimeAsync(0)
  chooseRouted()
  d.selection.replace([{ kind: 'cluster', id: 'c' }])
  await vi.advanceTimersByTimeAsync(100)
  expect(beginPreview).toHaveBeenCalledTimes(1)
  d.requests[0].onEvent({ type: 'ready', preview_token: 'preview', candidate: {} })
  document.querySelector('.def-btn.primary').click()
  await vi.advanceTimersByTimeAsync(0)
  expect(d.commit).toHaveBeenCalledOnce()
  tool.cancel()
  expect(release).toHaveBeenCalledOnce()
})

it('releases the previous view if canceled during a pending representation switch', async () => {
  let done
  const release = vi.fn(async () => {})
  const pick = vi.fn()
  const d = setup({ pick, beginPreview: () => ({ ready: new Promise(resolve => { done = resolve }), release }) })
  tool.open()
  tool.cancel()
  done(false)
  await vi.advanceTimersByTimeAsync(100)
  expect(release).toHaveBeenCalledOnce()
  expect(pick).not.toHaveBeenCalled()
  expect(d.showToast).not.toHaveBeenCalled()
})
