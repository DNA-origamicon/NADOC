/** Bounded scratch memory, independent of surface size; no duplicated full skin. */
let module = null, loading = null
export async function loadSurfaceMotion(bytes) { module = await WebAssembly.compile(bytes) }
export function warmSurfaceMotion() {
  return loading ??= (async()=>{
    try {
      const response=await fetch(`${import.meta.env.BASE_URL??'/'}surface-motion.wasm`)
      if(!response.ok) return false
      await loadSurfaceMotion(await response.arrayBuffer());return true
    } catch { return false }
  })()
}
export function compiledSurfaceMotion(count) {
  if(!module)return null
  const api=new WebAssembly.Instance(module).exports, chunk=16384
  let cursor=Math.ceil(Number(api.__heap_base.value)/8)*8
  const alloc=(n)=>{const p=cursor;cursor=Math.ceil((cursor+n)/8)*8;return p}
  const pose=alloc(count*96),xyz=alloc(chunk*24),id=alloc(chunk*16),dist=alloc(chunk*32)
  const weight=alloc(chunk*16),local=alloc(chunk*48),out=alloc(chunk*12)
  if(cursor>256*1024*1024)return null
  try { api.memory.grow(Math.max(0,Math.ceil((cursor-api.memory.buffer.byteLength)/65536))) } catch { return null }
  const memory=api.memory.buffer
  const pview=new Float64Array(memory,pose,count*12),vview=new Float64Array(memory,xyz,chunk*3)
  const iview=new Int32Array(memory,id,chunk*4),dview=new Float64Array(memory,dist,chunk*4)
  const wview=new Float32Array(memory,weight,chunk*4),lview=new Float32Array(memory,local,chunk*12),oview=new Float32Array(memory,out,chunk*3)
  return {
    chunk, distances:dview,
    bind(vertices,rest,ids,distances,weights,locals,start,n) {
      pview.set(rest);vview.set(vertices.subarray?vertices.subarray(start*3,(start+n)*3):vertices.slice(start*3,(start+n)*3))
      iview.set(ids.subarray(start*4,(start+n)*4));dview.set(distances.subarray(0,n*4))
      api.motion_bind(xyz,pose,id,dist,weight,local,n)
      weights.set(wview.subarray(0,n*4),start*4);locals.set(lview.subarray(0,n*12),start*12)
    },
    deform(current,ids,weights,locals,output) {
      pview.set(current)
      for(let start=0;start<output.length/3;start+=chunk) {
        const n=Math.min(chunk,output.length/3-start)
        iview.set(ids.subarray(start*4,(start+n)*4));wview.set(weights.subarray(start*4,(start+n)*4));lview.set(locals.subarray(start*12,(start+n)*12))
        api.motion_deform(pose,id,weight,local,out,n)
        output.set(oview.subarray(0,n*3),start*3)
      }
      return output
    }
  }
}
