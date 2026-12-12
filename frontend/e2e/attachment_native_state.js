import { auditRenderedAttachment } from './attachment_pose_audit.js'

const fields=['helix_id','bp_index','direction','backbone_position','base_position','base_normal',
  'axis_tangent','slab_position','slab_quaternion','placement_source','strand_id','strand_type',
  'domain_index','overhang_id','is_five_prime','is_three_prime','is_unpaired','nucleobase','copy_k','loop_order',
  'is_flexible_segment','extension_id','is_modification','modification','corner_inserts']
const defaults={domain_index:0,copy_k:0,is_five_prime:false,is_three_prime:false,is_unpaired:false,
  is_flexible_segment:false,is_modification:false}
const key=n=>JSON.stringify([n.helix_id,n.bp_index,n.direction,n.copy_k??0])
export const nativeRecords=records=>records.map(n=>Object.fromEntries(fields.map(f=>[f,n[f]??defaults[f]??null])))
  .sort((a,b)=>key(a).localeCompare(key(b)))

export function installNativeStateSnapshots() {
  const snapshots=new Map()
  const state=()=>{
    const s=window.__nadocTest.store.getState(),d=s.currentDesign
    return {designId:d.id,featureIds:d.feature_log.map(row=>row.id),
      geometry:JSON.stringify(nativeRecords(s.currentGeometry)),recordCount:s.currentGeometry.length,
      nanoparticles:JSON.stringify(d.nanoparticles),conjugations:JSON.stringify(d.nanoparticle_conjugations),
      strands:JSON.stringify(d.strands),overhangs:JSON.stringify(d.overhangs)}
  }
  window.__attachmentCaptureNativeState=name=>{
    const snapshot=state();snapshots.set(name,snapshot)
    return {name,designId:snapshot.designId,featureIds:snapshot.featureIds,recordCount:snapshot.recordCount}
  }
  window.__attachmentCompareNativeState=(name,id)=>{
    const expected=snapshots.get(name)
    if(!expected)throw new Error('Missing native state snapshot '+name)
    const actual=state()
    const mismatches=Object.keys(expected).filter(key=>JSON.stringify(actual[key])!==JSON.stringify(expected[key]))
    return {name,mismatches,recordCount:actual.recordCount,featureIds:actual.featureIds,
      integrityFailure:window.__nadocTest.store.getState().placementIntegrityFailure??null,
      rendered:auditRenderedAttachment(id)}
  }
}
