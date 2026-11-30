import { test, expect } from '@playwright/test'

// Graphics-only fixture. The file picker is replaced by an in-memory sink;
// no files, designs, jobs or downloads persist. Page teardown owns GL/encoder
// resources; configured reporter/global teardown remove output and bridge keys.
test('camera-only image exports retain WebGL preparation and material edits invalidate it', async ({ page }) => {
  test.setTimeout(120000)
  await page.route('**/export-optimization-check', r => r.fulfill({ contentType: 'text/html', body: '<html></html>' }))
  await page.goto('/export-optimization-check')
  const result = await page.evaluate(async () => {
    const T = await import('/node_modules/three/build/three.module.js')
    const { createPhotoMode } = await import('/src/scene/photo_mode.js')
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(45, 1, .1, 100)
    camera.position.z = 6
    const geometry = new T.SphereGeometry(1, 12, 8), material = new T.MeshStandardMaterial({ color: 0xaa6633 })
    const mesh = new T.Mesh(geometry, material); scene.add(mesh, new T.AmbientLight(0xffffff, .5))
    const renderer = new T.WebGLRenderer(); renderer.setSize(64, 64)
    const mode = createPhotoMode({ scene, camera, renderer, setRenderFn() {}, resetRenderFn() {}, setResizeCallback() {}, clearResizeCallback() {} })
    mode.activate(); mode.setPathTracing(true); mode.setPathTraceSamples(1)
    const session = mode.beginFrameSession(64, 64)
    try {
      const start = performance.now(); await session.renderFrameToCanvas()
      const cold = { ...session.getDiagnostics(), elapsed: performance.now() - start }
      camera.position.x = .4; camera.lookAt(0, 0, 0)
      const warmStart = performance.now(); await session.renderFrameToCanvas()
      const warm = { ...session.getDiagnostics(), elapsed: performance.now() - warmStart }
      mesh.material.roughness = .23
      await session.renderFrameToCanvas()
      return { cold, warm, changed: session.getDiagnostics() }
    } finally { await session.dispose(); mode.deactivate(); geometry.dispose(); material.dispose(); renderer.dispose() }
  })
  expect(result.cold).toMatchObject({ builds: 1, updates: 1 })
  expect(result.warm).toMatchObject({ builds: 1, updates: 1, reusedPreparations: 1 })
  expect(result.changed).toMatchObject({ builds: 1, updates: 2, reusedPreparations: 1 })
  console.log('EXPORT_PREPARATION', JSON.stringify(result))
})

