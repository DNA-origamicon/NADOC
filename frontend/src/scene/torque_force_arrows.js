import * as THREE from 'three'
import { setupForceVectors } from './torque_setup_forces.js'

/** Magnitudes are relative within the displayed frame; zero force has no arrow. */
export function forceArrowLengths(vectors, longest = 6) {
  const magnitudes = vectors.map(v => Math.hypot(...v.force_pn))
  const max = magnitudes.reduce((max,m) => Math.max(max,m),0)
  return magnitudes.map(m => max > 0 && Number.isFinite(m) ? longest*m/max : 0)
}

/** Two instanced draw calls even when a whole strand or cluster is driven. */
export function initTorqueForceArrows({scene, designRenderer, store}) {
  const group = new THREE.Group(); group.name = 'torque-force-arrows'; scene.add(group)
  const material=new THREE.MeshBasicMaterial({color:0x35d9ef,depthTest:false,depthWrite:false})
  const shaftGeometry=new THREE.CylinderGeometry(1,1,1,6), headGeometry=new THREE.ConeGeometry(1,1,8)
  let shafts=null,heads=null,capacity=0,vectors=[],selectedJob=null,frameJob=null,enabled=false,hasSites=false,visible=true,engine='oxdna'
  let preview = null, recorded = false, frameVectors = []
  const matrix=new THREE.Matrix4(),q=new THREE.Quaternion(),origin=new THREE.Vector3(),direction=new THREE.Vector3(),scale=new THREE.Vector3(),up=new THREE.Vector3(0,1,0)
  function paint() {
    const useFrame = recorded && selectedJob === frameJob
    vectors = useFrame ? frameVectors : setupForceVectors(preview?.settings, preview?.pose, designRenderer?.getBackboneEntries?.() || [], store?.getState?.().currentDesign)
    group.visible=enabled && hasSites && visible && engine==='oxdna' && (preview ? preview.visible : useFrame)
    if(vectors.length>capacity){
      for(const mesh of [shafts,heads])if(mesh){group.remove(mesh);mesh.dispose()}
      capacity=Math.max(16,vectors.length)
      shafts=new THREE.InstancedMesh(shaftGeometry,material,capacity);heads=new THREE.InstancedMesh(headGeometry,material,capacity)
      shafts.renderOrder=heads.renderOrder=1000
      shafts.name='force-shafts';heads.name='force-heads';shafts.frustumCulled=heads.frustumCulled=false
      group.add(shafts,heads)
    }
    const lengths=forceArrowLengths(vectors);let count=0
    vectors.forEach((v,i)=>{
      const length=lengths[i];if(!(length>1e-8))return
      direction.fromArray(v.force_pn).normalize();q.setFromUnitVectors(up,direction)
      const head=Math.min(.9,length*.3),shaft=length-head
      origin.fromArray(v.position_nm).addScaledVector(direction,shaft/2)
      matrix.compose(origin,q,scale.set(Math.min(.055,length*.05),shaft,Math.min(.055,length*.05)));shafts.setMatrixAt(count,matrix)
      origin.fromArray(v.position_nm).addScaledVector(direction,length-head/2)
      matrix.compose(origin,q,scale.set(head*.45,head,head*.45));heads.setMatrixAt(count,matrix);count++
    })
    if(shafts){shafts.count=heads.count=count;shafts.instanceMatrix.needsUpdate=heads.instanceMatrix.needsUpdate=true}
    group.userData={arrow_count:count,source:useFrame?'trajectory':'setup-direction-preview',maximum_force_pn:useFrame?vectors.reduce((max,v)=>Math.max(max,Math.hypot(...v.force_pn)),0):null,vectors}
  }
  window.addEventListener('nadoc:torque-display-axis',({detail})=>{frameJob=detail.jobId;recorded=!!(detail.value || detail.forces?.length) && !detail.editFrame;frameVectors=detail.forces||[];paint()})
  window.addEventListener('nadoc:torque-display',({detail})=>{selectedJob=detail.jobId;enabled=detail.enabled && detail.visible !== false;hasSites=detail.hasDrivenSites;paint()})
  window.addEventListener('nadoc:simulation-engine',({detail})=>{engine=detail.engine;paint()})
  window.addEventListener('nadoc:left-tab-change',({detail})=>{if(!detail?.navigationOnly){visible=(detail?.openPanels?.includes('dynamics')??detail?.activeTab==='dynamics')&&!detail?.collapsed;paint()}})
  window.addEventListener('nadoc:torque-setup-preview',({detail})=>{preview=detail;paint()})
  window.addEventListener('nadoc:display-rebuilt',()=>paint())
  let geometry
  store?.subscribe?.(()=>{const next=store.getState().currentGeometry;if(next!==geometry){geometry=next;paint()}})
  return {clear(){frameVectors=[];recorded=false;preview=null;enabled=false;vectors=[];paint()}}
}
