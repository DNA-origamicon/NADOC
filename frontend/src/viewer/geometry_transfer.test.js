import { expect, it } from 'vitest'
import { createGeometryTransfer } from './geometry_transfer.js'
import { mergeGeometry, patchSites } from './geometry_merge.js'

const token = 'c'.repeat(32)
function packet(copy, values, reused = 0, base = null) {
  return {
    geometry_rows: { version: 1, base, token, count: 2, reused },
    nucleotides_compact: { h: { F: { bp: [1,1], pose_rows: { width: 19, copy, values } } } },
  }
}

it('isolates concurrent requests, repeated sites, documents and mutable scene coordinates', () => {
  const transfer = createGeometryTransfer()
  const start = () => transfer.begin('A', '/design/geometry')
  const first = start().decode(packet(null, Float64Array.from({length:38}, (_,i)=>i)))
  first.nucleotides_compact.h.F.bb[1][0] = 77
  const concurrent = start()
  const second = start().decode(packet([1,-1], new Array(19).fill(-0), 1, token))
  expect(second.nucleotides_compact.h.F.bb).toEqual([[19,20,21],[-0,-0,-0]])
  transfer.clear()
  expect(concurrent.decode(packet('all', [], 2, token)).nucleotides_compact.h.F.sq[1]).toEqual([34,35,36,37])
  expect(start().token).toBe('v1')
  expect(transfer.begin('B','/design').token).toBe('v1')
  expect(transfer.begin('A','/assembly/geometry').token).toBe('v1')
})

it('rejects invalid references, counts, and truncated payloads', () => {
  const transfer = createGeometryTransfer()
  const start = () => transfer.begin('A', '/design')
  expect(() => start().decode(packet('all', [], 2, token))).toThrow()
  start().decode(packet(null, new Array(38).fill(0)))
  for (const invalid of [packet([0,2], [], 2, token), packet('all', [], 1, token),
    packet([-1,0], [0], 1, token), packet(null, new Array(38).fill(NaN))]) {
    expect(() => start().decode(invalid)).toThrow()
  }
})

it('replaces both poses by scope and distinguishes omitted and deleted axes', () => {
  const keep = {helix_id:'other'}, old = {helix_id:'h'}, next = {helix_id:'h',copy_k:1}
  const axes = { h:{}, other:{} }
  const merged = mergeGeometry([old,keep], axes, ['h'], [old,next])
  expect(merged.geometry).toEqual([keep,old,next])
  expect(merged.geometry[0]).toBe(keep)
  expect(merged.axes).toBe(axes)
  expect(mergeGeometry([keep,old], axes, ['h'], [], {}).axes).toEqual({other:{}})
})

it('requires unique unchanged site addresses for a matrix patch', () => {
  const n = {helix_id:'h',bp_index:1,direction:'F'}, moved = {...n,bp_index:2}
  const changed = new Set(['h'])
  expect(patchSites([n], [moved], changed)).toBeNull()
  expect(patchSites([n,n], [n,n], changed)).toBeNull()
  expect(patchSites([n,moved], [n,n], changed)).toBeNull()
  expect(patchSites([n], [], changed)).toBeNull()
  expect(patchSites([n,moved], [moved,n], changed)).toHaveLength(2)
})
