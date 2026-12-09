/** Resolve historical marks without seeking/mutating the live document.
 * Ordinary row highlighting stays synchronous; late responses cannot resurrect
 * a cleared selection or leak across documents/revisions.
 */
export function createFeatureLoopSkipSelection({ getDesign, getRevision, load, highlight = () => {}, onError }) {
  let generation = 0
  return async (refs, context) => {
    const ticket = ++generation, design = getDesign(), revision = getRevision?.()
    highlight(refs, context)
    if (context.assembly || !load) return
    const indices = (context.featureKeys ?? []).filter(key => !key.includes('.'))
      .map(key => Number(key) - 1)
      .filter(index => design?.feature_log?.[index]?.op_kind === 'apply-loop-skips')
    if (!indices.length) return
    try {
      const results = await Promise.all(indices.map(index => load(index)))
      if (ticket !== generation || getDesign() !== design || context.isCurrent?.() === false
          || getRevision?.() !== revision) return
      if (results.some((r, i) => !r || r.design_id !== design.id || r.feature_id !== design.feature_log[indices[i]].id
          || (revision != null && r.revision !== revision)))
        throw Error('The loop/skip feature changed. Select it again.')
      highlight([...refs, ...results.flatMap(result => result.marks)], context)
    } catch (error) {
      if (ticket === generation && getDesign() === design) onError?.(error)
    }
  }
}
