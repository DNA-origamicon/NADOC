/** Own the source and picker context; the ordinary Revolute popup owns the UI. */
export const isNativeRevoluteFeature = entry => entry?.feature_type === 'snapshot' && entry.op_kind === 'revolute'
  && entry.params?._proof_version === 1 && typeof entry.params.history_seed === 'string'
  && (entry.params.routing ?? 'none') === 'none' && !entry.params._generator && !entry.params._generated_scope

export function createRevoluteHistoryEditor({ api, store, slicePlane, openPanel, closePanel, showToast }) {
  let session = null
  const inputs = params => Object.fromEntries(['cells', 'plane', 'radius_nm', 'degrees', 'strand_filter'].map(key => [key, params[key]]))
  const current = s => session === s && api.isFeatureEditContextCurrent(s.context)
  function release() {
    const s = session
    session = null
    s?.releasePicker?.()
    s?.saveHold?.release()
  }
  async function open(entry, index) {
    if (session || !isNativeRevoluteFeature(entry)) return false
    const s = { entry, index, saveHold: api.holdFeatureEditSaves?.() }
    session = s
    try {
      await s.saveHold?.ready
      if (session !== s) return false
      s.context = api.captureFeatureEditContext()
      if (s.context.source?.feature_log?.[index]?.id !== entry.id) throw new Error('The Revolute feature changed.')
      const result = await api.previewRevoluteEdit(index, {}, s.context, entry.id, true)
      if (!current(s) || !result) throw new Error(store.getState().lastError?.message ?? 'Revolute inputs are unavailable.')
      s.releasePicker = slicePlane.usePrivateContext({ design: result.prefix, helixAxes: result.prefix_helix_axes ?? {}, displayLayer: 0 })
      openPanel(entry.params, {
        preview: params => api.previewRevoluteEdit(index, inputs(params), s.context, entry.id),
        save: params => api.editFeatureInputs(index, inputs(params), s.context, entry.id),
        close: release,
      })
      return true
    } catch (error) {
      if (session === s) release()
      showToast?.(error.message, { severity: 'error' })
      return false
    }
  }
  function changed() {
    if (session?.context && !current(session)) closePanel()
  }
  return { open, changed, dispose: release }
}
