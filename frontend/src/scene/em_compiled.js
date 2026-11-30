/** Independent C++ Smooth EM kernel compiled to WebAssembly. No server roundtrip.
 * Output arrays are owned copies: later calls/growth cannot invalidate live GPU data.
 */
const layouts=[['p0',3,0],['p1',3,3],['p2',3,6],['p3',3,9],['b0',4,12],['b1',4,16],['b2',4,20],['values',4,24]]
const MAX_BYTES=256*1024*1024
const flatCount=(a,stride)=>ArrayBuffer.isView(a)?a.length/stride:a.length
function copyRows(target,source,stride){
 if(ArrayBuffer.isView(source))target.set(source)
 else for(let i=0;i<source.length;i++){
  if(source[i]?.length!==stride)throw new Error('Invalid Smooth EM array dimensions')
  target.set(source[i],i*stride)
 }
}
export async function createCompiledVolumes(bytes){
 const {instance}=await WebAssembly.instantiate(bytes),api=instance.exports
 if(api.smooth_em_abi()!==1)throw new Error('Unsupported Smooth EM WASM ABI')
 return (result,grid,minimum=3)=>{
  const points=flatCount(grid.positions,3),cells=flatCount(grid.tetrahedra,4)
  if(!Number.isInteger(points)||!Number.isInteger(cells)||grid.values.length!==points)throw new Error('Invalid Smooth EM array dimensions')
  let cursor=(Number(api.__heap_base.value)+7)&~7
  const allocate=bytes=>{const offset=cursor;cursor=Math.ceil((cursor+bytes)/8)*8;return offset}
  const xyz=allocate(points*24),values=allocate(points*8),indices=allocate(cells*16),pose=allocate(96),output=allocate(cells*112)
  if(cursor>MAX_BYTES)throw new Error('Smooth EM preparation exceeds the 256 MiB compiled memory limit')
  if(cursor>api.memory.buffer.byteLength)api.memory.grow(Math.ceil((cursor-api.memory.buffer.byteLength)/65536))
  const memory=api.memory.buffer
  copyRows(new Float64Array(memory,xyz,points*3),grid.positions,3)
  new Float64Array(memory,values,points).set(grid.values)
  // Check before Uint32 conversion: negative/fractional/overflow indices must not wrap.
  const indexView=new Uint32Array(memory,indices,cells*4)
  for(let t=0;t<cells;t++)for(let j=0;j<4;j++){
   const id=ArrayBuffer.isView(grid.tetrahedra)?grid.tetrahedra[4*t+j]:grid.tetrahedra[t]?.[j]
   if(!Number.isInteger(id)||id<0||id>=points)throw new Error('Invalid Smooth EM tetrahedron index')
   indexView[4*t+j]=id
  }
  if(result.origin_nm?.length!==3||result.basis?.length!==3||result.basis.some(r=>r.length!==3))throw new Error('Invalid Smooth EM pose')
  new Float64Array(memory,pose,12).set([...result.origin_nm,...result.basis.flat()])
  const count=api.smooth_em_prepare(xyz,values,points,indices,cells,pose,minimum,output)
  if(count<0)throw new Error('Invalid Smooth EM coordinates, values or pose')
  const arrays=Object.fromEntries(layouts.map(([key,stride,offset])=>[key,new Float32Array(memory,output+offset*cells*4,count*stride).slice()]))
  return {arrays,count,backend:'wasm-cpp'}
 }
}
let compiled=null,loading=null,failure=null
export function warmCompiledVolumes(){
 if(!loading)loading=(async()=>{
  try{
   const response=await fetch(`${import.meta.env.BASE_URL??'/'}smooth-em.wasm`)
   if(!response.ok)throw new Error(`Smooth EM WASM unavailable (${response.status})`)
   compiled=await createCompiledVolumes(await response.arrayBuffer());return true
  }catch(error){failure=error.message;return false}
 })()
 return loading
}
export function compiledVolumeStatus(){return {ready:!!compiled,error:failure}}
export function prepareCompiledVolumes(result,grid,minimum){return compiled?.(result,grid,minimum)??null}
