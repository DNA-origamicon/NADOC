import { expect, it } from 'vitest'
import { buildContinuedRows, continuedHelixLabels, helixAtRowBp, reorderContinuedRows } from './pathview/continued_rows.js'
import { GROUP_GAP, ROW_H } from './pathview/layout.js'
import { legacyJoinArms } from './phase_join_layout.js'

// Minimal view records. Two cuts share a cell, and the residual is between stem lanes.
function input() {
  const helix = (id, row, step, moving = false) => ({
    id, grid_pos:[row, 1], bp_start:step === -1 ? 60 : 0, length_bp:40,
    phase_miter:step ? { paired:{step}, moving } : null,
  })
  return {
    helices:[helix('through',0), helix('residual',11), helix('left',1,1),
      helix('s2',12,-1,true), helix('right',1,-1), helix('s1',10,-1,true)],
    feature_log:[{op_kind:'cluster-join', params:{method:'phase_join', phase_join_version:2, fixed_cluster_id:'bar', moving_cluster_id:'stem'}}],
    cluster_transforms:[{id:'stem', helix_ids:['s1','residual','s2']}, {id:'bar',helix_ids:['left','through','right']}],
  }
}

function rows(design, nativeOrientation = true) {
  return buildContinuedRows(design, {
    cellOf:h=>({row:h.grid_pos[0],col:h.grid_pos[1]}), forwardOf:()=>true, nativeOrientation,
  }).rows
}

it('puts legacy crossbar domains on one original row and keeps residuals inside the stem', () => {
  const d = input(), before = structuredClone(d)
  const expected = ['left','through','s1','residual','s2']
  const layout = rows(d)
  expect(layout.map(r=>r.hid)).toEqual(expected)
  expect(layout.map(r=>r.info.idx)).toEqual([2,0,5,1,3])
  expect(layout.slice(1).map((r,i)=>r.info.fwdY - layout[i].info.fwdY))
    .toEqual([ROW_H,ROW_H+GROUP_GAP,ROW_H,ROW_H])
  expect(rows(d,false).map(r=>r.hid)).toEqual([...expected].reverse())
  expect(layout[0].hids).toEqual(['left','right'])
  expect(helixAtRowBp(layout[0],10)).toBe('left')
  expect(helixAtRowBp(layout[0],70)).toBe('right')
  expect(d).toEqual(before)
})

it('respects later manual reordering, including moving a single residual', () => {
  const d = input()
  const order = reorderContinuedRows(rows(d),new Set(['residual']),0,true)
  d.helices = order.map(id=>d.helices.find(h=>h.id===id))
  d.feature_log.push({feature_type:'routing-cluster',children:[{op_subtype:'helix-reorder'}]})
  expect(rows(d).flatMap(r=>r.hids)).toEqual(order)
  expect(order[0]).toBe('residual')
})

it('keeps non-Join and ambiguous ownership layouts unchanged', () => {
  const d = input(), ids = d.helices.map(h=>h.id)
  d.feature_log[0].params.phase_join_version = 6
  d.cluster_transforms[0].helix_ids.push('left')
  expect(rows(d).map(r=>r.hid)).toEqual(ids)
  d.cluster_transforms[0].helix_ids.pop()
  d.feature_log[0].suppressed = true
  expect(rows(d).map(r=>r.hid)).toEqual(ids)
})

it('uses label 14 for both legacy arm 14 and its generated arm 26 in either order', () => {
  const d = input()
  d.helices[2].label = '14'
  d.helices[4].label = '26'
  for (const direction of [true,false]) {
    if (!direction) d.helices.reverse()
    expect(legacyJoinArms(d).get('right')).toBe('left')
    expect(continuedHelixLabels(d).get('right')).toBe('14')
    expect(rows(d)[0].info.label).toBe('14')
  }
})

it('never aliases different frames, unrelated cells, or overlapping legacy arms', () => {
  const d = input(), right = d.helices[4]
  right.lattice_frame_id = 'other'
  expect(legacyJoinArms(d).size).toBe(0)
  right.lattice_frame_id = null
  right.bp_start = 39
  expect(legacyJoinArms(d).size).toBe(0)
  right.bp_start = 60
  d.feature_log[0].params.method = 'other'
  expect(legacyJoinArms(d).size).toBe(0)
})

it('keeps both native domains on the original helix after a current Join', () => {
  const d = input()
  const [through,residual,left,s2,right,s1] = d.helices
  left.phase_miter_right = right.phase_miter
  left.length_bp = 100
  d.helices = [through,left,s1,residual,s2]
  d.cluster_transforms[1].helix_ids = ['through','left']
  d.feature_log[0].params.phase_join_version = 6
  const layout = rows(d)
  expect(layout.map(r=>r.hid)).toEqual(d.helices.map(h=>h.id))
  expect(layout[1].hids).toEqual(['left'])
  expect([10,70].map(bp=>helixAtRowBp(layout[1],bp))).toEqual(['left','left'])
  expect(legacyJoinArms(d).size).toBe(0)
})
