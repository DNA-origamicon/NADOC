import { showDependentsDecision } from './primitives/dependents_dialog.js'

export async function deleteFeatureSelection(api, targets, context) {
  if (context.instanceId) throw new Error('Open the source part editor to delete part-owned features.')
  if (context.assembly) {
    const response = await api.deleteAssemblyFeatures(targets)
    if (!response) throw new Error('Assembly feature deletion failed; check its remaining dependencies.')
    return response
  }
  if (!api.deleteFeatures) throw new Error('Multi-feature deletion is unavailable in this editor.')
  const response = await api.deleteFeatures(targets)
  if (!response) throw new Error('Feature deletion failed; the selection has been retained.')
  if (response.needs_cascade_decision) {
    const choice = await showDependentsDecision({ targetLabel: `${targets.length} selected features`, targetCount: targets.length, dependents: response.dependents ?? [] })
    if (context.isCurrent && !context.isCurrent()) throw new Error('The document changed. Select the features again.')
    if (choice === 'cascade') {
      if (!await api.deleteFeatures(targets, { cascade: true })) throw new Error('Feature deletion failed.')
    } else if (choice === 'revert') await api.revertToBeforeFeature(Math.min(...targets.map(t => t.index)))
  }
  return response
}
