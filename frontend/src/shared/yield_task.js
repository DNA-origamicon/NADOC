// Timer-free task boundary: nested setTimeout calls are clamped, particularly
// in background tabs. Lazy construction also keeps unused Node imports inert.
let channel
const pending = []
export function yieldTask() {
  if (typeof MessageChannel !== 'function') return new Promise(resolve => setTimeout(resolve, 0))
  if (!channel) {
    channel = new MessageChannel()
    channel.port1.onmessage = () => pending.shift()?.()
    channel.port1.start?.()
    channel.port1.unref?.(); channel.port2.unref?.()
  }
  return new Promise(resolve => { pending.push(resolve); channel.port2.postMessage(0) })
}
