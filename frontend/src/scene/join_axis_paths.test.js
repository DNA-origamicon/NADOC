import { expect, it } from 'vitest'
import { joinAxisPaths } from './join_axis_paths.js'

it('clips beveled construction paths and keeps separated occupied intervals', () => {
  const helix = { bp_start: 0, length_bp: 85 }
  const samples = Array.from({ length: 13 }, (_, i) => [i * .7, 0, i * 7])
  const segment = { bp_lo: 14, bp_hi: 28, start: [1.4, 0, 14], end: [2.9, 0, 29] }
  const axis = { samples, segments: [segment, segment, { bp_lo: 49, bp_hi: 55, start: [4.9, 0, 49], end: [5.6, 0, 56] }] }
  const paths = joinAxisPaths(axis, helix)
  expect(paths).toHaveLength(2)
  expect(paths[0][0]).toEqual(segment.start)
  expect(paths[0].at(-1)).toEqual(segment.end)
  expect(paths[0].every(p => p[2] >= 14 && p[2] <= 29)).toBe(true)
  expect(paths[1].every(p => p[2] >= 49 && p[2] <= 56)).toBe(true)
  expect(joinAxisPaths({ ...axis, segments: [] }, helix)).toEqual([])
  expect(joinAxisPaths(null, helix)).toEqual([])
})
