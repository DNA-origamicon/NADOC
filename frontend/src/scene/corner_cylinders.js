import * as THREE from 'three'
import { cornerIntersection, miterCylinderGeometry } from './corner_cylinder_geometry.js'

/** Only reciprocal, explicitly authored Corner seams define duplex elbows. */
export function cornerDuplexPairs(design) {
  const groups = new Map()
  for (const link of design.forced_ligations ?? []) {
    if (!link.id?.includes(':seam:') || link.is_periodic_seam) continue
    let a={id:link.three_prime_helix_id,bp:link.three_prime_bp,direction:link.three_prime_direction}
    let b={id:link.five_prime_helix_id,bp:link.five_prime_bp,direction:link.five_prime_direction}
    if (a.id===b.id) continue
    if(a.id>b.id) [a,b]=[b,a]
    const key=JSON.stringify([a.id,b.id])
    if(!groups.has(key)) groups.set(key,[])
    groups.get(key).push({a,b})
  }
  const pairs=[]
  for(const links of groups.values()) {
    for(let i=0;i<links.length;i++) for(let j=i+1;j<links.length;j++) {
      const x=links[i],y=links[j]
      if(x.a.direction===y.a.direction || x.b.direction===y.b.direction) continue
      if(Math.abs(x.a.bp-y.a.bp)>8 || Math.abs(x.b.bp-y.b.bp)>8) continue
      pairs.push({a:{id:x.a.id,bp:(x.a.bp+y.a.bp)/2},b:{id:x.b.id,bp:(x.b.bp+y.b.bp)/2}})
    }
  }
  return pairs
}

function terminal(axes, endpoint, mode) {
  const axis=axes.find(a=>a.helixId===endpoint.id)
  if(!axis) return null
  const choices=[]
  const ranges = axis.segments?.length ? axis.segments : [{...axis,
    mesh:axis.straightShaft, tubeMesh:axis.shaft}]
  for(const s of ranges) {
    if(s.ovhgId) continue
    for(const low of [true,false]) {
      const bp=low?s.bp_lo:s.bp_hi
      choices.push({s,low,bp,score:Math.abs(endpoint.bp-bp)})
    }
  }
  choices.sort((a,b)=>a.score-b.score)
  const c=choices[0]
  if(!c || c.score>4) return null
  const mesh=mode==='deformed' && c.s.tubeMesh ? c.s.tubeMesh : c.s.mesh
  if(!mesh) return null
  mesh.updateMatrix()
  const path=mesh.geometry.parameters.path
  const height=mesh.geometry.parameters.height ?? c.s.adjLen
  const at=path ? path.getPoint(c.low?0:1) : new THREE.Vector3(0,(c.low?-1:1)*height/2,0)
  const direction=path ? path.getTangent(c.low?0:1) : new THREE.Vector3(0,1,0)
  return {...c, point:at.applyMatrix4(mesh.matrix),outward:direction.transformDirection(mesh.matrix).multiplyScalar(c.low?-1:1)}
}

/** Add only the missing miter surface; native cylinders remain the arm owners. */
export function createCornerCylinders({root,design,axes,columnRep,colorFor,visible,radius=()=>1.125,shaftMode=()=> 'deformed'}) {
  const entries=[]
  if (!axes.length) return { entries, refresh() {} }
  for(const pair of cornerDuplexPairs(design)) {
    const mesh=new THREE.InstancedMesh(new THREE.CylinderGeometry(1,1,.001,3),new THREE.MeshLambertMaterial({vertexColors:true,side:THREE.DoubleSide,transparent:true,opacity:0,depthWrite:false}),1)
    mesh.name='cornerCylinder'; mesh.frustumCulled=false
    mesh.setMatrixAt(0,new THREE.Matrix4()); mesh.userData.cornerPair=pair
    root.add(mesh)
    let signature=''
    function update() {
      const a=terminal(axes,pair.a,shaftMode()),b=terminal(axes,pair.b,shaftMode())
      const on=a&&b&&[ [pair.a,a], [pair.b,b] ].every(([e,t]) =>
        (mesh.userData.sharedInstanced || columnRep(e.id,t.bp)==='cylinders') && visible(e.id,t.s))
      const mid=on ? cornerIntersection(a.point,a.outward,b.point,b.outward) : null
      // Keep render callbacks alive while disabled; never draw at the old pose.
      mesh.material.opacity=mid?1:0; mesh.material.depthWrite=!!mid
      if(!mid) return
      const ca=colorFor({helixId:pair.a.id,bp_lo:a.bp,bp_hi:a.bp}),cb=colorFor({helixId:pair.b.id,bp_lo:b.bp,bp_hi:b.bp})
      // Extend the sleeve into each arm so coincident tips still have a full
      // miter ring; the original flat end caps become internal surfaces.
      const reach=radius()*1.5
      const start=a.point.clone().addScaledVector(a.outward,-Math.max(0,reach-a.point.distanceTo(mid)))
      const end=b.point.clone().addScaledVector(b.outward,-Math.max(0,reach-b.point.distanceTo(mid)))
      const points=[start,mid,end]
      const key=JSON.stringify([points.map(p=>p.toArray()),ca,cb,radius()])
      if(key===signature) return
      const geometry=miterCylinderGeometry(points,radius(),[ca,ca,cb])
      if(!geometry) {mesh.material.opacity=0; mesh.material.depthWrite=false;return}
      if(mesh.geometry.attributes.position.count===geometry.attributes.position.count) {
        for(const name of ['position','normal','color']) {
          mesh.geometry.attributes[name].array.set(geometry.attributes[name].array)
          mesh.geometry.attributes[name].needsUpdate=true
        }
        geometry.dispose()
      } else { mesh.geometry.dispose(); mesh.geometry=geometry }
      signature=key
      mesh.userData.cornerPath=points.map(p=>p.toArray())
    }
    mesh.onBeforeRender=update; entries.push({mesh,update})
  }
  for(const e of entries)e.update()
  return {refresh(){for(const e of entries)e.update()},entries}
}
