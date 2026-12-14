import { afterEach, describe, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { initPartSync } from '../shared/part_sync.js'
import { getDocId } from '../shared/doc_id.js'
import { createMockStore } from '../test-helpers/mock_store.js'
import { initClusterJoinTool, nearbyJoinSites } from './cluster_join_tool.js'
import { dnaRecord } from '../test-helpers/part_dna_comparison.js'

const deferred = () => { let resolve, reject; const promise = new Promise((yes, no) => { resolve = yes; reject = no }); return { promise, resolve, reject } }
const port = (id, cluster, position, kind = 'side') => ({ id, cluster_id: cluster, kind, position, normal: [0, 1, 0], axis: [1, 0, 0], from: { helix_id: cluster.toLowerCase(), bp_index: 12, direction: 'FORWARD' }, to: { helix_id: cluster.toLowerCase(), bp_index: 13, direction: 'FORWARD' } })
const a = port('a-side', 'A', [-8, 0, 0]), a2 = port('a-end', 'A', [-8, 5, 0], 'end'), b = port('b-end', 'B', [8, 0, 0], 'end')
const catalog = () => ({ design_id: 'part', revision: 7, clusters: [
  { cluster_id: 'A', name: 'Body', eligible: true, helix_ids: ['a'], ports: [a, a2] },
  { cluster_id: 'B', name: 'Branch', eligible: true, helix_ids: ['b'], ports: [b] },
], sites: [a, a2, b] })
const validPreview = (overrides = {}) => ({ valid: true, errors: [], warnings: [], preview_token: 'token-1', design_id: 'part', revision: 7,
  donor_helix_ids: ['b'], donor_world_delta: new THREE.Matrix4().makeTranslation(-16, 1, 0).toArray(),
  bridges: [{ from: [-8, 0, 0], to: [-8, 1, 0], points: [[-8, 0, 0], [-8, 0.5, 0.4], [-8, 1, 0]], span_nm: 1, extra_bases: 3 }, { from: [-7, 1, 0], to: [-7, 0, 0], points: [[-7, 1, 0], [-7, 0, 0]], span_nm: 1, extra_bases: 3 }], scaffold_count_before: 2, scaffold_count_after: 1, ...overrides })
let tool
function setup(extra = {}) {
  vi.useFakeTimers()
  document.body.innerHTML = '<canvas id="canvas"></canvas>'
  const canvas = document.getElementById('canvas')
  canvas.getBoundingClientRect = () => ({ left: 0, top: 0, width: 800, height: 600, right: 800, bottom: 600 })
  canvas.setPointerCapture = vi.fn(); canvas.hasPointerCapture = vi.fn(() => false)
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(45, 4 / 3, 0.1, 500)
  camera.position.set(0, 0, 80); camera.lookAt(0, 0, 0); camera.updateMatrixWorld()
  const design = { id: 'part', helices: [{ id: 'a' }, { id: 'b' }], cluster_transforms: [{ id: 'A', helix_ids: ['a'] }, { id: 'B', helix_ids: ['b'] }] }
  const store = createMockStore({ currentDesign: design, joinActive: false, selection: { items: [{ kind: 'cluster', id: 'A' }] }, currentHelixAxes: { a: { start: [-8, 0, 0], end: [-8, 5, 0] }, b: { start: [8, 0, 0], end: [8, 5, 0] } } })
  let revision = 7, documentToken = 'doc-A'
  const api = { getClusterJoinSites: vi.fn(async () => catalog()), previewClusterJoin: vi.fn(async () => validPreview()), applyClusterJoin: vi.fn(async () => ({ design: { ...design }, revision: 8 })), currentRevisionWatermark: () => revision }
  const onApplied = vi.fn(async response => { store.setState({ currentDesign: response.design }); return true })
  tool = initClusterJoinTool({ store, scene, canvas, camera, api, onApplied, getDocumentToken: () => documentToken, ...extra })
  return { tool, store, api, scene, canvas, camera, onApplied, design, setRevision: value => { revision = value }, setDocumentToken: value => { documentToken = value } }
}
async function choosePair() { tool.testApi.pickSite('a-side'); tool.testApi.pickSite('b-end'); await vi.advanceTimersByTimeAsync(130) }
afterEach(() => { tool?.dispose(); tool = null; vi.useRealTimers(); document.body.innerHTML = '' })

describe('native Join controller', () => {
  it('previews depth-controlled T Join and invalidates it when depth changes', async () => {
    const { api } = setup()
    await tool.activate(); tool.testApi.setMethod('corner_t')
    tool.testApi.setCornerSelection('first', 'A'); tool.testApi.setCornerSelection('second', 'B')
    await vi.advanceTimersByTimeAsync(130)
    expect(api.previewClusterJoin).toHaveBeenLastCalledWith(expect.objectContaining({
      method: 'corner_t', corner_depth: 1, fixed_cluster_id: 'A', moving_cluster_id: 'B', max_bridge_nt: 8,
    }), expect.anything())
    const depth = document.querySelector('#join-corner-depth')
    depth.value = '2'; depth.dispatchEvent(new Event('input'))
    expect(await tool.apply()).toBe(false)
    await vi.advanceTimersByTimeAsync(130)
    expect(api.previewClusterJoin).toHaveBeenLastCalledWith(expect.objectContaining({ corner_depth: 2 }), expect.anything())
    expect(await tool.apply()).toBe(true)
    expect(api.applyClusterJoin).toHaveBeenCalledWith(expect.objectContaining({ method: 'corner_t', corner_depth: 2, preview_token: 'token-1' }))
  })

  it('selects Experimental Corner Join through the panel and commits only its checked preview', async () => {
    const { api } = setup()
    api.getClusterJoinSites.mockResolvedValue({ ...catalog(), clusters: catalog().clusters.map(c => ({ ...c, eligible: false })), sites: [] })
    await tool.activate()
    const method = document.querySelector('[data-join-method]')
    method.value = 'corner'; method.dispatchEvent(new Event('change'))
    expect(document.querySelector('[data-join-corner]').hidden).toBe(false)
    expect(document.querySelector('[data-join-standard]').hidden).toBe(true)
    for (const [which, id] of [['first', 'A'], ['second', 'B']]) {
      const select = document.querySelector(`[data-join-corner-select=${which}]`)
      select.value = id; select.dispatchEvent(new Event('change'))
    }
    await vi.advanceTimersByTimeAsync(130)
    expect(api.previewClusterJoin).toHaveBeenCalledWith({ method: 'corner', fixed_cluster_id: 'A', moving_cluster_id: 'B', outward_nm: 0.2, preserve_scaffold_caps: false, expected_design_id: 'part', expected_revision: 7 }, expect.anything())
    expect(tool.testApi.toggleFreeMovement()).toBe(false)
    expect(await tool.apply()).toBe(true)
    expect(api.applyClusterJoin).toHaveBeenCalledWith(expect.objectContaining({ method: 'corner', preview_token: 'token-1' }))
  })

  it('sends explicit scaffold-cap preservation from the Corner controls', async () => {
    const { api } = setup()
    await tool.activate(); tool.testApi.setMethod('corner')
    tool.testApi.setCornerSelection('first', 'A'); tool.testApi.setCornerSelection('second', 'B')
    const caps = document.querySelector('#join-corner-caps')
    caps.checked = true; caps.dispatchEvent(new Event('input'))
    await vi.advanceTimersByTimeAsync(130)
    expect(api.previewClusterJoin).toHaveBeenLastCalledWith(expect.objectContaining({
      method: 'corner', preserve_scaffold_caps: true,
    }), expect.anything())
    expect(caps.checked).toBe(true)
  })

  it('invalidates a pending Corner preview when the method changes', async () => {
    const { api } = setup(); const pending = deferred()
    api.previewClusterJoin.mockReturnValue(pending.promise)
    await tool.activate(); tool.testApi.setMethod('corner')
    tool.testApi.setCornerSelection('first', 'A'); tool.testApi.setCornerSelection('second', 'B')
    await vi.advanceTimersByTimeAsync(130)
    tool.testApi.setMethod('standard'); pending.resolve(validPreview())
    await vi.advanceTimersByTimeAsync(1)
    expect(tool.getState().preview).toBe(null)
    expect(await tool.apply()).toBe(false)
    expect(api.applyClusterJoin).not.toHaveBeenCalled()
  })

  it('uses native ports, fixes the first cluster, previews the entire moving pose and commits exactly once', async () => {
    const { api, store, scene, onApplied, design } = setup()
    await tool.activate()
    expect(store.getState().joinActive).toBe(true)
    tool.testApi.pickSite('a-side')
    expect(tool.testApi.pickSite('a-end')).toBe(false)
    expect(tool.getState().first.id).toBe('a-side')
    tool.testApi.pickSite('b-end')
    await vi.advanceTimersByTimeAsync(130)
    expect(api.applyClusterJoin).not.toHaveBeenCalled()
    expect(api.previewClusterJoin).toHaveBeenCalledWith(expect.objectContaining({ first: { cluster_id: 'A', port_id: 'a-side' }, second: { cluster_id: 'B', port_id: 'b-end' }, expected_design_id: 'part', expected_revision: 7 }), expect.anything())
    const ghost = scene.getObjectByName('cluster-join-ghost')
    ghost.updateMatrixWorld(true)
    expect(ghost.children).toHaveLength(1)
    expect(new THREE.Box3().setFromObject(ghost).getCenter(new THREE.Vector3()).x).toBeCloseTo(-8)
    const anchors = scene.getObjectByName('cluster-join-markers').children.filter(mesh => ['fixed', 'moving'].includes(mesh.userData.role))
    expect(anchors).toHaveLength(2)
    expect(anchors.every(mesh => mesh.material.wireframe)).toBe(true)
    expect(store.getState().currentDesign).toBe(design)
    const one = tool.apply(), duplicate = tool.apply()
    await Promise.all([one, duplicate])
    expect(api.applyClusterJoin).toHaveBeenCalledOnce()
    expect(api.applyClusterJoin).toHaveBeenCalledWith(expect.objectContaining({ preview_token: 'token-1', expected_revision: 7 }))
    expect(onApplied).toHaveBeenCalledOnce()
    expect(tool.isActive()).toBe(false)
    expect(scene.getObjectByName('cluster-join-ghost').children).toHaveLength(0)
  })

  it('preserves native design and the chosen points on backend failure', async () => {
    const { api, store, design } = setup()
    const originalSelection = store.getState().selection
    await tool.activate(); await choosePair()
    api.applyClusterJoin.mockImplementation(async () => { store.setState({ lastError: { status: 422, message: 'Scaffold continuity would be broken' } }); return null })
    expect(await tool.apply()).toBe(false)
    expect(tool.getState().first.id).toBe('a-side')
    expect(tool.getState().second.id).toBe('b-end')
    expect(store.getState().currentDesign).toBe(design)
    expect(store.getState().selection).toBe(originalSelection)
    expect(document.querySelector('[data-join-status]').textContent).toContain('continuity')
    expect(tool.isActive()).toBe(true)
    expect(tool.getState().needsResync).toBe(false)
    expect(tool.getState().preview.valid).toBe(true)
  })

  it('requires a design refresh after an ambiguous transport failure without replaying the mutation', async () => {
    const { api, store, design } = setup()
    await tool.activate(); await choosePair()
    api.applyClusterJoin.mockRejectedValue(new TypeError('Failed to fetch'))
    await tool.apply()
    expect(tool.getState().needsResync).toBe(true)
    expect(tool.getState().first.id).toBe('a-side')
    expect(tool.getState().preview).toBe(null)
    expect(store.getState().currentDesign).toBe(design)
    expect(document.querySelector('[data-join-refresh]').textContent).toBe('Refresh design')
    tool.updateParameters({ gap_nm: 1.2 }); await vi.advanceTimersByTimeAsync(130)
    expect(api.previewClusterJoin).toHaveBeenCalledOnce()
    expect(await tool.apply()).toBe(false)
    expect(api.applyClusterJoin).toHaveBeenCalledOnce()
    api.getDesign = vi.fn(async () => { const response = { design: { ...design }, revision: 8 }; store.setState({ currentDesign: response.design }); return response })
    expect(await tool.refreshSites()).toBe(true)
    expect(api.getDesign).toHaveBeenCalledOnce()
    expect(tool.isActive()).toBe(false)
  })

  it('rejects stale preview results after newer parameters and uses only the latest token', async () => {
    const { api } = setup()
    const old = deferred(), latest = deferred()
    api.previewClusterJoin.mockReturnValueOnce(old.promise).mockReturnValueOnce(latest.promise)
    await tool.activate(); await choosePair()
    tool.updateParameters({ gap_nm: 1.5 })
    await vi.advanceTimersByTimeAsync(130)
    latest.resolve(validPreview({ preview_token: 'latest' }))
    await vi.advanceTimersByTimeAsync(0)
    old.resolve(validPreview({ preview_token: 'obsolete' }))
    await vi.advanceTimersByTimeAsync(0)
    expect(tool.getState().preview.preview_token).toBe('latest')
    await tool.apply()
    expect(api.applyClusterJoin).toHaveBeenCalledWith(expect.objectContaining({ preview_token: 'latest', gap_nm: 1.5 }))
  })

  it('cancels previews on document replacement and cannot apply stale data', async () => {
    const { api, store, scene } = setup()
    const pending = deferred()
    api.previewClusterJoin.mockReturnValue(pending.promise)
    await tool.activate(); await choosePair()
    store.setState({ currentDesign: { id: 'other' } })
    pending.resolve(validPreview())
    await vi.advanceTimersByTimeAsync(0)
    expect(tool.isActive()).toBe(false)
    expect(scene.getObjectByName('cluster-join-preview').visible).toBe(false)
    expect(await tool.apply()).toBe(false)
    expect(api.applyClusterJoin).not.toHaveBeenCalled()
  })

  it('releases picking and the preview when another CAD tool activates', async () => {
    const { store, scene } = setup()
    await tool.activate(); await choosePair()
    store.setState({ sweepActive: true })
    expect(tool.isActive()).toBe(false)
    expect(store.getState().joinActive).toBe(false)
    expect(scene.getObjectByName('cluster-join-ghost').children).toHaveLength(0)
    expect(document.querySelector('#cluster-join-panel').style.display).toBe('none')
  })

  it('refreshes metadata-only revision changes and keeps a failed preview from enabling Apply', async () => {
    const { api, setRevision } = setup()
    await tool.activate(); await choosePair()
    setRevision(8)
    api.getClusterJoinSites.mockResolvedValue({ ...catalog(), revision: 8 })
    api.previewClusterJoin.mockResolvedValue(validPreview({ revision: 8, preview_token: 'refreshed' }))
    expect(await tool.apply()).toBe(false)
    expect(api.applyClusterJoin).not.toHaveBeenCalled()
    await vi.advanceTimersByTimeAsync(130)
    expect(tool.getState().preview.preview_token).toBe('refreshed')
    expect(tool.getState().first.id).toBe('a-side')
    api.previewClusterJoin.mockResolvedValue(validPreview({ revision: 8, valid: false, preview_token: null, errors: ['No legal scaffold splice'] }))
    tool.updateParameters({ tilt_deg: 15 })
    await vi.advanceTimersByTimeAsync(130)
    expect(document.querySelector('[data-join-apply]').disabled).toBe(true)
    expect(tool.getState().first.id).toBe('a-side')
  })

  it('keeps the popup and selected ports through a same-design save acknowledgement and refreshes its preview token', async () => {
    const { api, store, setRevision, design } = setup()
    await tool.activate(); await choosePair()
    setRevision(8)
    api.getClusterJoinSites.mockResolvedValue({ ...catalog(), revision: 8 })
    api.previewClusterJoin.mockResolvedValue(validPreview({ revision: 8, preview_token: 'after-save' }))
    store.setState({ currentDesign: { ...JSON.parse(JSON.stringify(design)), metadata: { identity_last_known_path: 'new-part.nadoc' }, feature_log: [{ id: 'metadata-history' }] } })
    expect(tool.isActive()).toBe(true)
    expect(tool.getState().first.id).toBe('a-side')
    expect(tool.getState().second.id).toBe('b-end')
    expect(document.querySelector('#cluster-join-panel').style.display).not.toBe('none')
    await vi.advanceTimersByTimeAsync(130)
    expect(tool.getState().preview.preview_token).toBe('after-save')
    expect(api.applyClusterJoin).not.toHaveBeenCalled()
    await tool.apply()
    expect(api.applyClusterJoin).toHaveBeenCalledWith(expect.objectContaining({ preview_token: 'after-save', expected_revision: 8 }))
  })

  it.each(['reset', 'escape'])('does not restore cancelled picks after a metadata refresh (%s)', async action => {
    const { api, store, setRevision, design } = setup()
    await tool.activate(); await choosePair()
    const fresh = deferred()
    api.getClusterJoinSites.mockReturnValue(fresh.promise)
    setRevision(8)
    store.setState({ currentDesign: { ...design, metadata: { identity_confirmed_at: 'saved' } } })
    expect(tool.getState().loading).toBe(true)
    if (action === 'reset') tool.reset()
    else window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    expect(tool.getState().second).toBeNull()
    fresh.resolve({ ...catalog(), revision: 8 })
    await vi.advanceTimersByTimeAsync(130)
    expect(tool.getState().first?.id ?? null).toBe(action === 'reset' ? null : 'a-side')
    expect(tool.getState().second).toBeNull()
    expect(tool.getState().preview).toBeNull()
    expect(api.previewClusterJoin).toHaveBeenCalledOnce()
    expect(tool.isActive()).toBe(true)
  })

  it('deactivates for an actual native edit within the same document', async () => {
    const { store, design } = setup()
    await tool.activate(); await choosePair()
    store.setState({ currentDesign: { ...design, helices: [...design.helices, { id: 'new' }] } })
    expect(tool.isActive()).toBe(false)
    expect(await tool.apply()).toBe(false)
  })

  it('cannot reactivate from a retired asynchronous tool-start callback', async () => {
    const starting = deferred()
    const { api } = setup({ onActivate: () => starting.promise })
    const activation = tool.activate()
    tool.deactivate()
    starting.resolve(true)
    expect(await activation).toBe(false)
    expect(api.getClusterJoinSites).not.toHaveBeenCalled()
    expect(tool.isActive()).toBe(false)
  })

  it('reveals only nearby visible sites and lets actual mouse picks select them', async () => {
    const { canvas } = setup({ isSiteVisible: site => site.id !== 'a-end' })
    await tool.activate()
    const projected = tool.testApi.getSiteScreenPositions().find(site => site.id === 'a-side')
    const event = type => {
      const e = new MouseEvent(type, { bubbles: true, cancelable: true, clientX: projected.x, clientY: projected.y, button: 0 })
      Object.defineProperty(e, 'pointerId', { value: 1 }); return e
    }
    canvas.dispatchEvent(event('pointermove'))
    expect(tool.getState().hoveredSiteId).toBe('a-side')
    expect(tool.getState().visibleSiteIds).not.toContain('a-end')
    canvas.dispatchEvent(event('pointerdown')); canvas.dispatchEvent(event('pointerup'))
    expect(tool.getState().first.id).toBe('a-side')
    expect(tool.testApi.getSiteScreenPositions().every(site => site.cluster_id === 'B')).toBe(true)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    expect(tool.getState().first).toBe(null)
    expect(tool.isActive()).toBe(true)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))
    expect(tool.isActive()).toBe(false)
  })

  it('preserves an actual click when a metadata revision advances between hover and pointerdown', async () => {
    const { canvas, api, setRevision } = setup()
    await tool.activate()
    const point = tool.testApi.getSiteScreenPositions().find(site => site.id === 'a-side')
    const event = type => {
      const e = new MouseEvent(type, { bubbles: true, cancelable: true, clientX: point.x, clientY: point.y, button: 0 })
      Object.defineProperty(e, 'pointerId', { value: 1 }); return e
    }
    canvas.dispatchEvent(event('pointermove'))
    expect(tool.getState().hoveredSiteId).toBe('a-side')
    const fresh = deferred()
    api.getClusterJoinSites.mockReturnValue(fresh.promise)
    setRevision(8)
    canvas.dispatchEvent(event('pointerdown')); canvas.dispatchEvent(event('pointerup'))
    expect(tool.getState().first).toBeNull()
    expect(tool.getState().loading).toBe(true)
    fresh.resolve({ ...catalog(), revision: 8 })
    await vi.advanceTimersByTimeAsync(0)
    expect(tool.getState().first.id).toBe('a-side')
    expect(tool.getState().revision).toBe(8)
    expect(api.applyClusterJoin).not.toHaveBeenCalled()
  })

  it('does not sync an apply result into a different document', async () => {
    const { api, onApplied, store, setDocumentToken } = setup()
    const request = deferred()
    await tool.activate(); await choosePair()
    api.applyClusterJoin.mockReturnValue(request.promise)
    const applying = tool.apply()
    setDocumentToken('doc-B'); store.setState({ currentDesign: { id: 'part' } })
    request.resolve({ design: { id: 'part' }, revision: 8 })
    expect(await applying).toBe(false)
    expect(onApplied).not.toHaveBeenCalled()
  })
})

