import {trajectorySample} from './keyframe_smoothing.js'
import {frameAtProgress} from './trajectory_range.js'

/** Prepare only saved coordinate pages, never seek or apply a future scene. */
export async function prefetchAnimationFrame(schedule, time, trajectories, {signal} = {}) {
  if (signal?.aborted || !schedule.length) return false
  const segment = schedule.find(s => time <= s.endT) ?? schedule.at(-1)
  const t = segment.trajectory
  if (!t || !trajectories?.prefetchFrames) return false
  const span = segment.endT - segment.transEnd
  const progress = time < segment.transEnd ? 0 : span > 0 ? Math.max(0, Math.min(1, (time - segment.transEnd) / span)) : 1
  const sample = t.smooth ? trajectorySample(t.frameStart, t.frameEnd, progress, trajectories.markers?.(t.engine))
    : {frame: frameAtProgress(t.frameStart, t.frameEnd, progress)}
  const indices = [...new Set([sample.frame, sample.to, sample.neighbors?.before, sample.neighbors?.after].filter(i => i != null))]
  return trajectories.prefetchFrames(t.jobId, t.engine, indices, t.spec, {signal})
}

/** One future frame at most; always join work before the owning export tears down. */
export async function withFrameLookahead(player, render, {nextTime, signal} = {}) {
  const pending = nextTime == null || signal?.aborted ? null
    : Promise.resolve().then(() => player.prefetchFrame?.(nextTime, {signal})).catch(() => false)
  try { return await render() } finally { await pending }
}
