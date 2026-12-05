import { it, expect, vi } from 'vitest'
import { initPhotoBackendDefaults } from './photo_backend_defaults.js'

function fixture(saved = {}, fetcher = vi.fn(async () => ({ ok: true, json: async () => ({ installed: true, gpu_verified: true }) }))) {
  const settings = { pathTracePreviewBackend: 'webgl', pathTraceExportBackend: 'webgl', ...saved }, defaults = {}
  const mode = { isActive: () => true, getSettings: () => ({ ...settings }),
    setPathTracePreviewBackend: v => { settings.pathTracePreviewBackend = v },
    setPathTraceExportBackend: v => { settings.pathTraceExportBackend = v } }
  const root = document.createElement('div')
  root.innerHTML = '<select id="photo-trace-preview-backend"><option>webgl</option><option>optix</option></select>'
  const ui = initPhotoBackendDefaults({ mode, saved, defaults, changed: vi.fn(), root, fetcher })
  return { ui, settings, root, fetcher, defaults, mode }
}
it('defaults both renderers to verified OptiX', async () => {
  const f = fixture(); await f.ui.start()
  expect(f.settings).toEqual({ pathTracePreviewBackend: 'optix', pathTraceExportBackend: 'optix' })
  f.ui.dispose()
})
it.each([{ installed: true, gpu_verified: false }, { installed: false }, null])('keeps WebGL when verification fails: %j', async result => {
  const f = fixture({}, async () => { if (!result) throw Error('offline'); return { ok: true, json: async () => result } })
  await f.ui.start(); expect(f.settings.pathTracePreviewBackend).toBe('webgl'); f.ui.dispose()
})
it('preserves saved choices independently', async () => {
  const f = fixture({ pathTraceExportBackend: 'webgpu' }); await f.ui.start()
  expect(f.settings.pathTracePreviewBackend).toBe('optix'); expect(f.settings.pathTraceExportBackend).toBe('webgpu'); f.ui.dispose()
})
it('does not overwrite an in-flight manual choice, even WebGL', async () => {
  let resolve
  const f = fixture({}, () => new Promise(r => { resolve = r }))
  const pending = f.ui.start()
  f.root.querySelector('select').dispatchEvent(new Event('change', { bubbles: true }))
  resolve({ ok: true, json: async () => ({ installed: true, gpu_verified: true }) })
  await pending; expect(f.settings.pathTracePreviewBackend).toBe('webgl'); expect(f.settings.pathTraceExportBackend).toBe('optix'); f.ui.dispose()
})
it('does not apply a late result after disposal', async () => {
  let resolve
  const f = fixture({}, () => new Promise(r => { resolve = r }))
  const pending = f.ui.start()
  f.ui.dispose(); resolve({ ok: true, json: async () => ({ installed: true, gpu_verified: true }) })
  await pending; expect(f.settings.pathTraceExportBackend).toBe('webgl')
})

it('does not probe at initialization or while Appearance is inactive', async () => {
  const f = fixture()
  expect(f.fetcher).not.toHaveBeenCalled()
  f.mode.isActive = () => false
  await f.ui.start(); expect(f.fetcher).not.toHaveBeenCalled()
  f.mode.isActive = () => true
  await Promise.all([f.ui.start(), f.ui.start()])
  await f.ui.start(); expect(f.fetcher).toHaveBeenCalledTimes(1)
  f.ui.dispose()
})
it('aborts on exit, ignores late results and retries on the next activation', async () => {
  let resolve, signal
  const f = fixture({}, vi.fn((url, options) => { signal = options.signal; return new Promise(r => { resolve = r }) }))
  const pending = f.ui.start(); f.ui.stop()
  expect(signal.aborted).toBe(true)
  resolve({ ok: true, json: async () => ({ installed: true, gpu_verified: true }) })
  await pending; expect(f.settings.pathTracePreviewBackend).toBe('webgl')
  const retry = f.ui.start()
  resolve({ ok: true, json: async () => ({ installed: true, gpu_verified: true }) })
  await retry; expect(f.settings.pathTracePreviewBackend).toBe('optix')
  f.ui.dispose()
})
