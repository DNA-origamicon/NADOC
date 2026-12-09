import { describe, it, expect } from 'vitest'
import { quietHistoryRequest } from './history_request_policy.js'
describe('background history requests', () => {
  it.each([['DELETE', '/design/features/77'], ['POST', '/design/features/4/edit'],
    ['POST', '/design/features/3/revert?sub_index=1'], ['POST', '/assembly/features/2/edit'],
    ['POST', '/design/undo'], ['POST', '/design/redo'],
    ['POST', '/design/assign-scaffold-sequence'], ['POST', '/design/assign-staple-sequences']])('keeps %s %s nonmodal', (method, path) => {
    expect(quietHistoryRequest(method, path)).toBe(true)
  })
  it('does not change unrelated operations', () => {
    expect(quietHistoryRequest('GET', '/design/features/capabilities')).toBe(false)
    expect(quietHistoryRequest('POST', '/design/bundle')).toBe(false)
  })
})
