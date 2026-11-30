import {test,expect} from '@playwright/test'
import {readFileSync,writeFileSync} from 'node:fs'

// Optical data only. Optional large fixture is owned/removed by the benchmark
// launcher; this test creates no NADOC document, download or persistent job.
test('compiled live EM solve and display preparation stages',async({page,request})=>{
 test.setTimeout(120000)
 const input={particles:[
  {id:'a',center_nm:[-12.5,0,0],diameter_nm:20},
  {id:'b',center_nm:[12.5,0,0],diameter_nm:20}],resolution:25,sampling:'adaptive',wavelength_nm:520}
 const response=await request.post('/api/em-analysis/solve',{data:input})
 expect(response.ok()).toBe(true)
 const solved=await response.json()
 expect(solved.field_evaluator).toBe('nadoc-native-exterior-vsh-v1')
 expect(solved.timing_seconds.field_grid).toBeGreaterThan(0)
 const nextResponse=await request.post('/api/em-analysis/solve',{data:{...input,wavelength_nm:650}})
 expect(nextResponse.ok()).toBe(true)
 const next=await nextResponse.json()
 expect(next.display_connectivity.cache_hit).toBe(true)
 expect(next.display_tetrahedra).toEqual(solved.display_tetrahedra)
 expect(next.intensity).not.toEqual(solved.intensity)
 const moved=structuredClone(input);moved.particles[1].center_nm[0]+=1
 const movedResponse=await request.post('/api/em-analysis/solve',{data:moved})
 expect(movedResponse.ok()).toBe(true)
 expect((await movedResponse.json()).display_connectivity.cache_hit).toBe(false)
 const data=process.env.NADOC_EM_DISPLAY_FIXTURE?JSON.parse(readFileSync(process.env.NADOC_EM_DISPLAY_FIXTURE,'utf8')):solved
 await page.route('**/compiled-em-fixture',r=>r.fulfill({contentType:'text/html',body:'<html><body></body></html>'}))
 await page.goto('/compiled-em-fixture')
 const result=await page.evaluate(async data=>{
  const {warmCompiledVolumes}=await import('/src/scene/em_compiled.js')
  if(!await warmCompiledVolumes())throw new Error('WASM unavailable')
  const {volumeGrid,prepareVolumeCells,prepareVolumeCellsReference}=await import('/src/scene/em_volume_data.js')
  const {createEMFieldOverlay}=await import('/src/scene/em_field.js')
  const T=await import('/node_modules/.vite/deps/three.js')
  const median=a=>a.sort((a,b)=>a-b)[Math.floor(a.length/2)]
  const start=performance.now(),grid=volumeGrid(data),grid_ms=performance.now()-start
  const cases=[]
  for(const minimum of [1,3]){
   const js=[],wasm=[];let expected,actual,maxRelativeDifference=0
   for(let i=0;i<9;i++)for(const compiled of (i%2?[true,false]:[false,true])){
    const start=performance.now(),cells=(compiled?prepareVolumeCells:prepareVolumeCellsReference)(data,grid,minimum),elapsed=performance.now()-start
    if(i>1)(compiled?wasm:js).push(elapsed)
    if(compiled)actual=cells;else expected=cells
   }
   if(actual.count!==expected.count)throw new Error(`Cell mismatch ${actual.count}/${expected.count}`)
   for(const key of Object.keys(actual.arrays))for(let i=0;i<actual.arrays[key].length;i++){
    const a=actual.arrays[key][i],b=expected.arrays[key][i]
    maxRelativeDifference=Math.max(maxRelativeDifference,Math.abs(a-b)/Math.max(1,Math.abs(b)))
   }
   cases.push({minimum,cells:actual.count,js_ms:median(js),wasm_ms:median(wasm),maxRelativeDifference})
  }
  const scene=new T.Scene(),show=[]
  for(let i=0;i<5;i++){
   const overlay=createEMFieldOverlay(scene)
   try{const start=performance.now();overlay.show(data,{mode:'smooth',minimum:3});show.push(performance.now()-start)}
   finally{overlay.dispose()}
  }
  return {grid_ms,cases,compiled_full_overlay_ms:median(show.slice(1)),samples:data.intensity.length,tetrahedra:grid.tetrahedra.length}
 },data)
 for(const row of result.cases)expect(row.maxRelativeDifference).toBeLessThan(1e-4)
 console.log('COMPILED_EM_STAGES',JSON.stringify(result))
 if(process.env.NADOC_EM_BENCHMARK_OUTPUT)writeFileSync(process.env.NADOC_EM_BENCHMARK_OUTPUT,JSON.stringify(result,null,2))
})
