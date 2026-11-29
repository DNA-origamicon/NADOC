// @vitest-environment jsdom
import {afterEach,expect,it,vi} from 'vitest'
import {protocolSegments,annotatedTorqueRows,commandPoints,createTorqueProtocolPlot} from './torque_protocol_plot.js'
const result=()=>({fixture:{clamp_particles:2},protocol:{version:1,enabled:true,channel:'rotation',segments:[
 {kind:'hold',steps:1000,value:5},{kind:'ramp',steps:1000,from:5,to:-5},{kind:'hold',steps:1000,value:-5}]},
 rows:[{step:500,command:5,protocol_segment:0,twist_deg:1,applied_torque_pn_nm:2,clamp_reaction_pn_nm:1},
 {step:1000,command:5,protocol_segment:1,twist_deg:2,applied_torque_pn_nm:3,clamp_reaction_pn_nm:2},
 {step:1500,command:0,protocol_segment:1,twist_deg:1,applied_torque_pn_nm:1,clamp_reaction_pn_nm:0}]})
afterEach(()=>{vi.restoreAllMocks();document.body.innerHTML=''})
it('maps boundaries using recorded row ownership and preserves unmeasured segments',()=>{
 const data=result(),segments=protocolSegments(data)
 expect(segments.map(s=>s.samples.length)).toEqual([1,2,0])
 expect(segments[1]).toMatchObject({label:'S2',start:1000,end:2000,kind:'ramp'})
 expect(segments[1].description).toContain('5 → -5 °')
 expect(protocolSegments({...data,protocol:{...data.protocol,enabled:false}})).toEqual([])
 const rows=annotatedTorqueRows(data)
 expect(rows[1]).toMatchObject({protocol_label:'S2',protocol_start_step:1000,command_unit:'deg'})
 expect(data.rows[1].protocol_label).toBeUndefined()
 expect(annotatedTorqueRows({rows:data.rows})).toBe(data.rows)
})
it('clips recorded native commands to observations rather than plotting a future schedule',()=>{
 const data=result()
 expect(commandPoints(data,500,1500)).toEqual([[500,5],[1000,5],[1000,5],[1500,0]])
 data.protocol_stages=[{start_step:0,steps:2000,start:3,end:7}]
 expect(commandPoints(data,500,1500)).toEqual([[500,4],[1500,6]])
 expect(commandPoints({...data,protocol:null},0,100)).toEqual([])
 expect(commandPoints(result(),500,1000)).toEqual([[500,5],[1000,5]])
 expect(commandPoints(result(),1500,1500)).toEqual([[1500,0]])
})
it('redraws annotation options into the exported canvas and preserves view preferences',()=>{
 const ctx=Object.fromEntries(['fillRect','fillText','setLineDash','beginPath','moveTo','lineTo','stroke','arc','fill'].map(k=>[k,vi.fn()]))
 ctx.measureText=()=>({width:20})
 vi.spyOn(HTMLCanvasElement.prototype,'getContext').mockReturnValue(ctx)
 const state={},plot=createTorqueProtocolPlot(result(),state);document.body.append(plot.root)
 expect(plot.canvas.height).toBe(604)
 expect(ctx.fillText.mock.calls.some(([s])=>s==='Command (°)')).toBe(true)
 expect(plot.root.textContent).toContain('Not sampled')
 const axis=plot.root.querySelector('[aria-label="Horizontal axis"]');axis.value='twist_deg';axis.dispatchEvent(new Event('change'))
 expect(ctx.arc).toHaveBeenCalled();expect(state.axis).toBe('twist_deg')
 plot.root.querySelector('[aria-label="Command timeline"]').click()
 expect(plot.canvas.height).toBe(414);expect(state.command).toBe(false)
 const reopened=createTorqueProtocolPlot(result(),state)
 expect(reopened.root.querySelector('[aria-label="Horizontal axis"]').value).toBe('twist_deg')
 expect(reopened.canvas.height).toBe(414)
 ctx.fillText.mockClear();ctx.arc.mockClear()
 plot.root.querySelector('[aria-label="Segment labels"]').click()
 plot.root.querySelector('[aria-label="Segment boundaries"]').click()
 ctx.fillText.mockClear();ctx.arc.mockClear()
 axis.dispatchEvent(new Event('change'))
 expect(ctx.arc).not.toHaveBeenCalled()
 expect(ctx.fillText.mock.calls.some(([s])=>/^S\d/.test(s))).toBe(false)
})
it('does not invent annotations for legacy jobs or inactive drafts',()=>{
 vi.spyOn(HTMLCanvasElement.prototype,'getContext').mockReturnValue(null)
 const data=result();delete data.protocol
 const plot=createTorqueProtocolPlot(data)
 expect(plot.root.textContent).toContain('No executed protocol')
 expect(plot.root.querySelector('[aria-label="Segment labels"]')).toBeNull()
 expect(plot.canvas.height).toBe(340)
})
it('annotates large row sets without losing sample ownership',()=>{
 const data=result()
 data.rows=Array.from({length:50000},(_,i)=>({step:i%1000,protocol_segment:i%3,command:0}))
 const rows=annotatedTorqueRows(data)
 expect(rows).toHaveLength(50000)
 expect(rows[49999].protocol_label).toBe('S2')
 expect(data.rows[49999].protocol_label).toBeUndefined()
})
