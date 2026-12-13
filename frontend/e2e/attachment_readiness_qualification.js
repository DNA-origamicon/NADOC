import { expect } from '@playwright/test'
import { readReadinessEvidence } from './attachment_readiness_evidence.js'
import { assertRenderedPose, qualifyNativeRecovery, qualifySequenceLabels, verifyNativeDisplay } from './attachment_recovery_qualification.js'
import { inspectViewport } from './helpers/viewport_validation.js'
import { captureIncrementalScene, qualifyIncrementalScene } from './attachment_incremental_qualification.js'

const endpoint='http://127.0.0.1:8004/api'

async function targetFor(page,nanoparticleId,alreadyAttached) {
  return page.evaluate(({nanoparticleId,alreadyAttached})=>{
    const d=window.__nadocTest.store.getState().currentDesign
    const owner=d.nanoparticle_conjugations.find(c=>c.nanoparticle_id===nanoparticleId)
    const particle=d.nanoparticles.find(p=>p.id===nanoparticleId)
    const center=[particle.pose.values[3],particle.pose.values[7],particle.pose.values[11]]
    const occupied=new Set(d.nanoparticle_conjugations.flatMap(c=>c.surface_strands.map(s=>s.bound_overhang_id)))
    const complement=owner.sequence.split('').reverse().map(b=>({A:'T',T:'A',C:'G',G:'C'})[b]).join('')
    const ranked=d.overhangs.filter(o=>!o.auxiliary_endpoint&&o.sequence===complement)
      .sort((a,b)=>Math.hypot(...a.pivot.map((v,i)=>v-center[i]))-Math.hypot(...b.pivot.map((v,i)=>v-center[i])))
    const target=alreadyAttached?ranked[1]:ranked.find(o=>!occupied.has(o.id))
    if(!target||occupied.has(target.id))throw new Error('The ordinary requested target is not free')
    return {nanoparticleId,target:target.id,center,count:d.feature_log.length,targetRank:ranked.indexOf(target)+1,
      previousBindings:owner.surface_strands.filter(r=>r.bound_overhang_id).map(r=>r.bound_overhang_id)}
  },{nanoparticleId,alreadyAttached})
}

async function observeReservation(page) {
  await page.evaluate(()=>{
    const original=window.fetch
    window.__qualificationReservation=new Promise((resolve,reject)=>{
      window.fetch=function(...args) {
        const result=original.apply(this,args)
        if(String(args[0]?.url??args[0]).endsWith('/attach-overhang/prepare')) {
          window.fetch=original
          Promise.resolve(result).then(async response=>{
            const body=await response.clone().json()
            if(!response.ok||!body.warmup_id)throw new Error('Native reservation failed')
            resolve({body,observedAt:performance.now()})
          }).catch(reject)
        }
        return result
      }
    })
  })
}

async function waitPrepared(page,headers) {
  return page.evaluate(async headers=>{
    const reservation=await window.__qualificationReservation
    const opened=window.__nadocTest.store.getState().nanoparticleAttachmentStatus.pickerOpenedAt
    let status=reservation.body
    const observations=[{atMs:reservation.observedAt-opened,...status}]
    while(status.status!=='ready') {
      if(performance.now()-opened>120000)throw new Error('Native preparation timeout')
      const response=await fetch('/api/design/nanoparticle-attachment-warmup/'+reservation.body.warmup_id,{headers})
      status=await response.json();observations.push({atMs:performance.now()-opened,...status})
      if(!response.ok||['absent','unavailable'].includes(status.status))throw new Error('Native preparation unavailable')
      if(status.status!=='ready')await new Promise(resolve=>setTimeout(resolve,25))
    }
    if(!status.worker_ready||!status.source_prepared||!status.geometry_prepared)
      throw new Error('Prepared qualification requires the native geometry cache ready marker')
    return {warmupMs:performance.now()-opened,warmupReadyStatus:status,warmupObservations:observations,
      reservationResolvedMs:reservation.observedAt-opened}
  },headers)
}

