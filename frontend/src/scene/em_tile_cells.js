import * as THREE from 'three'
/** Combine display cells so hundreds of tiles share one screen-sized render target. */
export function mergeEMTileCells(chunks) {
 const count=chunks.reduce((sum,c)=>sum+c.count,0),bounds=new THREE.Box3(),arrays={}
 for(const chunk of chunks)bounds.union(chunk.bounds)
 for(const key of Object.keys(chunks[0]?.arrays??{})){
  const size=chunks.reduce((sum,c)=>sum+c.arrays[key].length,0)
  const merged=new Float32Array(size);let offset=0
  for(const chunk of chunks){merged.set(chunk.arrays[key],offset);offset+=chunk.arrays[key].length}
  arrays[key]=merged
 }
 return {count,bounds,arrays,backend:'tiled'}
}