describe('Join screen projection', () => {
  it('excludes hidden sites, positions behind the camera and offscreen markers', () => {
    const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100)
    camera.position.set(0, 0, 20); camera.lookAt(0, 0, 0); camera.updateMatrixWorld()
    const points = [port('front', 'A', [0, 0, 0]), port('rear', 'B', [0, 0, 30]), port('offscreen', 'C', [100, 0, 0]), port('hidden', 'D', [0, 1, 0])]
    const result = nearbyJoinSites(points, { camera, rect: { left: 0, top: 0, width: 400, height: 400 }, clientX: 200, clientY: 200, isVisible: site => site.id !== 'hidden' })
    expect(result.map(item => item.site.id)).toEqual(['front'])
  })
})

describe('clearable selections and free movement', () => {
  it('clears either field independently and invalidates an in-flight preview', async () => {
    const { api } = setup()
    await tool.activate(); await choosePair()
    const pending = deferred(); api.previewClusterJoin.mockReturnValueOnce(pending.promise)
    tool.updateParameters({ gap_nm: 2 }); await vi.advanceTimersByTimeAsync(130)
    document.querySelector('[data-join-clear=first]').click()
    expect(tool.getState().first).toBeNull()
    expect(tool.getState().second.id).toBe('b-end')
    pending.resolve(validPreview()); await vi.advanceTimersByTimeAsync(130)
    expect(tool.getState().preview).toBeNull()
    expect(await tool.apply()).toBe(false)
    tool.testApi.pickSite('a-side'); await vi.advanceTimersByTimeAsync(130)
    expect(tool.getState().preview.valid).toBe(true)
    document.querySelector('[data-join-clear=second]').click()
    expect(tool.getState().first.id).toBe('a-side')
    expect(tool.getState().second).toBeNull()
  })

  it('previews the exact free pose, retires stale replies and commits once', async () => {
    const { api, store, design, scene } = setup()
    api.previewClusterJoin.mockResolvedValue(validPreview({ mode: 'free', connection_count: 3 }))
    await tool.activate()
    document.querySelector('[data-join-free]').click()
    expect(tool.testApi.pickCluster('B')).toBe(true)
    expect(scene.getObjectByName('join-movement-gizmo')).toBeTruthy()
    const pose = { world_translation: [-14, 2, 0], world_rotation: [0, 0, 0, 1] }
    tool.testApi.setFreePose(pose); await vi.advanceTimersByTimeAsync(130)
    expect(api.previewClusterJoin).toHaveBeenLastCalledWith(expect.objectContaining({ mode: 'free', moving_cluster_id: 'B', fixed_cluster_id: null, ...pose }), expect.anything())
    expect(store.getState().currentDesign).toBe(design)
    expect(document.querySelector('[data-join-report]').textContent).toContain('3 connections')
    const pending = deferred(); api.previewClusterJoin.mockReturnValueOnce(pending.promise)
    tool.testApi.setFreePose({ ...pose, world_translation: [-12, 2, 0] }); await vi.advanceTimersByTimeAsync(130)
    tool.testApi.setFreePose(pose)
    pending.resolve(validPreview({ connection_count: 99 })); await vi.advanceTimersByTimeAsync(130)
    expect(tool.getState().preview.connection_count).toBe(3)
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true }))
    expect(tool.getState().movementMode).toBe('rotate')
    const first = tool.apply(); const duplicate = tool.apply(); await Promise.all([first, duplicate])
    expect(api.applyClusterJoin).toHaveBeenCalledOnce()
    expect(api.applyClusterJoin).toHaveBeenCalledWith(expect.objectContaining({ ...pose, mode: 'free', preview_token: 'token-1' }))
    expect(scene.getObjectByName('join-free-ghost').children).toHaveLength(0)
  })

  it('keeps a free pose through metadata refresh and cancels it without editing', async () => {
    const { store, design, api, setRevision, scene } = setup()
    await tool.activate(); tool.testApi.toggleFreeMovement(); tool.testApi.pickCluster('B')
    const pose = { world_translation: [-14, 2, 0], world_rotation: [0, 0, 0, 1] }
    tool.testApi.setFreePose(pose); await vi.advanceTimersByTimeAsync(130)
    setRevision(8); api.getClusterJoinSites.mockResolvedValue({ ...catalog(), revision: 8 })
    api.previewClusterJoin.mockResolvedValue(validPreview({ revision: 8 }))
    store.setState({ currentDesign: { ...design, metadata: { saved: true } } })
    await vi.advanceTimersByTimeAsync(130)
    expect(tool.getState().freePose).toEqual(pose)
    expect(api.previewClusterJoin).toHaveBeenLastCalledWith(expect.objectContaining({ ...pose, expected_revision: 8 }), expect.anything())
    document.querySelector('[data-join-clear=second]').click()
    expect(scene.getObjectByName('join-free-ghost').children).toHaveLength(0)
    expect(tool.getState().preview).toBeNull()
    tool.deactivate()
    expect(api.applyClusterJoin).not.toHaveBeenCalled()
    expect(store.getState().currentDesign.cluster_transforms).toEqual(design.cluster_transforms)
  })
})

