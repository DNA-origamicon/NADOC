import { it, expect, vi } from 'vitest'
import * as THREE from 'three'
import { createMockStore } from '../test-helpers/mock_store.js'
import { initRevolutePanel } from './revolute_panel.js'

it.each([true, false])('retains the footprint and guards the previewed revision (commit succeeds: %s)', async succeeds => {
  vi.useFakeTimers()
  document.body.innerHTML = '<button id="menu-tools-revolute"></button>'
  let selection
  const slicePlane = { show: vi.fn(), hide: vi.fn(), setPreviewEnabled: vi.fn(), setExtrudeUiOpen: vi.fn(),
    setSelectedCells: c => selection?.(c), subscribeSelection: fn => { selection = fn; return vi.fn() }, setAuthoringStage: vi.fn() }
  const api = { previewRevolute: vi.fn(async () => ({ revision: 5, length_bp: 554, realized_radius_nm: 29.98, helix_paths_nm: [] })), createRevolute: vi.fn(async () => { if (!succeeds) throw new Error('Design revision changed'); return {} }) }
  const panel = initRevolutePanel({ store: createMockStore({ currentDesign: { id: 'part', lattice_type: 'HONEYCOMB', helices: [] } }), api,
    slicePlane, scene: new THREE.Scene(), extrudePanel: { hide: vi.fn() } })
  const el = id => document.getElementById(`revolute-${id}`)
  try {
    panel.activate()
    expect(el('apply').disabled).toBe(true)
    expect(el('degrees').value).toBe('360')
    selection([[0,0],[0,1]])
    el('apply').click()
    await vi.advanceTimersByTimeAsync(130)
    expect(el('parameters').hidden).toBe(false)
    expect(el('status').textContent).toContain('29.98')
    api.previewRevolute.mockResolvedValueOnce({ revision: 6, length_bp: 10, realized_radius_nm: 1, helix_paths_nm: [],
      feasibility: { status: 'blocked', errors: ['The cross-section crosses the revolution axis'], warnings: [], helices: [] } })
    expect(el('routing')).toBe(null)
    el('radius').dispatchEvent(new Event('input'))
    await vi.advanceTimersByTimeAsync(130)
    expect(el('report-content').textContent).toContain('revolution axis')
    expect(el('apply').disabled).toBe(true)
    expect(el('report').open).toBe(true)
    el('cancel').click()
    expect(el('count').textContent).toBe('2 cells selected')
    el('apply').click()
    await vi.advanceTimersByTimeAsync(130)
    el('apply').click()
    await vi.advanceTimersByTimeAsync(0)
    expect(api.createRevolute).toHaveBeenCalledWith(expect.objectContaining({ cells: [[0,0],[0,1]], radius_nm: 30, degrees: 360, expected_revision: 5 }))
    expect(panel.isActive()).toBe(!succeeds)
    if (!succeeds) {
      expect(el('status').textContent).toContain('Design revision changed')
      expect(el('apply').disabled).toBe(true)
      expect(el('radius').disabled).toBe(false)
    }
  } finally { panel.dispose(); vi.useRealTimers() }
})

it('opens history at step 2, previews edits and reuses the lattice picker on Previous', async () => {
  vi.useFakeTimers()
  const entry = { id: 'feature', feature_type: 'snapshot', op_kind: 'revolute', params: {
    _proof_version: 1, history_seed: 'seed', cells: [[0,0],[0,1]], plane: 'XY', radius_nm: 20, degrees: 360, strand_filter: 'both',
  } }
  const design = { id: 'part', lattice_type: 'HONEYCOMB', feature_log: [entry], helices: [] }
  const store = createMockStore({ currentDesign: design })
  let selection
  const release = vi.fn(), releaseSave = vi.fn()
  const slicePlane = { show: vi.fn(), hide: vi.fn(), setPreviewEnabled: vi.fn(), setExtrudeUiOpen: vi.fn(),
    setSelectedCells: c => selection?.(c), subscribeSelection: fn => { selection = fn; return vi.fn() },
    setAuthoringStage: vi.fn(), usePrivateContext: vi.fn(() => release) }
  const context = { source: design, designId: 'part', revision: 7 }
  const api = { captureFeatureEditContext: () => context, isFeatureEditContextCurrent: () => true,
    holdFeatureEditSaves: () => ({ ready: Promise.resolve(), release: releaseSave }),
    previewRevoluteEdit: vi.fn(async () => ({ revision: 7, length_bp: 376, realized_radius_nm: 19.98,
      helix_paths_nm: [[[0,0,0],[1,1,1]]], prefix: { ...design, helices: [] }, prefix_helix_axes: [] })),
    editFeatureInputs: vi.fn(async () => ({})), createRevolute: vi.fn(), previewRevolute: vi.fn() }
  const scene = new THREE.Scene()
  const panel = initRevolutePanel({ store, api, slicePlane, scene, extrudePanel: { hide: vi.fn() } })
  const el = id => document.getElementById(`revolute-${id}`)
  try {
    await panel.edit(entry, 0)
    await vi.advanceTimersByTimeAsync(130)
    expect(el('parameters').hidden).toBe(false)
    expect(el('radius').value).toBe('20')
    expect(el('apply').textContent).toBe('Save')
    expect(scene.getObjectByName('revolute-preview').children.length).toBe(1)
    el('cancel').click()
    expect(el('section').hidden).toBe(false)
    expect(el('count').textContent).toBe('2 cells selected')
    selection([[1,0],[1,1]])
    el('apply').click()
    el('radius').value = '19'; el('radius').dispatchEvent(new Event('input'))
    await vi.advanceTimersByTimeAsync(130)
    expect(api.previewRevoluteEdit).toHaveBeenLastCalledWith(0, expect.objectContaining({ cells: [[1,0],[1,1]], radius_nm: 19 }), context, 'feature')
    el('apply').click(); await vi.advanceTimersByTimeAsync(0)
    expect(api.editFeatureInputs).toHaveBeenCalledWith(0, expect.objectContaining({ cells: [[1,0],[1,1]], radius_nm: 19 }), context, 'feature')
    expect(api.createRevolute).not.toHaveBeenCalled()
    expect(api.previewRevolute).not.toHaveBeenCalled()
    expect(release).toHaveBeenCalledOnce()
    expect(releaseSave).toHaveBeenCalledOnce()
    expect(store.getState().currentDesign).toBe(design)
  } finally { panel.dispose(); vi.useRealTimers() }
})
