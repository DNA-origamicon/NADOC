import {test, expect} from '@playwright/test'
import {guardNativeLease} from './native_lease_guard.js'

test.use({launchOptions:{args:['--enable-unsafe-webgpu']}})
guardNativeLease(test)
// Generic display primitives only; no designs/jobs/downloads are written.
// Native scratch is lease-owned, with afterEach and server shutdown fallbacks.
// Standard reporter/global teardown own reports and bridge credentials.
test.beforeEach(async ({page}) => {
  await page.route('**/render-reuse-check', r => r.fulfill({contentType:'text/html',body:'<html></html>'}))
  await page.goto('/render-reuse-check')
})

test('WebGPU reuses preparation across camera movement and invalidates material edits', async ({page}) => {
  test.setTimeout(180000)
  const errors=[];page.on('pageerror',e=>errors.push(e.message))
  const result=await page.evaluate(async()=>{
    const T=await import('/node_modules/.vite/deps/three.js')
    const {createPhotoMode}=await import('/src/scene/photo_mode.js')
    const scene=new T.Scene(),camera=new T.PerspectiveCamera(45,1,.1,100);camera.position.z=6
    const mesh=new T.Mesh(new T.SphereGeometry(1,12,8),new T.MeshStandardMaterial({color:0xaa6633}));scene.add(mesh)
    const renderer=new T.WebGLRenderer();renderer.setSize(64,64)
    const mode=createPhotoMode({scene,camera,renderer,setRenderFn(){},resetRenderFn(){},setResizeCallback(){},clearResizeCallback(){}})
    mode.activate();mode.setPathTracing(true);mode.setPathTraceSamples(1);mode.setPathTraceExportBackend('webgpu')
    const session=mode.beginFrameSession(64,64)
    let pixels
    const render=async()=>{const start=performance.now();const canvas=await session.renderFrameToCanvas();pixels=canvas.getContext('2d').getImageData(0,0,64,64).data;return {...session.getDiagnostics(),ms:performance.now()-start}}
    try{
      const cold=await render();camera.position.x=.4;camera.lookAt(0,0,0)
      const warm=await render(),warmPixels=pixels.slice(),roughness=mesh.material.roughness;mesh.material.roughness=.23
      const changed=await render();mesh.material.roughness=roughness;await render()
      let max=0;for(let i=0;i<pixels.length;i++)max=Math.max(max,Math.abs(pixels[i]-warmPixels[i]))
      return {cold,warm,changed,max}
    }finally{await session.dispose();mode.deactivate();mesh.geometry.dispose();mesh.material.dispose();renderer.dispose()}
  })
  console.log('WEBGPU_REUSE',JSON.stringify(result))
  expect(result.cold).toMatchObject({updates:1,reusedPreparations:0})
  expect(result.warm).toMatchObject({updates:1,reusedPreparations:1})
  expect(result.changed).toMatchObject({updates:2,reusedPreparations:1})
  expect(result.max).toBeLessThanOrEqual(1)
  expect(errors).toEqual([])
})

test('two Smooth EM fields share depth and preserve additive pixels', async ({page})=>{
  const result=await page.evaluate(async()=>{
    const T=await import('/node_modules/.vite/deps/three.js')
    const {createEMFieldOverlay}=await import('/src/scene/em_field.js')
    const {volumeDepthDiagnostics}=await import('/src/scene/em_volume_depth.js')
    const scene=new T.Scene(),camera=new T.PerspectiveCamera(40,1,.01,100);camera.position.z=6
    const renderer=new T.WebGLRenderer();renderer.setSize(64,64);renderer.setClearColor(0)
    const target=new T.WebGLRenderTarget(64,64,{type:T.FloatType}),pixels=new Float32Array(64*64*4)
    const data={shape:[2,2,2],lower_nm:[-1,-1,-1],upper_nm:[1,1,1],origin_nm:[0,0,0],basis:[[1,0,0],[0,1,0],[0,0,1]],intensity:Array(8).fill(100),outside:Array(8).fill(true)}
    const a=createEMFieldOverlay(scene),b=createEMFieldOverlay(scene)
    const render=()=>{renderer.setRenderTarget(target);renderer.render(scene,camera);renderer.readRenderTargetPixels(target,0,0,64,64,pixels);return pixels.slice()}
    try{
      a.show(data,{mode:'smooth',minimum:3});const one=render()
      b.show(data,{mode:'smooth',minimum:3});const two=render(),shared=volumeDepthDiagnostics(scene,renderer)
      let error=0,peak=0;for(let i=0;i<one.length;i++)if(i%4!==3){error=Math.max(error,Math.abs(two[i]-2*one[i]));peak=Math.max(peak,one[i])}
      a.weight(.5);render();const weighted=volumeDepthDiagnostics(scene,renderer)
      camera.position.x=.2;camera.lookAt(0,0,0);render();const moved=volumeDepthDiagnostics(scene,renderer)
      a.dispose();b.dispose()
      return {error,peak,shared,weighted,moved,released:volumeDepthDiagnostics(scene,renderer)}
    }finally{a.dispose();b.dispose();target.dispose();renderer.dispose()}
  })
  console.log('EM_SHARED_DEPTH',JSON.stringify(result))
  expect(result.peak).toBeGreaterThan(.01);expect(result.error).toBeLessThan(.002)
  expect(result.shared).toEqual({renders:1,references:2})
  expect(result.weighted.renders).toBe(1);expect(result.moved.renders).toBe(2);expect(result.released).toBeNull()
})