it('shows saved unrouted joins after Apply and follows geometry, undo and document changes', () => {
  const { store, scene, design } = setup()
  const endpoint = (helix_id, bp_index) => ({ helix_id, bp_index, direction: 'FORWARD' })
  const constraint = { id: 'plan', first: { cluster_id: 'A', source: endpoint('a', 1), target: endpoint('a', 2) },
    second: { cluster_id: 'B', source: endpoint('b', 1), target: endpoint('b', 2) } }
  const geometry = ['a', 'b'].flatMap((h, i) => [1, 2].map(bp => ({ ...endpoint(h, bp), backbone_position: [i * 5, bp, 0] })))
  const saved = { ...design, cluster_join_constraints: [constraint] }
  store.setState({ currentDesign: saved, currentGeometry: geometry })
  const layer = scene.getObjectByName('cluster-join-constraints')
  expect(layer.children).toHaveLength(2)
  expect(tool.isActive()).toBe(false)
  expect(layer.children.every(line => line.material.isLineDashedMaterial)).toBe(true)
  store.setState({ currentGeometry: geometry.map(n => ({ ...n, backbone_position: n.backbone_position.map(v => v + 10) })) })
  expect(layer.children[0].geometry.attributes.position.getX(0)).toBe(10)
  store.setState({ currentDesign: design })
  expect(layer.children).toHaveLength(0)
  store.setState({ currentDesign: saved })
  expect(layer.children).toHaveLength(2)
  store.setState({ currentDesign: null })
  expect(layer.children).toHaveLength(0)
})

