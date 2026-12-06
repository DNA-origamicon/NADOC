import { expect, it, vi } from 'vitest'
import { createJoinArrangements } from './join_arrangements.js'
const body={expected_design_id:'d',expected_revision:4,fixed_cluster_id:'a',moving_cluster_id:'b',side_face:'row-',end_face:'end',quarter_turns:0,corner_depth:1,algorithm_version:2,attachment_bp:47,max_bridge_nt:8}
const catalog={valid:true,design_id:'d',revision:4,arrangements:[{id:'one',pairs:[]},{id:'two',pairs:[]}]}
it('reuses catalogs for seam edits but rechecks terminal clearance on bp edits but keys checks to the exact selection',async()=>{
  const api={getClusterJoinArrangements:vi.fn(async()=>catalog)}, state=createJoinArrangements(api)
  await state.load(body)
  expect(await state.load({...body,max_bridge_nt:6})).toBe(catalog)
  expect(api.getClusterJoinArrangements).toHaveBeenCalledTimes(1)
  expect(state.peek({...body,quarter_turns:1})).toBeUndefined()
  expect(state.peek({...body,rotation_deg:30})).toBeUndefined()
  expect(state.peek({...body,intersection_angle_deg:60})).toBeUndefined()
  expect(state.peek({...body,expected_revision:5})).toBeUndefined()
  state.record({...body,arrangement_id:'one'},{valid:true})
  state.record({...body,arrangement_id:'two'},{valid:false})
  expect(state.options(body).map(a=>a.validation)).toEqual(['fully checked','not feasible'])
  expect(state.options({...body,attachment_bp:40})).toEqual([])
  state.clear();expect(state.peek(body)).toBeUndefined()
})
it('rejects stale responses and does not cache aborted discovery',async()=>{
  const api={getClusterJoinArrangements:vi.fn(async()=>({...catalog,revision:5}))}, state=createJoinArrangements(api)
  await expect(state.load(body)).rejects.toThrow('stale')
  api.getClusterJoinArrangements.mockResolvedValue(catalog)
  const abort=new AbortController();abort.abort()
  await state.load(body,abort.signal)
  expect(state.peek(body)).toBeUndefined()
})