async function measure(page,input,mode,snapshotName,previousCompletedAt) {
  return page.evaluate(async ({input,mode,snapshotName,previousCompletedAt,spans})=>{
    const t=window.__nadocTest,{nanoparticleId:id,target,count}=input
    const clock=()=>({wallUnixMs:Date.now(),monotonicEpochMs:performance.timeOrigin+performance.now()})
    const clockStart=clock()
    const previousObserver=window.__nadocObserveViewerDraw
    window.__attachmentRenderMarks=[]
    if(spans)window.__attachmentClientSpans=[]
    let started,pickerOpenedAt=t.store.getState().nanoparticleAttachmentStatus?.pickerOpenedAt,pickerReturnedAt=null
    let completedAt,nativeFrame,nativePresentedAt,settled=false,resolveFrame,rejectFrame
    const promise=new Promise((resolve,reject)=>{resolveFrame=resolve;rejectFrame=reject})
    const ready=()=>{
      const s=t.store.getState(),d=s.currentDesign,status=s.nanoparticleAttachmentStatus
      const row=document.querySelector(`[data-fl-row="${count+1}"]`)
      return d.feature_log.length===count+1&&d.feature_log.at(-1)?.params&&row&&!row.querySelector('[data-history-status]')
        &&d.nanoparticle_conjugations.find(c=>c.nanoparticle_id===id)?.surface_strands.some(r=>r.bound_overhang_id===target)
        &&status?.busy===false&&status.phase==='ready'&&status.id===id&&status.overhangId===target
        &&s.selection.items.some(r=>r.kind==='nanoparticle'&&r.id===id)&&!s.featureSeekPending
        &&!s.placementIntegrityFailure&&!document.querySelector('.asset-operation-progress[open]')
    }
    const matches=snapshot=>{
      const s=t.store.getState()
      return snapshot.design===s.currentDesign&&snapshot.geometry===s.currentGeometry
        &&snapshot.selection===s.selection&&ready()
    }
    const draws=[]
    window.__nadocObserveViewerDraw=event=>{
      if(event.canvas!==document.getElementById('canvas'))return
      if(event.phase==='start') {
        const s=t.store.getState()
        return {design:s.currentDesign,geometry:s.currentGeometry,selection:s.selection,ready:ready()}
      }
      const draw={startedMs:event.startedAt-started,completedMs:event.completedAt-started,
        cpuMs:event.completedAt-event.startedAt,frame:event.frame,readyAtStart:!!event.snapshot?.ready}
      draws.push(draw);if(draws.length>100)draws.shift()
      if(nativeFrame||!event.snapshot?.ready||!matches(event.snapshot))return
      nativeFrame={...draw,snapshot:event.snapshot}
      const candidate=nativeFrame
      requestAnimationFrame(()=>{
        if(settled||nativeFrame!==candidate)return
        if(!matches(candidate.snapshot)){nativeFrame=null;return}
        completedAt=nativePresentedAt=performance.now();settled=true;resolveFrame()
      })
    }
    const timeout=setTimeout(()=>{
      settled=true;rejectFrame(new Error('Native attachment final frame/input readiness timed out'))
    },60000)
    try {
      performance.setResourceTimingBufferSize(10000);performance.clearResourceTimings()
      if(mode==='immediate') {
        const button=[...document.querySelectorAll('.nanoparticle-context-menu button')]
          .find(button=>button.textContent==='Attach to overhang')
        if(!button)throw new Error('Native attachment menu is unavailable')
        button.click();pickerReturnedAt=performance.now()
        pickerOpenedAt=t.store.getState().nanoparticleAttachmentStatus?.pickerOpenedAt
      }
      started=performance.now()
      t.selectRefsForTest([{kind:'overhang',id:target}])
      await promise
      // Capture the scene immediately after its complete native draw, before
      // yielding to idle consolidation or making any geometry/history GET.
      const immediateRenderedPoseAudit=window.__attachmentPoseAudit(id)
      const stateSnapshot=window.__attachmentCaptureNativeState(snapshotName)
      const immediatePoseAuditAndSnapshotMs=performance.now()-completedAt
      const s=t.store.getState(),status=s.nanoparticleAttachmentStatus
      const nextInput=window.__qualificationContextInputAt
      return {selectionMode:mode==='immediate'?'immediate-after-picker':'after-worker-ready',
        selectionToResolvedMs:completedAt-started,completedAt,featureId:s.currentDesign.feature_log.at(-1).id,
        selectionStartedEpochMs:performance.timeOrigin+started,pickerOpenedEpochMs:performance.timeOrigin+pickerOpenedAt,
        completedEpochMs:performance.timeOrigin+completedAt,browserClock:{start:clockStart,end:clock()},
        pickerToSelectionMs:started-pickerOpenedAt,pickerReturnToSelectionMs:pickerReturnedAt===null?null:started-pickerReturnedAt,
        inputReadyMs:status.inputReadyAt-started,handlerBusyAtCompletion:status.busy,
        nativeDraws:draws,nativeCompleteFrame:{...nativeFrame,snapshot:undefined,presentationOpportunityMs:nativePresentedAt-started,
          readyToDrawStartMs:nativeFrame.startedMs-(status.inputReadyAt-started)},
        completionMetric:'native-complete-draw-next-presentation-v2',
        presentationLimitation:'Next browser presentation opportunity after a complete native draw; not a GPU fence.',
        immediateRenderedPoseAudit,immediatePoseAuditAndSnapshotMs,stateSnapshot,
        nextAuthoredInput:previousCompletedAt===null?null:{
          completionToContextInputMs:nextInput-previousCompletedAt,
          previousBusy:window.__qualificationPreviousStatus?.busy,
          previousPhase:window.__qualificationPreviousStatus?.phase,
          pickerOpenedAt,pickerAccepted:true},
        clientSpans:window.__attachmentClientSpans?.map(({startedAt,completedAt,...span})=>({
          ...span,startMs:startedAt-started,endMs:completedAt-started,durationMs:completedAt-startedAt})),
        renderMarks:window.__attachmentRenderMarks,
        requests:performance.getEntriesByType('resource').filter(r=>r.startTime>=started&&r.name.includes('/api/'))
          .map(r=>({path:new URL(r.name).pathname,startMs:r.startTime-started,durationMs:r.duration,
            responseEndMs:r.responseEnd-started,encodedBytes:r.encodedBodySize,decodedBytes:r.decodedBodySize}))}
    } finally {
      clearTimeout(timeout);settled=true
      if(previousObserver===undefined)delete window.__nadocObserveViewerDraw
      else window.__nadocObserveViewerDraw=previousObserver
      delete window.__attachmentClientSpans
    }
  },{input,mode,snapshotName,previousCompletedAt,
    spans:process.env.NADOC_ATTACHMENT_CLIENT_SPANS==='1'||process.env.NADOC_ATTACHMENT_CLIENT_PROFILE==='1'})
}

