import {createServer} from 'node:net'

export function requireRunning(children) {
  for(const child of children) {
    if(child.startupError)throw child.startupError
    if(child.exitCode!==null||child.signalCode!==null)
      throw new Error(`Worker application exited during startup (${child.exitCode??child.signalCode})`)
  }
}

/** Refuse occupied ports before probing readiness or loading any scene. */
export async function requireFreePorts(ports) {
  const servers=[]
  try {
    for(const port of ports) {
      const server=createServer();servers.push(server)
      await new Promise((resolve,reject)=>{
        server.once('error',reject)
        server.listen(Number(port),'127.0.0.1',resolve)
      })
    }
  } finally {
    await Promise.all(servers.map(server=>new Promise(resolve=>server.close(resolve))))
  }
}

export function retainedFrameOffset(record, inner, spec) {
  const offset=record?.frameOffset
  if(!Number.isInteger(offset)||offset<0||offset>=spec.frame_count||inner.frames!==spec.frame_count-offset)
    throw new Error('Retained native package has a missing or inconsistent frame offset; cannot safely resume')
  return offset
}
