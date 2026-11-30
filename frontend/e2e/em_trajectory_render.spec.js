import {test,expect} from '@playwright/test'

// Real EM trajectory jobs, synthetic optical/molecular-player inputs only.
// No documents or simulations authored. finally deletes jobs and native leases;
// isolated API shutdown is the failure/timeout backstop for all temporary state.
for(const backend of ['webgl','optix'])test(`simulation trajectory Smooth EM to Appearance ${backend}`,async({page})=>{
 test.skip(backend==='optix'&&!process.env.NADOC_TEST_OPTIX,'Explicit native GPU check')
 test.setTimeout(180000)
 await page.route('**/trajectory-em-render',r=>r.fulfill({contentType:'text/html',body:'<html><body><div><input id="oxdna-jobs-traj-slider"></div><input id="oxdna-jobs-traj-interpolate" type="checkbox"><div id="oxdna-jobs-viz-body"></div><div><input id="md-jobs-traj-slider"></div><input id="md-jobs-traj-interpolate" type="checkbox"><div id="md-jobs-viz-body"></div></body></html>'}))
 await page.goto('/trajectory-em-render')
 const result=await page.evaluate(async backend=>{
  const T=await import('/node_modules/.vite/deps/three.js')
  const {initEMSimulation}=await import('/src/ui/em_simulation.js')
  const {saveEMSettings}=await import('/src/ui/em_settings.js')
  const {warmCompiledVolumes}=await import('/src/scene/em_compiled.js')
  const {settleEMExport,hasVisibleEM}=await import('/src/scene/em_export.js')
  const {nativeTraceVolumes,nativeVolumeKey}=await import('/src/scene/photo_renderer/path_trace_volumes.js')
  const {createPhotoMode}=await import('/src/scene/photo_mode.js')
  if(!await warmCompiledVolumes())throw new Error('WASM unavailable')
  saveEMSettings({shell:'none',sampling:'adaptive',resolution:25,mode:'smooth',minimum:3,lighting:'illuminate'})
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(45,1,.1,200)
  camera.position.set(0,15,45);camera.lookAt(0,0,0)
  const renderer=new T.WebGLRenderer({preserveDrawingBuffer:true});renderer.setSize(96,96);document.body.append(renderer.domElement)
  const particles=[{id:'a',diameter_nm:5,center_nm:[-6,0,0]},{id:'b',diameter_nm:5,center_nm:[6,0,0]}]
  const spheres=particles.map(p=>{const mesh=new T.Mesh(new T.SphereGeometry(2.5,12,8),new T.MeshStandardMaterial({color:0x777777,roughness:.3}));mesh.position.fromArray(p.center_nm);scene.add(mesh);return mesh})
  const frames=[new Float32Array([-6,0,0,1,0,0,6,0,0,1,0,0]),new Float32Array([-5,0,0,1,0,0,6,0,0,1,0,0])]
  const data={key:'synthetic-trajectory',keys:[['__gold__',0],['__gold__',1]],frames,frameStart:10,frameStep:2,currentIndex:10,playing:false}
  let preparePlayback,feature,mode,session,timer,current=particles.map(p=>({...p,center_nm:[...p.center_nm]}))
  const jobs=new Set(),deletions=[],fields=[],payloads=[],nativeCounts=[]
  const api={_request:async(method,path,payload,options={})=>{
   const response=await fetch('/api'+path,{method,signal:options.signal,headers:{'Content-Type':'application/json'},...(payload?{body:JSON.stringify(payload)}:{})})
   if(!response.ok)throw new Error(await response.text())
   const value=await response.json()
   if(method==='POST'&&path==='/em-analysis/trajectories'){jobs.add(value.id);payloads.push(payload)}
   if(path.includes('/frames/'))fields.push(value)
   return value
  }}
  const originalRequest=api._request
  api._request=(...args)=>{const task=originalRequest(...args);if(args[0]==='DELETE')deletions.push(task);return task}
  const display={isActive:()=>true,mode:()=> 'trajectory',activeJobId:()=> 'synthetic',emTrajectory:()=>data,setEMPlaybackPreparation:fn=>{preparePlayback=fn}}
  const wait=async predicate=>{const end=performance.now()+60000;while(!predicate()){if(performance.now()>end)throw new Error('Trajectory preparation timed out');await new Promise(r=>setTimeout(r,100));await feature.tick()}}
  const inspect=()=>{
   const meshes=[];scene.traverseVisible(o=>{if(o.userData.emVolume)meshes.push(o)})
   if(!meshes.length||meshes.some(m=>m.userData.emPreparationBackend!=='wasm-cpp'))throw new Error('Trajectory did not use compiled Smooth EM')
   return nativeTraceVolumes(scene)
  }
  const pixels=canvas=>{const copy=document.createElement('canvas');copy.width=canvas.width;copy.height=canvas.height;const ctx=copy.getContext('2d');ctx.drawImage(canvas,0,0);return ctx.getImageData(0,0,copy.width,copy.height).data}
  const colored=p=>{let n=0;for(let i=0;i<p.length;i+=4)if(Math.max(p[i],p[i+1],p[i+2])-Math.min(p[i],p[i+1],p[i+2])>15)n++;return n}
  try{
   feature=initEMSimulation({scene,api,store:{getState:()=>({})},displays:{oxdna:()=>display,md:()=>display},captureSimulation:()=>current,openSettings(){},
    addFrameCallback:fn=>{timer=setInterval(()=>void fn(),100)},removeFrameCallback:()=>clearInterval(timer)})
   await feature.tick()
   document.querySelector('#oxdna-jobs-viz-body [data-em-trajectory]').click()
   document.querySelector('.modal__actions .btn--primary').click()
   await wait(()=>!!preparePlayback)
   if(!await preparePlayback([10,12]))throw new Error('Playback could not prepare both optical endpoints')
   await settleEMExport(scene)
   const first=inspect(),firstKey=nativeVolumeKey(first)
   mode=createPhotoMode({scene,camera,renderer,setRenderFn(){},resetRenderFn(){},setResizeCallback(){},clearResizeCallback(){}})
   mode.activate()
   // Exercise raster session palette wiring before switching to path tracing.
   session=mode.beginFrameSession(64,64)
   const freshPalette=session.requiresFreshPalette();await session.dispose();session=null
   mode.setPathTracing(true);mode.setPathTraceSamples(2);mode.setPathTraceExportBackend(backend)
   session=mode.beginFrameSession(64,64)
   const firstPixels=pixels(await session.renderFrameToCanvas())
   if(backend==='optix')nativeCounts.push({actual:session.getDiagnostics().em_volume_cells,expected:first.reduce((n,v)=>n+v.values.byteLength/16,0)})
   const blended=frames[0].map((v,i)=>(v+frames[1][i])/2)
   data.transition={from:10,to:12,t:.5,frame:blended};data.playing=true
   current=current.map((p,i)=>({...p,center_nm:Array.from(blended.slice(i*6,i*6+3))}));spheres.forEach((m,i)=>m.position.fromArray(current[i].center_nm))
   await settleEMExport(scene)
   const blend=inspect(),weights=blend.map(v=>v.weight)
   const blendPixels=pixels(await session.renderFrameToCanvas())
   if(backend==='optix')nativeCounts.push({actual:session.getDiagnostics().em_volume_cells,expected:blend.reduce((n,v)=>n+v.values.byteLength/16,0)})
   delete data.transition;data.currentIndex=12;data.playing=false
   current=current.map((p,i)=>({...p,center_nm:Array.from(frames[1].slice(i*6,i*6+3))}));spheres.forEach((m,i)=>m.position.fromArray(current[i].center_nm))
   await settleEMExport(scene)
   const lastKey=nativeVolumeKey(inspect()),lastPixels=pixels(await session.renderFrameToCanvas())
   current[0]={...current[0],center_nm:[40,0,0]}
   let rejected=false;try{await settleEMExport(scene)}catch{rejected=true}
   const cleared=!hasVisibleEM(scene)
   await session.dispose();session=null
   // NAMD fixed-core trajectory: moving DNA must not invent nanoparticle motion.
   document.querySelector('#oxdna-jobs-viz-body [data-em-toggle]').click()
   current=particles.map(p=>({...p,center_nm:[...p.center_nm]}))
   spheres.forEach((m,i)=>m.position.fromArray(current[i].center_nm))
   data.keys=[['dna',0]];data.frames=[new Float32Array([0,0,0,1,0,0]),new Float32Array([1,0,0,1,0,0])];data.currentIndex=10;data.key='fixed-core-trajectory'
   preparePlayback=null
   document.querySelector('#md-jobs-viz-body [data-em-trajectory]').click()
   const fixedNotice=document.querySelector('[role=dialog]').textContent.includes('fixed spheres')
   document.querySelector('.modal__actions .btn--primary').click()
   await wait(()=>!!preparePlayback)
   if(!await preparePlayback([10,12]))throw new Error('NAMD EM frames unavailable')
   await settleEMExport(scene);inspect()
   const submitted=payloads.at(-1).frames
   return {freshPalette,weights,rejected,cleared,nativeCounts,changed:firstKey!==lastKey,colors:[firstPixels,blendPixels,lastPixels].map(colored),fixedNotice,
    fixedPositions:JSON.stringify(submitted[0].input.particles)===JSON.stringify(submitted[1].input.particles),frames:fields.length}
  }finally{
   clearInterval(timer);await session?.dispose();mode?.deactivate();feature?.dispose()
   await Promise.allSettled(deletions)
   for(const id of jobs)await fetch(`/api/em-analysis/trajectories/${id}`,{method:'DELETE'})
   spheres.forEach(m=>{m.geometry.dispose();m.material.dispose()});renderer.dispose()
  }
 },backend)
 console.log('TRAJECTORY_EM_RENDER',backend,JSON.stringify(result))
 expect(result.freshPalette).toBe(true);expect(result.weights).toEqual([.5,.5]);expect(result.changed).toBe(true)
 expect(result.rejected).toBe(true);expect(result.cleared).toBe(true)
 expect(result.colors.every(n=>n>10)).toBe(true)
 expect(result.fixedNotice).toBe(true);expect(result.fixedPositions).toBe(true);expect(result.frames).toBeGreaterThanOrEqual(4)
 for(const row of result.nativeCounts){expect(row.actual).toBeGreaterThan(0);expect(row.actual).toBe(row.expected)}
})
