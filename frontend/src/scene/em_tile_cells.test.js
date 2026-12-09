import {expect,it} from 'vitest'
import * as THREE from 'three'
import {mergeEMTileCells} from './em_tile_cells.js'
it('retains every prepared cell and unions bounds without averaging',()=>{
 const chunks=[0,10].map(x=>({count:1,bounds:new THREE.Box3(new THREE.Vector3(x,0,0),new THREE.Vector3(x+1,1,1)),arrays:{p0:new Float32Array([x,1,2]),values:new Float32Array([0,x,3,4])}}))
 const merged=mergeEMTileCells(chunks)
 expect(merged.count).toBe(2)
 expect(Array.from(merged.arrays.values)).toEqual([0,0,3,4,0,10,3,4])
 expect(merged.bounds.max.x).toBe(11)
 expect(Array.from(chunks[0].arrays.p0)).toEqual([0,1,2])
})
