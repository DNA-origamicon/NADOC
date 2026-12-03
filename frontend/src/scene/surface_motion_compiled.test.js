import { it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { surfaceMotionIndex } from './surface_motion_index.js'
import { bindSurfaceMotion } from './surface_motion.js'
import { loadSurfaceMotion, compiledSurfaceMotion } from './surface_motion_compiled.js'

it('finds the exact four anchors including ties, duplicates and fewer than four anchors',()=>{
  const rest=Float64Array.from({length:1200},(_,i)=>i%12<3?Math.sin(i)*10:0)
  rest.set(rest.subarray(0,12),12)
  for(const candidates of [[0],[0,1],[0,1,2,3,4],Array.from({length:100},(_,i)=>i)]) {
    const query=surfaceMotionIndex(rest,candidates)
    for(let i=0;i<100;i++) {
      const xyz=i===0?[0,0,0]:[Math.sin(i)*10,Math.cos(i)*10,i/10]
      const expected=candidates.map(k=>({k,d:xyz.reduce((s,v,a)=>s+(v-rest[k*12+a])**2,0)})).sort((a,b)=>a.d-b.d||a.k-b.k).slice(0,4)
      const near=new Int32Array(4),dist=new Float64Array(4);query(xyz,0,near,dist)
      expect([...near]).toEqual([...expected.map(x=>x.k),...Array(4-expected.length).fill(-1)])
    }
  }
})

it('compiled binding and deformation exactly match float32 JS output across scratch chunks',async()=>{
  const keys=Array.from({length:51},(_,i)=>['h',i,'FORWARD'])
  const rest=Array.from({length:keys.length*9},(_,i)=>Math.sin(i*.19)*10)
  const frame=rest.map((v,i)=>v+Math.cos(i*.71))
  const mesh={vertices:Float64Array.from({length:17001*3},(_,i)=>Number((Math.sin(i)*50).toFixed(5)))}
  // No module has been loaded: this binds using the independent JS arithmetic.
  const fallback=bindSurfaceMotion(mesh,keys,rest)
  const expected=fallback.deform(frame).slice()
  const binary=readFileSync('public/surface-motion.wasm')
  const receipt=JSON.parse(readFileSync('public/surface-motion.wasm.json','utf8'))
  const hash=value=>createHash('sha256').update(value).digest('hex')
  expect(hash(binary)).toBe(receipt.binary_sha256)
  expect(hash(readFileSync('../native/surface_motion/motion.cpp'))).toBe(receipt.source_sha256)
  await loadSurfaceMotion(binary)
  expect(compiledSurfaceMotion(keys.length)).not.toBeNull()
  expect(fallback.deform(frame)).toEqual(expected)
  const binding=bindSurfaceMotion(mesh,keys,rest)
  expect(binding.deform(frame)).toEqual(expected)
  expect(binding.deform(frame)).toEqual(expected)
})
