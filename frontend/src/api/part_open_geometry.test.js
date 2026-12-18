import { afterEach, expect, it, vi } from 'vitest'
import { getGeometry, openLibraryPart, resetRevisionWatermark } from './client.js'
import { store } from '../state/store.js'

afterEach(() => { vi.unstubAllGlobals(); window.dispatchEvent(new Event('nadoc:document-reset')) })
it('opens through deferred compact geometry and installs design and display together', async () => {
  resetRevisionWatermark()
  store.setState({ currentDesign: null, currentGeometry: null })
  const design = { id: 'opened', helices: [], strands: [], feature_log: [] }
  const seen = [], calls = []
  const unsubscribe = store.subscribe(s => seen.push([s.currentDesign, s.currentGeometry]))
  vi.stubGlobal('fetch', vi.fn(async url => {
    calls.push(url)
    return { ok: true, status: 200, headers: new Headers(), json: async () =>
      url.endsWith('/library/open-part') ? { design, revision: 1, defer_corner_rebuild: true }
        : { nucleotides_compact: {}, helix_axes: [], corner_background: { status: 'queued' } } }
  }))
  try {
    await openLibraryPart('part.nadoc', 'part')
    expect(calls).toEqual(['/api/library/open-part', '/api/design/geometry?defer_corner_rebuild=true&wire_format=ndgb1'])
    expect(store.getState().currentGeometry).toEqual([])
    expect(store.getState().cornerBackground.status).toBe('queued')
    expect(seen.filter(([d]) => d === design).every(([, geometry]) => Array.isArray(geometry))).toBe(true)
  } finally { unsubscribe() }
})

it('requests binary geometry for a full joined part refresh', async () => {
  store.setState({ currentDesign: { id: 'joined', helices: [{ id: 'h', phase_miter: {} }] } })
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: true, status: 200, headers: new Headers(),
    json: async () => ({ nucleotides_compact: {}, helix_axes: [] }),
  })))
  await getGeometry()
  expect(fetch.mock.calls[0][0]).toBe('/api/design/geometry?wire_format=ndgb1')
})
