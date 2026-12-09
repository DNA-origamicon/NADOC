import { expect, it, vi } from 'vitest'
import { createFeatureHighlights, featureElementIndex } from './feature_highlights.js'
import { selectionRefKey } from '../scene/selection_ref.js'

it('highlights exact domains and cluster members without selecting unrelated domains', () => {
  const design = { strands: [{ id: 's', domains: [
    { helix_id: 'a', start_bp: 0, end_bp: 10, direction: 'FORWARD' },
    { helix_id: 'b', start_bp: 10, end_bp: 0, direction: 'REVERSE' },
  ] }], cluster_transforms: [{ id: 'c', helix_ids: ['a'] }] }
  const index = featureElementIndex(design)
  const keys = index.get(selectionRefKey({ kind: 'domain', strandId: 's', domainIndex: 0 }))
  expect(keys).toEqual(['line:a_0_10_FORWARD', 'end:a_0_FORWARD', 'end:a_10_FORWARD'])
  expect(index.get(selectionRefKey({ kind: 'cluster', id: 'c' }))).toEqual(keys)
  let subscriber
  const store = { getState: () => ({ design }), subscribe: cb => { subscriber = cb } }
  const pathview = { setFeatureHighlightKeys: vi.fn() }
  const select = createFeatureHighlights(store, pathview)
  select([{ kind: 'domain', strandId: 's', domainIndex: 0 }])
  expect(pathview.setFeatureHighlightKeys).toHaveBeenLastCalledWith(keys, [])
  subscriber({ design: null }, { design })
  select([{ kind: 'strand', id: 's' }])
  expect(pathview.setFeatureHighlightKeys).toHaveBeenLastCalledWith([], [])
})
