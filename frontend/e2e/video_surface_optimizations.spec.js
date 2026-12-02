/** Graphics-only app exercise. No molecular structure is authored or saved. */
import { test, expect } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const root=fileURLToPath(new URL('../../',import.meta.url))
const doc='__e2e__video-surface-optimizations'
test.afterEach(async({page,request})=>{
  await page.close()
  await request.delete(`${process.env.NADOC_E2E_API_BASE}/api/documents/${doc}`)
})
test('compiled trajectory surface retains rendered pixels and improves preparation',async({page})=>{
  test.setTimeout(90000)
  const errors=[];page.on('pageerror',e=>errors.push(e.message))
  const baseline=execFileSync('git',['show','HEAD:frontend/src/scene/surface_motion.js'],{cwd:root,encoding:'utf8'})
  await page.route('**/src/scene/__motion_baseline.js',r=>r.fulfill({contentType:'text/javascript',body:baseline}))
  await page.goto(`/?doc=${doc}`)
  await page.waitForFunction(()=>window.__nadocTest)
  const result=await page.evaluate(async()=>{
    const t=window.__nadocTest;t.pauseViewerRenderingForTest()
    document.getElementById('welcome-screen')?.classList.add('hidden')
    t.applyCameraPoseForTest({position:[1.5,1.5,9],target:[1.5,1.5,0],up:[0,1,0]})
    const {initSurfaceRenderer}=await import('/src/scene/surface_renderer.js')
    const before=await import('/src/scene/__motion_baseline.js')
    const after=await import('/src/scene/surface_motion.js')
    if(!await after.warmSurfaceMotion())throw new Error('Compiled surface asset did not load')
    const n=100,vertices=[],faces=[],keys=[],rest=[]
    for(let y=0;y<n;y++)for(let x=0;x<n;x++) {
      vertices.push(x*3/n,y*3/n,Math.sin(x*.2)*Math.cos(y*.2)*.1)
      if(x&&y){const i=y*n+x;faces.push(i,i-1,i-n,i-1,i-n-1,i-n)}
    }
    for(let i=0;i<500;i++){keys.push(['h',i,'FORWARD']);rest.push((i%25)*.12,Math.floor(i/25)*.15,0,1,0,0,0,0,1)}
    const mesh={vertices:new Float32Array(vertices),faces:new Uint32Array(faces)}
    const rows=[]
    for(const [name,module] of [['before',before],['after',after]]) {
      let start=performance.now();const motion=module.bindSurfaceMotion(mesh,keys,rest),bindMs=performance.now()-start
      const r=initSurfaceRenderer(t.scene),pixels=[],times=[]
      try {
        r.update(mesh)
        for(let k=0;k<8;k++) {
          const frame=rest.map((v,i)=>i%9===2?v+Math.sin(i*.1+k*.2)*.2:v)
          start=performance.now();const positions=motion.deform(frame);times.push(performance.now()-start)
          const data={...mesh,vertices:positions};r.applyPositionLerp(data,data,0)
          pixels.push(t.renderedPixelCensus())
        }
      } finally {r.dispose()}
      rows.push({name,bindMs,deformMs:times,pixels})
    }
    return rows
  })
  expect(result[0].pixels).toEqual(result[1].pixels)
  expect(result[1].pixels.every(p=>p.visible>100)).toBe(true)
  expect(new Set(result[1].pixels.map(p=>p.pixelHash)).size).toBeGreaterThan(1)
  expect(errors).toEqual([])
  console.log('SURFACE_MOTION_METRICS '+JSON.stringify(result.map(({pixels,...row})=>row)))
})
