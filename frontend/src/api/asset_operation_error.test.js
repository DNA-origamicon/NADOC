import { expect, it } from 'vitest'
import { assetOperationIssue } from './asset_operation_error.js'
it('explains field mismatches and retains worker error codes', () => {
  expect(assetOperationIssue({ issues: [{ code: 'authoring_state_mismatch', fields: ['staple_groups'] }] }).detail).toContain('staple_groups')
  expect(assetOperationIssue({ issues: [{ code: 'timeout' }] }).detail).toContain('timeout')
  expect(assetOperationIssue({}, true).detail).toContain('busy')
})
it('unwraps attributed HTTP failures', () => {
  expect(assetOperationIssue({ issues: [{ code: 'evaluation_rejected', detail: { code: 'missing_reference', detail: 'Missing handle', feature_id: 'f' } }] }))
    .toEqual({ code: 'missing_reference', detail: 'Missing handle', feature_id: 'f' })
})
