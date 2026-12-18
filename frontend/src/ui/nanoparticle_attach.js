import { showConfirm } from './primitives/confirm.js'
import { attachmentExclusions, attachmentSequenceChoice } from '../scene/nanoparticle_attachment_selection.js'

/** One-shot overhang picking; selection filters are restored on every exit. */
export function initNanoparticleAttach({ store, api, selectionController, notify, confirm = showConfirm }) {
  let pending = null
  let busy = false
  let documentGeneration = 0
  let operationSerial = 0
  const now = () => globalThis.performance?.now?.() ?? Date.now()
  const release = preparation => preparation?.then(value =>
    api.cancelNanoparticleAttachmentPreparation?.(value)).catch(() => {})
  function cancel(consume = false) {
    if (!pending) return
    const previous = pending
    pending = null
    if (!consume) release(previous.preparation)
    store.setState({ selectableTypes: previous.selectableTypes, toolFilters: previous.toolFilters,
      ...(!consume ? { nanoparticleAttachmentStatus: { busy: false, phase: 'idle', id: previous.id } } : {}) })
  }
  function begin(id) {
    if (busy) return false
    const pickerOpenedAt = now()
    cancel()
    const state = store.getState()
    pending = { id, designId: state.currentDesign?.id,
      selectableTypes: state.selectableTypes, toolFilters: state.toolFilters,
      preparation: Promise.resolve(api.prepareNanoparticleAttachment?.(id)).catch(() => null) }
    selectionController.clear()
    store.setState({
      selectableTypes: Object.fromEntries(Object.keys(state.selectableTypes).map(k => [k, ['overhangs', 'scaffold', 'staples'].includes(k)])),
      toolFilters: { ...state.toolFilters, overhangLocations: true,
        nanoparticleAttachmentExclusions: attachmentExclusions(state.currentDesign, id) },
      nanoparticleAttachmentStatus: { busy: false, phase: 'picking', id, pickerOpenedAt },
    })
    notify('Select an overhang to attach this nanoparticle. Esc cancels.', 6000)
    return true
  }
  const unsubscribe = store.subscribe((state, previous) => {
    if (!pending || busy) return
    if (state.currentDesign?.id !== pending.designId) { cancel(); return }
    if (state.selection === previous.selection) return
    const picks = state.selection?.items?.filter(r => r.kind === 'overhang') ?? []
    if (picks.length !== 1) return
    const target = state.currentDesign?.overhangs?.find(o => o.id === picks[0].id)
    if (!target || target.auxiliary_endpoint) return
    if (attachmentExclusions(state.currentDesign, pending.id).overhangIds.includes(target.id)) {
      selectionController.clear()
      notify('This strand is already attached. Select an unoccupied overhang.', { severity: 'warning' })
      return
    }
    const id = pending.id
    const designId = pending.designId
    const preparation = pending.preparation
    const generation = documentGeneration
    const serial = ++operationSerial, selectedAt = now()
    let completed = false, failed = false
    busy = true
    cancel(true)
    store.setState({ nanoparticleAttachmentStatus: { busy: true, phase: 'attaching', serial,
      id, overhangId: target.id, selectedAt } })
    const source = state.currentDesign
    ;(async () => {
      const choice = attachmentSequenceChoice(source, id, target)
      if (choice.mismatch) {
        const yes = await confirm({ title: 'Override overhang sequence?',
          message: `${target.label || 'Selected overhang'} does not match a free nanoparticle conjugate. Replace its sequence with 5′-${choice.sequence}-3′, the reverse complement of the conjugate sequence?`,
          confirmLabel: 'Yes', cancelLabel: 'No' })
        if (!yes) return false
        if (store.getState().currentDesign !== source) throw new Error('Design changed while confirming. Select the overhang again.')
        if (!await api.patchOverhang(target.id, { sequence: choice.sequence }))
          throw new Error('The overhang sequence could not be saved; attachment cancelled.')
        if (store.getState().currentDesign?.id !== designId) return false
      }
      notify('Fitting nanoparticle attachment…', 6000)
      // Wait for reservation, not readiness. An early pick can use a worker
      // that is still importing; preparation failure keeps the ordinary path.
      await preparation
      if (generation !== documentGeneration || store.getState().currentDesign?.id !== designId) return false
      await api.attachNanoparticleToOverhang(id, target.id)
      return true
    })()
      .then(attached => {
        if (!attached) return
        if (store.getState().currentDesign?.id !== designId) return
        selectionController.select({ kind: 'nanoparticle', id }); notify('Nanoparticle attached.')
        completed = true
      })
      .catch(error => {
        failed = true
        const message = error.message?.includes('No collision-free placement was found within the bounded attachment solve')
          ? 'Couldn’t find a collision-free attachment.'
          : error.message
        notify(message, { severity: 'error', duration: 8000 })
      })
      .finally(() => {
        release(preparation); busy = false
        store.setState({ nanoparticleAttachmentStatus: { busy: false,
          phase: completed ? 'ready' : failed ? 'failed' : 'idle', serial, id,
          overhangId: target.id, selectedAt, inputReadyAt: now() } })
      })
  })
  function onKey(event) { if (event.key === 'Escape' && pending) { cancel(); notify('Attachment cancelled.') } }
  const onDocumentReset = () => { documentGeneration++; cancel() }
  document.addEventListener('keydown', onKey)
  window.addEventListener('nadoc:document-reset', onDocumentReset)
  return { begin, cancel, isBusy: () => busy,
    dispose() { cancel(); unsubscribe?.(); document.removeEventListener('keydown', onKey); window.removeEventListener('nadoc:document-reset', onDocumentReset) } }
}
