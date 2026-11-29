/** Metadata-only estimates: sampling restarts at each stage/attempt boundary. */
export function sampledFrameCount(meta, interval) {
  if (!Number.isSafeInteger(interval) || interval < 1 || interval > 100000000) return null
  if (Array.isArray(meta?.stages)) return meta.stages.reduce((n,s) => n + Math.ceil(s.n_frames / interval),0)
  return Math.ceil((meta?.n_frames || 0) / interval)
}

export function initOxdnaFrameCount({ output, interval, chain, selected, getJobId, getMetadata }) {
  if (!output || !getMetadata) return { sync() {}, paint() {} }
  let key=null, metadata=null, controller=null, error=false
  function paint() {
    output.hidden=!key
    if (!key) { output.textContent=''; return }
    if (error) { output.textContent='Frame count unavailable'; return }
    if (!metadata) { output.textContent='Counting frames…'; return }
    const count=sampledFrameCount(metadata,Number(interval?.value))
    output.textContent=`${metadata.n_frames.toLocaleString()} available · ${count == null ? 'enter a valid interval' : `${count.toLocaleString()} to load`}`
  }
  function sync() {
    const job=getJobId?.(),scope=chain?.checked?'lineage':'job'
    const next=selected()&&job?`${job}:${scope}`:null
    if (next===key) { paint(); return }
    controller?.abort();key=next;metadata=null;error=false;paint()
    if (!key) return
    const request=controller=new AbortController()
    Promise.resolve().then(()=>getMetadata(job,scope,request.signal)).then(result=>{
      if (request.signal.aborted || key!==next) return
      if (!result || !Number.isSafeInteger(result.n_frames)) throw new Error('Unavailable frame count')
      metadata=result;paint()
    }).catch(()=>{if(!request.signal.aborted&&key===next){error=true;paint()}})
  }
  interval?.addEventListener('input',paint)
  return {sync,paint}
}