it('refreshes saved Join lines immediately from effective endpoint visibility without a server response', () => {
  const hidden = new Set()
  const key = endpoint => `${endpoint.helix_id}:${endpoint.bp_index}:${endpoint.direction}`
  const isSiteVisible = vi.fn(site => [site.from, site.to].every(endpoint => !hidden.has(key(endpoint))))
  const { store, scene, design, api } = setup({ isSiteVisible })
  const endpoint = (helix_id, bp_index) => ({ helix_id, bp_index, direction: 'FORWARD' })
  const constraint = { id: 'plan', first: { cluster_id: 'A', source: endpoint('a', 1), target: endpoint('a', 2) },
    second: { cluster_id: 'B', source: endpoint('b', 1), target: endpoint('b', 2) } }
  const geometry = ['a', 'b'].flatMap((h, i) => [1, 2].map(bp => ({ ...endpoint(h, bp), backbone_position: [i * 5, bp, 0] })))
  const saved = { ...design, cluster_join_constraints: [constraint] }
  store.setState({ currentDesign: saved, currentGeometry: geometry })
  const layer = scene.getObjectByName('cluster-join-constraints')
  expect(layer.children).toHaveLength(2)
  const lines = [...layer.children]
  const previous = lines.map(line => ({ line, geometry: line.geometry, material: line.material,
    disposeGeometry: vi.spyOn(line.geometry, 'dispose'), disposeMaterial: vi.spyOn(line.material, 'dispose') }))
  isSiteVisible.mockClear()
  hidden.add(key(constraint.first.source))
  tool.refreshVisibility()
  expect(layer.children).toEqual(lines)
  expect(lines.map(line => line.visible)).toEqual([false, true])
  expect(isSiteVisible).toHaveBeenCalledWith({ from: constraint.first.source, to: constraint.second.target })
  expect(isSiteVisible).toHaveBeenCalledWith({ from: constraint.second.source, to: constraint.first.target })
  for (const resource of previous) {
    expect(resource.line.geometry).toBe(resource.geometry)
    expect(resource.line.material).toBe(resource.material)
    expect(resource.disposeGeometry).not.toHaveBeenCalled()
    expect(resource.disposeMaterial).not.toHaveBeenCalled()
  }
  hidden.add(key(constraint.second.source)); tool.refreshVisibility()
  expect(lines.every(line => !line.visible)).toBe(true)
  hidden.clear(); tool.refreshVisibility()
  expect(layer.children).toEqual(lines)
  expect(lines.every(line => line.visible)).toBe(true)
  for (const resource of previous) {
    expect(resource.disposeGeometry).not.toHaveBeenCalled()
    expect(resource.disposeMaterial).not.toHaveBeenCalled()
  }
  expect(store.getState().currentDesign).toBe(saved)
  expect(store.getState().currentGeometry).toBe(geometry)
  expect(api.getClusterJoinSites).not.toHaveBeenCalled()
  expect(api.previewClusterJoin).not.toHaveBeenCalled()
  expect(api.applyClusterJoin).not.toHaveBeenCalled()
})