test('native field updates retain geometry and match rebuilt frame pixels', async ({page})=>{
  test.skip(!process.env.NADOC_TEST_OPTIX,'Explicit native GPU check')
  test.setTimeout(240000)
  const result=await page.evaluate(async()=>{
    const T=await import('/node_modules/.vite/deps/three.js')
    const {createEMFieldOverlay}=await import('/src/scene/em_field.js')
    const {traceSnapshot}=await import('/src/scene/photo_renderer/path_trace_snapshot.js')
    const {nativeTracePayload}=await import('/src/scene/photo_renderer/path_trace_native_payload.js')
    const {nativeTraceVolumes}=await import('/src/scene/photo_renderer/path_trace_volumes.js')
    const {requestOptix}=await import('/src/scene/photo_renderer/path_trace_errors.js')
    const {createNativeSession}=await import('/src/scene/photo_renderer/path_trace_native_session.js')
    const scene=new T.Scene(),camera=new T.PerspectiveCamera(45,1,.1,100);camera.position.z=6;camera.updateMatrixWorld(true)
    const mesh=new T.Mesh(new T.SphereGeometry(.8,24,16),new T.MeshStandardMaterial({color:0xcccccc,metalness:.9,roughness:.1}));scene.add(mesh)
    const overlay=createEMFieldOverlay(scene);let data={shape:[2,2,2],lower_nm:[-1,-1,-1],upper_nm:[1,1,1],origin_nm:[0,0,1.5],basis:[[1,0,0],[0,1,0],[0,0,1]],intensity:Array(8).fill(100),outside:Array(8).fill(true)}
    const env=new T.DataTexture(new Float32Array([.05,.05,.05,1]),1,1,T.RGBAFormat,T.FloatType),lease=await createNativeSession()
    const frame={width:64,height:64,samples:32,camera:{matrix:camera.matrixWorld.toArray(),projection:camera.projectionMatrix.toArray(),orthographic:false}}
    const render=async payload=>{const r=await requestOptix(`/${lease.id}/frame`,{...payload,...frame});return {pixels:new Float32Array(await r.arrayBuffer()),stats:JSON.parse(r.headers.get('X-NADOC-Render-Stats'))}}
    const full=async()=>{const snapshot=traceSnapshot(scene,camera,64,{compactEM:true});try{return await render(nativeTracePayload(snapshot,env,scene,{bgColor:'#000000'}))}finally{snapshot.dispose()}}
    try{
      overlay.show(data,{mode:'smooth',minimum:3});const cold=await full(),rows=[]
      for(const change of [()=>overlay.weight(.5),()=>{data={...data,intensity:Array(8).fill(50)};overlay.show(data,{mode:'smooth',minimum:3})},()=>{data={...data,origin_nm:[.2,0,1.5]};overlay.show(data,{mode:'smooth',minimum:3})},()=>overlay.show(data,{mode:'smooth',minimum:3,colormap:'magma'})]){
        change();const warm=await render({reuse_scene:true,volumes:nativeTraceVolumes(scene),smoothEM:true})
        await render({reuse_scene:true,volumes:[],smoothEM:false})
        const rebuilt=await full()
        let max=0,signal=0;for(let i=0;i<warm.pixels.length;i++){max=Math.max(max,Math.abs(warm.pixels[i]-rebuilt.pixels[i]));if(i%4!==3)signal+=warm.pixels[i]}
        rows.push({max,signal,warm:warm.stats,rebuilt:rebuilt.stats})
      }
      const removed=await render({reuse_scene:true,volumes:[],smoothEM:false})
      return {cold:cold.stats,rows,removed:removed.stats}
    }finally{await lease.close();overlay.dispose();mesh.geometry.dispose();mesh.material.dispose();env.dispose()}
  })
  console.log('NATIVE_FIELD_REUSE',JSON.stringify(result))
  expect(result.cold.pixel_delivery).toBe('pipe')
  for(const row of result.rows){expect(row.warm.scene_reused).toBe(true);expect(row.warm.em_volume_updates.builds).toBe(0);expect(row.max).toBeLessThan(.0001);expect(row.signal).toBeGreaterThan(0)}
  expect(result.rows[0].warm.em_volume_updates.attributes).toBe(1)
  expect(result.rows[1].warm.em_volume_updates.attributes).toBe(1)
  expect(result.rows[2].warm.em_volume_updates.transforms).toBe(1)
  expect(result.removed.scene_reused).toBe(true)
})