for (const format of ['webm', 'mp4']) test(`ordinary and Appearance ${format} exports stream valid timestamped files before committing`, async ({ page }) => {
  test.setTimeout(60000)
  await page.route('**/video-stream-check', r => r.fulfill({ contentType: 'text/html', body: '<html></html>' }))
  await page.goto('/video-stream-check')
  const errors = []; page.on('pageerror', e => errors.push(e.message))
  const results = await page.evaluate(async format => {
    const { exportVideo, exportPhotoVideo } = await import('/src/scene/export_video.js')
    const { Input, BlobSource, ALL_FORMATS, VideoSampleSink } = await import('/node_modules/mediabunny/dist/bundles/mediabunny.mjs')
    const html = new DOMParser().parseFromString(await (await fetch('/')).text(), 'text/html')
    for (const id of ['anim-export-format', 'photo-video-format']) {
      const select = html.getElementById(id); select.value = format
      if (select.value !== format) throw new Error(`Missing ${format} option in ${id}`)
    }
    const canvas = Object.assign(document.createElement('canvas'), { width: 63, height: 61 })
    document.body.append(canvas)
    const ctx = canvas.getContext('2d'), results = []
    for (const photo of [false, true]) for (const streamed of [true, false]) {
      let bytes = new Uint8Array(), closed = false, aborted = false, writes = 0, chosen = false, stops = 0, disposed = false
      window.showSaveFilePicker = async options => {
        if (!options.suggestedName.endsWith(`.${format}`) || !options.types[0].accept[`video/${format}`]) throw new Error('Wrong container metadata')
        chosen = true
        return { createWritable: async () => ({
          async write({ position, data }) {
            if (closed) throw new Error('write after commit')
            const end = position + data.byteLength
            if (end > bytes.length) { const grown = new Uint8Array(end); grown.set(bytes); bytes = grown }
            bytes.set(new Uint8Array(data.buffer, data.byteOffset, data.byteLength), position); writes++
          },
          async close() { closed = true }, async abort() { aborted = true },
        }) }
      }
      let downloaded = null
      const createURL = URL.createObjectURL.bind(URL)
      URL.createObjectURL = blob => { downloaded = blob; return createURL(blob) }
      HTMLAnchorElement.prototype.click = function () {
        if (!this.download.endsWith(`.${format}`)) throw new Error('Wrong download extension')
      }
      if (!streamed) window.showSaveFilePicker = undefined
      const times = [], aheadTimes = [], player = {
        async prefetchFrame(time) { await Promise.resolve(); aheadTimes.push(time) },
        async play() { if (streamed && !chosen) throw new Error('prepared before destination chosen') }, pause() {}, stop() { stops++ },
        getTotalDuration: () => format === 'mp4' ? .25 : .3, seekTo(time) { times.push(time); ctx.fillStyle = time ? '#00ff00' : '#ff0000'; ctx.fillRect(0, 0, 64, 64) },
      }
      const args = { animation: { name: 'stream-check' }, player, options: { format, fps: 10 } }
      if (photo) await exportPhotoVideo({ ...args, width: 63, height: 61,
        photoRenderer: { beginFrameSession: () => ({ renderFrameToCanvas: () => canvas, dispose() { disposed = true } }) } })
      else await exportVideo({ ...args, renderer: { domElement: canvas, render() {} }, scene: {}, camera: {} })
      URL.createObjectURL = createURL
      const blob = streamed ? new Blob([bytes], { type: `video/${format}` }) : downloaded
      if (blob?.type !== `video/${format}`) throw new Error('Wrong download MIME type')
      const input = new Input({ source: new BlobSource(blob), formats: ALL_FORMATS })
      try {
        const track = await input.getPrimaryVideoTrack(), sink = new VideoSampleSink(track), decoded = []
        const readCanvas = Object.assign(document.createElement('canvas'), { width: 64, height: 64 }), read = readCanvas.getContext('2d')
        for await (const sample of sink.samples()) {
          try { sample.draw(read, 0, 0); decoded.push({ timestamp: sample.timestamp, pixel: Array.from(read.getImageData(20, 20, 1, 1).data) }) }
          finally { sample.close() }
        }
        results.push({ photo, streamed, times, aheadTimes, closed, aborted, writes, stops, disposed, decoded,
          codec: await track.getCodec(), width: await track.getSquarePixelWidth(), height: await track.getSquarePixelHeight(), duration: await input.computeDuration() })
      }
      finally { input.dispose() }
    }
    return results
  }, format)
  for (const result of results) {
    expect(result).toMatchObject({ times: [0, .1, .2], closed: result.streamed, aborted: false, stops: 1 })
    if (result.streamed) expect(result.writes).toBeGreaterThan(0); expect(result.duration).toBeCloseTo(format === 'mp4' ? .25 : .3, 2)
    if (result.photo) expect(result.disposed).toBe(true)
    expect(result.decoded.map(f => f.timestamp)).toEqual([0, .1, .2])
    expect(result.aheadTimes).toEqual([.1, .2])
    expect(result.decoded[0].pixel[0]).toBeGreaterThan(200)
    expect(result.decoded[1].pixel[1]).toBeGreaterThan(200)
    if (format === 'mp4') expect(result).toMatchObject({ codec: 'avc', width: 64, height: 62 })
    else expect(result).toMatchObject({ width: 63, height: 61 })
  }
  expect(errors).toEqual([])
})
