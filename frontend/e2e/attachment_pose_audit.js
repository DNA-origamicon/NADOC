import * as THREE from 'three'

// Synchronous inspection, installed before measurement. No awaited import or
// idle frame may consolidate a broken partial scene before this snapshot.
export function auditRenderedAttachment(id) {
  const t=window.__nadocTest,s=t.store.getState()
  t.scene.updateMatrixWorld(true)
  const entries=t.getDesignRenderer().attachmentAuditEntries()
  const key=n=>`${n.helix_id}:${n.bp_index}:${n.direction}:${n.copy_k??0}`
  const expected=new Map(s.currentGeometry.map(n=>[key(n),n]))
  const strands=new Set(s.currentDesign.nanoparticle_conjugations.find(c=>c.nanoparticle_id===id).surface_strands.map(r=>r.strand_id))
  const required=new Set(s.currentGeometry.filter(n=>strands.has(n.strand_id)).map(key))
  const result={overlay:entries.overlay}
  for(const kind of ['backbone','slabs']) {
    const seen=new Set(),errors=[],matrix=new THREE.Matrix4(),world=new THREE.Matrix4()
    const position=new THREE.Vector3(),rotation=new THREE.Quaternion(),scale=new THREE.Vector3()
    let maxPosition=0,maxRotation=0
    for(const entry of entries[kind]) {
      let visible=true
      for(let o=entry.instMesh;o;o=o.parent)if(!o.visible){visible=false;break}
      if(!visible)continue
      entry.instMesh.getMatrixAt(entry.id,matrix)
      world.multiplyMatrices(entry.instMesh.matrixWorld,matrix).decompose(position,rotation,scale)
      if(Math.max(...scale.toArray().map(Math.abs))<1e-8)continue
      const identity=key(entry.nuc),n=expected.get(identity)
      if(!n){errors.push({identity,reason:'unowned rendered record'});continue}
      seen.add(identity)
      const distance=position.distanceTo(new THREE.Vector3(...n[kind==='backbone'?'backbone_position':'slab_position']))
      const angle=kind==='slabs'?rotation.angleTo(new THREE.Quaternion(...n.slab_quaternion).normalize()):0
      maxPosition=Math.max(maxPosition,distance);maxRotation=Math.max(maxRotation,angle)
      if(distance>1e-4||angle>1e-3)errors.push({identity,distance,angle})
    }
    result[kind]={count:seen.size,maxPosition,maxRotation,errors:errors.slice(0,5),
      missingCarriers:[...required].filter(k=>!seen.has(k)).slice(0,5),
      missingNativeRecords:[...expected.keys()].filter(k=>!seen.has(k)).slice(0,5)}
  }
  const particles=[]
  for(const particle of s.currentDesign.nanoparticles.filter(p=>p.visible)) {
    const mesh=t.scene.getObjectByName(`${particle.kind==='quantum_dot'?'quantum-dot':'gold-nanosphere'}:${particle.id}`)
    const expected=new THREE.Matrix4().fromArray(particle.pose.values).transpose()
    particles.push({id:particle.id,present:!!mesh,matrixError:mesh?Math.max(...mesh.matrixWorld.elements.map((v,i)=>Math.abs(v-expected.elements[i]))):null,
      radiusError:mesh?Math.abs(mesh.geometry.parameters.radius-particle.diameter_nm/2):null})
  }
  result.nanoparticles=particles
  return result
}
