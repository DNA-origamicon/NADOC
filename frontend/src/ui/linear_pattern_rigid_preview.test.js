import { expect, it, vi } from 'vitest'
import { createRigidPatternDraft } from './linear_pattern_rigid_preview.js'
import { linearPatternDefaults } from './linear_pattern_controls.js'

const pose = { values: [0, -1, 0, 5, 1, 0, 0, 6, 0, 0, 1, 7, 0, 0, 0, 1] }
export const rigidDesign = () => ({
  nanoparticles: [{ id: 'np', diameter_nm: 8, pose }],
  protein_assets: [{ id: 'asset', atoms: [{ x: -2, y: -1, z: 0 }, { x: 2, y: 1, z: 0 }] }],
  protein_attachments: [{ id: 'protein', asset_id: 'asset', target: { kind: 'free' }, pose }],
})
const params = { ...linearPatternDefaults, nanoparticle_ids: ['np'], protein_ids: ['protein'] }
it('translates rigid world poses and preserves rotated protein bounds without mutating input', () => {
  const d = rigidDesign(), before = JSON.stringify(d), draft = createRigidPatternDraft(d)
  const result = draft(params)
  expect(result.ellipsoids).toHaveLength(4)
  expect(result.ellipsoids[0]).toMatchObject({ center: [0, 0, 0], radii: [4, 4, 4], transform: [[0, -1, 0, 15], [1, 0, 0, 6], [0, 0, 1, 7], [0, 0, 0, 1]] })
  expect(result.ellipsoids[1].radii).toEqual([2.18, 1.18, .18])
  expect(draft({ ...params, direction: 'Y', spacing: -3, instances: 128 }).ellipsoids.at(-1).transform[1][3]).toBe(6 - 127*3)
  expect(JSON.stringify(d)).toBe(before)
})
it('caches atom bounds across spacing and direction edits', () => {
  const d = rigidDesign(), x = vi.fn(() => 2)
  Object.defineProperty(d.protein_assets[0].atoms[1], 'x', { get: x })
  const draft = createRigidPatternDraft(d)
  draft(params); const reads = x.mock.calls.length
  draft({ ...params, spacing: 17 }); draft({ ...params, direction: 'Z' })
  expect(reads).toBeGreaterThan(0); expect(x).toHaveBeenCalledTimes(reads)
})
it('falls back for conjugated, anchored, mixed DNA and invalid drafts', () => {
  const d = rigidDesign()
  expect(createRigidPatternDraft(d)({ ...params, spacing: 0 })).toBeNull()
  expect(createRigidPatternDraft(d)({ ...params, strand_ids: ['s'] })).toBeNull()
  d.protein_attachments[0].target.kind = 'overhang'
  expect(createRigidPatternDraft(d)(params)).toBeNull()
  d.protein_attachments[0].target.kind = 'free'
  d.nanoparticle_conjugations = [{ nanoparticle_id: 'np', surface_strands: [{strand_id:'s'}] }]
  expect(createRigidPatternDraft(d)(params)).toBeNull()
})

it('previews posed grafts with their particle and caches geometry across edits', () => {
  const d=rigidDesign()
  d.nanoparticle_conjugations=[{nanoparticle_id:'np',surface_strands:[{strand_id:'graft'}]}]
  const read=vi.fn(()=>[1,2,3])
  const geometry=[{strand_id:'graft',helix_id:'graft-h',bp_index:0,axis_tangent:[0,0,1],helical_site:{get axis_point(){return read()}}},
    {strand_id:'graft',helix_id:'graft-h',bp_index:1,axis_tangent:[0,0,1],helical_site:{axis_point:[1,2,3.334]}}]
  const draft=createRigidPatternDraft(d,geometry), result=draft({...params,strand_ids:['graft']})
  expect(result.cylinders).toHaveLength(2)
  expect(result.cylinders[0].start).toEqual([11,2,2.833])
  expect(result.cylinders[0].end[2]).toBeCloseTo(3.501)
  const reads=read.mock.calls.length
  expect(draft({...params,spacing:20}).cylinders[0].start).toEqual([21,2,2.833])
  expect(read).toHaveBeenCalledTimes(reads)
})
