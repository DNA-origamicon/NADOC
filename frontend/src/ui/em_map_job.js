/** Cancellable disk-backed maps; polling reports work, never time-based percentages. */
export function createEMMapJob(api, onProgress = () => {}) {
  let id = null, retired = false, creation = null, deletion = null
  const controller = new AbortController()
  async function request(method, path, body, signal = controller.signal) {
    let failure
    const value = await api._request(method, path, body, {signal, suppressBusy:true, protectedRetry:false, timeoutMs:120000,
      onError:(_status, detail)=>{failure=api.errorDetailToMessage?.(detail) ?? (typeof detail==='string'?detail:detail?.message)}})
    if (!value) throw new Error(failure || 'The EM request ended without a result.')
    return value
  }
  const remove = async () => {
    if(id){const old=id;id=null;deletion=api._request('DELETE',`/em-analysis/maps/${old}`,undefined,{suppressBusy:true,protectedRetry:false})}
    await deletion
  }
  return {
    async solve(payload) {
      // Let creation settle even if cancelled, so a just-created worker is retired.
      if(retired)throw new DOMException('Cancelled','AbortError')
      creation=request('POST','/em-analysis/maps',payload,null)
      const created=await creation
      id=created.id
      if(retired){await remove();throw new DOMException('Cancelled','AbortError')}
      while(!retired){
        const state=await request('GET',`/em-analysis/maps/${id}`)
        onProgress(state.progress)
        if(state.status==='failed')throw new Error(state.error || 'EM calculation failed.')
        if(state.status==='complete')return {...state.result, map_id:id}
        await new Promise(resolve=>setTimeout(resolve,500))
      }
      throw new DOMException('Cancelled','AbortError')
    },
    tile(ordinal, smooth, signal, minimum) { return request('GET',`/em-analysis/maps/${id}/tiles/${ordinal}?smooth=${smooth}${smooth&&minimum!==undefined?`&minimum=${encodeURIComponent(minimum)}`:''}`,undefined,signal) },
    download() { const a=document.createElement('a');a.href=`/api/em-analysis/maps/${id}/download`;a.download='em-field-tiles.zip';a.click() },
    async dispose() { retired=true;controller.abort();await creation?.catch(()=>{});await remove() },
  }
}