it('keeps placement-level saved Join hiding and makes visibility refresh inert after disposal', () => {
  const isSiteVisible = vi.fn(() => true)
  const { store, scene, design } = setup({ isSiteVisible })
  const endpoint = (helix_id, bp_index) => ({ helix_id, bp_index, direction: 'FORWARD' })
  const constraint = { id: 'plan', first: { cluster_id: 'A', source: endpoint('a', 1), target: endpoint('a', 2) },
    second: { cluster_id: 'B', source: endpoint('b', 1), target: endpoint('b', 2) } }
  const geometry = ['a', 'b'].flatMap((h, i) => [1, 2].map(bp => ({ ...endpoint(h, bp), backbone_position: [i * 5, bp, 0] })))
  store.setState({ currentDesign: { ...design, cluster_join_constraints: [constraint],
    visibility_state: { hidden_cluster_ids: ['A'] } }, currentGeometry: geometry })
  const layer = scene.getObjectByName('cluster-join-constraints')
  tool.refreshVisibility()
  expect(layer.children.filter(line => line.visible)).toHaveLength(0)
  isSiteVisible.mockClear()
  tool.dispose(); tool.refreshVisibility()
  expect(layer.children).toHaveLength(0)
  expect(scene.getObjectByName('cluster-join-constraints')).toBeUndefined()
  expect(isSiteVisible).not.toHaveBeenCalled()
})

it('stages side and end picks, exposes bp and quarter-turn API, and invalidates previews', async () => {
  let level = 'strand'
  const selectionManager = { getSelectionLevel: () => level, setSelectionLevel: vi.fn(value => { level = value }) }
  const setTemporaryCylinderHelices = vi.fn()
  const { api } = setup({ selectionManager, getHelixCtrl: () => ({setTemporaryCylinderHelices}) })
  api.getClusterJoinFaces = vi.fn(async () => ({ design_id: 'part', revision: 7, clusters: ['A', 'B'].map(id => ({
    cluster_id:id, name:id, eligible:true, min_bp:0, max_bp:95, midpoint_bp:47,
    faces:[{id:'row-',kind:'side',normal:[-1,0,0]},{id:'end',kind:'end',normal:[0,1,0]}],
  })) }))
  api.previewClusterJoinPlacement = vi.fn(async () => validPreview())
  api.getClusterJoinArrangements = vi.fn(async () => ({valid:true,design_id:'part',revision:7,
    arrangements:[{id:'one',label:'First',pairs:[]},{id:'two',label:'Second',pairs:[]}]}))
  await tool.activate(); tool.testApi.setMethod('end_to_side')
  expect(tool.getState().faceStage).toBe('side-cluster')
  expect(level).toBe('cluster')
  expect(tool.testApi.pickFace('A')).toBe(true)
  expect(setTemporaryCylinderHelices).toHaveBeenLastCalledWith(['a'])
  expect(level).toBe('default')
  expect(tool.testApi.pickFace('A','end')).toBe(false)
  expect(tool.testApi.pickFace('A','row-')).toBe(true)
  expect(level).toBe('cluster')
  expect(tool.testApi.pickFace('A')).toBe(false)
  expect(tool.testApi.pickFace('B')).toBe(true)
  expect(setTemporaryCylinderHelices).toHaveBeenLastCalledWith(['a', 'b'])
  expect(api.previewClusterJoin).not.toHaveBeenCalled()
  expect(tool.testApi.pickFace('B','end')).toBe(true)
  await vi.advanceTimersByTimeAsync(130)
  expect(api.previewClusterJoin).toHaveBeenCalledWith(expect.objectContaining({method:'end_to_side',side_face:'row-',end_face:'end',attachment_bp:47,quarter_turns:0}),expect.anything())
  document.querySelector('[data-turn="1"]').click()
  expect(await tool.apply()).toBe(false)
  await vi.advanceTimersByTimeAsync(130)
  expect(api.previewClusterJoin).toHaveBeenLastCalledWith(expect.objectContaining({quarter_turns:1}),expect.anything())
  tool.updateParameters({attachment_bp:40})
  await vi.advanceTimersByTimeAsync(130)
  expect(api.previewClusterJoinPlacement).not.toHaveBeenCalled()
  expect(api.previewClusterJoin).toHaveBeenLastCalledWith(expect.objectContaining({attachment_bp:40}),expect.anything())
  expect(tool.getState().arrangements).toHaveLength(2)
  expect(tool.getState().params.arrangement_id).toBe('one')
  tool.updateParameters({arrangement_id:'two'})
  expect(await tool.apply()).toBe(false)
  await vi.advanceTimersByTimeAsync(130)
  expect(api.previewClusterJoin).toHaveBeenLastCalledWith(expect.objectContaining({arrangement_id:'two',algorithm_version:5,intersection_angle_deg:90}),expect.anything())
  expect(tool.getState().arrangements.find(a=>a.id==='two').validation).toBe('fully checked')
  tool.testApi.selectFaceStage('side-face')
  expect(tool.getState().second).toBe(null)
  expect(tool.getState().first.face_id).toBeUndefined()
  expect(await tool.apply()).toBe(false)
  await tool.refreshSites()
  expect(tool.getState().faceStage).toBe('side-cluster')
  expect(tool.getState().first).toBe(null)
  tool.deactivate()
  expect(level).toBe('strand')
  expect(setTemporaryCylinderHelices).toHaveBeenLastCalledWith([])
})