export async function runConsecutiveQualification({page,request,headers,report,output}) {
  if((report.experimentalVariants??'').split(',').filter(Boolean).some(v=>v!=='trace-http'))
    throw new Error('Consecutive qualification allows only observational trace-http')
  const rendererQualification=process.env.NADOC_ATTACHMENT_VERIFY_INCREMENTAL==='1'
  if(!process.env.NADOC_ATTACHMENT_READINESS_REPORT&&(!rendererQualification||process.env.NADOC_ATTACHMENT_ACCEPTANCE==='1'))
    throw new Error('Consecutive readiness qualification requires a readiness evidence path')
  const modes=(process.env.NADOC_ATTACHMENT_CONSECUTIVE_MODES??'prepared,immediate').split(',')
  if(modes.length!==2||modes.some(mode=>!['prepared','immediate'].includes(mode)))throw new Error('Use two explicit prepared/immediate modes')
  await page.evaluate(async()=>{
    ;(await import('/e2e/attachment_native_state.js')).installNativeStateSnapshots()
    window.__attachmentCaptureNativeState('before')
  })
  const ids=await page.evaluate(()=>{
    const owners=window.__nadocTest.store.getState().currentDesign.nanoparticle_conjugations
    return [owners.find(c=>c.surface_strands.every(s=>!s.bound_overhang_id))?.nanoparticle_id,
      owners.find(c=>c.surface_strands.some(s=>s.bound_overhang_id))?.nanoparticle_id]
  })
  expect(ids.every(Boolean)).toBe(true)
  report.qualificationMode='two consecutive ordinary authored attachments on one live document'
  report.selectionMode='per-action'
  report.attachmentCase='consecutive-known-cases'
  report.actions=[]
  report.renderer=await page.evaluate(()=>{
    const gl=document.getElementById('canvas').getContext('webgl2'),extension=gl.getExtension('WEBGL_debug_renderer_info')
    return extension?gl.getParameter(extension.UNMASKED_RENDERER_WEBGL):'unknown'
  })
  report.hardwareRendering=!/SwiftShader|llvmpipe|unknown/i.test(report.renderer)
  await page.evaluate(()=>{
    window.__qualificationProgressSeen=false
    window.__qualificationProgressObserver=new MutationObserver(records=>{
      for(const record of records)for(const node of record.addedNodes)
        if(node.nodeType===1&&(node.matches('.asset-operation-progress')||node.querySelector('.asset-operation-progress')))
          window.__qualificationProgressSeen=true
    })
    window.__qualificationProgressObserver.observe(document.body,{childList:true,subtree:true})
  })
  for(let index=0;index<2;index++) {
    const input=await targetFor(page,ids[index],index===1)
    const action={...input,index:index+1,attachmentCase:index?'already-attached-second':'unattached-nearest-free'}
    report.actions.push(action)
    await page.bringToFront()
    await page.evaluate(center=>{
      const t=window.__nadocTest
      t.applyCameraPoseForTest({target:center,position:[center[0],center[1]+60,center[2]],up:[0,0,1]})
      window.__qualificationPreviousStatus=t.store.getState().nanoparticleAttachmentStatus
      document.addEventListener('pointerdown',()=>{window.__qualificationContextInputAt=performance.now()},{once:true,capture:true})
    },input.center)
    // Projection and the real raycaster must see the new camera matrix from
    // its native frame, as in the single-attachment benchmark.
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
    const point=await page.evaluate(id=>window.__nadocTest.nanoparticles.screenPosition(id),ids[index])
    expect(point).toBeTruthy()
    await page.bringToFront()
    await page.mouse.click(point.x,point.y,{button:'right'})
    await expect.poll(()=>page.evaluate(()=>window.__nadocTest.nanoparticles.selected()?.id)).toBe(ids[index])
    await observeReservation(page)
    if(modes[index]==='prepared') {
      await page.getByRole('button',{name:'Attach to overhang',exact:true}).click()
      Object.assign(action,await waitPrepared(page,headers))
    } else action.warmupMs=null
    if(process.env.NADOC_ATTACHMENT_VERIFY_INCREMENTAL==='1')await captureIncrementalScene(page)
    const timing=await measure(page,input,modes[index],`after-${index+1}`,index?report.actions[index-1].completedAt:null)
    Object.assign(action,timing)
    assertRenderedPose(action.immediateRenderedPoseAudit)
    if(process.env.NADOC_ATTACHMENT_READINESS_REPORT) {
      action.workerReadiness=readReadinessEvidence(process.env.NADOC_ATTACHMENT_READINESS_REPORT,timing,ids[index])
      expect(action.workerReadiness).toMatchObject({sourcePrepared:true,geometryPrepared:true})
    } else action.workerClockObservation='Not instrumented in renderer qualification; native input-ready, complete frame, geometry and history assertions remain active.'
    expect(action.handlerBusyAtCompletion).toBe(false)
    if(modes[index]==='immediate')expect(action.pickerReturnToSelectionMs).toBeLessThan(20)
    if(index)expect(action.nextAuthoredInput).toMatchObject({previousBusy:false,previousPhase:'ready',pickerAccepted:true})
  }
  // No model/history oracle, reload, recovery action, or extra picker happened
  // between the two measured edits. Every following operation is outside timing.
  if(process.env.NADOC_ATTACHMENT_VERIFY_INCREMENTAL==='1')
    report.incrementalScene=await qualifyIncrementalScene(page,request,headers,output)
  report.progressDialogSeen=await page.evaluate(()=>{
    window.__qualificationProgressObserver.disconnect();return window.__qualificationProgressSeen
  })
  expect(report.progressDialogSeen).toBe(false)
  report.displayOracleRecords=await verifyNativeDisplay(page,request,headers)
  report.finalBindings=await page.evaluate(()=>window.__nadocTest.store.getState().currentDesign.nanoparticle_conjugations
    .map(c=>({id:c.nanoparticle_id,bindings:c.surface_strands.map(r=>r.bound_overhang_id).filter(Boolean)})))
  for(const action of report.actions) {
    const actual=report.finalBindings.find(c=>c.id===action.nanoparticleId).bindings
    for(const id of [...action.previousBindings,action.target])expect(actual).toContain(id)
  }
  report.nativeRecovery=await qualifyNativeRecovery(page,request,headers,['before','after-1','after-2'],ids[1])
  const proof=await request.get(endpoint+'/__e2e__/history/proof?numerical=true',{headers,timeout:120000})
  expect(proof.ok()).toBe(true);report.independentHistoryProof=await proof.json()
  expect(report.independentHistoryProof.status).toBe('verified')
  await page.screenshot({path:output.replace(/\.json$/,'.png')})
  if(process.env.NADOC_ATTACHMENT_VERIFY_SEQUENCES==='1')report.sequenceLabels=await qualifySequenceLabels(page,output)
  const visible=await inspectViewport(page);expect(visible.status).toBe('visible')
  const camera=await page.evaluate(()=>({position:window.__nadocTest.camera.position.toArray(),
    target:window.__nadocTest.controls.target.toArray(),up:window.__nadocTest.camera.up.toArray()}))
  await page.evaluate(pose=>window.__nadocTest.applyCameraPoseForTest({...pose,
    position:pose.position.map((v,i)=>v+(i===0?100000:0)),target:pose.target.map((v,i)=>v+(i===0?100000:0))}),camera)
  expect((await inspectViewport(page)).status).toBe('out-of-view')
  await page.evaluate(pose=>window.__nadocTest.applyCameraPoseForTest(pose),camera)
  expect((await inspectViewport(page)).status).toBe('visible')
  await page.evaluate(async()=>{await (await import('/src/api/client.js')).createDesign('__e2e__attachment-empty-control')})
  expect((await inspectViewport(page)).status).toBe('empty-model')
  report.visualControls={statuses:['visible','out-of-view','restored-visible','empty-model'],modelPoints:visible.modelPoints}
  report.status='measured'
  if(process.env.NADOC_ATTACHMENT_ACCEPTANCE==='1')for(const action of report.actions) {
    expect(action.selectionToResolvedMs).toBeLessThan(1000)
    if(action.warmupMs!==null)expect(action.warmupMs).toBeLessThan(1000)
    expect(action.workerReadiness.pickerToWorkerPreparedMs
      +action.workerReadiness.crossClock.estimatedResolutionUncertaintyMs).toBeLessThan(1000)
  }
}
