import { videoBitrate } from './video_quality.js'

/** Offline encoding: presentation timestamps come from the animation clock,
 * never from how long rendering, GPU readback, or background loading took.
 * CanvasSource queues native encoding (up to its bounded backpressure threshold)
 * while subsequent frames render; no frames are dropped to catch up.
 * Hardware preference is capability-tested, not a guarantee of GPU execution.
 */
export async function encodeVideo({ format = 'webm', canvas, fps, totalDur, renderFrame, onProgress, onPhase, signal, writable }) {
  const { Output, WebMOutputFormat, Mp4OutputFormat, BufferTarget, StreamTarget, CanvasSource, getFirstEncodableVideoCodec, canEncodeVideo } = await import('mediabunny')
  if (!['webm', 'mp4'].includes(format)) throw new Error('Unsupported video format')
  if (format === 'mp4' && (canvas.width % 2 || canvas.height % 2)) throw new Error('H.264 requires even video dimensions')
  const candidates = format === 'mp4' ? ['avc'] : ['vp9', 'vp8']
  const dimensions = { width: canvas.width, height: canvas.height, frameRate: fps, bitrate: videoBitrate(canvas.width, canvas.height, fps) }
  let codec = null, hardwareAcceleration = 'prefer-hardware'
  for (const candidate of candidates) {
    if (await canEncodeVideo(candidate, { ...dimensions, hardwareAcceleration })) { codec = candidate; break }
  }
  if (!codec) {
    hardwareAcceleration = 'no-preference'
    codec = await getFirstEncodableVideoCodec(candidates, dimensions)
  }
  if (!codec && format === 'mp4') throw new Error('MP4 export needs a WebCodecs H.264 encoder at this resolution. Try Chrome/Edge with H.264 support, a smaller video size, or WebM.')
  if (!codec) throw new Error('Frame-accurate WebM export needs WebCodecs VP9 or VP8 support. Use Chrome/Edge or export GIF.')
  // Standard MP4 with metadata at the end streams without retaining media bytes
  // or relying on fragmented-MP4 support in presentation players.
  const output = new Output({ format: format === 'mp4' ? new Mp4OutputFormat({ fastStart: false }) : new WebMOutputFormat(), target: writable ? new StreamTarget(writable, { chunked: true, chunkSize: 1 << 20 }) : new BufferTarget() })
  const source = new CanvasSource(canvas, { codec, bitrate: dimensions.bitrate, hardwareAcceleration, latencyMode: 'quality', alpha: 'discard' })
  // A fixed-rate track rounds packet durations to whole frames in the muxer.
  // For MP4, leave it unspecified when the authored end needs a shorter final
  // frame. WebM retains its existing fixed-frame-rate container behavior.
  const wholeFrames = Math.abs(totalDur * fps - Math.round(totalDur * fps)) < 1e-8
  output.addVideoTrack(source, format !== 'mp4' || wholeFrames ? { frameRate: fps } : {})
  const frames = Math.ceil(totalDur * fps)
  try {
    await output.start()
    for (let i = 0; i < frames; i++) {
      signal?.throwIfAborted()
      const time = i / fps
      await renderFrame(time, {nextTime: i + 1 < frames ? (i + 1) / fps : null, signal})
      signal?.throwIfAborted()
      await source.add(time, Math.min(1 / fps, totalDur - time))
      onProgress?.((i + 1) / frames, { frame: i + 1, frames })
      onPhase?.('capture', { done: i + 1, total: frames })
    }
    onPhase?.('encode')
    await output.finalize()
    signal?.throwIfAborted()
    return writable ? null : new Blob([output.target.buffer], { type: `video/${format}` })
  } catch (error) {
    if (output.state !== 'finalized') await output.cancel()
    throw error
  }
}