it('rebuilds staged hull targets when native geometry arrives after activation', async () => {
  const {api,store,scene} = setup()
  const axes = store.getState().currentHelixAxes
  store.setState({currentHelixAxes:null})
  api.getClusterJoinFaces = vi.fn(async () => ({design_id:'part',revision:7,clusters:['A','B'].map(id => ({cluster_id:id,eligible:true,faces:[]}))}))
  await tool.activate(); tool.testApi.setMethod('end_to_side')
  expect(scene.getObjectByName('join-face-selector').children).toHaveLength(0)
  store.setState({currentHelixAxes:axes})
  expect(scene.getObjectByName('join-face-selector').children).toHaveLength(2)
})

it.each([false, true])('shows checked native Full DNA and fails closed if display is invalid (%s)', async broken => {
  const live = new THREE.Group()
  const {api,scene,store,design} = setup({getLiveRoot:()=>live})
  scene.add(live)
  api.getClusterJoinFaces = vi.fn(async () => ({ design_id:'part', revision:7,
    clusters:['A','B'].map(cluster_id => ({cluster_id,eligible:true,midpoint_bp:47,
      faces:[{id:'row-',kind:'side',normal:[-1,0,0]},{id:'end',kind:'end',normal:[0,1,0]}]})) }))
  const component = {component_kind:'corner-preview-dna',component_version:broken ? 99 : 1,
    nucleotides:[dnaRecord(0),dnaRecord(1)],helix_axes:[],seam_inserts:[],
    display_topology:{helices:[],strands:[{id:'s',strand_type:'scaffold',domains:[]}],crossovers:[],forced_ligations:[]}}
  const original = JSON.stringify(component)
  api.previewClusterJoin.mockResolvedValue(validPreview({native_preview:component}))
  await tool.activate(); tool.testApi.setMethod('end_to_side')
  for (const args of [['A'],['A','row-'],['B'],['B','end']]) tool.testApi.pickFace(...args)
  await vi.advanceTimersByTimeAsync(130)
  if (broken) {
    expect(await tool.apply()).toBe(false)
    expect(document.querySelector('[data-join-status]').textContent).toContain('Unsupported Corner preview')
    expect(live.visible).toBe(true)
  } else {
    const full = scene.getObjectByName('corner-full-preview')
    expect(full.getObjectByName('backboneSpheres').count).toBe(1)
    expect(full.getObjectByName('backboneCubes').count).toBe(1)
    expect(full.getObjectByName('baseSlabs').count).toBe(2)
    expect(full.getObjectByName('backboneSpheres').visible).toBe(true)
    expect(live.visible).toBe(false)
    const pending = deferred()
    api.previewClusterJoin.mockReturnValue(pending.promise)
    tool.updateParameters({attachment_bp:40})
    await vi.advanceTimersByTimeAsync(130)
    expect(await tool.apply()).toBe(false)
    tool.deactivate()
    expect(scene.getObjectByName('corner-full-preview')).toBeUndefined()
    expect(live.visible).toBe(true)
    pending.resolve(validPreview({native_preview:component}))
    await vi.advanceTimersByTimeAsync(1)
    expect(scene.getObjectByName('corner-full-preview')).toBeUndefined()
  }
  expect(store.getState().currentDesign).toBe(design)
  expect(JSON.stringify(component)).toBe(original)
})

it('blocks a known impossible depth before sending an arrangement or solve request',async()=>{
 const {api}=setup()
 api.getClusterJoinFaces=vi.fn(async()=>({design_id:'part',revision:7,clusters:['A','B'].map((id,index)=>{
  const offset=index*30
  return {cluster_id:id,eligible:true,min_bp:0,max_bp:95,midpoint_bp:47,
   display_frame:{axis:[0,0,1],row:[1,0,0],rise:.334,axes:Array.from({length:16},(_,i)=>({helix_id:id+i,
    start:[offset+2.25*(Math.floor(i/4)-1.5),2.25*(i%4-1.5),0],end:[offset+2.25*(Math.floor(i/4)-1.5),2.25*(i%4-1.5),32]}))},
   faces:[{id:'row-',kind:'side',normal:[-1,0,0],center:[offset-4.5,0,16]},
    {id:'end',kind:'end',normal:[0,0,1],center:[offset,0,32]}]}
 })}))
 api.getClusterJoinArrangements=vi.fn()
 await tool.activate();tool.testApi.setMethod('end_to_side')
 for(const args of [['A'],['A','row-'],['B'],['B','end']]) tool.testApi.pickFace(...args)
 tool.updateParameters({corner_depth:3})
 await vi.advanceTimersByTimeAsync(130)
 expect(document.querySelector('#join-corner-depth').max).toBe('2')
 expect(api.getClusterJoinArrangements).not.toHaveBeenCalled()
 expect(api.previewClusterJoin).not.toHaveBeenCalled()
 expect(await tool.apply()).toBe(false)
 expect(tool.getState().status).toContain('Maximum corner depth')
})

it.each(['success', 'request failure', 'refresh failure', 'document switch'])('releases deferred scene drawing after Apply: %s', async outcome => {
  const release = vi.fn(), deferSceneDraws = vi.fn(() => release)
  const { api, onApplied, setDocumentToken } = setup({ deferSceneDraws })
  await tool.activate(); await choosePair()
  if (outcome === 'request failure') api.applyClusterJoin.mockRejectedValueOnce(new Error('offline'))
  if (outcome === 'refresh failure') onApplied.mockRejectedValueOnce(new Error('refresh failed'))
  if (outcome === 'document switch') api.applyClusterJoin.mockImplementationOnce(async () => { setDocumentToken('another'); return {} })
  await tool.apply()
  expect(deferSceneDraws).toHaveBeenCalledTimes(1)
  expect(release).toHaveBeenCalledTimes(1)
})

