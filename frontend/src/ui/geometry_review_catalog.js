// Prepared evidence plus an explicitly selected, isolated Corner evaluation.
const attachmentURL = new URL('./geometry_review_data/platform-attachment.json.gz', import.meta.url).href
const directURL = new URL('./geometry_review_data/direct-linker.json.gz', import.meta.url).href
const nativeDirectURL = new URL('./geometry_review_data/direct-native.json.gz', import.meta.url).href

async function loadEvidence(url, { signal }) {
  const response = await fetch(url, { signal })
  if (!response.ok) throw new Error(`Could not load geometry evidence (HTTP ${response.status}).`)
  // Vite serves .json.gz with Content-Encoding:gzip, which fetch decompresses.
  // Other static servers serve the gzip file as-is. Inspect the received bytes
  // so both development and built apps load the same evidence exactly once.
  const bytes = new Uint8Array(await response.arrayBuffer())
  const body = bytes[0] === 0x1f && bytes[1] === 0x8b
    ? new Response(bytes).body.pipeThrough(new DecompressionStream('gzip'))
    : bytes
  return new Response(body).json()
}
const loadAttachment = options => loadEvidence(attachmentURL, options)
const loadDirect = options => loadEvidence(directURL, options)
const loadNativeDirect = options => loadEvidence(nativeDirectURL, options)
const loadDirectRenderer = () => import('./direct_linker_review.js')
const loadCorner = options => loadEvidence(new URL('./geometry_review_data/corner-closure.json.gz', import.meta.url).href, options)
const loadCornerRenderer = () => import('./corner_placement_review.js')

// Add future prepared issues here, using their own loader and content renderer.
// Entries sharing a loader share one in-memory bundle until the workspace closes.
async function reviewCurrentCorner({ signal, profile = 'screened-closure-v1' }) {
  const { _request, currentRevisionWatermark } = await import('../api/client.js')
  const { store } = await import('../state/store.js')
  if (store.getState().assemblyActive) throw new Error('Open a part to review Corner placement.')
  const source = store.getState().currentDesign
  if (!source) throw new Error('Open a part containing a recorded Corner first.')
  const result = await _request('POST', '/design/corner/placement-review', {
    expected_design_id: source.id, expected_revision: currentRevisionWatermark(),
    profile,
  }, { signal })
  if (!result) throw new Error(store.getState().lastError?.message || 'Corner review failed.')
  return result
}

const loadPreparedCornerFit = id => async ({ signal }) => {
  const { _request } = await import('../api/client.js')
  const result = await _request('GET', `/corner-placement-reviews/${id}`, undefined, { signal })
  if (!result) throw new Error('Local Corner review is unavailable or stale. Regenerate and replay its evidence.')
  return result
}

export const geometryReviewCases = [
  { id: 'platform', title: 'Platform attachment — rejected draft / candidate', load: loadAttachment },
  { id: 'clear', title: '2HB — unchanged clean control', load: loadAttachment, control: 'clear' },
  { id: 'pierced', title: '2HB — unchanged pierced control', load: loadAttachment, control: 'pierced' },
  { id: 'direct', title: 'Direct root linker — isolated diagnostic', load: loadDirect, loadRenderer: loadDirectRenderer },
  { id: 'direct-native', title: 'Direct — native Extrude, unreachable layout', load: loadDirect, loadRenderer: loadDirectRenderer, control: 'native' },
  { id: 'direct-contact', title: 'Direct — phase control with atom contact', load: loadDirect, loadRenderer: loadDirectRenderer, control: 'contact' },
  { id: 'direct-reachable', title: 'Direct — same-cluster strain exemption', load: loadNativeDirect, loadRenderer: loadDirectRenderer },
  { id: 'gold-distal', title: 'Gold attachment — maximum anchor distance',
    load: options => loadEvidence(new URL('./geometry_review_data/gold-distal.json.gz', import.meta.url).href, options),
    loadRenderer: () => import('./nanoparticle_distal_review.js') },
  { id: 'gold-multi-distal', title: 'Gold attachment — four anchors',
    load: options => loadEvidence(new URL('./geometry_review_data/gold-multi-distal.json.gz', import.meta.url).href, options),
    loadRenderer: () => import('./nanoparticle_distal_review.js') },
  { id: 'corner', title: 'Corner — 6HB seam closure candidate', load: loadCorner, loadRenderer: loadCornerRenderer },
  { id: 'corner-square', title: 'Corner — flat 1×8 square', load: loadCorner, loadRenderer: loadCornerRenderer, control: 'square' },
  { id: 'corner-hc2', title: 'Corner — 2HB honeycomb control', load: loadCorner, loadRenderer: loadCornerRenderer, control: 'hc2' },
  { id: 'corner-sq2', title: 'Corner — 2HB square control', load: loadCorner, loadRenderer: loadCornerRenderer, control: 'sq2' },
  { id: 'corner-fast-fit-hc2', title: 'Faster fitting — prepared 2HB comparison', load: loadPreparedCornerFit('hc2'), loadRenderer: loadCornerRenderer },
  { id: 'corner-fast-fit-rejected', title: 'Faster fitting — rejected 2HB trial (ring piercing)', load: loadPreparedCornerFit('hc2-rejected'), loadRenderer: loadCornerRenderer },
  { id: 'corner-fast-fit-6hb', title: 'Faster fitting — prepared 6HB comparison', load: loadPreparedCornerFit('six-hb'), loadRenderer: loadCornerRenderer },
  { id: 'corner-fast-fit', title: 'Review Corner Placement — faster fitting (current part)',
    load: reviewCurrentCorner, loadRenderer: loadCornerRenderer },
  { id: 'corner-exact-lookup', title: 'Review Corner Placement — exact lookup (current part)',
    load: options => reviewCurrentCorner({ ...options, profile: 'exact-lookup-v1' }), loadRenderer: loadCornerRenderer },
  { id: 'corner-repair-piercing', title: 'Review Corner Placement — repair ring piercing (current part)',
    load: options => reviewCurrentCorner({ ...options, profile: 'repair-piercing-v1' }), loadRenderer: loadCornerRenderer },
  { id: 'corner-lookup-2hb', title: 'Exact lookup — prepared square 2HB comparison',
    load: loadPreparedCornerFit('lookup-2hb'), loadRenderer: loadCornerRenderer },
  { id: 'corner-lookup-85-repair', title: 'Exact lookup — 85° ring-piercing repair',
    load: loadPreparedCornerFit('lookup-85-repair'), loadRenderer: loadCornerRenderer },
  { id: 'corner-lookup-85', title: 'Exact lookup — 85° complete bundle',
    load: loadPreparedCornerFit('lookup-85'), loadRenderer: loadCornerRenderer },
  { id: 'corner-lookup-85-contact', title: 'Exact lookup — rejected 85° 4×4 transfer (contact)',
    load: loadPreparedCornerFit('lookup-85-contact'), loadRenderer: loadCornerRenderer },
]
