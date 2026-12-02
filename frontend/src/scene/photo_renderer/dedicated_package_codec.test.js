import {describe,it,expect,vi} from 'vitest'
import {shuffle4,unshuffle4,gzip,gunzip,encodeAsset,createPackageAssets,externalizeBuffers,sha256Hex} from './dedicated_package_codec.js'

const floats=n=>{const a=new Float32Array(n);for(let i=0;i<n;i++)a[i]=Math.sin(i*.01)*40+i*1e-3;return a}
const bytes=a=>new Uint8Array(a.buffer,a.byteOffset,a.byteLength)

describe('dedicated package codec',()=>{
 it('byte shuffle is an exact permutation',()=>{
  const raw=bytes(floats(1001)),planes=shuffle4(raw)
  expect(planes).not.toEqual(raw);expect(unshuffle4(planes)).toEqual(raw)
  expect(()=>shuffle4(new Uint8Array(3))).toThrow(/4-byte/)
 })
 it('chooses the smallest lossless encoding and records raw identity',async()=>{
  const raw=bytes(floats(30000))
  const {stored,encoding}=await encodeAsset(floats(30000))
  expect(encoding).toMatchObject({codec:'shuffle4-gzip',raw_bytes:raw.byteLength,raw_sha256:await sha256Hex(raw)})
  expect(stored.byteLength).toBeLessThan(raw.byteLength*.9)
  expect(unshuffle4(await gunzip(stored))).toEqual(raw)
  const text=await encodeAsset(JSON.stringify({shader:'x'.repeat(5000)}))
  expect(text.encoding.codec).toBe('gzip')
  const tiny=await encodeAsset(new Uint8Array([1,2,3]))
  expect(tiny.encoding.codec).toBe('raw')
  const noise=new Uint8Array(8192);crypto.getRandomValues(noise)
  expect((await encodeAsset(noise)).encoding.codec).toBe('raw')       // incompressible
 })
 it('uploads identical buffers once and externalizes requests',async()=>{
  let n=0
  const upload=vi.fn(async stored=>({name:`assets/${String(++n).padStart(64,'0')}`,sha256:await sha256Hex(stored)}))
  const pkg=createPackageAssets(upload)
  const index=new Uint32Array(4096).map((_,i)=>i)
  const request={meshes:[{position:floats(3000),index,groups:[{start:0,count:9}],skip:undefined}],background:'#fff',volumes:[]}
  const first=await externalizeBuffers(request,pkg.put)
  const second=await externalizeBuffers({...request,meshes:[{...request.meshes[0],position:floats(3000).map(v=>v+1)}]},pkg.put)
  expect(first.meshes[0].index).toEqual(second.meshes[0].index)
  expect(first.meshes[0].position).not.toEqual(second.meshes[0].position)
  expect(first.meshes[0]).not.toHaveProperty('skip')
  expect(upload).toHaveBeenCalledTimes(3)
  expect(pkg.stats).toMatchObject({buffers:4,reused:1})
  expect(Object.keys(pkg.encodings)).toEqual(Object.keys(pkg.assets))
  expect(JSON.parse(JSON.stringify(first)).background).toBe('#fff')
 })
 it('gzip round trip is byte exact',async()=>{
  const raw=new TextEncoder().encode('nadoc '.repeat(1000))
  expect(Array.from(await gunzip(await gzip(raw)))).toEqual(Array.from(raw))
 })
})
it('falls back to inline encoding where Workers are unavailable',async()=>{
 const {createEncoderPool}=await import('./dedicated_package_codec.js')
 const saved=globalThis.Worker;delete globalThis.Worker
 try{expect(createEncoderPool()).toBeNull()}finally{if(saved)globalThis.Worker=saved}
})
