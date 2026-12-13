import { copyFileSync, readFileSync, writeFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import path from 'node:path'
import { test, expect } from '@playwright/test'
import { withHistoryFixture } from './helpers/deformation_history.js'
import { inspectViewport } from './helpers/viewport_validation.js'
import { readReadinessEvidence } from './attachment_readiness_evidence.js'
import { runConsecutiveQualification } from './attachment_readiness_qualification.js'
import { qualifyNativeRecovery, qualifySequenceLabels } from './attachment_recovery_qualification.js'
import { captureIncrementalScene, qualifyIncrementalScene } from './attachment_incremental_qualification.js'

// All parts, project revisions, profile and caches belong to the launcher's
// finally-cleaned root. Only the explicit report and its PNG persist for review.
// Source bytes are copied unchanged; attachment uses the ordinary recorded UI.
test('overhang selection through resolved attachment feature', async ({page,request})=>{
  page.setDefaultTimeout(20000)
  const source=process.env.NADOC_RECOVERED_PART, output=process.env.NADOC_ATTACHMENT_BENCHMARK_REPORT
  if(!source||!output||!path.isAbsolute(output))throw new Error('Set source and absolute report paths')
  const hash=()=>createHash('sha256').update(readFileSync(source)).digest('hex')
  const original=hash(), report={sourceSha256:original,skipped:[],deferred:[],selection:'ordinary selection controller and UI attachment handler'}
  report.experimentalVariants=process.env.NADOC_ATTACHMENT_VARIANT || null
  report.profileEnabled=process.env.NADOC_ATTACHMENT_PROFILE==='1'
  report.shaderObservationEnabled=process.env.NADOC_ATTACHMENT_SHADER_OBSERVE==='1'
  report.fullGeometryOracleEnabled=process.env.NADOC_ATTACHMENT_VERIFY_REUSE==='1'
  const immediate=process.env.NADOC_ATTACHMENT_IMMEDIATE==='1'
  report.selectionMode=immediate?'immediate-after-picker':'after-worker-ready'
  if(immediate&&(report.experimentalVariants??'').split(',').filter(Boolean).some(variant=>variant!=='trace-http'))
    throw new Error('Immediate readiness qualification permits only observational trace-http instrumentation')
  report.http=[]
  page.on('request',r=>{if(r.url().includes('/attach-overhang')||r.url().includes('/evaluation/jobs'))report.http.push({path:new URL(r.url()).pathname,method:r.method(),body:r.postData()})})
  const observedResponses=[]
  page.on('response',r=>{
    if((new URL(r.url()).pathname==='/api/design'&&r.url().includes('include_geometry=true'))
      ||(new URL(r.url()).pathname.endsWith('/attach-overhang')&&r.request().method()==='POST')
      ||(new URL(r.url()).pathname.includes('/evaluation/jobs/')&&new URL(r.url()).pathname.endsWith('/commit')))observedResponses.push(r)
  })
  try {
    await withHistoryFixture({page,request},'bend',async ({root,headers,checkpoint})=>{
      if(report.shaderObservationEnabled)await page.evaluate(async()=>{
        const {observeAttachmentShaders}=await import('/e2e/attachment_shader_observation.js')
        const t=window.__nadocTest
        window.__attachmentShaderObserver=observeAttachmentShaders(t.experimentalRenderer,t.scene)
      })
      const copy=path.join(root,'workspace','__e2e__attachment-latency.nadoc')
      copyFileSync(source,copy)
      report.sourceLoadMs=await page.evaluate(async file=>{
        const started=performance.now()
        if(!await (await import('/src/api/client.js')).loadDesign(file))throw new Error('Part load failed')
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
        return performance.now()-started
      },copy)
      console.log('Attachment latency: source loaded')
      await page.evaluate(async()=>{
        window.__attachmentPoseAudit=(await import('/e2e/attachment_pose_audit.js')).auditRenderedAttachment
      })
      if(process.env.NADOC_ATTACHMENT_CONSECUTIVE==='1') {
        await runConsecutiveQualification({page,request,headers,report,output})
        return
      }
      if(process.env.NADOC_ATTACHMENT_VERIFY_RECOVERY==='1')await page.evaluate(async()=>{
        ;(await import('/e2e/attachment_native_state.js')).installNativeStateSnapshots()
        window.__attachmentCaptureNativeState('before')
      })
      const before=(await checkpoint()).design
      const alreadyAttached=process.env.NADOC_ATTACHMENT_CASE==='already-attached-second'
      report.attachmentCase=alreadyAttached?'already-attached-second':'unattached-nearest-free'
      const owner=before.nanoparticle_conjugations.find(c=>alreadyAttached?c.surface_strands.some(s=>s.bound_overhang_id):c.surface_strands.every(s=>!s.bound_overhang_id))
      const particle=before.nanoparticles.find(p=>p.id===owner.nanoparticle_id)
      const center=[particle.pose.values[3],particle.pose.values[7],particle.pose.values[11]]
      const occupied=new Set(before.nanoparticle_conjugations.flatMap(c=>c.surface_strands.map(s=>s.bound_overhang_id)))
      const complement=owner.sequence.split('').reverse().map(b=>({A:'T',T:'A',C:'G',G:'C'})[b]).join('')
      const ranked=before.overhangs.filter(o=>!o.auxiliary_endpoint&&o.sequence===complement)
        .sort((a,b)=>Math.hypot(...a.pivot.map((v,i)=>v-center[i]))-Math.hypot(...b.pivot.map((v,i)=>v-center[i])))
      const target=alreadyAttached?ranked[1]:ranked.find(o=>!occupied.has(o.id))
      expect(target).toBeTruthy()
      expect(occupied.has(target.id)).toBe(false)
      report.targetRank=ranked.indexOf(target)+1
      report.previousBindings=owner.surface_strands.filter(r=>r.bound_overhang_id).map(r=>r.bound_overhang_id)
      report.renderer=await page.evaluate(()=>{
        const gl=document.getElementById('canvas').getContext('webgl2'),ext=gl.getExtension('WEBGL_debug_renderer_info')
        return ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'unknown'
      })
      report.hardwareRendering=!/SwiftShader|llvmpipe|unknown/i.test(report.renderer)
      report.nanoparticleId=particle.id;report.overhangId=target.id
      await page.bringToFront()
      await page.evaluate(c=>window.__nadocTest.applyCameraPoseForTest({target:c,position:[c[0],c[1]+60,c[2]],up:[0,0,1]}),center)
      await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
      const point=await page.evaluate(id=>window.__nadocTest.nanoparticles.screenPosition(id),particle.id)
      await page.bringToFront()
      report.startupPointer=await page.evaluate(point=>({point,
        element:document.elementFromPoint(point.x,point.y)?.id,
        hit:window.__nadocTest.nanoparticles.hitAt(point)?.id}),point)
      expect(report.startupPointer.element).toBe('canvas')
      expect(report.startupPointer.hit).toBe(particle.id)
      await page.mouse.click(point.x,point.y,{button:'right'})
      await expect.poll(()=>page.evaluate(()=>window.__nadocTest.nanoparticles.selected()?.id)).toBe(particle.id)
      let preparationResponse
      if(!immediate) {
        // Observe the native reservation in the browser, so Playwright action
        // scheduling and its post-click wait are not counted as worker work.
        // The original fetch promise still goes unchanged to the application.
        await page.evaluate(headers=>{
          performance.setResourceTimingBufferSize(10000)
          const originalFetch=window.fetch
          window.__attachmentWarmupObservation=new Promise((resolve,reject)=>{
            window.fetch=function(...args) {
              const result=originalFetch.apply(this,args)
              const url=String(args[0]?.url??args[0])
              if(url.endsWith('/attach-overhang/prepare')) {
                window.fetch=originalFetch
                ;(async()=>{
                  const response=await result,prepared=await response.clone().json()
                  if(!response.ok||!prepared.warmup_id)throw new Error('Native attachment reservation failed')
                  const pickerOpenedAt=window.__nadocTest.store.getState().nanoparticleAttachmentStatus?.pickerOpenedAt
                  if(!Number.isFinite(pickerOpenedAt))throw new Error('Native picker begin timestamp is missing')
                  const reservationResolvedMs=performance.now()-pickerOpenedAt
                  const observations=[{atMs:reservationResolvedMs,source:'prepare',...prepared}]
                  let status=prepared
                  while(status.status!=='ready') {
                    if(performance.now()-pickerOpenedAt>120000)throw new Error('Attachment warmup timed out')
                    const started=performance.now()
                    const polled=await originalFetch(`/api/design/nanoparticle-attachment-warmup/${prepared.warmup_id}`,{headers})
                    status=await polled.json()
                    observations.push({atMs:performance.now()-pickerOpenedAt,source:'status',
                      durationMs:performance.now()-started,...status})
                    if(!polled.ok||['absent','unavailable'].includes(status.status))throw new Error('Attachment warmup unavailable: '+JSON.stringify(status))
                    if(status.status!=='ready')await new Promise(resolve=>setTimeout(resolve,25))
                  }
                  const warmupMs=performance.now()-pickerOpenedAt
                  resolve({warmupMs,reservationResolvedMs,warmupObservations:observations,
                    warmupReadyStatus:status,warmupClock:'native begin() through browser-observed ready',
                    warmupRequests:performance.getEntriesByType('resource')
                      .filter(r=>r.startTime>=pickerOpenedAt&&(r.name.includes('/attach-overhang/prepare')||r.name.includes('/nanoparticle-attachment-warmup/')))
                      .map(r=>({path:new URL(r.name).pathname,startMs:r.startTime-pickerOpenedAt,durationMs:r.duration,
                        requestStartMs:r.requestStart-pickerOpenedAt,responseStartMs:r.responseStart-pickerOpenedAt,
                        responseEndMs:r.responseEnd-pickerOpenedAt,encodedBytes:r.encodedBodySize,decodedBytes:r.decodedBodySize}))})
                })().catch(reject)
              }
              return result
            }
          })
        },headers)
        await page.getByRole('button',{name:'Attach to overhang',exact:true}).click()
        console.log('Attachment latency: picker opened')
        Object.assign(report,await page.evaluate(()=>window.__attachmentWarmupObservation))
        expect(report.warmupReadyStatus).toMatchObject({worker_ready:true,source_prepared:true,geometry_prepared:true})
        if(process.env.NADOC_ATTACHMENT_REQUIRE_GEOMETRY_REUSE==='1')
          expect(report.warmupReadyStatus.geometry_reused).toBe(true)
        console.log('Attachment latency: warmup ready',report.warmupMs)
      } else report.warmupMs=null // no readiness wait is hidden before the pick
      // Playwright retains completed request timing even when the browser's
      // startup resource buffer has filled. No response bodies are read here.
      report.nativeBaselineSetup=observedResponses
        .filter(r=>new URL(r.url()).pathname==='/api/design'&&r.url().includes('compact_geometry=true'))
        .map(r=>({durationMs:r.request().timing().responseEnd}))
      if ((report.experimentalVariants ?? '').split(',').includes('delta-response')) {
        const started=Date.now()
        const warmed=await request.post('http://127.0.0.1:8004/api/__test__/attachment-display-warm',{headers})
        expect(warmed.ok(),await warmed.text()).toBe(true)
        report.displayPreparationMs=Date.now()-started
      }
      if ((report.experimentalVariants ?? '').split(',').includes('retain-programs')) {
        report.shaderPreparationMs=await page.evaluate(async preserveCallbacks=>{
          const started=performance.now(),t=window.__nadocTest
          const scene=t.scene.clone(true), materials=new Map()
          scene.traverse(object=>{
            if(!object.material)return
            const clone=material=>{
              if(!materials.has(material)) {
                const retained=material.clone()
                if(preserveCallbacks) {
                  retained.onBeforeCompile=material.onBeforeCompile
                  retained.customProgramCacheKey=material.customProgramCacheKey
                }
                materials.set(material,retained)
              }
              return materials.get(material)
            }
            object.material=Array.isArray(object.material)?object.material.map(clone):clone(object.material)
          })
          // Retain compiled program owners across the ordinary full scene rebuild.
          // Never display this clone; the owned browser context releases it on close.
          await t.experimentalRenderer.compileAsync(scene,t.camera)
          window.__attachmentProgramOwners={scene,materials}
          return performance.now()-started
        },(report.experimentalVariants??'').split(',').includes('retain-shader-callbacks'))
      }
      const pointer=process.env.NADOC_ATTACHMENT_POINTER==='1'
      if(immediate&&pointer)throw new Error('Immediate qualification selects in the picker-opening event turn; do not combine with pointer mode')
      if((report.experimentalVariants??'').split(',').includes('speculate-targets')) {
        const prepared=await request.post(`http://127.0.0.1:8004/api/__test__/attachment-prepare-targets?nanoparticle_id=${encodeURIComponent(particle.id)}`,{headers,timeout:210000})
        expect(prepared.ok(),await prepared.text()).toBe(true)
        report.speculativePreparation=await prepared.json()
        report.deferred.push(`Native fitting and candidate feature construction for ${report.speculativePreparation.targets.length} nearest compatible free target(s) moved before selection; only the selected native job is committed.`)
        if((report.experimentalVariants??'').split(',').includes('prepare-display'))report.deferred.push('Display projections for those native candidates prepared before selection; exact display-provider key checked again after commit.')
      }
      let clickPoint
      if((report.experimentalVariants??'').split(',').includes('prepare-scene')) {
        const started=Date.now()
        report.preparedScenes=await page.evaluate(async headers=>{
          const response=await fetch('/api/__test__/attachment-prepared-scenes',{headers})
          if(!response.ok)throw new Error('Prepared scene read failed')
          const {candidates}=await response.json()
          const t=window.__nadocTest,results=[]
          for(const candidate of candidates)results.push(await t.getDesignRenderer().attachmentPrepareScene(candidate,t.experimentalRenderer,t.camera))
          return results
        },headers)
        report.scenePreparationMs=Date.now()-started
        report.deferred.push('Native partial scene controllers and GPU compilation for speculative candidates prepared before selection; reuse requires source identity and exact rendering inputs plus ordered feature IDs. Serialized history bodies are excluded from the rendering cache, but native history proof/commit remain active.')
      }
      if(pointer) {
        clickPoint=await page.evaluate(target=>{
          const t=window.__nadocTest,key=n=>`${n.helix_id}:${n.bp_index}:${n.direction}`
          const keys=new Set(t.store.getState().currentGeometry.filter(n=>n.overhang_id===target).map(key))
          return t.getOverhangBeadScreenPositions().filter(p=>p.id===target).find(p=>{
            if(document.elementFromPoint(p.x,p.y)?.id!=='canvas')return false
            const hit=t.pickBeadAt(p.x,p.y)
            return hit&&keys.has(key(hit))
          })
        },target.id)
        expect(clickPoint,'Target must be genuinely visible and raycast reachable').toBeTruthy()
        report.selection='actual mouse pointerdown through native raycast and UI attachment handler'
      }
      let profiler
      if((report.experimentalVariants??'').split(',').includes('prepare-client-response')) {
        report.clientResponsePreparation=await page.evaluate(async headers=>{
          const started=performance.now(),source=window.__nadocTest.store.getState().currentDesign
          const response=await fetch('/api/__test__/attachment-prepared-responses',{headers})
          if(!response.ok)throw new Error('Prepared browser response read failed')
          const {responses}=await response.json()
          if(window.__nadocTest.store.getState().currentDesign!==source)throw new Error('Source changed while preparing browser response')
          window.__attachmentResponseCache=new Map(responses.map(r=>[r.key,{source,payload:r.payload}]))
          return {ms:performance.now()-started,candidates:responses.length}
        },headers)
        report.deferred.push('JSON transfer and parsing for native candidate responses moved before selection; committed model fingerprint, source identity and normal revision/job guards still checked before adoption.')
      }
      if((report.experimentalVariants??'').split(',').includes('collect-before-selection')) {
        const response=await request.post('http://127.0.0.1:8004/api/__test__/attachment-collect',{headers})
        expect(response.ok()).toBe(true)
        report.preselectionCollection=await response.json()
        expect(report.preselectionCollection.automatic_gc_enabled).toBe(true)
        report.deferred.push('One full Python cyclic garbage collection moved before selection; automatic garbage collection remains enabled throughout attachment.')
      }
      if(report.shaderObservationEnabled)
        report.shaderBaseline=await page.evaluate(()=>window.__attachmentShaderObserver.baseline())
      if(process.env.NADOC_ATTACHMENT_CLIENT_PROFILE==='1') {
        profiler=await page.context().newCDPSession(page)
        await profiler.send('Profiler.enable')
        await profiler.send('Profiler.start')
      }
      if((report.experimentalVariants??'').split(',').includes('collect-browser-before-selection')) {
        const started=Date.now(),collector=await page.context().newCDPSession(page)
        await collector.send('HeapProfiler.collectGarbage')
        await collector.detach()
        report.preselectionBrowserCollectionMs=Date.now()-started
        report.deferred.push('Explicit browser garbage collection performed before selection through the isolated test connection; normal automatic collection remains enabled.')
      }
      let timeline
      if(process.env.NADOC_ATTACHMENT_TIMELINE==='1') {
        timeline=await page.context().newCDPSession(page)
        await timeline.send('Tracing.start',{categories:'devtools.timeline,blink.user_timing',transferMode:'ReturnAsStream'})
      }
      await page.evaluate(() => {
        window.__attachmentProgressSeen = false
        window.__attachmentProgressObserver = new MutationObserver(records => {
          for (const record of records) for (const node of record.addedNodes) {
            if (node.nodeType === 1 && (node.matches('.asset-operation-progress') || node.querySelector('.asset-operation-progress')))
              window.__attachmentProgressSeen = true
          }
        })
        window.__attachmentProgressObserver.observe(document.body, {childList: true, subtree: true})
      })
      if(immediate)preparationResponse=page.waitForResponse(r=>r.url().endsWith('/attach-overhang/prepare')&&r.request().method()==='POST')
      if(process.env.NADOC_ATTACHMENT_VERIFY_INCREMENTAL==='1')await captureIncrementalScene(page)
      const pendingTiming=page.evaluate(async ({id,target,count,onChange,pointer,cullZero,completeGate,presentedFrame,skipAuto,finalOnly,deferCallbacks,immediate,observeNativeFrames,profileClient})=>{
        const t=window.__nadocTest
        const clock=()=>({wallUnixMs:Date.now(),monotonicEpochMs:performance.timeOrigin+performance.now()})
        const clockStart=clock()
        performance.setResourceTimingBufferSize(10000);performance.clearResourceTimings()
        window.__nadocOperationTiming?.clear()
        window.__attachmentRenderMarks=[]
        window.__attachmentHandlerDone=false
        if(profileClient)window.__attachmentClientSpans=[]
        let started=performance.now()
        let restoreRender=()=>{},finalRender=()=>{},requireRender=()=>{},skippedFrames=0,culledMaterials=0,lastPresented=null
        let deferredCallbackFrames=0,readyFrame=null,pickerReturnedAt=null,pickerOpenedAt=t.store.getState().nanoparticleAttachmentStatus?.pickerOpenedAt
        let nativeFrame=null,nativePresentedAt=null,nativeFinish=null,timingSettled=false
        const nativeDraws=[],previousDrawObserver=window.__nadocObserveViewerDraw
        const inputReady=()=>{
          const status=t.store.getState().nanoparticleAttachmentStatus
          return status?.busy===false&&status.phase==='ready'&&status.id===id&&status.overhangId===target
        }
        const operationReady=()=>{
          const s=t.store.getState(),d=s.currentDesign
          return d.feature_log.length===count+1&&d.nanoparticle_conjugations.find(c=>c.nanoparticle_id===id)?.surface_strands.some(r=>r.bound_overhang_id===target)
            &&(skipAuto?window.__attachmentHandlerDone===true:s.selection.items.some(r=>r.kind==='nanoparticle'&&r.id===id))&&!s.featureSeekPending
            &&!document.querySelector('.asset-operation-progress[open]')&&inputReady()
        }
        const featureReady=()=>{
          if(!operationReady())return false
          const d=t.store.getState().currentDesign,row=document.querySelector(`[data-fl-row="${count+1}"]`)
          return !!d.feature_log.at(-1)?.params&&!!row&&!row.querySelector('[data-history-status]')
        }
        const stateMatches=snapshot=>{
          const s=t.store.getState()
          return snapshot.geometry===s.currentGeometry&&snapshot.design===s.currentDesign&&snapshot.selection===s.selection
            &&!s.placementIntegrityFailure&&featureReady()
        }
        if(observeNativeFrames)window.__nadocObserveViewerDraw=event=>{
          if(event.canvas!==document.getElementById('canvas'))return
          if(event.phase==='start') {
            const s=t.store.getState()
            return {geometry:s.currentGeometry,design:s.currentDesign,selection:s.selection,ready:featureReady()}
          }
          const snapshot=event.snapshot
          const draw={startedMs:event.startedAt-started,completedMs:event.completedAt-started,
            cpuMs:event.completedAt-event.startedAt,frame:event.frame,readyAtStart:!!snapshot?.ready}
          nativeDraws.push(draw)
          if(nativeDraws.length>100)nativeDraws.shift()
          if(nativeFrame||!snapshot?.ready||!stateMatches(snapshot))return
          nativeFrame={...draw,snapshot}
          const completed=nativeFrame
          // The complete native draw includes its silhouette pass. Observe
          // the next presentation opportunity; never force another redraw or
          // wait for an additional render-counter increment.
          requestAnimationFrame(()=>{
            if(nativeFrame!==completed||timingSettled)return
            if(!stateMatches(snapshot)){nativeFrame=null;return}
            nativePresentedAt=performance.now()
            nativeFinish?.()
          })
        }
        if(deferCallbacks)window.__attachmentCallbacksGate=()=>{if(operationReady())return true;deferredCallbackFrames++;return false}
        if(presentedFrame)window.__attachmentFrameComplete=()=>{
          const s=t.store.getState()
          lastPresented={geometry:s.currentGeometry,design:s.currentDesign,selection:s.selection,at:performance.now()}
        }
        if(onChange||cullZero) {
          const renderer=t.experimentalRenderer,baseRender=renderer.render
          const originalRender=function(scene,camera) {
            const suppressed=new Set()
            if(cullZero)scene.traverseVisible(object=>{
              const materials=Array.isArray(object.material)?object.material:[object.material]
              for(const material of materials)if(material?.visible&&material.transparent&&material.opacity===0
                &&!material.depthWrite&&!material.stencilWrite&&!material.isShaderMaterial&&material.blending===1) {
                suppressed.add(material);material.visible=false
              }
            })
            culledMaterials+=suppressed.size
            try {return baseRender.call(this,scene,camera)}
            finally {for(const material of suppressed)material.visible=true}
          }
          let dirty=true,cameraSignature=''
          requireRender=()=>{dirty=true}
          const unsubscribe=t.store.subscribe(()=>{dirty=true})
          if(completeGate)window.__attachmentDrawGate=()=>{
            if(finalOnly) {
              if(!operationReady()){skippedFrames++;return false}
            }
            const signature=JSON.stringify([t.camera.matrixWorld.elements,t.camera.projectionMatrix.elements])
            if(dirty||signature!==cameraSignature){dirty=false;cameraSignature=signature;return true}
            skippedFrames++;return false
          }
          renderer.render=function(scene,camera) {
            const signature=JSON.stringify([camera.matrixWorld.elements,camera.projectionMatrix.elements])
            if(completeGate||!onChange||scene!==t.scene||camera!==t.camera||dirty||signature!==cameraSignature) {
              dirty=false;cameraSignature=signature
              return originalRender.call(this,scene,camera)
            }
            skippedFrames++
          }
          finalRender=()=>{
            if(completeGate)window.__attachmentCompleteFrame()
            else originalRender.call(renderer,t.scene,t.camera)
            dirty=false
          }
          restoreRender=()=>{unsubscribe();renderer.render=baseRender;delete window.__attachmentDrawGate;delete window.__attachmentFrameComplete}
        }
        if(immediate) {
          const button=[...document.querySelectorAll('.nanoparticle-context-menu button')]
            .find(button=>button.textContent==='Attach to overhang')
          if(!button)throw new Error('The native attachment picker menu is unavailable')
          button.click()
          pickerReturnedAt=performance.now()
          pickerOpenedAt=t.store.getState().nanoparticleAttachmentStatus?.pickerOpenedAt
          started=performance.now()
          t.selectRefsForTest([{kind:'overhang',id:target}])
        } else if(pointer) {
          await new Promise(resolve=>{
            document.addEventListener('pointerdown',()=>{started=performance.now();resolve()},{once:true,capture:true})
            window.__attachmentMouseArmed=true
          })
        } else t.selectRefsForTest([{kind:'overhang',id:target}])
        await new Promise((resolve,reject)=>{
          const finish=()=>{timingSettled=true;resolve()}
          nativeFinish=finish
          const frame=()=>{
            if(timingSettled)return
            const s=t.store.getState(),d=s.currentDesign,last=d.feature_log.at(-1)
            if(s.placementIntegrityFailure){reject(new Error(JSON.stringify(s.placementIntegrityFailure)));return}
            if(observeNativeFrames) {
              if(performance.now()-started>60000){reject(new Error('Native attachment frame was not presented after feature/input readiness'));return}
              requestAnimationFrame(frame);return
            }
            const row=document.querySelector(`[data-fl-row="${count+1}"]`)
            const bound=d.nanoparticle_conjugations.find(c=>c.nanoparticle_id===id)?.surface_strands.some(r=>r.bound_overhang_id===target)
            const progress=!!document.querySelector('.asset-operation-progress[open]')
            if(bound&&d.feature_log.length===count+1&&last.params&&row&&!row.querySelector('[data-history-status]')
              &&!s.featureSeekPending&&!progress&&inputReady()&&(skipAuto?window.__attachmentHandlerDone===true:s.selection.items.some(r=>r.kind==='nanoparticle'&&r.id===id))) {
              if(presentedFrame) {
                if(lastPresented?.geometry!==s.currentGeometry||lastPresented?.design!==d||lastPresented?.selection!==s.selection) {
                  requireRender();requestAnimationFrame(frame);return
                }
              } else {
                const viewer=t.viewerFrameState()
                if(!readyFrame||readyFrame.geometry!==s.currentGeometry||readyFrame.design!==d||readyFrame.selection!==s.selection) {
                  readyFrame={...viewer,geometry:s.currentGeometry,design:d,selection:s.selection}
                  finalRender();requestAnimationFrame(frame);return
                }
                if(viewer.rendered<=readyFrame.rendered){requestAnimationFrame(frame);return}
              }
              requestAnimationFrame(finish);return
            }
            if(performance.now()-started>60000){reject(new Error('Attachment/feature resolution did not complete: '+JSON.stringify({bound,count:d.feature_log.length,row:!!row,progress,selection:s.selection,filters:s.toolFilters,lastError:s.lastError,text:document.body.innerText.slice(-1600)})));return}
            requestAnimationFrame(frame)
          };requestAnimationFrame(frame)
        })
        restoreRender()
        delete window.__attachmentCallbacksGate
        if(observeNativeFrames) {
          if(previousDrawObserver===undefined)delete window.__nadocObserveViewerDraw
          else window.__nadocObserveViewerDraw=previousDrawObserver
        }
        const completedAt=performance.now()
        const immediateRenderedPoseAudit=window.__attachmentPoseAudit(id)
        const nativeStateSnapshot=window.__attachmentCaptureNativeState?.('after')
        const immediatePoseAuditMs=performance.now()-completedAt
        const clientSpans=window.__attachmentClientSpans?.map(({startedAt,completedAt,...row})=>({
          ...row,startMs:startedAt-started,endMs:completedAt-started,durationMs:completedAt-startedAt}))
        delete window.__attachmentClientSpans
        const shaderObservation=window.__attachmentShaderObserver?.finish()
        if(shaderObservation)shaderObservation.selectionStartedAt=started
        return {selectionToResolvedMs:completedAt-started,completedAt,
          immediateRenderedPoseAudit,immediatePoseAuditMs,nativeStateSnapshot,
          selectionStartedEpochMs:performance.timeOrigin+started,
          pickerOpenedEpochMs:performance.timeOrigin+pickerOpenedAt,
          completedEpochMs:performance.timeOrigin+completedAt,
          browserClock:{start:clockStart,end:clock()},
          clientSpans,shaderObservation,
          completionMetric:observeNativeFrames?'native-complete-draw-next-presentation-v2':'legacy-render-counter-v1',
          completionMetricChange:observeNativeFrames?'Observe the first complete native draw of ready design/geometry/selection, then its next browser presentation opportunity; no forced redraw or extra render-counter frame.':null,
          nativeDraws:observeNativeFrames?nativeDraws:undefined,
          nativeCompleteFrame:nativeFrame?{startedMs:nativeFrame.startedMs,completedMs:nativeFrame.completedMs,
            cpuMs:nativeFrame.cpuMs,frame:nativeFrame.frame,presentationOpportunityMs:nativePresentedAt-started,
            readyToDrawStartMs:nativeFrame.startedMs-(t.store.getState().nanoparticleAttachmentStatus.inputReadyAt-started)}:null,
          pickerToSelectionMs:Number.isFinite(pickerOpenedAt)?started-pickerOpenedAt:null,
          pickerReturnToSelectionMs:Number.isFinite(pickerReturnedAt)?started-pickerReturnedAt:null,
          inputReadyMs:t.store.getState().nanoparticleAttachmentStatus.inputReadyAt-started,
          handlerBusyAtCompletion:t.store.getState().nanoparticleAttachmentStatus.busy,
          deferredCallbackFrames,
          skippedUnchangedFrames:skippedFrames,
          culledZeroAlphaMaterialDraws:culledMaterials,
          finalCompleteFrameMs:nativeFrame?.completedMs??(lastPresented?lastPresented.at-started:null),
          operationTimings:window.__nadocOperationTiming?.recent(),
          renderMarks:window.__attachmentRenderMarks,
          featureId:t.store.getState().currentDesign.feature_log.at(-1).id,
          requests:performance.getEntriesByType('resource').filter(r=>r.startTime>=started&&r.name.includes('/api/'))
            .map(r=>({path:new URL(r.name).pathname,startMs:r.startTime-started,durationMs:r.duration,
              requestStartMs:r.requestStart-started,responseStartMs:r.responseStart-started,responseEndMs:r.responseEnd-started,
              encodedBytes:r.encodedBodySize,decodedBytes:r.decodedBodySize,serverTiming:r.serverTiming?.map(s=>({name:s.name,duration:s.duration}))}))}
      },{id:particle.id,target:target.id,count:before.feature_log.length,
        profileClient:process.env.NADOC_ATTACHMENT_CLIENT_PROFILE==='1'||process.env.NADOC_ATTACHMENT_CLIENT_SPANS==='1',
        onChange:(report.experimentalVariants??'').split(',').includes('render-on-change'),pointer,immediate,
        observeNativeFrames:(report.experimentalVariants??'').split(',').filter(Boolean).every(variant=>variant==='trace-http'),
        completeGate:(report.experimentalVariants??'').split(',').includes('complete-draw-gate'),
        presentedFrame:(report.experimentalVariants??'').split(',').includes('presented-frame'),
        skipAuto:(report.experimentalVariants??'').split(',').includes('skip-autoselect'),
        finalOnly:(report.experimentalVariants??'').split(',').includes('render-final-only'),
        deferCallbacks:(report.experimentalVariants??'').split(',').includes('defer-frame-callbacks'),
        cullZero:(report.experimentalVariants??'').split(',').includes('cull-zero-alpha')})
      if(pointer) {
        await page.waitForFunction(()=>window.__attachmentMouseArmed===true)
        await page.mouse.click(clickPoint.x,clickPoint.y)
      }
      const timing=await pendingTiming
      Object.assign(report,timing)
      for(const kind of ['backbone','slabs']) {
        expect(timing.immediateRenderedPoseAudit[kind].errors).toEqual([])
        expect(timing.immediateRenderedPoseAudit[kind].missingCarriers).toEqual([])
        expect(timing.immediateRenderedPoseAudit[kind].missingNativeRecords).toEqual([])
      }
      for(const np of timing.immediateRenderedPoseAudit.nanoparticles) {
        expect(np.present).toBe(true)
        expect(np.matrixError).toBeLessThan(1e-6)
        expect(np.radiusError).toBeLessThan(1e-6)
      }
      report.workerReadiness=readReadinessEvidence(process.env.NADOC_ATTACHMENT_READINESS_REPORT,timing,particle.id)
      if(report.workerReadiness)expect(report.workerReadiness).toMatchObject({sourcePrepared:true,geometryPrepared:true})
      // Send the next physical input immediately after the completion response,
      // before response inspection or slow molecular/history oracles. Record
      // browser event clocks separately from Playwright scheduling latency.
      const nextPoint=await page.evaluate(id=>{
        const t=window.__nadocTest,s=t.store.getState()
        const baseline={design:s.currentDesign,geometry:s.currentGeometry,
          count:s.currentDesign.feature_log.length,status:s.nanoparticleAttachmentStatus,
          probeStartedAt:performance.now(),contextInputAt:null,toolInputAt:null}
        const observe=event=>{
          if(event.button===2&&baseline.contextInputAt===null)baseline.contextInputAt=performance.now()
          const button=event.target?.closest?.('button')
          if(button?.textContent.trim()==='Attach to overhang')baseline.toolInputAt=performance.now()
        }
        document.addEventListener('pointerdown',observe,true)
        baseline.removeObserver=()=>document.removeEventListener('pointerdown',observe,true)
        window.__attachmentInputBaseline=baseline
        return t.nanoparticles.screenPosition(id)
      },particle.id)
      expect(nextPoint).toBeTruthy()
      await page.mouse.click(nextPoint.x,nextPoint.y,{button:'right'})
      expect(await page.evaluate(()=>window.__nadocTest.nanoparticles.selected()?.id)).toBe(particle.id)
      const nextPreparation=page.waitForRequest(r=>r.url().endsWith('/attach-overhang/prepare')&&r.method()==='POST')
      await page.getByRole('button',{name:'Attach to overhang',exact:true}).click()
      report.nextInputAcceptance=await page.evaluate(({id,completedAt})=>{
        const s=window.__nadocTest.store.getState(),before=window.__attachmentInputBaseline
        before.removeObserver()
        return {probeBeforeOracles:true,
          completionToProbeMs:before.probeStartedAt-completedAt,
          completionToContextInputMs:before.contextInputAt===null?null:before.contextInputAt-completedAt,
          completionToToolInputMs:before.toolInputAt===null?null:before.toolInputAt-completedAt,
          toolInputToPickerMs:before.toolInputAt===null?null:s.nanoparticleAttachmentStatus?.pickerOpenedAt-before.toolInputAt,beforePhase:before.status?.phase,beforeBusy:before.status?.busy,
          pickerPhase:s.nanoparticleAttachmentStatus?.phase,pickerBusy:s.nanoparticleAttachmentStatus?.busy,
          pickerActive:s.nanoparticleAttachmentStatus?.id===id&&s.toolFilters.overhangLocations===true,
          openedAfterCompletion:s.nanoparticleAttachmentStatus?.pickerOpenedAt>before.status?.inputReadyAt,
          designUnchanged:s.currentDesign===before.design,geometryUnchanged:s.currentGeometry===before.geometry,
          historyUnchanged:s.currentDesign.feature_log.length===before.count}
      },{id:particle.id,completedAt:timing.completedAt})
      report.nextInputAcceptance.requestedRevision=(await nextPreparation).postDataJSON().expected_revision
      expect(report.nextInputAcceptance).toMatchObject({beforePhase:'ready',beforeBusy:false,
        pickerPhase:'picking',pickerBusy:false,pickerActive:true,openedAfterCompletion:true,
        designUnchanged:true,geometryUnchanged:true,historyUnchanged:true})
      expect(report.nextInputAcceptance.toolInputToPickerMs).not.toBeNull()
      expect(report.nextInputAcceptance.toolInputToPickerMs).toBeGreaterThanOrEqual(0)
      await page.keyboard.press('Escape')
      report.nextInputAcceptance.cancelledWithoutEdit=await page.evaluate(()=>{
        const s=window.__nadocTest.store.getState(),before=window.__attachmentInputBaseline
        delete window.__attachmentInputBaseline
        return s.nanoparticleAttachmentStatus?.phase==='idle'&&s.nanoparticleAttachmentStatus?.busy===false
          &&s.currentDesign===before.design&&s.currentGeometry===before.geometry
          &&s.currentDesign.feature_log.length===before.count
      })
      expect(report.nextInputAcceptance.cancelledWithoutEdit).toBe(true)
      if(immediate) {
        const reservation=await preparationResponse
        report.reservationMs=reservation.request().timing().responseEnd
        expect(timing.pickerReturnToSelectionMs).toBeLessThan(20)
      }
      expect(timing.handlerBusyAtCompletion).toBe(false)
      report.progressDialogSeen = await page.evaluate(() => {
        window.__attachmentProgressObserver.disconnect()
        return window.__attachmentProgressSeen
      })
      expect(report.progressDialogSeen).toBe(false)
      if(timeline) {
        const completed=new Promise(resolve=>timeline.once('Tracing.tracingComplete',resolve))
        await timeline.send('Tracing.end')
        const {stream}=await completed
        let raw=''
        for(;;) {const chunk=await timeline.send('IO.read',{handle:stream});raw+=chunk.data;if(chunk.eof)break}
        await timeline.send('IO.close',{handle:stream})
        const events=JSON.parse(raw).traceEvents.filter(e=>e.ph==='X'&&e.dur>0)
        const totals=new Map()
        for(const e of events)totals.set(e.name,(totals.get(e.name)??0)+e.dur/1000)
        report.browserTimeline={inclusiveTotals:[...totals].sort((a,b)=>b[1]-a[1]).slice(0,40),
          longest:events.sort((a,b)=>b.dur-a.dur).slice(0,45).map(e=>({name:e.name,ms:e.dur/1000,args:e.args}))}
        await timeline.detach()
      }
      if(timing.skippedUnchangedFrames)report.skipped.push('Unchanged 3D frames omitted; a complete final frame remains required.')
      if(timing.culledZeroAlphaMaterialDraws)report.skipped.push('Draw submissions for fully transparent materials with depth writing disabled; visibility restored after each render, preserving picking.')
      if((report.experimentalVariants??'').split(',').includes('skip-autoselect'))report.skipped.push('Automatic NP reselection and its final selection highlight; the ordinary attachment handler must still finish completely.')
      if((report.experimentalVariants??'').split(',').includes('retain-partial-scene'))report.skipped.push('Scheduled whole-scene consolidation; the native partial scene remains active and its rendered bead/slab poses are audited.')
      if((report.experimentalVariants??'').split(',').includes('skip-silhouette'))report.skipped.push('Selection silhouette rendering; native NP selection and molecular geometry remain active.')
      if((report.experimentalVariants??'').split(',').includes('skip-shader-diagnostics'))report.skipped.push('Three.js shader compilation error-log queries; shader compilation and actual rendering remain active.')
      if((report.experimentalVariants??'').split(',').includes('skip-progress-dialog'))report.skipped.push('Progress dialog presentation and its interactive cancellation/refresh controls; native job resolution, commit and handler completion remain required.')
      if((report.experimentalVariants??'').split(',').includes('render-final-only'))report.skipped.push('Intermediate 3D frames during attachment; final committed geometry/selection frame remains required.')
      if((report.experimentalVariants??'').split(',').includes('defer-frame-callbacks'))report.deferred.push('Intermediate per-frame callbacks deferred until the committed state is ready; final full callback tick and rendered geometry are required. Static-scene experiment; ongoing animation/VR interaction is not qualified.')
      if((report.experimentalVariants??'').split(',').includes('no-gzip'))report.skipped.push('HTTP gzip compression in this isolated local server; complete native JSON payload and validation are preserved.')
      if((report.experimentalVariants??'').split(',').includes('idle-overlays'))report.deferred.push('Hidden sequence-letter geometry rebuilt when enabled; empty annotation layers avoid viewport/layout reads. Visible molecular geometry remains fully updated.')
      if((report.experimentalVariants??'').split(',').includes('lazy-feature-highlights'))report.deferred.push('Invisible feature-highlight buffers built when a feature is selected; feature rows and native history remain resolved.')
      if((report.experimentalVariants??'').split(',').includes('prepare-response'))report.deferred.push('Native validation and JSON response encoding performed before selection; after normal commit, complete model content plus document/revision/loadout are checked before reusing the prepared response. Native proof and commit checks remain active.')
      if(profiler) {
        const {profile}=await profiler.send('Profiler.stop')
        writeFileSync(output.replace(/\.json$/,'.cpuprofile'),JSON.stringify(profile))
        await profiler.detach()
      }
      report.responseBodiesReadAfterTiming=true
      for(const response of new Map(observedResponses.map(r=>[new URL(r.url()).pathname,r])).values()) {
        try {
          const body=await response.json()
          if(body.display_preparation)report.incrementalDisplayPreparation=body.display_preparation
          if(body.local_update) {
            report.localUpdateProvided=true
            report.localUpdateHelices=body.local_update.changed_helix_ids?.length??0
            const jsonBytes=value=>Buffer.byteLength(JSON.stringify(value),'utf8')
            report.localUpdateBytes=jsonBytes(body.local_update)
            report.localUpdateFieldBytes=Object.fromEntries(Object.entries(body.local_update).map(([key,value])=>[key,jsonBytes(value)]))
            report.localUpdateDesignPatchBytes=Object.fromEntries(Object.entries(body.local_update.design_patch??{}).map(([key,value])=>[key,jsonBytes(value)]))
            report.localUpdateCollectionBytes=Object.fromEntries(Object.entries(body.local_update.design_patch?.collections??{}).map(([key,value])=>[key,jsonBytes(value)]))
            report.localUpdateGeometryBucketBytes=Object.fromEntries(Object.entries(body.local_update.nucleotides_compact??{}).map(([key,value])=>[key,jsonBytes(value)]))
          }
          if(new URL(response.url()).pathname==='/api/design') {
            report.geometryDeltaUsed=!!body.geometry_delta
            report.geometryDeltaHelices=body.geometry_delta?.changed_helix_ids?.length??0
            report.preparedDisplayUsed=body.experimental_prepared_display===true
            report.preparedResponseUsed=body.experimental_prepared_response===true
            if(body.experimental_prepared_response_ref)report.preparedResponseUsed=true
          } else report.preparedCandidateUsed=body.experimental_prepared_candidate===true
        } catch {}
      }
      if((report.experimentalVariants??'').split(',').includes('prepare-response'))expect(report.preparedResponseUsed).toBe(true)
      Object.assign(report,timing)
      report.localUpdateApplied=await page.evaluate(()=>{
        const state=window.__nadocTest.store.getState(),update=state.nativeAttachmentUpdate
        return !!update&&update.design===state.currentDesign&&update.geometry===state.currentGeometry
      })
      report.preparedSceneReuse=await page.evaluate(()=>window.__nadocTest.getDesignRenderer().attachmentSceneStats?.()??null)
      report.preparedClientResponseHits=await page.evaluate(()=>window.__attachmentResponseCacheHits??0)
      if((report.experimentalVariants??'').split(',').includes('prepare-client-response'))expect(report.preparedClientResponseHits).toBe(1)
      if((report.experimentalVariants??'').split(',').includes('prepare-scene'))expect(report.preparedSceneReuse.hits).toBe(1)
      if((report.experimentalVariants??'').split(',').includes('profile-commit'))report.commitProfile=await (await request.get('http://127.0.0.1:8004/api/__test__/attachment-commit-profile',{headers})).json()
      if((report.experimentalVariants??'').split(',').includes('profile-refresh'))report.refreshProfile=await (await request.get('http://127.0.0.1:8004/api/__test__/attachment-refresh-profile',{headers})).json()
      report.renderedPoseAudit=await page.evaluate(id=>window.__attachmentPoseAudit(id),particle.id)
      for(const kind of ['backbone','slabs']) {
        expect(report.renderedPoseAudit[kind].errors).toEqual([])
        expect(report.renderedPoseAudit[kind].missingCarriers).toEqual([])
        expect(report.renderedPoseAudit[kind].missingNativeRecords).toEqual([])
      }
      for(const particle of report.renderedPoseAudit.nanoparticles) {
        expect(particle.present).toBe(true)
        expect(particle.matrixError).toBeLessThan(1e-6)
        expect(particle.radiusError).toBeLessThan(1e-6)
      }
      report.renderInventory=await page.evaluate(()=>{
        const t=window.__nadocTest
        return {frame:t.experimentalRenderer?.info.render,
          groups:t.scene.children.map(root=>{
            let meshes=0,instances=0
            root.traverseVisible(o=>{if(o.isMesh){meshes++;if(o.isInstancedMesh)instances+=o.count}})
            return {name:root.name||root.type,meshes,instances}
          }).filter(g=>g.meshes).sort((a,b)=>b.meshes-a.meshes).slice(0,12)}
      })
      const after=(await checkpoint()).design
      report.attachmentEngine=after.feature_log.at(-1).params.engine
      expect(after.feature_log.at(-1).id).toBe(report.featureId)
      expect(after.nanoparticle_conjugations.find(c=>c.nanoparticle_id===particle.id).surface_strands.some(r=>r.bound_overhang_id===target.id)).toBe(true)
      for(const prior of report.previousBindings)expect(after.nanoparticle_conjugations.find(c=>c.nanoparticle_id===particle.id).surface_strands.some(r=>r.bound_overhang_id===prior)).toBe(true)
      if ((report.experimentalVariants ?? '').split(',').includes('delta-response') || process.env.NADOC_ATTACHMENT_VERIFY_DISPLAY === '1') {
        const full=await request.get('http://127.0.0.1:8004/api/design/geometry',{headers})
        expect(full.ok()).toBe(true)
        const expected=(await full.json()).nucleotides
        const actual=await page.evaluate(()=>window.__nadocTest.store.getState().currentGeometry)
        const key=n=>JSON.stringify([n.helix_id,n.bp_index,n.direction,n.copy_k??0])
        const ordered=records=>records.map(n=>[key(n),n]).sort((a,b)=>a[0].localeCompare(b[0]))
        if (process.env.NADOC_ATTACHMENT_VERIFY_DISPLAY === '1') {
          // Compact decoding adds explicit defaults; compare native scientific
          // coordinates and ownership independently of those wire defaults.
          const fields=['helix_id','bp_index','direction','backbone_position','base_position','base_normal',
            'axis_tangent','slab_position','slab_quaternion','placement_source','strand_id','strand_type',
            'domain_index','overhang_id','is_five_prime','is_three_prime','is_unpaired','nucleobase','copy_k','loop_order',
            'is_flexible_segment','extension_id','is_modification','modification','corner_inserts']
          const defaults={domain_index:0,copy_k:0,is_five_prime:false,is_three_prime:false,is_unpaired:false,
            is_flexible_segment:false,is_modification:false}
          const project=rows=>rows.map(n=>Object.fromEntries(fields.map(f=>[f,n[f]??defaults[f]??null])))
          expect(ordered(project(actual))).toEqual(ordered(project(expected)))
        } else expect(ordered(actual)).toEqual(ordered(expected))
        report.displayOracleRecords=actual.length
        if ((report.experimentalVariants ?? '').split(',').includes('reuse-straight')) {
          const straight=await request.get('http://127.0.0.1:8004/api/design/geometry?apply_deformations=false',{headers})
          expect(straight.ok()).toBe(true)
          const expectedStraight=(await straight.json()).nucleotides
          const actualStraight=await page.evaluate(()=>window.__nadocTest.store.getState().straightGeometry)
          const poses=records=>records.map(n=>({helix_id:n.helix_id,bp_index:n.bp_index,direction:n.direction,
            backbone_position:n.backbone_position,base_position:n.base_position,base_normal:n.base_normal,
            slab_position:n.slab_position,slab_quaternion:n.slab_quaternion,placement_source:n.placement_source}))
          expect(ordered(poses(actualStraight))).toEqual(ordered(poses(expectedStraight)))
          report.straightOracleRecords=actualStraight.length
        }
      }
      if(process.env.NADOC_ATTACHMENT_VERIFY_INCREMENTAL==='1')
        report.incrementalScene=await qualifyIncrementalScene(page,request,headers,output)
      await page.screenshot({path:output.replace(/\.json$/,'.png')})
      if(process.env.NADOC_ATTACHMENT_VERIFY_RECOVERY==='1')
        report.nativeRecovery=await qualifyNativeRecovery(page,request,headers,['before','after'],particle.id)
      if(process.env.NADOC_ATTACHMENT_VERIFY_SEQUENCES==='1')report.sequenceLabels=await qualifySequenceLabels(page,output)
      if(process.env.NADOC_ATTACHMENT_VERIFY_PERSISTENCE==='1') {
        const saved=path.join(root,'workspace','__e2e__attachment-benchmark-saved.nadoc')
        report.persistence=await page.evaluate(async ({file,featureId})=>{
          const api=await import('/src/api/client.js'),t=window.__nadocTest
          const before=t.store.getState().currentDesign
          let start=performance.now()
          if(!await api.saveDesign(file))throw new Error('Benchmark save failed')
          const saveMs=performance.now()-start
          start=performance.now()
          if(!await api.loadDesign(file))throw new Error('Benchmark reload failed')
          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
          const reloadMs=performance.now()-start,after=t.store.getState().currentDesign
          if(after.feature_log.at(-1).id!==featureId||after.feature_log.length!==before.feature_log.length)
            throw new Error('Saved attachment history changed on reload')
          return {saveMs,reloadMs,featureCount:after.feature_log.length,lastFeatureId:featureId}
        },{file:saved,featureId:report.featureId})
      }
      if(process.env.NADOC_ATTACHMENT_VERIFY_HISTORY==='1') {
        const proof=await request.get('http://127.0.0.1:8004/api/__e2e__/history/proof?numerical=true',{headers,timeout:120000})
        expect(proof.ok()).toBe(true)
        report.independentHistoryProof=await proof.json()
        expect(report.independentHistoryProof.status).toBe('verified')
      }
      // Browser-composited visibility and negative controls are outside timing.
      // The empty control uses the native command in the same owned document;
      // the launcher's finally removes its store and any autosave after failure.
      const visible = await inspectViewport(page)
      expect(visible.status).toBe('visible')
      const camera = await page.evaluate(() => ({position:window.__nadocTest.camera.position.toArray(),
        target:window.__nadocTest.controls.target.toArray(),up:window.__nadocTest.camera.up.toArray()}))
      await page.evaluate(pose=>window.__nadocTest.applyCameraPoseForTest({...pose,
        position:pose.position.map((v,i)=>v+(i===0?100000:0)),
        target:pose.target.map((v,i)=>v+(i===0?100000:0))}),camera)
      expect((await inspectViewport(page)).status).toBe('out-of-view')
      await page.evaluate(pose=>window.__nadocTest.applyCameraPoseForTest(pose),camera)
      expect((await inspectViewport(page)).status).toBe('visible')
      await page.evaluate(async()=>{
        await (await import('/src/api/client.js')).createDesign('__e2e__attachment-empty-control')
      })
      await page.waitForFunction(()=>window.__nadocTest.store.getState().currentDesign?.metadata?.name==='__e2e__attachment-empty-control')
      expect((await inspectViewport(page)).status).toBe('empty-model')
      report.visualControls={statuses:['visible','out-of-view','restored-visible','empty-model'],
        modelPoints:visible.modelPoints,renderedInstances:visible.renderedInstances,
        unobscuredPoints:visible.unobscuredPoints,supportedPixels:visible.supportedPixels}
      report.status='measured'
      console.log('Selection-to-feature benchmark',JSON.stringify({ms:report.selectionToResolvedMs,warmupMs:report.warmupMs,renderer:report.renderer,variants:report.experimentalVariants}))
      if(process.env.NADOC_ATTACHMENT_ACCEPTANCE==='1') {
        expect(timing.selectionToResolvedMs).toBeLessThan(1000)
        if(report.warmupMs!==null)expect(report.warmupMs).toBeLessThan(1000)
        if(report.workerReadiness)expect(report.workerReadiness.pickerToWorkerPreparedMs
          +report.workerReadiness.crossClock.estimatedResolutionUncertaintyMs).toBeLessThan(1000)
      }
    },'linear-period',{waitForReadiness:false})
  } catch(error) {report.error=String(error);throw error}
  finally {
    if(report.shaderObservationEnabled)await page.evaluate(()=>window.__attachmentShaderObserver?.dispose()).catch(()=>{})
    report.sourceUnchanged=hash()===original;writeFileSync(output,JSON.stringify(report,null,2)+'\n')
  }
})
