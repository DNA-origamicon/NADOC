// @vitest-environment jsdom
import {expect, it, vi} from 'vitest'
import {initSpectrum, spectrumGraph} from './em_spectrum.js'

const samples = [400, 500, 600].map((w,i)=>({wavelength_nm:w, extinction_nm2:i+2, absorption_nm2:i+1, scattering_nm2:1}))
it('uses actual wavelength positions and independent ticks, labels and grids',()=>{
  const graph = spectrumGraph(samples, {x:4,y:3,labels:false,grid:'vertical'}, ['extinction'])
  expect(graph).toContain('polyline')
  expect(graph).not.toContain('Wavelength (nm)')
  expect(graph.match(/class="grid"/g)).toHaveLength(5)
  expect(graph.match(/<polyline/g)).toHaveLength(1)
})
it('cancels stale snapshots, updates style locally and removes the inset',async()=>{
  document.body.innerHTML='<div id="canvas-area"></div><input type="checkbox">'
  const toggle=document.querySelector('input')
  let key='a'
  const api={_request:vi.fn().mockResolvedValue({samples,gap_warning:'Small gap'})}
  const onGap=vi.fn()
  const plot=initSpectrum({toggle,api,onGap,fingerprint:()=>key,input:()=>({particles:[]})})
  toggle.click()
  await vi.waitFor(()=>expect(document.querySelectorAll('#em-spectrum polyline')).toHaveLength(3))
  const root=document.getElementById('em-spectrum')
  expect(root.parentElement.id).toBe('canvas-area')
  expect(root.textContent).not.toContain('Small gap')
  expect(onGap).toHaveBeenCalledWith('Small gap')
  expect(root.querySelector('[data-y-label] title').textContent).toContain('Whole design')
  root.querySelector('[data-gear]').click()
  expect(root.querySelector('form').hidden).toBe(false)
  root.querySelector('[name=labels]').click()
  expect(root.querySelector('svg[data-graph]').textContent).not.toContain('Wavelength')
  expect(api._request).toHaveBeenCalledTimes(1)
  root.querySelector('[name=start_nm]').value='450'
  root.querySelector('[type=submit]').click()
  expect(api._request.mock.lastCall[2].start_nm).toBe(450)
  key='b'
  plot.check()
  expect(onGap).toHaveBeenLastCalledWith(null)
  expect(api._request.mock.lastCall[3].signal.aborted).toBe(true)
  expect(root.querySelector('polyline')).toBeNull()
  toggle.click()
  expect(root.hidden).toBe(true)
  plot.dispose()
  expect(root.isConnected).toBe(false)
})

it('explains shell rejection and does not substitute uncoated particles',async()=>{
  document.body.innerHTML='<input type="checkbox">'
  const toggle=document.querySelector('input')
  const api={_request:vi.fn(async (_method,_path,_payload,options)=>{
    options.onError(422,'DNA dielectric shells overlap or touch.')
    return null
  })}
  const plot=initSpectrum({toggle,api,fingerprint:()=>1,input:()=>({shell:{model:'manual',thickness_nm:4}})})
  toggle.click()
  await vi.waitFor(()=>expect(document.querySelector('#em-spectrum p').textContent).toMatch(/shells overlap/))
  expect(api._request).toHaveBeenCalledTimes(1)
  expect(api._request.mock.calls[0][2].shell.model).toBe('manual')
  expect(document.querySelector('#em-spectrum [data-csv]').disabled).toBe(true)
  plot.dispose()
})

it('compares selected isolated sizes and reports only resolved extinction shifts',async()=>{
  document.body.innerHTML='<input type="checkbox">'
  const toggle=document.querySelector('input')
  const fit={center_nm:500,height_nm2:4,start_nm:400,stop_nm:600,curvature:-.0001}
  const api={_request:vi.fn().mockResolvedValueOnce({samples,peak_fit:fit})
    .mockResolvedValueOnce({isolated:[
      {diameter_nm:10,count:12,samples,peak_fit:{...fit,center_nm:495}},
      {diameter_nm:15,count:1,samples,peak_fit:null}
    ]})}
  const plot=initSpectrum({toggle,api,fingerprint:()=>1,input:()=>({particles:[],shell:{model:'none'}})})
  toggle.click()
  const root=document.getElementById('em-spectrum')
  await vi.waitFor(()=>expect(root.querySelectorAll('polyline')).toHaveLength(3))
  root.querySelector('[data-gear]').click()
  root.querySelector('[name=peakFit]').click()
  root.querySelector('[name=compare]').click()
  root.querySelector('[type=submit]').click()
  await vi.waitFor(()=>expect(root.querySelectorAll('[data-isolated]')).toHaveLength(3))
  expect(api._request.mock.lastCall[2]).toMatchObject({isolated_only:true,start_nm:400,shell:{model:'none'}})
  expect(root.querySelectorAll('[data-fit]')).toHaveLength(2)
  expect(root.textContent).toContain('+5.0 nm')
  const sizes=root.querySelector('[data-sizes]')
  sizes.value='1'
  sizes.dispatchEvent(new Event('change'))
  expect(root.textContent).not.toContain('+5.0 nm')
  expect(root.textContent).toContain('unresolved')
  root.querySelector('.series [name=extinction]').click()
  expect(root.querySelector('[data-fit]')).toBeNull()
  expect(api._request).toHaveBeenCalledTimes(2)
  plot.dispose()
})

it('separates per-particle amplitude, shape and shared relative OD scaling',async()=>{
  const {scaleSpectrum}=await import('./em_spectrum_scale.js')
  const main={samples,peak_fit:{center_nm:500,height_nm2:4,curvature:-2}}
  const ref={samples:samples.map(r=>({...r,extinction_nm2:r.extinction_nm2/24}))}
  const equal=scaleSpectrum(main,ref,'particle',12)
  expect(equal.main.samples[2].extinction_nm2).toBeCloseTo(4/12)
  expect(equal.reference.samples[2].extinction_nm2).toBeCloseTo(4/24)
  const relative=scaleSpectrum(main,ref,'relative',12)
  expect(relative.main.samples[2].extinction_nm2).toBe(2)
  expect(relative.reference.samples[2].extinction_nm2).toBe(1)
  expect(relative.main.peak_fit).toMatchObject({center_nm:500,height_nm2:2,curvature:-1})
  const normalized=scaleSpectrum(main,ref,'peak',12)
  for(const curve of [normalized.main,normalized.reference]){
    expect(curve.samples[2]).toMatchObject({extinction_nm2:1,absorption_nm2:1,scattering_nm2:1})
  }
  expect(main.samples[2].extinction_nm2).toBe(4)
  expect(scaleSpectrum(main,null,'relative',12)).toBeNull()
})
