import { expect, it } from 'vitest'
import { mergeContextReturn } from './context_return.js'
it('preserves the resident history and appends the server-recorded operation', () => {
  const prefix = { id: 'old', params: { content: 'original' } }
  const resident = { id: 'a', feature_log: [prefix] }
  const added = { id: 'new' }
  const delta = { history_base_count: 1, revision: 8, assembly: { id: 'a', feature_log: [added], instances_v2: [] } }
  const result = mergeContextReturn(resident, delta)
  expect(result.assembly.feature_log).toEqual([prefix, added])
  expect(result.assembly.feature_log[0]).toBe(prefix)
  expect(resident.feature_log).toEqual([prefix])
  expect(result.revision).toBe(8)
})
it('rejects a different document or history prefix length', () => {
  for (const resident of [{ id: 'b', feature_log: [] }, { id: 'a', feature_log: [{}] }]) {
    expect(() => mergeContextReturn(resident, { history_base_count: 0, assembly: { id: 'a', feature_log: [] } })).toThrow('history changed')
  }
})
