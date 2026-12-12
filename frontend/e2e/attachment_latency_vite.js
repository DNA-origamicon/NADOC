import base from './deformation_history_vite.js'
import { attachmentScenePreparation } from './attachment_scene_preparation.js'

// Revision-bound geometry experiment, confined to this isolated test server.
export default () => {
  const config = base()
  const variants = (process.env.NADOC_ATTACHMENT_VARIANT ?? '').split(',')
  config.plugins.push({ name: 'attachment-delta-experiment', enforce: 'pre',
    transform(code, id) {
      // Profiling-only observations retain native subscriber ordering, return
      // values and recovery writes. No callbacks or serialization are skipped.
      if((process.env.NADOC_ATTACHMENT_CLIENT_SPANS==='1'||process.env.NADOC_ATTACHMENT_CLIENT_PROFILE==='1')&&id.endsWith('/src/state/store.js')) {
        const from='      const notify = (fn, label) => {'
        if(code.split(from).length!==2)throw new Error('Attachment store observation drift')
        code=code.replace(from,from+`
        const spans=window.__attachmentClientSpans
        if(spans) {
          const original=fn
          fn=(...args)=>{
            const startedAt=performance.now()
            try { return original(...args) }
            finally {
              const completedAt=performance.now()
              if(completedAt-startedAt>=2&&spans.length<2000)
                spans.push({kind:'store-subscriber',label,startedAt,completedAt,keys:Object.keys(partial)})
            }
          }
        }
`)
        return code
      }
      if((process.env.NADOC_ATTACHMENT_CLIENT_SPANS==='1'||process.env.NADOC_ATTACHMENT_CLIENT_PROFILE==='1')&&id.endsWith('/src/api/client.js')) {
        const sync='  return _applyTimedResponse(json, () => _applyDesignResponse(json, options))'
        const write='  const write = () => _setItemWithEvict(key, _serializeRecovery(design))'
        if(code.split(sync).length!==2||code.split(write).length!==2)throw new Error('Attachment client observation drift')
        code=code.replace(sync,`  const spans=window.__attachmentClientSpans,startedAt=performance.now()
  const result=_applyTimedResponse(json, () => _applyDesignResponse(json, options))
  if(spans&&json?.native_attachment_update) {
    const completed=()=>spans.push({kind:'client-sync',label:'native attachment response',startedAt,completedAt:performance.now()})
    Promise.resolve(result).then(completed,completed)
  }
  return result`).replace(write,`  const write = () => {
    const spans=window.__attachmentClientSpans,startedAt=performance.now()
    const serialized=_serializeRecovery(design),serializedAt=performance.now()
    try { return _setItemWithEvict(key, serialized) }
    finally {
      if(spans) {
        spans.push({kind:'recovery-serialize',label:'complete design recovery',startedAt,completedAt:serializedAt})
        spans.push({kind:'recovery-write',label:'localStorage',startedAt:serializedAt,completedAt:performance.now()})
      }
    }
  }`)
        return code
      }
      if(variants.includes('unchanged-bead-scale')&&id.endsWith('/src/scene/helix_renderer.js')) {
        const from='function _setBeadScale(entry, s) {'
        if(code.split(from).length!==2)throw new Error('Bead scale shortcut drift')
        code=code.replace(from,from+`
  const a=entry.instMesh.instanceMatrix.array, i=entry.id*16, f=Math.fround(s)
  if(a[i]===f&&a[i+5]===f&&a[i+10]===f&&a[i+1]===0&&a[i+2]===0&&a[i+4]===0&&a[i+6]===0&&a[i+8]===0&&a[i+9]===0) {
    entry.pos.set(a[i+12],a[i+13],a[i+14]); return
  }
`)
      }
      if(variants.includes('lazy-feature-highlights')&&id.endsWith('/src/scene/feature_highlight_layer.js')) {
        const from='  function rebuild() {',select='      active = new Set(context.featureKeys ?? [])'
        if(code.split(from).length!==2||code.split(select).length!==2)throw new Error('Lazy feature highlight drift')
        return code.replace(from,`  let attachmentHighlightsDirty=false
  function rebuild() {
    if(!active.size) { queued=false; attachmentHighlightsDirty=true; window.__attachmentDeferredHighlights=(window.__attachmentDeferredHighlights??0)+1; return }
    attachmentHighlightsDirty=false
`).replace(select,select+'\n      if(attachmentHighlightsDirty&&active.size)rebuild()')
      }
      if(variants.includes('defer-frame-callbacks')&&id.endsWith('/src/viewer/runtime.js')) {
        const from='    for (const fn of _frameCallbacks) {'
        if(code.split(from).length!==2)throw new Error('Frame callback experiment drift')
        code=code.replace(from,'    if (window.__attachmentCallbacksGate?.() !== false) for (const fn of _frameCallbacks) {')
      }
      if(variants.includes('idle-overlays')&&id.endsWith('/src/scene/annotation_overlay.js')) {
        const from='    if (!on) return\n    const camera ='
        if(code.split(from).length!==2)throw new Error('Empty annotation experiment drift')
        return code.replace(from,'    if (!on) return\n    if (!controller.list().length) { if (records.size) sync(); return }\n    const camera =')
      }
      if(variants.includes('idle-overlays')&&id.endsWith('/src/scene/sequence_overlay.js')) {
        const from='    if (geomChanged || axesChanged || designChanged) {'
        const show='    if (newState.showSequences !== prevState.showSequences) {'
        if(code.split(from).length!==2||code.split(show).length!==2)throw new Error('Hidden sequence experiment drift')
        return code.replace(from,'    if ((geomChanged || axesChanged || designChanged) && newState.showSequences) {')
          .replace(show,show+'\n      if (newState.showSequences && !(geomChanged || axesChanged || designChanged)) rebuild(newState.currentGeometry, newState.currentDesign, newState.currentHelixAxes)')
      }
      if(variants.includes('cache-label-canvases')&&id.endsWith('/src/scene/domain_ends.js')) {
        const start="  const size = 128, cv = document.createElement('canvas')"
        const end='  const tex = new THREE.CanvasTexture(cv)'
        if(code.split(start).length!==2||code.split(end).length!==2)throw new Error('Label canvas experiment drift')
        code=code.replace('function _makeNumberSprite(num) {','const attachmentLabelCanvases = new Map()\nfunction _makeNumberSprite(num) {')
          .replace(start,"  let cv = attachmentLabelCanvases.get(String(num))\n  if (!cv) {\n  const size = 128; cv = document.createElement('canvas')")
          .replace(end,"  attachmentLabelCanvases.set(String(num), cv)\n  }\n"+end)
        return code
      }
      if(variants.includes('skip-progress-dialog')&&id.endsWith('/src/ui/asset_operation_progress.js')) {
        const start='  document.body.append(modal)'
        const end="  if (!background) window.addEventListener('keydown', escape, { capture: true })"
        const a=code.indexOf(start),b=code.indexOf(end,a)
        if(a<0||b<0)throw new Error('Progress dialog experiment drift')
        return code.slice(0,a)+'  // Experimental omission of progress presentation and interactive cancellation.\n'+code.slice(b+end.length)
      }
      if(variants.includes('skip-shader-diagnostics')&&id.endsWith('/src/viewer/runtime.js')) {
        const from='  installBoundedMeshDraws(renderer)'
        if(code.split(from).length!==2)throw new Error('Shader diagnostics experiment drift')
        code=code.replace(from,from+'\n  renderer.debug.checkShaderErrors = false // isolated timing experiment')
      }
      if(variants.includes('skip-silhouette')&&id.endsWith('/src/viewer/runtime.js')) {
        const from='renderSilhouetteHighlights(renderer, scene, _renderCamera)'
        if(code.split(from).length!==2)throw new Error('Silhouette timing experiment drift')
        code=code.replace(from,'void 0 /* selection silhouette experiment */')
      }
      if(variants.includes('partial-selection')&&id.endsWith('/src/scene/helix_renderer.js')) {
        const from='    setBeadScale:   _setBeadScale,'
        if(code.split(from).length!==2)throw new Error('Hidden bead selection experiment drift')
        return code.replace(from,'    setBeadScale(entry, scale) { _setBeadScale(entry, _isNucHidden(entry.nuc, entry._copy ?? 0) ? 0 : scale) },')
      }
      if (variants.includes('skip-autoselect') && id.endsWith('/src/ui/nanoparticle_attach.js')) {
        const select = "selectionController.select({ kind: 'nanoparticle', id }); "
        const done = '.finally(() => { release(preparation); busy = false })'
        if(code.split(select).length!==2||code.split(done).length!==2)throw new Error('Attachment UI bypass drift')
        return code.replace(select, '').replace(done,
          '.finally(() => { release(preparation); busy = false; window.__attachmentHandlerDone = true })')
      }
      if (variants.includes('complete-draw-gate') && id.endsWith('/src/viewer/runtime.js')) {
        const from = '    _renderFn()\n'
        if(code.split(from).length!==2)throw new Error('Complete render gate drift')
        return code.replace(from, '    if (window.__attachmentDrawGate?.() !== false) { _renderFn(); window.__attachmentFrameComplete?.() }\n')
          .replace('  renderer.setAnimationLoop(() => {', '  window.__attachmentCompleteFrame = () => _renderFn()\n  renderer.setAnimationLoop(() => {')
      }
      if (id.endsWith('/src/scene/design_renderer.js')) {
        if(variants.includes('prepare-scene'))code=attachmentScenePreparation(code)
        // Partial selection ownership now lives in the production renderer.
        // The flag still controls the independent hidden-bead experiment above.
        if(variants.includes('partial-native-receipt')) {
          const start=code.indexOf('      if (_tryStructuralOverlay(')
          const end=code.indexOf('        finishOperationAfterRender()',start)
          if(start<0||end<0)throw new Error('Partial native receipt experiment drift')
          code=code.slice(0,end)+`        const batch = { geometry: newState.currentGeometry }
        _nativePoseBatch = batch
        queueMicrotask(() => { if (_nativePoseBatch === batch) _nativePoseBatch = null })
`+code.slice(end)
        }
        if(variants.includes('retain-partial-scene')) {
          const start=code.indexOf('    _structuralConsolidateTimer = setTimeout(() => {')
          const end=code.indexOf('    }, 750)',start)
          if(start<0||end<0)throw new Error('Structural consolidation experiment drift')
          code=code.slice(0,start)+'    _structuralConsolidateTimer = null\n'+code.slice(end+'    }, 750)'.length)
        }
        const facade='    getBackboneEntries() {'
        if(code.split(facade).length!==2)throw new Error('Rendered attachment audit facade drift')
        code=code.replace(facade, `    attachmentAuditEntries() {
      return {backbone: [...(_helixCtrl?.backboneEntries ?? []), ...(_structuralOverlay?.ctrl.backboneEntries ?? [])],
        slabs: [...(_helixCtrl?.slabEntries ?? []), ...(_structuralOverlay?.ctrl.slabEntries ?? [])],
        overlay: !!_structuralOverlay}
    },
`+facade)
        return code.replaceAll('markOperationTiming(', 'attachmentRenderMark(') + `
function attachmentRenderMark(name, data, trace) {
  (window.__attachmentRenderMarks ??= []).push({name, data, at: performance.now()})
  return markOperationTiming(name, data, trace)
}
`
      }
      if ((process.env.NADOC_ATTACHMENT_SHADER_OBSERVE==='1'||variants.some(v => ['retain-programs', 'render-on-change', 'cull-zero-alpha'].includes(v))) && id.endsWith('/src/app/test_api.js')) {
        const from = 'window.__nadocTest = {'
        if (code.split(from).length !== 2) throw new Error('Attachment renderer facade drift')
        return code.replace(from, 'window.__nadocTest = { experimentalRenderer: renderer,')
      }
      if (!variants.includes('delta-response')) return null
      if (!id.endsWith('/src/api/part_repair_endpoints.js')) return null
      if(variants.includes('prepare-client-response')) {
        const read="      const design = await json('GET', '/design?include_geometry=true', undefined, options)"
        if(code.split(read).length!==2)throw new Error('Prepared response transport drift')
        code=code.replace(read,read.replace('const design','let design')+`
      if(design.experimental_prepared_response_ref) {
        const ref=design.experimental_prepared_response_ref
        if(design.design_id!==receipt.design_id||design.revision!==receipt.revision)throw changed()
        const entry=window.__attachmentResponseCache?.get(ref)
        if(entry && entry.source===window.__nadocTest.store.getState().currentDesign) {
          design=entry.payload
          window.__attachmentResponseCache.delete(ref)
          window.__attachmentResponseCacheHits=(window.__attachmentResponseCacheHits??0)+1
        } else design=await json('GET','/__test__/attachment-prepared-response/'+encodeURIComponent(ref),undefined,options)
      }
`)
      }
      const from = '|| geometry.partial_geometry)'
      if (code.split(from).length !== 2) throw new Error('Attachment delta experiment transport drift')
      return code.replace(from, '|| (geometry.partial_geometry && geometry.geometry_base_revision !== context.revision))')
    },
  })
  return config
}
