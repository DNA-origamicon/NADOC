import {test,expect} from '@playwright/test'
import {readFile,mkdir,writeFile,unlink} from 'node:fs/promises'
import {createHash} from 'node:crypto'
import {guardNativeLease} from './native_lease_guard.js'

test.use({launchOptions:{args:['--enable-gpu','--ignore-gpu-blocklist','--use-angle=gl']}})
guardNativeLease(test)
// Explicit read-only legacy benchmark. No molecular authoring or saved design.
// Source is hashed before/after; saves are blocked, session cache is disabled by
// the standard config. Native leases have afterEach/server-shutdown cleanup.
// Retained evidence is benchmark.json and four PNGs, plus partial.json on failure.
// Evidence stays in the declared
// development directory; reports and bridge credentials use standard teardown.
test('Plasmonic fixed versus adaptive Native OptiX with and without Smooth EM',async({page})=>{
  test.skip(!process.env.NADOC_ADAPTIVE_BENCHMARK,'Explicit native design benchmark')
  expect(process.env.NADOC_WORKSPACE,'Run this benchmark with an isolated temporary workspace').toBeTruthy()
  test.setTimeout(1800000)
  const source=new URL('../../workspace/Plasmonic_test.nadoc',import.meta.url)
  const bytes=await readFile(source),hash=b=>createHash('sha256').update(b).digest('hex'),sourceHash=hash(bytes),design=JSON.parse(bytes)
  const particles=design.nanoparticles.map(p=>({id:p.id,diameter_nm:p.diameter_nm,center_nm:[3,7,11].map(i=>p.pose.values[i])}))
  const pose=design.camera_poses[0]
  const output=new URL('../../.development-artifacts/adaptive-plasmonic/',import.meta.url)
  await mkdir(output,{recursive:true})
  await page.exposeFunction('saveAdaptiveEvidence',async(name,data)=>{
    if(name==='partial.json')await writeFile(new URL(name,output),JSON.stringify(data,null,2))
    else if(/^(with|without)-em-(fixed|adaptive)\.png$/.test(name))await writeFile(new URL(name,output),Buffer.from(data.split(',')[1],'base64'))
    else throw new Error('Unexpected benchmark evidence')
  })
  const errors=[];page.on('pageerror',e=>errors.push(e.message))
  page.on('console',m=>{if(m.text().startsWith('ADAPTIVE_BENCH'))console.log(m.text())})
  await page.addInitScript(()=>localStorage.setItem('nadoc:preferences:v1',JSON.stringify({autosave:false})))
  await page.route('**/api/design/save*',r=>r.fulfill({status:403,json:{detail:'Read-only benchmark'}}))
  await page.route('**/api/library/open-part',async route=>{
    const response=await page.request.post('/api/design/load',{headers:route.request().headers(),data:{path:source.pathname}})
    await route.fulfill({response})
  })
  try{
    await page.setViewportSize({width:1280,height:900})
    await page.goto('/?doc=__e2e__adaptive-plasmonic&open=Plasmonic_test.nadoc')
    await page.waitForFunction(()=>window.__photoMode&&window.__nadocTest&&window.__nadocScene,{},{timeout:60000})
    await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/,{timeout:60000})
    await page.locator('#photo-lighting-enabled').evaluate(el=>{el.checked=true;el.dispatchEvent(new Event('change'))})
    await page.waitForFunction(()=>window.__photoMode.isActive())
    const result=await page.evaluate(async({particles,pose})=>{
      const mode=window.__photoMode,scene=window.__nadocScene
      const gl=document.getElementById('canvas').getContext('webgl2'),ext=gl.getExtension('WEBGL_debug_renderer_info')
      const browserRenderer=gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)
      console.log('ADAPTIVE_BENCH_GRAPHICS',browserRenderer)
      if(/swiftshader|llvmpipe|software/i.test(browserRenderer))throw new Error('Hardware browser graphics required for representative frame timings')
      const {createEMFieldOverlay}=await import('/src/scene/em_field.js')
      const overlay=createEMFieldOverlay(scene),width=960,height=540,samples=256
      mode.activate();mode.setBackground('solid','#000000');mode.setTraceDenoise(false)
      mode.setPathTraceExportBackend('optix');mode.setPathTraceSamples(samples);mode.setFOV(pose.fov)
      window.__nadocTest.applyCameraPoseForTest(pose)
      mode.setPathTracing(true)
      let stage=''
      const session=mode.beginFrameSession(width,height,{onProgress:p=>{if(p.stage!==stage){stage=p.stage;console.log('ADAPTIVE_BENCH_STAGE',p.stage,p.label)}}}),rows=[],images={},quality={}
      const pixels=canvas=>canvas.getContext('2d').getImageData(0,0,width,height).data.slice()
      const run=async(adaptive,em,record)=>{
        // Use the actual panel event path. Clearing the export cache ensures
        // repeated timing trials render rather than return a completed canvas.
        const box=document.getElementById('photo-trace-adaptive');box.checked=adaptive;box.dispatchEvent(new Event('change'))
        if(mode.getSettings().pathTraceAdaptive!==adaptive)throw new Error('Adaptive UI wiring failed')
        const start=performance.now(),canvas=await session.renderFrameToCanvas()
        const row={em,adaptive,total_ms:performance.now()-start,...session.getDiagnostics()}
        if(row.adaptive_sampling!==adaptive||row.reused)throw new Error('Wrong sampling policy or cached output')
        console.log('ADAPTIVE_BENCH_FRAME',JSON.stringify({record,...row}))
        if(record){rows.push(row);await window.saveAdaptiveEvidence('partial.json',{width,height,samples,rows,quality})}
        return {pixels:pixels(canvas),png:canvas.toDataURL('image/png')}
      }
      try{
        let solver_ms=0,field_samples=0,field_cells=0
        for(const em of [false,true]){
          if(em){
            const start=performance.now(),response=await fetch('/api/em-analysis/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({particles,shell:{model:'none'},sampling:'field_adaptive',resolution:33,solver:'multipole',polarization:'parallel',wavelength_nm:520})})
            if(!response.ok)throw new Error(await response.text())
            const field=await response.json();solver_ms=performance.now()-start;field_samples=field.intensity.length;field_cells=field.display_tetrahedra.length
            overlay.show(field,{mode:'smooth',minimum:3,lighting:'glow',opacity:1});mode.resync()
          }
          await run(false,em,false);await run(true,em,false)
          for(let repeat=0;repeat<3;repeat++){
            const outputs={}
            for(const adaptive of repeat%2?[true,false]:[false,true])outputs[adaptive?'adaptive':'fixed']=await run(adaptive,em,true)
            if(repeat===0){
              const a=outputs.fixed.pixels,b=outputs.adaptive.pixels;let square=0,absolute=0,max=0,n=0,foregroundSquare=0,foregroundN=0
              for(let i=0;i<a.length;i+=4)for(let c=0;c<3;c++){
                const difference=Math.abs(a[i+c]-b[i+c]);square+=difference*difference;absolute+=difference;max=Math.max(max,difference);n++
                if(Math.max(a[i],a[i+1],a[i+2])>10){foregroundSquare+=difference*difference;foregroundN++}
              }
              quality[em?'with_em':'without_em']={rmse_8bit:Math.sqrt(square/n),mae_8bit:absolute/n,max_8bit:max,foreground_rmse_8bit:Math.sqrt(foregroundSquare/foregroundN),foreground_fraction:foregroundN/n}
              for(const kind of ['fixed','adaptive']){
                const name=`${em?'with-em':'without-em'}-${kind}`;images[name]=outputs[kind].png
                await window.saveAdaptiveEvidence(`${name}.png`,outputs[kind].png)
              }
            }
          }
        }
        return {browserRenderer,width,height,samples,pose:{...pose,thumbnail:undefined},settings:mode.getSettings(),solver_ms,field_samples,field_cells,rows,quality,images}
      }finally{await session.dispose();overlay.dispose();mode.setPathTracing(false);mode.deactivate()}
    },{particles,pose})
    expect(errors).toEqual([]);expect(result.rows).toHaveLength(12)
    const {images,...report}=result
    for(const [name,url]of Object.entries(images))await writeFile(new URL(`${name}.png`,output),Buffer.from(url.split(',')[1],'base64'))
    await writeFile(new URL('benchmark.json',output),JSON.stringify({source:source.pathname,source_sha256:sourceHash,...report},null,2))
    await unlink(new URL('partial.json',output))
    console.log('ADAPTIVE_BENCH_RESULT',JSON.stringify({...report,settings:undefined}))
  }finally{expect(hash(await readFile(source))).toBe(sourceHash)}
})
