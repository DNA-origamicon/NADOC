import {nativeVolumeSettings} from '../../ui/em_settings.js'
/** Original adaptive tetrahedra for native reflected-ray volume emission.
 * Camera radiance remains in the shared compositor; never bake it twice. */
export function nativeTraceVolumes(scene,representation=nativeVolumeSettings()){
 const volumes=[]
 scene.traverseVisible(mesh=>{
  if(!mesh.userData.emVolume||!mesh.material.visible||mesh.material.opacity<=0)return
  const u=mesh.material.uniforms,arrays=mesh.emVolumeCells
  const packed=a=>new Uint8Array(a.buffer,a.byteOffset,a.byteLength)
  volumes.push({positions:[0,1,2,3].map(i=>packed(arrays[`p${i}`])),values:packed(arrays.values),
   palette:packed(u.palette.value.image.data),minimum:u.cutoff.value,
   colorLow:u.colorLow.value,colorHigh:u.colorHigh.value,weight:mesh.material.opacity,...representation})
 })
 return volumes
}

/** Content signature for field-only updates; never stringify large binary arrays. */
export function nativeVolumeKey(volumes){
 const hash=bytes=>{let a=2166136261,b=5381;for(const v of bytes){a=Math.imul(a^v,16777619);b=Math.imul(b,33)^v}return [bytes.length,a>>>0,b>>>0]}
 return JSON.stringify(volumes.map(v=>({...v,positions:v.positions.map(hash),values:hash(v.values),palette:hash(v.palette)})))
}
