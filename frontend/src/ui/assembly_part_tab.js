import { getDocId } from '../shared/doc_id.js'
import { partDraftStorage, partDraftKey, nativeContent } from './assembly_part_drafts.js'
import { attachPartDraft } from './assembly_part_updates.js'

/** Explicit document identity prevents opener sessionStorage from sharing slots. */
export function openAssemblyPartTab(instance) {
  const assemblyDoc = getDocId() ?? '__default__'
  const partDoc = `pe-${assemblyDoc}-${instance.id}`
  const query = new URLSearchParams({ 'part-instance': instance.id, doc: partDoc, 'assembly-doc': assemblyDoc })
  return window.open(`/?${query}`, `nadoc-part-${assemblyDoc}-${instance.id}`)
}

/** Restore the standalone part host and its existing save-to-assembly contract. */
export async function bootAssemblyPartTab({ api, resetPart, setPartEditContext, setName, revealPart, fit, showToast, storage = partDraftStorage }) {
  const params = new URLSearchParams(location.search)
  const instanceId = params.get('part-instance')
  if (!instanceId) return false
  const parent = params.get('assembly-doc')
  const assemblyDoc = parent === '__default__' ? null : parent
  try {
    const read = () => api._request('GET', `/assembly/instances/${encodeURIComponent(instanceId)}/design`, undefined,
      { docId: assemblyDoc, suppressBusy: true })
    let response = await read()
    if (!response?.design) {
      const cached = api.getPersistedAssembly(assemblyDoc)
      if (cached && await api.importAssembly(JSON.stringify(cached), { docId: assemblyDoc })) response = await read()
    }
    if (!response?.design) throw new Error('Could not open part: the assembly session is unavailable.')
    const key = partDraftKey(assemblyDoc, response.assembly_id, instanceId)
    const retained = await storage.get(key)
    const baseContent = nativeContent(response.design)
    const content = retained?.content !== retained?.baseContent ? retained?.content : baseContent
    resetPart()
    // Native loading retains the source recipe; occurrence names are UI labels.
    if (!await api.importDesign(content)) throw new Error('Could not load the part document.')
    const name = response.instance_name || response.design.metadata?.name || 'Part'
    const context = { key, instanceId, name, assemblyDoc, assemblyId: response.assembly_id, baseContent }
    await storage.change(key, current => current && current.content !== current.baseContent
      ? current : { ...context, content: baseContent })
    setPartEditContext({ ...context, saveDraft: attachPartDraft({ context, storage }) })
    api.setPersistedMode(`part-edit:${instanceId}`)
    setName(name); revealPart(); fit()
    document.title = `NADOC 3D — ${name} [part edit]`
    const indicator = document.getElementById('mode-indicator')
    if (indicator) indicator.textContent = `PART EDIT — ${name}`
  } catch (error) {
    document.getElementById('welcome-screen')?.classList.remove('hidden')
    showToast(error.message, { severity: 'error' })
  }
  return true
}
