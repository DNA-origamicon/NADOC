import { it, expect, vi } from 'vitest'
import { deleteFeatureSelection } from './feature_selection_delete.js'
import { showDependentsDecision } from './primitives/dependents_dialog.js'
vi.mock('./primitives/dependents_dialog.js', () => ({ showDependentsDecision: vi.fn() }))

it('deletes the selected set with one request and cascades only after a decision', async () => {
  const targets = [{ index: 1 }, { index: 4, sub_index: 2 }]
  const api = { deleteFeatures: vi.fn().mockResolvedValueOnce({ needs_cascade_decision: true, dependents: [] }).mockResolvedValueOnce({ design: {} }) }
  showDependentsDecision.mockResolvedValueOnce('cascade')
  await deleteFeatureSelection(api, targets, { isCurrent: () => true })
  expect(api.deleteFeatures.mock.calls).toEqual([[targets], [targets, { cascade: true }]])
  expect(showDependentsDecision).toHaveBeenCalledWith(expect.objectContaining({ targetCount: 2 }))
})

it('refuses a stale dependent decision without another mutation', async () => {
  const api = { deleteFeatures: vi.fn().mockResolvedValue({ needs_cascade_decision: true }) }
  showDependentsDecision.mockResolvedValueOnce('cascade')
  await expect(deleteFeatureSelection(api, [{ index: 0 }], { isCurrent: () => false })).rejects.toThrow('document changed')
  expect(api.deleteFeatures).toHaveBeenCalledOnce()
})
