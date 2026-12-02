/** Serializable protocol definitions shared by mechanical and thermal editors. */
export const PROTOCOL_VERSION = 1
export const protocolSteps = protocol => protocol?.segments?.reduce((sum, row) => sum + Number(row.steps), 0) || 0
export function protocolError(protocol, channel = 'torque') {
  if (!protocol || protocol.channel !== channel || protocol.version !== PROTOCOL_VERSION || !Array.isArray(protocol.segments)
    || !protocol.segments.length || protocol.segments.length > 101) return 'Use between 1 and 101 protocol segments.'
  if (protocol.enabled != null && typeof protocol.enabled !== 'boolean') return 'Choose whether to use the protocol.'
  const interval = protocol.update_steps ?? 100000
  if (!Number.isSafeInteger(interval) || interval < 1 || interval > 10000000000) return 'Update interval must be 1–10,000,000,000 whole steps.'
  for (const [i, row] of protocol.segments.entries()) {
    const prefix = `Segment ${i + 1}: `
    if (!['hold', 'ramp', ...(channel === 'temperature' ? [] : ['sine'])].includes(row.kind)) return prefix + 'choose a supported pattern.'
    if (!Number.isSafeInteger(row.steps) || row.steps < 1000 || row.steps > 10_000_000_000) return prefix + 'duration must be 1,000–10,000,000,000 whole simulation steps.'
    const values = row.kind === 'hold' ? [row.value] : row.kind === 'ramp' ? [row.from, row.to] : [row.offset, row.amplitude, row.cycles]
    if (values.some(v => typeof v !== 'number' || !Number.isFinite(v))) return prefix + 'enter finite values.'
    if (channel === 'temperature' && values.some(v => v <= -273.15 || v > 200)) return prefix + 'temperatures must be above −273.15 °C and at most 200 °C.'
    if (row.kind === 'sine' && (row.amplitude < 0 || row.cycles <= 0 || row.cycles > 100)) return prefix + 'use a nonnegative amplitude and 0–100 cycles (excluding zero).'
    if (row.kind === 'sine' && Math.ceil(row.cycles * 32) > row.steps) return prefix + 'use at least 32 simulation steps per cycle.'
  }
  if (protocolSteps(protocol) > 10000000000) return 'Protocol total must not exceed 10,000,000,000 steps.'
  if (protocol.segments.reduce((n,row)=>n+pieceCount(row,protocol),0)>2048) return 'Protocol exceeds 2048 native stages; increase the update interval or reduce cycles.'
  if (protocolPieces(protocol).some(p=>![p.start,p.end,p.end-p.start].every(Number.isFinite))) return 'Protocol commands exceed finite numerical range.'
  return null
}
export function segmentValue(row, fraction) {
  if (row.kind === 'hold') return row.value
  if (row.kind === 'ramp') return row.from + (row.to - row.from) * fraction
  return row.offset + row.amplitude * Math.sin(2 * Math.PI * row.cycles * fraction)
}
function pieceCount(row, protocol) {
  const interval=protocol.update_steps ?? 100000
  return Math.min(row.steps,row.kind==='sine' ? Math.max(Math.ceil(row.steps/interval),Math.ceil(row.cycles*32))
    : row.kind==='ramp' && protocol.channel==='temperature' ? Math.max(2,Math.ceil(row.steps/interval)) : 1)
}
export function protocolPieces(protocol) {
  let time=0
  return protocol.segments.flatMap((row,segment)=>{
    const count=pieceCount(row,protocol)
    const result=Array.from({length:count},(_,i)=>{
      const a=Math.floor(i*row.steps/count),b=Math.floor((i+1)*row.steps/count)
      const start=segmentValue(row,protocol.channel==='temperature'?i/Math.max(1,count-1):a/row.steps)
      const end=protocol.channel==='temperature'?start:segmentValue(row,b/row.steps)
      return {channel:protocol.channel,segment,start_step:time+a,steps:b-a,start,end}
    })
    time+=row.steps
    return result
  })
}
export function protocolPoints(protocol) {
  return protocolPieces(protocol).flatMap(p=>[[p.start_step,p.start],[p.start_step+p.steps,p.end]])
}
export function defaultSegment(kind, value = 0, steps = 100000) {
  return kind === 'hold' ? {kind, steps, value} : kind === 'ramp' ? {kind, steps, from:value, to:value}
    : {kind, steps, offset:0, amplitude:Math.abs(value) || 10, cycles:1}
}
