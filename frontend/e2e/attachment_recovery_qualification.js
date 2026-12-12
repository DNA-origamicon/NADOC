import { expect } from '@playwright/test'
import { nativeRecords } from './attachment_native_state.js'

export function assertRenderedPose(audit) {
  for(const kind of ['backbone','slabs']) {
    expect(audit[kind].errors).toEqual([])
    expect(audit[kind].missingCarriers).toEqual([])
    expect(audit[kind].missingNativeRecords).toEqual([])
  }
  for(const np of audit.nanoparticles) {
    expect(np.present).toBe(true)
    expect(np.matrixError).toBeLessThan(1e-6)
    expect(np.radiusError).toBeLessThan(1e-6)
  }
}

export async function verifyNativeDisplay(page,request,headers) {
  const response=await request.get('http://127.0.0.1:8004/api/design/geometry',{headers})
  expect(response.ok()).toBe(true)
  const expected=(await response.json()).nucleotides
  const actual=await page.evaluate(()=>window.__nadocTest.store.getState().currentGeometry)
  expect(nativeRecords(actual)).toEqual(nativeRecords(expected))
  return actual.length
}

// These are the real user-facing API operations. No model snapshots are sent
// back to the app, no authored file is written, and no histories are fabricated.
export async function qualifyNativeRecovery(page,request,headers,snapshots,nanoparticleId) {
  const checks=[]
  async function action(operation,expected) {
    await page.evaluate(async operation=>{
      const api=await import('/src/api/client.js')
      const result=operation==='revert-last'
        ?await api.revertToBeforeFeature(window.__nadocTest.store.getState().currentDesign.feature_log.length-1)
        :await api[operation]()
      if(!result)throw new Error('Native '+operation+' failed')
      await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
    },operation)
    const check=await page.evaluate(({name,id})=>window.__attachmentCompareNativeState(name,id),
      {name:expected,id:nanoparticleId})
    expect(check.integrityFailure).toBeNull()
    expect(check.mismatches,operation+' must restore every native record, NP, conjugate, strand, and overhang').toEqual([])
    assertRenderedPose(check.rendered)
    check.nativeOracleRecords=await verifyNativeDisplay(page,request,headers)
    checks.push({operation,...check})
  }
  for(let i=snapshots.length-2;i>=0;i--)await action('undo',snapshots[i])
  for(let i=1;i<snapshots.length;i++)await action('redo',snapshots[i])
  await action('revert-last',snapshots.at(-2))
  await action('undo',snapshots.at(-1))
  return checks
}

export async function qualifySequenceLabels(page,output) {
  expect(await page.evaluate(()=>window.__nadocTest.store.getState().showSequences)).toBe(false)
  await page.locator('#menu-item-view > button').click()
  await page.locator('#menu-view-sequences').click()
  await page.waitForFunction(()=>window.__nadocTest.store.getState().showSequences===true)
  const result=await page.evaluate(async()=>{
    const THREE=await import('/node_modules/three/build/three.module.js')
    const {buildNucLetterMap}=await import('/src/scene/helix_renderer/palette.js')
    const t=window.__nadocTest,s=t.store.getState(),expected=new Map(),errors=[]
    if(s.unfoldActive)throw new Error('This sequence qualification requires the ordinary folded view')
    for(const [n,letter] of buildNucLetterMap(s.currentDesign,s.currentGeometry)) {
      const point=new THREE.Vector3(...n.backbone_position),axis=s.currentHelixAxes?.[n.helix_id]
      if(axis) {
        const start=new THREE.Vector3(...axis.start),tangent=new THREE.Vector3(...axis.end).sub(start).normalize()
        const radial=point.clone().sub(start.clone().addScaledVector(tangent,point.clone().sub(start).dot(tangent)))
        if(radial.length()<1e-9)radial.set(1,0,0)
        point.addScaledVector(radial.normalize(),.28)
      }
      if(!expected.has(letter))expected.set(letter,[])
      expected.get(letter).push(point)
    }
    t.scene.updateMatrixWorld(true)
    const matrix=new THREE.Matrix4(),position=new THREE.Vector3()
    let count=0,maxError=0
    for(const [letter,points] of expected) {
      const mesh=t.scene.getObjectByName('seqLabel_'+letter)
      let visible=!!mesh
      for(let parent=mesh;parent;parent=parent.parent)visible&&=parent.visible
      if(!visible||mesh.count!==points.length){errors.push({letter,visible,count:mesh?.count,expected:points.length});continue}
      points.forEach((point,index)=>{
        mesh.getMatrixAt(index,matrix);position.setFromMatrixPosition(matrix).applyMatrix4(mesh.matrixWorld)
        maxError=Math.max(maxError,position.distanceTo(point));count++
      })
    }
    return {count,maxError,errors}
  })
  expect(result.errors).toEqual([])
  expect(result.count).toBeGreaterThan(0)
  expect(result.maxError).toBeLessThan(1e-4)
  await page.screenshot({path:output.replace(/\.json$/,'-sequences.png')})
  await page.locator('#menu-item-view > button').click()
  await page.locator('#menu-view-sequences').click()
  expect(await page.evaluate(()=>window.__nadocTest.store.getState().showSequences)).toBe(false)
  return result
}
