import { it, expect, vi } from 'vitest'
import { createFeatureLoopSkipSelection } from './feature_loop_skip_selection.js'

const design = () => ({ id: 'd', feature_log: [{ id: 'f', op_kind: 'apply-loop-skips' }] })
const mark = { kind: 'feature-loop-skip', helixId: 'h', bpIndex: 12, delta: -1 }
const result = { design_id: 'd', feature_id: 'f', revision: 2, marks: [mark] }

it('adds exact recorded markers without changing the source or seeking', async () => {
  const d = design(), highlight = vi.fn(), load = vi.fn().mockResolvedValue(result)
  const select = createFeatureLoopSkipSelection({ getDesign: () => d, getRevision: () => 2, load, highlight })
  const context = { featureKeys: ['1'] }
  const pending = select([], context)
  expect(highlight).toHaveBeenLastCalledWith([], context)
  await pending
  expect(load).toHaveBeenCalledExactlyOnceWith(0)
  expect(highlight).toHaveBeenLastCalledWith([mark], context)
  expect(d).toEqual(design())
})

it.each(['clear', 'document', 'revision'])('drops stale results after %s', async change => {
  let d = design(), revision = 2, resolve
  const highlight = vi.fn(), load = () => new Promise(r => { resolve = r })
  const select = createFeatureLoopSkipSelection({ getDesign: () => d, getRevision: () => revision, load, highlight })
  const pending = select([], { featureKeys: ['1'] })
  if (change === 'clear') await select([], {})
  if (change === 'document') d = design()
  if (change === 'revision') revision++
  const count = highlight.mock.calls.length
  resolve(result); await pending
  expect(highlight).toHaveBeenCalledTimes(count)
})

it('reports unavailable history and never substitutes all live marks', async () => {
  const d = design(), highlight = vi.fn(), onError = vi.fn()
  const select = createFeatureLoopSkipSelection({ getDesign: () => d, highlight, onError,
    load: async () => null })
  await select([], { featureKeys: ['1'] })
  expect(highlight).toHaveBeenCalledExactlyOnceWith([], { featureKeys: ['1'] })
  expect(onError).toHaveBeenCalledOnce()
})
