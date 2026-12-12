import { expect, it } from 'vitest'
import { createGeometryBaseline } from './geometry_baseline.js'
const context = { docId: 'd', designId: 'p', loadoutId: 'l', revision: 2 }
const first = 'a'.repeat(64), next = 'b'.repeat(64)
const full = () => ({ geometry_key: first, nucleotides_compact: { h: { x: [1] }, keep: { x: [2] } }, helix_axes: [{ helix_id: 'h' }, { helix_id: 'keep' }] })
const patch = () => ({ geometry_key: next, geometry_delta: { version: 1, base_key: first, target_key: next,
  changed_helix_ids: ['h'], has_straight: false }, nucleotides_compact: { h: { x: [9] } }, helix_axes: [{ helix_id: 'h' }] })

it('owns its baseline and every reconstructed projection independently of the scene', () => {
  const cache = createGeometryBaseline(), input = full()
  cache.remember(input, context)
  input.nucleotides_compact.keep.x[0] = 90
  const baseline = cache.capture(context), result = cache.resolve(patch(), baseline)
  expect(result.nucleotides_compact).toEqual({ h: { x: [9] }, keep: { x: [2] } })
  result.nucleotides_compact.keep.x[0] = 80
  expect(cache.resolve(patch(), baseline).nucleotides_compact.keep.x).toEqual([2])
  expect(cache.capture({ ...context, revision: 3 })).toBeNull()
  expect(cache.capture({ ...context, docId: 'elsewhere' })).toBeNull()
})

it('handles deletion and posed-to-straight transitions without retaining stale buckets', () => {
  const cache = createGeometryBaseline()
  cache.remember({ ...full(), straight_positions_by_helix: { h: {} }, straight_helix_axes: [] }, context)
  const result = cache.resolve({ ...patch(), nucleotides_compact: {}, helix_axes: [] }, cache.capture(context))
  expect(Object.keys(result.nucleotides_compact)).toEqual(['keep'])
  expect(result.helix_axes).toEqual([{ helix_id: 'keep' }])
  expect(result.straight_positions_by_helix).toBeUndefined()
})

it('refuses absent, mismatched and incomplete patch baselines', () => {
  const cache = createGeometryBaseline(); cache.remember(full(), context)
  const baseline = cache.capture(context)
  expect(() => cache.resolve(patch(), null)).toThrow()
  expect(() => cache.resolve({ ...patch(), geometry_key: first }, baseline)).toThrow()
  expect(() => cache.resolve({ ...patch(), nucleotides: [] }, baseline)).toThrow()
  expect(() => cache.resolve({ ...patch(), nucleotides_compact: { unrelated: {} } }, baseline)).toThrow()
  const needsStraight = patch(); needsStraight.geometry_delta.has_straight = true
  expect(() => cache.resolve(needsStraight, baseline)).toThrow('Straight geometry')
})
