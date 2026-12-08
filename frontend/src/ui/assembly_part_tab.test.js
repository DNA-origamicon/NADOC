import { afterEach, expect, it, vi } from 'vitest'
import { openAssemblyPartTab, bootAssemblyPartTab } from './assembly_part_tab.js'
vi.mock('../shared/doc_id.js', () => ({ getDocId: () => 'parent & assembly' }))
afterEach(() => { vi.restoreAllMocks(); document.body.innerHTML = ''; history.replaceState({}, '', '/') })
it('opens a named isolated tab tied to the parent assembly and selected occurrence', () => {
  const open = vi.spyOn(window, 'open').mockImplementation(() => null)
  openAssemblyPartTab({ id: 'part/one' })
  const [url, target] = open.mock.calls[0]
  const q = new URL(url, location.origin).searchParams
  expect(q.get('doc')).toBe('pe-parent & assembly-part/one')
  expect(q.get('assembly-doc')).toBe('parent & assembly')
  expect(q.get('part-instance')).toBe('part/one')
  expect(target).toBe('nadoc-part-parent & assembly-part/one')
})
function fixture() {
  history.replaceState({}, '', '/?doc=child&part-instance=i&assembly-doc=parent')
  document.body.innerHTML = '<div id="mode-indicator"></div><div id="welcome-screen" class="hidden"></div>'
  const design = { id: 'source', metadata: { name: 'Source' }, feature_log: [{ id: 'native-command' }] }
  const deps = { storage: { get: vi.fn(async () => null), change: vi.fn() }, api: { _request: vi.fn(async () => ({ design, instance_name: 'Occurrence' })), importDesign: vi.fn(async () => ({})), setPersistedMode: vi.fn(), getPersistedAssembly: vi.fn(), importAssembly: vi.fn(async () => ({})) }, resetPart: vi.fn(), setPartEditContext: vi.fn(), setName: vi.fn(), revealPart: vi.fn(), fit: vi.fn(), showToast: vi.fn() }
  return { design, deps }
}
it('loads the complete source without renaming it and restores standalone save routing', async () => {
  const { design, deps } = fixture()
  await bootAssemblyPartTab(deps)
  expect(deps.api._request).toHaveBeenCalledWith('GET', '/assembly/instances/i/design', undefined, { docId: 'parent', suppressBusy: true })
  expect(JSON.parse(deps.api.importDesign.mock.calls[0][0])).toEqual(design)
  expect(deps.setPartEditContext).toHaveBeenCalledWith(expect.objectContaining({ instanceId: 'i', assemblyDoc: 'parent', name: 'Occurrence', saveDraft: expect.any(Function) }))
  expect(deps.revealPart).toHaveBeenCalledOnce()
  expect(deps.showToast).not.toHaveBeenCalled()
})
it('restores only the parent assembly cache when the server session was lost', async () => {
  const { deps } = fixture()
  history.replaceState({}, '', '/?doc=child&part-instance=i&assembly-doc=__default__')
  deps.api._request.mockResolvedValueOnce(null)
  deps.api.getPersistedAssembly.mockReturnValue({ id: 'parent' })
  await bootAssemblyPartTab(deps)
  expect(deps.api.getPersistedAssembly).toHaveBeenCalledWith(null)
  expect(deps.api.importAssembly).toHaveBeenCalledWith('{"id":"parent"}', { docId: null })
  expect(deps.setPartEditContext).toHaveBeenCalledWith(expect.objectContaining({ assemblyDoc: null }))
})
it('does not install save routing when loading the part fails', async () => {
  const { deps } = fixture()
  deps.api.importDesign.mockResolvedValue(null)
  await bootAssemblyPartTab(deps)
  expect(deps.setPartEditContext).not.toHaveBeenCalled()
  expect(deps.showToast).toHaveBeenCalled()
  expect(document.getElementById('welcome-screen').classList.contains('hidden')).toBe(false)
})

it('reopens an unapplied native draft instead of replacing it with the assembly source', async () => {
  const { deps } = fixture()
  const retained = { content: '{"id":"source","feature_log":[{"id":"edit"}]}', baseContent: 'original' }
  deps.storage.get.mockResolvedValue(retained)
  await bootAssemblyPartTab(deps)
  expect(deps.api.importDesign).toHaveBeenCalledWith(retained.content)
})
