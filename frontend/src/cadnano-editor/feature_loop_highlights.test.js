import { it, expect, vi } from 'vitest'
import { createFeatureHighlights } from './feature_highlights.js'
import { loopSkipKey } from './element_keys.js'

it('highlights exact loop/skip glyphs, including historical marks hidden by the view toggle', () => {
  const pathview = { setFeatureHighlightKeys: vi.fn() }
  const highlight = createFeatureHighlights({ getState: () => ({ design: {} }), subscribe: () => {} }, pathview)
  const refs = [{ kind: 'feature-loop-skip', helixId: 'h', bpIndex: -4, delta: -1 },
    { kind: 'feature-loop-skip', helixId: 'h', bpIndex: 9, delta: 2 }]
  highlight(refs)
  expect(pathview.setFeatureHighlightKeys).toHaveBeenLastCalledWith(
    [loopSkipKey('h', -4, -1), loopSkipKey('h', 9, 2)], refs)
  highlight([])
  expect(pathview.setFeatureHighlightKeys).toHaveBeenLastCalledWith([], [])
})
