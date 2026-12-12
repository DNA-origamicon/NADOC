// Test-server transform: stage native partial controllers without publishing them.
export function attachmentScenePreparation(code) {
  const projectionStart=code.indexOf('    const changedSet = new Set(changedHelixIds)',code.indexOf('  function _tryStructuralOverlay('))
  const projectionEnd=code.indexOf('    // Hide resident instances',projectionStart)
  if(projectionStart<0||projectionEnd<0)throw new Error('Scene preparation projection drift')
  const projection=code.slice(projectionStart,projectionEnd)
  const build='const ctrl = displayGeometry.observe(buildHelixObjects(\n      patchGeometry, patchDesign, displayGeometry.root, customColors,'
  if(code.split(build).length!==2)throw new Error('Scene preparation build drift')
  code=code.replace(build,'const ctrl = displayGeometry.observe(attachmentCachedHelices(prevState.currentDesign,\n      patchGeometry, patchDesign, displayGeometry.root, customColors,')
  code=code.replace('  const displayGeometry = createDisplayGeometry(scene)',`  const attachmentPreparedScenes = new Map()
  const attachmentSceneStats = { hits: 0, misses: 0 }
  // Native helix construction reads molecular/display fields, never serialized
  // feature command bodies. Retain ordered feature identities and every other
  // design field; native job proof/commit still validate the complete process.
  const attachmentSceneKey = (geometry, design, colors, loops, axes) => JSON.stringify([geometry, {...design,feature_log:design.feature_log.map(f=>({id:f.id}))}, colors, loops, axes])
  function attachmentCachedHelices(source, geometry, design, parent, colors, loops, axes) {
    const key=attachmentSceneKey(geometry, design, colors, loops, axes)
    const entry=attachmentPreparedScenes.get(key)
    if(entry && entry.source===source) {
      attachmentPreparedScenes.delete(key)
      attachmentSceneStats.hits++
      parent.add(entry.ctrl.root)
      return entry.ctrl
    }
    attachmentSceneStats.misses++
    const expected=[...attachmentPreparedScenes.keys()].map(k=>JSON.parse(k)).find(a=>a[1].feature_log.at(-1).id===design.feature_log.at(-1).id)
    if(expected) {
      const actual=[geometry,design,colors,loops,axes]
      attachmentSceneStats.differentArguments=actual.map((a,i)=>JSON.stringify(a)===JSON.stringify(expected[i])?null:i).filter(i=>i!==null)
      attachmentSceneStats.differentDesignFields=Object.keys({...expected[1],...design}).filter(k=>JSON.stringify(expected[1][k])!==JSON.stringify(design[k]))
      attachmentSceneStats.sourceMatches=[...attachmentPreparedScenes.values()].some(e=>e.source===source)
    }
    return buildHelixObjects(geometry, design, parent, colors, loops, axes)
  }
  const displayGeometry = createDisplayGeometry(scene)`)
  const facade='    getBackboneEntries() {'
  return code.replace(facade,`    attachmentSceneStats() { return {...attachmentSceneStats} },
    async attachmentPrepareScene(payload, renderer, camera) {
      const source=storeRef.getState().currentDesign
      const changedHelixIds=payload.changed_helix_ids
      const realIds=changedHelixIds.filter(id=>!id.startsWith('__'))
      const realSet=new Set(realIds)
      const axes={}
      for(const ax of payload.helix_axes) axes[ax.helix_id]={start:ax.start,end:ax.end,samples:ax.samples??null,ovhgAxes:ax.ovhg_axes??null,residue_transformed:ax.residue_transformed===true,segments:ax.segments??null}
      const newState={...storeRef.getState(),currentDesign:payload.design,currentHelixAxes:axes,loopStrandIds:payload.loop_strand_ids}
      const newGeo=payload.nucleotides
${projection}
      const holder=new THREE.Scene()
      const ctrl=buildHelixObjects(patchGeometry,patchDesign,holder,customColors,newState.loopStrandIds??[],patchAxes)
      ctrl.setMode(_currentMode)
      ctrl.setDetailLevel(_detailLevel)
      await renderer.compileAsync(holder,camera,scene)
      if(storeRef.getState().currentDesign!==source)throw new Error('Source changed while staging native scene')
      const key=attachmentSceneKey(patchGeometry,patchDesign,customColors,newState.loopStrandIds??[],patchAxes)
      attachmentPreparedScenes.set(key,{source,ctrl})
      return {nucleotides:patchGeometry.length,keyBytes:key.length}
    },
`+facade)
}
