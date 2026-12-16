// @vitest-environment jsdom
import {expect,it,vi} from 'vitest'
import {initStrain, strainFrames} from './em_strain.js'
import {strainCSV} from './em_strain_plot.js'

const particles=[{id:'g1',diameter_nm:10},{id:'g2',diameter_nm:10}]
const frame=[0,0,0,1,0,0,12,0,0,1,0,0,8,0,0,1,0,0]
const data={key:'run3',keys:[['__gold__',0],['__gold__',1],['h',2,'fwd']],
  frames:[frame,null,frame],readFrame:async()=>frame,frameStart:5,frameStep:2}
it('extracts paged source frames and the selected DNA to gold vector',async()=>{
  const rows=await strainFrames(data,particles,{first:1,last:3,stride:1,a:2,b:1},()=>true)
  expect(rows.map(r=>r.frame_index)).toEqual([5,7,9])
  expect(rows[1].gauge_vector_nm).toEqual([4,0,0])
  expect(rows[1].particles[1].center_nm).toEqual([12,0,0])
  await expect(strainFrames(data,particles,{first:1,last:2,stride:1,a:0,b:0},()=>true)).rejects.toThrow(/different/)
})
it('cancels an in-flight trajectory without moving the displayed frame',async()=>{
  const display={activeJobId:()=>1,emTrajectory:()=>data,isActive:()=>true}
  const api={_request:vi.fn(()=>new Promise(()=>{}))}
  const feature=initStrain({api,source:()=>display,capture:()=>particles,shell:()=>({model:'none'})})
  feature.open()
  document.querySelector('.em-strain [type=submit]').click()
  await vi.waitFor(()=>expect(api._request).toHaveBeenCalled())
  const [method,path,payload,options]=api._request.mock.calls[0]
  expect(method).toBe('POST')
  expect(path).toContain('/strain/')
  expect(payload.frames[0].gauge_vector_nm).toEqual([12,0,0])
  feature.dispose()
  expect(options.signal.aborted).toBe(true)
  expect(document.querySelector('.em-strain')).toBeNull()
})
it('exports source frame numbers and bin spectra',()=>{
  const row={frame_index:5,values:[[2,1,1]],gap_nm:.8,strain_pct:0}
  const csv=strainCSV({wavelengths_nm:[520],modes:{longitudinal:{frames:[row],bins:[{mean:row.values,count:1}],ensemble_mean:row.values}}})
  expect(csv).toContain('longitudinal,frame,6')
  expect(csv).toContain('longitudinal,bin')
  expect(csv).toContain('longitudinal,ensemble')
})
it('suggests numeric fields from paged gauge endpoints and preserves manual input',async()=>{
  const last=[...frame]
  last[6]=13.2
  const trajectory={...data,frames:[null,frame,last],readFrame:async()=>frame}
  const display={activeJobId:()=>1,emTrajectory:()=>trajectory,isActive:()=>true}
  const tool=initStrain({api:{},source:()=>display,capture:()=>particles,shell:()=>({model:'none'}),peak:()=>570.6})
  tool.open()
  const form=document.querySelector('.em-strain form'), f=form.elements
  await vi.waitFor(()=>expect(f.reference.valueAsNumber).toBe(12))
  expect(f.lambda1.valueAsNumber).toBe(570.6)
  for(const input of form.querySelectorAll('[type=number]'))expect(Number.isFinite(input.valueAsNumber)).toBe(true)
  function edit(k,value){f[k].value=value;f[k].dispatchEvent(new Event('input',{bubbles:true}))}
  edit('first',3)
  expect(f.reference.valueAsNumber).toBe(13.2)
  edit('reference',14)
  edit('first',1)
  await Promise.resolve()
  expect(f.reference.valueAsNumber).toBe(14)
  form.querySelector('[data-defaults]').click()
  await vi.waitFor(()=>expect(f.reference.valueAsNumber).toBe(12))
  tool.dispose()
})

it('colors each frame by its strain on a shared intensity scale',async()=>{
  const {strainPalette,renderStrain}=await import('./em_strain_plot.js')
  const flat=strainPalette([{strain_pct:-1}])
  expect(flat.color(-1)).toBe('rgb(64,226,194)')
  const root=document.createElement('div')
  const ctx=new Proxy({}, {get:()=>()=>{}})
  const canvas=vi.spyOn(HTMLCanvasElement.prototype,'getContext').mockReturnValue(ctx)
  try{
    const frames=[2,-1,2].map((strain_pct,i)=>({frame_index:i*2,strain_pct,values:[[1+i,1,1],[2,1,1]]}))
    const mean=frames[0].values
    const series={frames,ensemble_mean:mean,bins:[{mean,center_pct:0,count:3,strain_pct:1}]}
    renderStrain(root,{wavelengths_nm:[500,550],modes:{longitudinal:series,average:series}},5)
    const bin=root.querySelector('[data-bin]')
    bin.value='frames';bin.onchange()
    const lines=root.querySelectorAll('polyline')
    expect(lines).toHaveLength(3)
    expect(lines[0].getAttribute('stroke')).toBe(lines[2].getAttribute('stroke'))
    expect(lines[0].getAttribute('stroke')).not.toBe(lines[1].getAttribute('stroke'))
    expect(lines[0].getAttribute('points').split(' ')[1]).toBe(lines[2].getAttribute('points').split(' ')[1])
    expect(lines[1].textContent).toContain('Frame 3 · -1.000%')
    const mode=root.querySelector('[data-mode]')
    mode.value='average';mode.onchange()
    expect(bin.value).toBe('frames')
    root.querySelector('tbody tr').click()
    expect(root.querySelectorAll('polyline')).toHaveLength(1)
    expect(root.querySelector('[data-strain-key]').hidden).toBe(true)
  }finally{canvas.mockRestore()}
})