it('shows native direction verdicts before the solve timer and retires an older pending solve',async()=>{
  const {api}=setup()
  const axes=(offset,stem)=>Array.from({length:4},(_,i)=>({helix_id:`${offset}-${i}`,
    start:[offset+2.25*(Math.floor(i/2)-.5),2.25*(i%2-.5),0],
    end:[offset+2.25*(Math.floor(i/2)-.5),2.25*(i%2-.5),32],
    scaffold_direction:stem && i<2?'REVERSE':'FORWARD'}))
  const rails=[
    [-1,true,'REVERSE','FORWARD'],[1,true,'FORWARD','REVERSE'],
    [-1,false,'FORWARD','REVERSE'],[1,false,'REVERSE','FORWARD'],
  ].map(([side,stem_high,f,r])=>({side,stem_high,connections:[{host_direction:'FORWARD',stem_direction:f},{host_direction:'REVERSE',stem_direction:r}]}))
  api.getClusterJoinFaces=vi.fn(async()=>({design_id:'part',revision:7,direction_rules:{version:1,rails},clusters:[0,30].map((offset,i)=>({
    cluster_id:i?'B':'A',name:i?'Stem':'Crossbar',eligible:true,min_bp:0,max_bp:100,midpoint_bp:50,
    display_frame:{axis:[0,0,1],row:[1,0,0],rise:.32,axes:axes(offset,!!i)},
    faces:[{id:'row-',kind:'side',normal:[-1,0,0],center:[offset-2.25,0,16]},{id:'end',kind:'end',normal:[0,0,1],center:[offset,0,32]}],
  }))}))
  const pending=deferred();api.previewClusterJoin.mockImplementation(()=>pending.promise)
  await tool.activate();tool.testApi.setMethod('end_to_side')
  tool.testApi.pickFace('A');tool.testApi.pickFace('A','row-');tool.testApi.pickFace('B');tool.testApi.pickFace('B','end')
  expect(tool.getState().compatibility.state).toBe('compatible')
  expect(document.querySelector('[data-join-compatibility]').textContent).toContain('Direction compatible')
  expect(api.previewClusterJoin).not.toHaveBeenCalled()
  await vi.advanceTimersByTimeAsync(130)
  expect(api.previewClusterJoin).toHaveBeenCalledTimes(1)
  tool.updateParameters({quarter_turns:2})
  expect(tool.getState().compatibility.state).toBe('incompatible')
  expect(document.querySelector('[data-join-compatibility]').hidden).toBe(false)
  expect(document.querySelector('[data-join-compatibility]').textContent).toContain('Direction incompatible')
  await vi.advanceTimersByTimeAsync(500)
  expect(api.previewClusterJoin).toHaveBeenCalledTimes(1)
  pending.resolve(validPreview());await Promise.resolve();await Promise.resolve()
  expect(tool.getState().compatibility.state).toBe('incompatible')
  expect(tool.getState().preview).toBeNull()
  expect(await tool.apply()).toBe(false)
})

it('defaults Phase-Aware Join to full depth and applies the revised residual preview', async () => {
  const { api, design, setRevision } = setup()
  api.getClusterJoinFaces = vi.fn(async () => ({ design_id: 'part', revision: 7, phase_join: true, clusters: ['A', 'B'].map(id => ({
    cluster_id: id, name: id, eligible: true, lattice_type: 'SQUARE', min_bp: 0, max_bp: 128, midpoint_bp: 64,
    faces: [{ id: 'row+', kind: 'side', normal: [0, 1, 0] }, { id: 'start', kind: 'end', normal: [0, 0, -1] }],
  })) }))
  api.getClusterJoinArrangements = vi.fn()
  await tool.activate()
  expect(tool.testApi.setMethod('phase_join')).toBe(true)
  expect(tool.getState().method).toBe('phase_join')
  expect(tool.testApi.setMethod('end_to_side')).toBe(true)
  expect(tool.getState().params.corner_depth).toBe(1)
  expect(tool.testApi.setMethod('phase_join')).toBe(true)
  for (const [id, face] of [['A', 'row+'], ['B', 'start']]) {
    expect(tool.testApi.pickFace(id)).toBe(true)
    expect(tool.testApi.pickFace(id, face)).toBe(true)
  }
  await vi.advanceTimersByTimeAsync(150)
  expect(api.getClusterJoinArrangements).not.toHaveBeenCalled()
  const expected = { method: 'phase_join', fixed_cluster_id: 'A', moving_cluster_id: 'B',
    side_face: 'row+', end_face: 'start', attachment_bp: 64, corner_depth: 4,
    intersection_angle_deg: 90, expected_design_id: 'part', expected_revision: 7 }
  expect(api.previewClusterJoin).toHaveBeenCalledWith(expected, expect.anything())
  expect(document.querySelector('#join-method').value).toBe('phase_join')
  const depth = document.querySelector('#join-corner-depth')
  expect(depth.disabled).toBe(false)
  expect(depth.max).toBe('4')
  tool.testApi.updateParameters({ corner_depth: 0 })
  await vi.advanceTimersByTimeAsync(150)
  expect(api.previewClusterJoin).toHaveBeenCalledTimes(1)
  expect(document.querySelector('#join-intersection-angle').disabled).toBe(false)
  expect(document.querySelector('[data-arrangement-row]').hidden).toBe(true)
  tool.testApi.updateParameters({ attachment_bp: 65, corner_depth: 2, intersection_angle_deg:104.73 })
  expect(document.querySelector('[data-join-apply]').disabled).toBe(true)
  await vi.advanceTimersByTimeAsync(150)
  let stream
  const refresh = vi.fn(), response = deferred()
  const sync = initPartSync({
    EventSourceClass: class { constructor() { stream = this } close() {} },
    getDocId, getDesignId: () => design.id, getRevision: api.currentRevisionWatermark, refresh,
  })
  try {
    api.applyClusterJoin.mockReturnValueOnce(response.promise)
    const pending = tool.testApi.apply()
    stream.onmessage({ data: JSON.stringify({ design_id: design.id, revision: 8, owner_id: 'server' }) })
    await vi.advanceTimersByTimeAsync(500)
    expect(refresh).not.toHaveBeenCalled()
    setRevision(8)
    response.resolve({ design: { ...design }, revision: 8 })
    expect(await pending).toBe(true)
    await vi.advanceTimersByTimeAsync(1)
    expect(refresh).not.toHaveBeenCalled()
  } finally { sync.dispose() }
  expect(api.applyClusterJoin).toHaveBeenCalledWith({ ...expected, attachment_bp: 65, corner_depth: 2, intersection_angle_deg:104.73, preview_token: 'token-1' })
})

