import { it, expect, vi, beforeEach } from 'vitest'
const fake = vi.hoisted(() => ({ add: vi.fn(), cancel: vi.fn(), finalize: vi.fn(), codec: 'vp9', outputs: [], hardware: false, configs: [], probes: [] }))
vi.mock('mediabunny', () => ({
  getFirstEncodableVideoCodec: async () => fake.codec,
  canEncodeVideo: async (codec, options) => { fake.probes.push({ codec, options }); return fake.hardware && codec === 'vp8' },
  BufferTarget: class { buffer = new ArrayBuffer(8) },
  StreamTarget: class { constructor(writable, options) { this.writable = writable; this.options = options } },
  WebMOutputFormat: class {},
  Mp4OutputFormat: class { constructor(options) { this.options = options } },
  CanvasSource: class { constructor(_, config) { fake.configs.push(config) } add = fake.add },
  Output: class {
    constructor({ target, format }) { this.target = target; this.format = format; fake.outputs.push(this) }
    addVideoTrack(source, metadata) { this.metadata = metadata }
    async start() { this.state = 'started' }
    async finalize() { await fake.finalize(); this.state = 'finalized' }
    cancel = fake.cancel
  },
}))
import { encodeWebM } from './encode_webm.js'
import { encodeVideo } from './encode_video.js'
beforeEach(() => { vi.resetAllMocks(); fake.codec = 'vp9'; fake.outputs.length = 0; fake.hardware = false; fake.configs = []; fake.probes = [] })
const options = () => ({ canvas: { width: 640, height: 480 }, fps: 10, totalDur: 0.25, renderFrame: vi.fn(async () => {}) })
it('encodes all frames at explicit timeline timestamps, including a partial last frame', async () => {
  const opts = options(), completed = []
  opts.renderFrame = async time => { await Promise.resolve(); completed.push(time) }
  fake.add.mockImplementation(async timestamp => { expect(completed.at(-1)).toBe(timestamp) })
  const blob = await encodeWebM(opts)
  expect(completed).toEqual([0, 0.1, 0.2])
  expect(fake.add.mock.calls[2][1]).toBeCloseTo(0.05)
  expect(fake.add.mock.calls.map(c => c[1]).reduce((a, b) => a + b, 0)).toBeCloseTo(0.25)
  expect(blob.type).toBe('video/webm')
  expect(fake.outputs[0].metadata).toEqual({})
  expect(fake.finalize).toHaveBeenCalledOnce()
})
it('cancels resources on render failure and never writes a partial movie', async () => {
  const opts = options(); opts.renderFrame.mockRejectedValue(new Error('missing build state'))
  await expect(encodeWebM(opts)).rejects.toThrow('missing build state')
  expect(fake.cancel).toHaveBeenCalledOnce()
  expect(fake.finalize).not.toHaveBeenCalled()
})
it('cancels after a pending frame when the user aborts', async () => {
  const controller = new AbortController(), opts = options()
  opts.signal = controller.signal; opts.renderFrame = async () => controller.abort()
  await expect(encodeWebM(opts)).rejects.toMatchObject({ name: 'AbortError' })
  expect(fake.add).not.toHaveBeenCalled()
  expect(fake.cancel).toHaveBeenCalledOnce()
})
it('reports an unsupported encoder instead of silently recording wrong timing', async () => {
  fake.codec = null
  await expect(encodeWebM(options())).rejects.toThrow('WebCodecs')
  expect(fake.outputs).toHaveLength(0)
})

it('prefers a supported hardware codec and retains lossless timing/backpressure', async () => {
  fake.hardware = true
  await encodeWebM(options())
  expect(fake.configs[0]).toMatchObject({ codec: 'vp8', hardwareAcceleration: 'prefer-hardware', latencyMode: 'quality' })
  expect(fake.probes).toHaveLength(2)
})
it('falls back to the browser encoder when hardware configurations are unsupported', async () => {
  await encodeWebM(options())
  expect(fake.configs[0]).toMatchObject({ codec: 'vp9', hardwareAcceleration: 'no-preference' })
})

it('streams encoded output with bounded chunks instead of returning a movie buffer', async () => {
  const writable = new WritableStream()
  expect(await encodeWebM({ ...options(), writable })).toBeNull()
  expect(fake.outputs[0].target).toMatchObject({ writable, options: { chunked: true, chunkSize: 1 << 20 } })
  expect(fake.outputs[0].target.buffer).toBeUndefined()
  expect(fake.finalize).toHaveBeenCalledOnce()
})

it('encodes MP4 as AVC with standard seekable metadata and exact duration', async () => {
  fake.codec = 'avc'
  const opts = { ...options(), format: 'mp4' }
  const blob = await encodeVideo(opts)
  expect(blob.type).toBe('video/mp4')
  expect(fake.configs[0]).toMatchObject({ codec: 'avc', alpha: 'discard' })
  expect(fake.probes.map(p => p.codec)).toEqual(['avc'])
  expect(fake.outputs[0].format.options).toEqual({ fastStart: false })
  expect(fake.outputs[0].metadata).toEqual({})
  expect(fake.add.mock.calls.map(c => c[0])).toEqual([0, .1, .2])
  expect(fake.add.mock.calls[2][1]).toBeCloseTo(.05)
})
it('reports unavailable H.264 without switching the requested file format', async () => {
  fake.codec = null
  await expect(encodeVideo({ ...options(), format: 'mp4' })).rejects.toThrow('H.264')
  expect(fake.outputs).toHaveLength(0)
})
it('rejects odd MP4 input dimensions before allocating an encoder', async () => {
  await expect(encodeVideo({ ...options(), format: 'mp4', canvas: { width: 641, height: 480 } })).rejects.toThrow('even')
  expect(fake.outputs).toHaveLength(0)
})
it('streams MP4 and cancels its muxer on an interrupted frame', async () => {
  fake.codec = 'avc'
  const opts = { ...options(), format: 'mp4', writable: new WritableStream() }
  expect(await encodeVideo(opts)).toBeNull()
  expect(fake.outputs[0].target.buffer).toBeUndefined()
  opts.renderFrame.mockRejectedValue(new DOMException('Cancelled', 'AbortError'))
  await expect(encodeVideo(opts)).rejects.toMatchObject({ name: 'AbortError' })
  expect(fake.cancel).toHaveBeenCalledOnce()
})

it('retains the encoder frame-rate hint for whole-frame durations', async () => {
  await encodeVideo({ ...options(), totalDur: .3 })
  expect(fake.outputs[0].metadata).toEqual({ frameRate: 10 })
})
