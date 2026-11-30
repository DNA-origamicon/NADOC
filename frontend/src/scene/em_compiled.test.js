import {beforeAll,expect,it,vi} from 'vitest'
import {readFileSync} from 'node:fs'
import {createCompiledVolumes} from './em_compiled.js'
import {prepareVolumeCellsReference,volumeGrid,tetraRayInterval} from './em_volume_data.js'
import * as THREE from 'three'
let prepare
beforeAll(async()=>{prepare=await createCompiledVolumes(readFileSync('public/smooth-em.wasm'))})
const field=()=>({sampling:{layout:'octree'},sample_positions_nm:[[1,0,0],[0,1,0],[0,0,1],[0,0,0]],display_tetrahedra:[[0,1,2,3]],intensity:[100,1,1,1],outside:[1,1,1,1],shape:[4,1,1],origin_nm:[0,0,0],basis:[[1,0,0],[0,1,0],[0,0,1]]})
it('preserves affine interpolation, reflected winding and poses against the independent JS implementation',()=>{
 for(let i=0;i<20;i++){
  const data=field(),m=new THREE.Matrix4().makeRotationFromEuler(new THREE.Euler(i*.1,i*.2,i*.3))
  data.basis=[new THREE.Vector3(i%2?1:-1,0,0),new THREE.Vector3(.2,1,0),new THREE.Vector3(0,0,1)].map(v=>v.applyMatrix4(m).toArray())
  data.origin_nm=[4.1,-7.3,2];data.sample_positions_nm[0][0]=i%3?.001:1
  const grid=volumeGrid(data),before=JSON.stringify(data),actual=prepare(data,grid,3),expected=prepareVolumeCellsReference(data,grid,3)
  expect(actual.count).toBe(expected.count)
  for(const key of Object.keys(actual.arrays))for(let j=0;j<actual.arrays[key].length;j++)expect(actual.arrays[key][j]).toBeCloseTo(expected.arrays[key][j],3)
  expect(JSON.stringify(data)).toBe(before)
 }
})
it('keeps narrow peaks, masks interior samples and rejects coplanar cells',()=>{
 const data=field();data.sample_positions_nm[0][0]=.001
 let cells=prepare(data,volumeGrid(data),3),planes=[cells.arrays.b0,cells.arrays.b1,cells.arrays.b2].map(a=>Array.from(a))
 expect(cells.count).toBe(1);expect(Array.from(cells.arrays.values)).toEqual([100,1,1,1])
 expect(tetraRayInterval(planes,[-1,.1,.1],[1,0,0])[1]).toBeCloseTo(1.0008,8)
 expect(prepare(data,volumeGrid(data),101).count).toBe(0)
 data.outside[0]=0;expect(prepare(data,volumeGrid(data),3).count).toBe(0)
 data.outside[0]=1;data.sample_positions_nm=[[0,0,0],[1,0,0],[1,1,1e-15],[0,1,0]]
 expect(prepare(data,volumeGrid(data),3).count).toBe(0)
 data.sample_positions_nm[2][2]=1e-4;expect(prepare(data,volumeGrid(data),3).count).toBe(1)
})
it('handles packed arrays and memory growth without invalidating prior output',()=>{
 const data=field(),grid=volumeGrid(data),small=prepare(data,grid,3),saved=small.arrays.values.slice()
 const count=3000,large={positions:Float64Array.from(grid.positions.flat()),values:grid.values,tetrahedra:Uint32Array.from(Array(count).fill([0,1,2,3]).flat())}
 expect(prepare(data,large,3).count).toBe(count);expect(small.arrays.values).toEqual(saved)
 expect(prepare(data,grid,3).arrays.p0).toEqual(small.arrays.p0)
})
it('rejects invalid indices before integer conversion and nonfinite values',()=>{
 const data=field(),grid=volumeGrid(data)
 for(const index of [-1,.5,2**32,NaN])expect(()=>prepare(data,{...grid,tetrahedra:[[index,1,2,3]]})).toThrow(/index/)
 expect(()=>prepare(data,{...grid,values:new Float64Array([NaN,1,1,1])})).toThrow(/Invalid/)
 expect(()=>prepare({...data,origin_nm:[Infinity,0,0]},grid)).toThrow(/Invalid/)
})
it('reports missing WASM and preserves the JavaScript fallback',async()=>{
 vi.resetModules()
 vi.stubGlobal('fetch',vi.fn(async()=>({ok:false,status:404})))
 try{
  const loader=await import('./em_compiled.js')
  expect(await loader.warmCompiledVolumes()).toBe(false)
  expect(loader.compiledVolumeStatus()).toEqual({ready:false,error:'Smooth EM WASM unavailable (404)'})
  expect(loader.prepareCompiledVolumes(field(),volumeGrid(field()),3)).toBe(null)
  expect(await loader.warmCompiledVolumes()).toBe(false)
  expect(fetch).toHaveBeenCalledTimes(1)
  await expect(createCompiledVolumes(new Uint8Array([1,2,3]))).rejects.toThrow()
 }finally{vi.unstubAllGlobals()}
})