it('tracks the selected side-face pivot and removes it when picks are reset', async () => {
  const frames = new Set()
  const { api } = setup({addFrameCallback: f => frames.add(f), removeFrameCallback: f => frames.delete(f)})
  api.getClusterJoinFaces = vi.fn(async () => ({ design_id:'part', revision:7, phase_join:true,
    clusters:['A','B'].map(id=>({cluster_id:id,eligible:true,name:id,min_bp:10,max_bp:110,midpoint_bp:60,
      display_frame:{axis:[1,0,0], row:[0,1,0], rise:.32,axes:Array.from({length:8},(_,i)=>({start:[0,2*i,0]}))},
      faces:[{id:'row+',kind:'side',normal:[0,1,0],center:[0,5,0]},{id:'start',kind:'end',normal:[-1,0,0],center:[0,0,0]}]}))}))
  await tool.activate()
  tool.testApi.setMethod('phase_join')
  for (const [id,face] of [['A','row+'],['B','start']]) {
    tool.testApi.pickFace(id)
    tool.testApi.pickFace(id,face)
  }
  const layer = document.querySelector('.join-pivot')
  expect(layer.textContent).toContain('Beam pivot · 60 bp · 90°')
  function projectedX() {
    const live = document.querySelector('.join-pivot')
    Object.defineProperties(live,{clientWidth:{value:800,configurable:true},clientHeight:{value:600,configurable:true}})
    frames.forEach(f=>f())
    return Number(live.querySelector('circle').getAttribute('cx'))
  }
  expect(projectedX()).toBeCloseTo(400)
  tool.testApi.updateParameters({attachment_bp:70})
  expect(projectedX()).toBeGreaterThan(400)
  expect(frames.size).toBe(1)
  document.querySelector('[data-join-reset]').click()
  expect(document.querySelector('.join-pivot')).toBeNull()
  expect(frames.size).toBe(0)
})

it('blocks incompatible stem rolls at the pivot and restores the selected roll after correction', async () => {
  const {api} = setup({addFrameCallback:vi.fn(), removeFrameCallback:vi.fn()})
  const axes = Array.from({length:16},(_,i)=>{
    const x=2.25*(i%4), y=2.25*Math.floor(i/4)
    return {helix_id:'h'+i,start:[x,y,0],end:[x,y,32]}
  })
  api.getClusterJoinFaces = vi.fn(async()=>({design_id:'part',revision:7,phase_join:true,
    clusters:['A','B'].map(id=>({cluster_id:id,eligible:true,name:id,min_bp:0,max_bp:100,midpoint_bp:50,
      display_frame:{axis:[0,0,1],row:[0,1,0],rise:.32,axes},
      faces:[{id:'row+',kind:'side',normal:[0,1,0],center:[0,7,16]},
        {id:'start',kind:'end',normal:[0,0,-1],center:[0,0,0]}]}))}))
  await tool.activate()
  tool.testApi.setMethod('phase_join')
  for (const [id,face] of [['A','row+'],['B','start']]) {
    tool.testApi.pickFace(id)
    tool.testApi.pickFace(id,face)
  }
  expect(document.querySelector('#join-corner-depth').value).toBe('2')
  expect(document.querySelector('[data-auto-roll]').getAttribute('aria-pressed')).toBe('true')
  api.previewClusterJoin.mockResolvedValueOnce({valid:false,design_id:'part',revision:7,errors:['Direction mismatch'],
    compatibility:{state:'incompatible',kind:'direction',pairs:[{host:'a',stem:'b'}],roll_deg:90}})
  document.querySelector('[data-turn="1"]').click()
  await vi.advanceTimersByTimeAsync(150)
  expect(api.previewClusterJoin).toHaveBeenLastCalledWith(expect.objectContaining({quarter_turns:1}),expect.anything())
  expect(document.querySelector('.join-direction-error')?.textContent).toContain('5′–5′ / 3′–3′')
  expect(await tool.apply()).toBe(false)
  document.querySelector('[data-turn="2"]').click()
  expect(document.querySelector('.join-direction-error')).toBeNull()
  await vi.advanceTimersByTimeAsync(150)
  expect(await tool.apply()).toBe(true)
  expect(api.applyClusterJoin).toHaveBeenCalledWith(expect.objectContaining({quarter_turns:2,corner_depth:2}))
})

it('coalesces Phase-Aware slider fits and commits only the settled result', async () => {
  const { api } = setup()
  api.getClusterJoinFaces = vi.fn(async () => ({design_id:'part', revision:7, phase_join:true,
    clusters:['A','B'].map(cluster_id => ({cluster_id, name:cluster_id, eligible:true,
      lattice_type:'SQUARE', min_bp:0,max_bp:128,midpoint_bp:64,
      faces:[{id:'row+',kind:'side',normal:[0,1,0]}, {id:'start',kind:'end',normal:[0,0,-1]}]}))}))
  await tool.activate()
  tool.testApi.setMethod('phase_join')
  for (const [id,face] of [['A','row+'],['B','start']]) {
    tool.testApi.pickFace(id); tool.testApi.pickFace(id,face)
  }
  await vi.advanceTimersByTimeAsync(150)
  const slider = document.querySelector('#join-angle-slider')
  function drag(value) { slider.value = String(value); slider.dispatchEvent(new Event('input')) }
  const first = deferred(), late = deferred()
  api.previewClusterJoin.mockClear().mockReturnValueOnce(first.promise).mockReturnValueOnce(late.promise)
  drag(81)
  await vi.advanceTimersByTimeAsync(1)
  expect(api.previewClusterJoin.mock.calls[0][0]).toMatchObject({drag_preview:true,intersection_angle_deg:81})
  drag(82); drag(83)
  await vi.advanceTimersByTimeAsync(20)
  expect(api.previewClusterJoin).toHaveBeenCalledTimes(1)
  first.resolve(validPreview())
  await vi.advanceTimersByTimeAsync(1)
  expect(api.previewClusterJoin.mock.calls[1][0]).toMatchObject({drag_preview:true,intersection_angle_deg:83})
  expect(await tool.testApi.apply()).toBe(false)
  slider.dispatchEvent(new Event('change'))
  await vi.advanceTimersByTimeAsync(1)
  expect(api.previewClusterJoin.mock.calls[2][0].drag_preview).toBeUndefined()
  late.resolve(validPreview({preview_token:'obsolete'}))
  await vi.advanceTimersByTimeAsync(210)
  expect(tool.getState().preview.preview_token).toBe('token-1')
  expect(api.previewClusterJoin).toHaveBeenCalledTimes(3)
  drag(85)
  await vi.advanceTimersByTimeAsync(95)
  expect(await tool.testApi.apply()).toBe(false)
  await vi.advanceTimersByTimeAsync(100)
  expect(api.previewClusterJoin).toHaveBeenCalledTimes(5)
  expect(api.previewClusterJoin.mock.calls[4][0].drag_preview).toBeUndefined()
  expect(document.querySelector('[data-join-apply]').disabled).toBe(false)
  drag(86); tool.testApi.reset()
  await vi.advanceTimersByTimeAsync(240)
  expect(api.previewClusterJoin).toHaveBeenCalledTimes(6)
  expect(api.previewClusterJoin.mock.calls[5][1].signal.aborted).toBe(true)
})
