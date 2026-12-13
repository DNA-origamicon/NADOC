import { Vector3, Quaternion } from 'three'
import { createTetherNetworkSolver } from './tether_network_solver.js'
import { buildContactBodies } from './tether_contacts.js'
import { clusterMemberFilter } from './cluster_entries.js'
import { nanoparticlePoseMatrix } from './nanoparticle_display.js'

/** Adapt NP/duplex ownership to the SAME rigid-body network used by cluster Move/Rotate.
 * The host is fixed. Native root bonds, rigid links and graft joints retain their lengths.
 * No atom, strand, contour or cluster membership is authored by this adapter.
 */
export function nanoparticleTetherModel(design, geometry, particleId, constraints) {
  const particle = design.nanoparticles.find(p => p.id === particleId)
  const owner = design.nanoparticle_conjugations.find(c => c.nanoparticle_id === particleId)
  const versions = design.nanoparticle_connection_versions.filter(v => v.applied && v.nanoparticle_id === particleId)
  if (!particle || !owner || !versions.length) throw new Error('Nanoparticle tether ownership is missing.')
  const matrix = nanoparticlePoseMatrix(particle), center = new Vector3().setFromMatrixPosition(matrix)
  const fixed = 'fixed-host', driver = `nanoparticle:${particleId}`
  const bodies = { [fixed]: {center:[0,0,0],radius:1,size:1},
    [driver]: {center:center.toArray(),radius:particle.diameter_nm/2,size:Math.max(1,particle.diameter_nm**3)} }
  const edges = [], links = []
  const rigid = (a,b,pa,pb,contour) => edges.push({a,b,pa,pb,contour,rigid:true,tolerance_nm:1e-7})
  for(const version of versions) {
    const cluster=design.cluster_transforms.find(c=>c.overhang_duplex_driver_id===version.overhang_id)
    const record=owner.surface_strands.find(r=>r.strand_id===version.strand_id)
    if(!cluster || !record) throw new Error('Nanoparticle duplex ownership is missing.')
    const member=clusterMemberFilter(cluster,design), points=geometry.filter(n=>member?.(n)).map(n=>n.backbone_position)
    if(!points.length) throw new Error('Nanoparticle duplex geometry is missing.')
    const origin=points.reduce((v,p)=>v.add(new Vector3(...p)),new Vector3()).divideScalar(points.length)
    bodies[cluster.id]={center:origin.toArray(),size:points.length,radius:Math.max(1,...points.map(p=>origin.distanceTo(new Vector3(...p))))}
    const constraint=constraints.find(c=>c.overhang_id===version.overhang_id)
    if(!constraint) throw new Error('Nanoparticle overhang has no resolved native movement constraints.')
    rigid(fixed,cluster.id,constraint.root_nm,constraint.joint_nm,constraint.radius_nm)
    for(const bond of constraint.root_bonds)
      rigid(fixed,cluster.id,bond.fixed_nm,bond.moving_nm,bond.length_nm)
    const joint=new Vector3(...constraint.local_joint_nm).applyMatrix4(matrix)
    if(joint.distanceTo(new Vector3(...constraint.joint_nm))>3e-6)
      throw new Error('An existing attachment is separated from its graft. Reattach it before moving.')
    rigid(driver,cluster.id,joint.toArray(),constraint.joint_nm,0)
    links.push({id:cluster.id,overhangId:version.overhang_id,strandId:version.strand_id,cluster,origin:origin.toArray()})
  }
  const freeHelices=new Set(owner.surface_strands.filter(r=>!r.bound_overhang_id).map(r=>`static:${r.helix_id}`))
  return {driver,fixed,bodies,edges,links,rods:buildContactBodies(design,geometry).map(r=>freeHelices.has(r.owner)?{...r,owner:driver}:r)}
}

export function createNanoparticleTetherMotion(model, options) {
  let solver=createTetherNetworkSolver(model,options), latest=null, contacts=true
  return {
    setEnabled(value){contacts=!!value},
    reset(){solver=createTetherNetworkSolver(model,options);latest=null},
    solve(position,rotation,interactive=false){
      // Reset is an exact return to authored poses, including pre-existing strain.
      // Running an identity request through projection would nudge those poses.
      if(position.distanceToSquared(new Vector3(...model.bodies[model.driver].center))<1e-24
          && rotation.angleTo(new Quaternion())<1e-12) {
        solver=createTetherNetworkSolver(model,options)
        latest={poses:Object.fromEntries(Object.entries(model.bodies).map(([id,b])=>[id,{pos:[...b.center],quat:[0,0,0,1]}]))}
        return {position:position.clone(),rotation:rotation.clone(),links:model.links.map(link=>({...link,pose:latest.poses[link.id]}))}
      }
      latest=solver.solve({pos:position.toArray(),quat:rotation.toArray()},contacts,interactive?undefined:Infinity)
      const primary=latest.poses[model.driver]
      return {position:new Vector3(...primary.pos),rotation:new Quaternion(...primary.quat),links:model.links.map(link=>({...link,pose:latest.poses[link.id]}))}
    },
    moves(){return latest ? model.links.map(link=>({overhang_id:link.overhangId,gizmo_move:{pivot:link.origin,
      translation:latest.poses[link.id].pos.map((v,i)=>v-link.origin[i]),rotation:latest.poses[link.id].quat}})) : []},
  }
}
