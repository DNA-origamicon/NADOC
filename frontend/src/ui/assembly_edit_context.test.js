import { describe, it, expect } from 'vitest'
import * as THREE from 'three'
import { contextFrame, transformContextView } from './assembly_edit_context.js'

describe('assembly edit context coordinates', () => {
  it('preserves the camera relative to a rotated and translated selected instance', () => {
    const values = [0,-1,0,10, 1,0,0,20, 0,0,1,30, 0,0,0,1]
    const frame = contextFrame(values)
    const view = { position: [10,22,35], target: [10,20,30], up: [0,1,0], zoom: 2 }
    const local = transformContextView(view, frame.clone().invert())
    expect(local.position).toEqual([2,0,5])
    expect(local.target).toEqual([0,0,0])
    expect(local.up).toEqual([1,0,0])
    expect(transformContextView(local, frame)).toEqual(view)
    expect(new THREE.Vector3().applyMatrix4(frame).toArray()).toEqual([10,20,30])
  })
  it('refuses a singular anchor instead of corrupting edit coordinates', () => {
    expect(() => contextFrame(Array(16).fill(0))).toThrow('singular')
  })
})

// Navigation and requests are injected/mocked; verify source ownership through
// observable effects, including failed saves and the normal Save shortcut.
import { vi, beforeEach, afterEach } from 'vitest'
import { initAssemblyEditContext } from './assembly_edit_context.js'
import { createMockStore } from '../test-helpers/mock_store.js'

beforeEach(() => { history.replaceState({}, '', '/'); document.body.innerHTML = '<span id="mode-indicator"></span>' })
afterEach(() => vi.unstubAllGlobals())

function factory(extra = {}) {
  const store = createMockStore({ assemblyActive: true })
  const navigate = vi.fn(), showToast = vi.fn(), stopPlayback = vi.fn()
  const camera = new THREE.PerspectiveCamera(), controls = { target: new THREE.Vector3(), update: vi.fn() }
  const controller = initAssemblyEditContext({ store, api: {}, scene: new THREE.Scene(), camera, controls,
    navigate, showToast, stopPlayback, getAssemblyPath: () => 'assembly.nass',
    revealPart: vi.fn(), setName: vi.fn(), setPartEditContext: vi.fn(), ...extra })
  return { controller, navigate, showToast, stopPlayback, store }
}
it('hands off in place, retaining the assembly and compact controls', async () => {
  const transform = { values: new THREE.Matrix4().identity().toArray() }
  const session = { part_name: 'Part', context: { assembly_name: 'Assembly', instance_name: 'Instance' }, target_ids: ['instance'], view: { position: [0,0,10], target: [0,0,0], up: [0,1,0] } }
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, json: async () => ({ doc_id: 'part-draft', session, design: { id: 'part' }, revision: 1 }) })))
  const assemblyRenderer = { getInstanceBackboneEntries: () => ({ nucleotides: [{}], helixAxes: {} }), beginEditContext: vi.fn(), setContextOpacity: vi.fn(), endEditContext: vi.fn(), dispose: vi.fn() }
  const api = { switchContextDocument: vi.fn(), _syncFromDesignResponse: vi.fn() }
  const exitAssembly = vi.fn()
  const f = factory({ assemblyRenderer, api, exitAssembly })
  await f.controller.enter({ id: 'instance', transform })
  expect(f.navigate).not.toHaveBeenCalled()
  expect(api.switchContextDocument).toHaveBeenCalledWith('part-draft')
  expect(assemblyRenderer.beginEditContext).toHaveBeenCalledOnce()
  expect(exitAssembly).toHaveBeenCalledOnce()
  const banner = document.getElementById('assembly-edit-context-banner')
  expect(banner.textContent).toContain('Editing part: Part')
  expect([...banner.querySelectorAll('button')].map(b => b.textContent)).toEqual(['Save & return', 'Discard'])
  expect(banner.textContent).not.toContain('Measure context')
  expect(banner.querySelector('input').getAttribute('aria-label')).toBe('Assembly opacity')
  f.controller.dispose()
})
it('keeps the assembly open on a source revision conflict', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, json: async () => ({ detail: 'Source changed' }) })))
  const f = factory()
  await f.controller.enter({ id: 'instance' })
  expect(f.navigate).not.toHaveBeenCalled()
  expect(f.showToast).toHaveBeenCalledWith('Source changed', { severity: 'error' })
  f.controller.dispose()
})
it('refuses to switch documents while an editing operation is active', async () => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch)
  const f = factory(); f.store.setState({ busy: true })
  await f.controller.enter({ id: 'instance' })
  expect(fetch).not.toHaveBeenCalled()
  expect(f.navigate).not.toHaveBeenCalled()
  f.controller.dispose()
})


