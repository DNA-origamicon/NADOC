/** Lossless, content-addressed assets for dedicated graphics packages (v2).
 *
 * Every binary buffer becomes one asset keyed by the SHA-256 of its raw bytes, so
 * buffers that do not change between frames (indices, colours, UVs, environment,
 * EM palettes, shaders) are uploaded and stored once. Buffers of whole 4-byte
 * elements are byte-shuffled before gzip; text uses gzip. A codec is kept only
 * when it saves space. Python (`backend/rendering/package_codec.py`) decodes and
 * verifies the raw length and SHA-256 of every asset, so decoding is exact.
 */
export const PACKAGE_FORMAT_V2 = 'nadoc-dedicated-video-v2'
const MIN_COMPRESS_BYTES = 1024
const MIN_SAVING = 0.98

export function bytesOf(data) {
  if (data instanceof Uint8Array) return data
  if (ArrayBuffer.isView(data)) return new Uint8Array(data.buffer, data.byteOffset, data.byteLength)
  if (data instanceof ArrayBuffer) return new Uint8Array(data)
  if (typeof data === 'string') return new TextEncoder().encode(data)
  throw new TypeError('Unsupported package asset')
}

/** Transpose 4-byte elements into four byte planes (a permutation; exact). */
export function shuffle4(bytes) {
  if (bytes.byteLength % 4) throw new Error('Byte shuffle requires whole 4-byte elements')
  const n = bytes.byteLength >> 2, out = new Uint8Array(bytes.byteLength)
  for (let k = 0; k < 4; k++) {
    const plane = k * n
    for (let i = 0, j = k; i < n; i++, j += 4) out[plane + i] = bytes[j]
  }
  return out
}

export function unshuffle4(planes) {
  const n = planes.byteLength >> 2, out = new Uint8Array(planes.byteLength)
  for (let k = 0; k < 4; k++) for (let i = 0; i < n; i++) out[i * 4 + k] = planes[k * n + i]
  return out
}

async function streamBytes(bytes, transform) {
  const stream = new ReadableStream({start(controller) { controller.enqueue(bytes); controller.close() }}).pipeThrough(transform)
  return new Uint8Array(await new Response(stream).arrayBuffer())
}
export const gzip = bytes => streamBytes(bytes, new CompressionStream('gzip'))
export const gunzip = bytes => streamBytes(bytes, new DecompressionStream('gzip'))

export async function sha256Hex(bytes) {
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))
  return Array.from(digest, b => b.toString(16).padStart(2, '0')).join('')
}

/** Smallest lossless encoding for one buffer. `text` selects plain gzip. */
export async function encodeAsset(data, {text = typeof data === 'string'} = {}) {
  const raw = bytesOf(data)
  const record = {raw_bytes: raw.byteLength, raw_sha256: await sha256Hex(raw)}
  if (raw.byteLength < MIN_COMPRESS_BYTES) return {stored: raw, encoding: {codec: 'raw', ...record}}
  const codec = !text && raw.byteLength % 4 === 0 ? 'shuffle4-gzip' : 'gzip'
  const stored = await gzip(codec === 'gzip' ? raw : shuffle4(raw))
  return stored.byteLength < raw.byteLength * MIN_SAVING
    ? {stored, encoding: {codec, ...record}}
    : {stored: raw, encoding: {codec: 'raw', ...record}}
}

/** Deduplicating asset writer. `upload(bytes)` stores encoded bytes and returns
 *  the package asset name (`assets/<sha256 of stored bytes>`). */
export function createPackageAssets(upload, {encode = encodeAsset} = {}) {
  const byRaw = new Map(), assets = {}, encodings = {}
  const stats = {buffers: 0, reused: 0, raw_bytes: 0, stored_bytes: 0}
  async function put(data, options) {
    const {stored, encoding} = await encode(data, options)
    stats.buffers++; stats.raw_bytes += encoding.raw_bytes
    const known = byRaw.get(encoding.raw_sha256)
    if (known) { stats.reused++; return known }
    const pending = (async () => {
      const {name, sha256} = await upload(stored)
      assets[name] = sha256; encodings[name] = encoding
      stats.stored_bytes += stored.byteLength
      return name
    })()
    byRaw.set(encoding.raw_sha256, pending)
    try { return await pending } catch (error) { byRaw.delete(encoding.raw_sha256); throw error }
  }
  return {put, assets, encodings, stats}
}

/** Replace every binary buffer in a native request with `{$asset: name}`.
 *  Up to `concurrency` buffers are hashed/compressed/uploaded at once. */
export async function externalizeBuffers(value, put, {concurrency = 4} = {}) {
  const jobs = []
  const walk = node => {
    if (ArrayBuffer.isView(node)) { const ref = {}; jobs.push([ref, node]); return ref }
    if (Array.isArray(node)) return node.map(walk)
    if (node && typeof node === 'object') {
      const out = {}
      for (const [key, child] of Object.entries(node)) {
        if (child === undefined || typeof child === 'function' || typeof child === 'symbol') continue
        out[key] = walk(child)
      }
      return out
    }
    return node
  }
  const result = walk(value)
  let next = 0
  const lane = async () => { while (next < jobs.length) { const [ref, data] = jobs[next++]; ref.$asset = await put(data) } }
  await Promise.all(Array.from({length: Math.min(concurrency, jobs.length)}, lane))
  return result
}

/** Parallel, off-main-thread `encodeAsset` (identical output). Returns null
 *  where Workers are unavailable; callers then encode inline. */
export function createEncoderPool(size = Math.min(4, Math.max(1, (globalThis.navigator?.hardwareConcurrency ?? 4) - 2))) {
  if (typeof Worker === 'undefined') return null
  const workers = [], waiting = new Map()
  let nextId = 0, turn = 0
  const failAll = message => { for (const pending of waiting.values()) pending.reject(new Error(message)); waiting.clear() }
  for (let i = 0; i < size; i++) {
    const worker = new Worker(new URL('./dedicated_package_worker.js', import.meta.url), {type: 'module'})
    worker.onmessage = ({data}) => {
      const pending = waiting.get(data.id); waiting.delete(data.id)
      if (!pending) return
      if (data.error) pending.reject(new Error(data.error))
      else pending.resolve({stored: new Uint8Array(data.stored), encoding: data.encoding})
    }
    worker.onerror = event => failAll(event?.message || 'Package encoder worker failed')
    workers.push(worker)
  }
  return {
    encode(data, {text = typeof data === 'string'} = {}) {
      const copy = bytesOf(data).slice().buffer, id = nextId++
      return new Promise((resolve, reject) => {
        waiting.set(id, {resolve, reject})
        workers[turn++ % workers.length].postMessage({id, bytes: copy, text}, [copy])
      })
    },
    dispose() { for (const worker of workers) worker.terminate(); failAll('Package encoder stopped') },
  }
}