it('recovers an expired context as a separate part with no source save relationship', async () => {
  history.replaceState({}, '', '/?doc=retained-draft&edit-context=1&assembly-doc=assembly')
  const fetch = vi.fn(async (_, options) => options.method === 'GET'
    ? { ok: false, json: async () => ({ detail: 'Context expired' }) }
    : { ok: true, json: async () => ({ recovered: true }) })
  vi.stubGlobal('fetch', fetch)
  const api = { getDesign: vi.fn(async () => ({ design: { metadata: { name: 'Retained' } } })), getGeometry: vi.fn() }
  const setPartEditContext = vi.fn(), setName = vi.fn()
  const log = vi.spyOn(console, 'error').mockImplementation(() => {})
  const f = factory({ api, setPartEditContext, setName })
  try {
    expect(await f.controller.boot()).toBe(true)
    const recovery = document.getElementById('assembly-context-recovery')
    expect(recovery.textContent).toContain('Context expired')
    await recovery.querySelector('button').onclick()
    expect(fetch.mock.calls[1][0]).toBe('/api/design/assembly-context/recover')
    expect(setPartEditContext).toHaveBeenCalledWith(null)
    expect(setName).toHaveBeenCalledWith('Retained')
    expect(location.search).not.toContain('edit-context')
    expect(document.getElementById('assembly-context-recovery')).toBeNull()
  } finally { log.mockRestore(); f.controller.dispose() }
})

it('restores the original document and file scope when handoff fails', async () => {
  const session = { part_name: 'Part', view: {} }
  const fetch = vi.fn(async () => ({ ok: true, json: async () => ({ doc_id: 'failed-draft', session }) }))
  vi.stubGlobal('fetch', fetch)
  const assemblyRenderer = { getInstanceBackboneEntries: () => ({ nucleotides: [{}] }), endEditContext: vi.fn() }
  const api = { switchContextDocument: vi.fn(), _syncFromDesignResponse: vi.fn().mockRejectedValue(new Error('Display failed')) }
  const enterAssembly = vi.fn(), setWorkspacePath = vi.fn()
  const f = factory({ api, assemblyRenderer, enterAssembly, getWorkspacePath: () => 'prior.nadoc', setWorkspacePath })
  const prior = { id: 'prior' }; f.store.setState({ currentDesign: prior })
  await f.controller.enter({ id: 'instance', transform: { values: new THREE.Matrix4().toArray() } })
  expect(api.switchContextDocument).toHaveBeenCalledTimes(2)
  expect(f.store.getState().currentDesign).toBe(prior)
  expect(f.store.getState().assemblyEditContext).toBe(false)
  expect(setWorkspacePath).toHaveBeenLastCalledWith('prior.nadoc')
  expect(enterAssembly).toHaveBeenCalledOnce()
  expect(fetch.mock.calls.at(-1)[0]).toBe('/api/design/assembly-context/discard')
  expect(document.getElementById('assembly-edit-context-banner')).toBeNull()
  f.controller.dispose()
})

it('replaces an expired context URL with its original assembly without touching the draft', async () => {
  history.replaceState({}, '', '/?doc=old-draft&edit-context=1&assembly-doc=original')
  const fetch = vi.fn(async () => ({ ok: false, status: 409, json: async () => ({ detail: 'Session expired' }) }))
  vi.stubGlobal('fetch', fetch)
  const replaceLocation = vi.fn()
  const f = factory({ replaceLocation })
  expect(await f.controller.boot()).toBe(true)
  expect(replaceLocation).toHaveBeenCalledWith('/?doc=original&context-draft=old-draft')
  expect(fetch).toHaveBeenCalledTimes(1)
  expect(document.getElementById('assembly-context-recovery')).toBeNull()
  f.controller.dispose()
})
it('keeps recovery available when the user explicitly opens an expired draft', async () => {
  history.replaceState({}, '', '/?doc=old-draft&edit-context=1&assembly-doc=original&recover-draft=1')
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 409, json: async () => ({ detail: 'Session expired' }) })))
  const replaceLocation = vi.fn(), log = vi.spyOn(console, 'error').mockImplementation(() => {})
  const f = factory({ replaceLocation })
  try {
    await f.controller.boot()
    expect(replaceLocation).not.toHaveBeenCalled()
    expect(document.getElementById('assembly-context-recovery')).not.toBeNull()
  } finally { log.mockRestore(); f.controller.dispose() }
})
it('cleans the restored assembly URL and offers optional draft recovery', async () => {
  history.replaceState({}, '', '/?doc=original&context-draft=old-draft')
  const f = factory()
  expect(await f.controller.boot()).toBe(false)
  expect(location.search).not.toContain('context-draft')
  const options = f.showToast.mock.calls[0][1]
  expect(options.action.label).toBe('Open draft')
  options.action.onClick()
  expect(f.navigate.mock.calls[0][0]).toContain('doc=old-draft&edit-context=1')
  expect(f.navigate.mock.calls[0][0]).toContain('recover-draft=1')
  f.controller.dispose()
})
