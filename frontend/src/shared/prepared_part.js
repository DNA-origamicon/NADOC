import { docHeaders } from './doc_id.js'
import { readGeometryResponse } from '../viewer/native_geometry_binary.js'

// Only an explicit click on the initial welcome screen calls this. Use the
// canonical server open/geometry routes while the editor module graph loads;
// the editor's ordinary file-open lifecycle publishes the result after reset.
export async function prepareLibraryPart(path, name) {
  name = (name || String(path || '').split(/[\\/]/).pop() || 'Part').replace(/\.[^.]+$/, '') || 'Part'
  const headers = { 'Content-Type': 'application/json', ...docHeaders() }
  const request = async (url, options = {}) => {
    const response = await fetch(`/api${url}`, { ...options, headers, signal: AbortSignal.timeout(180000) })
    const json = await readGeometryResponse(response)
    if (!response.ok) throw new Error(typeof json?.detail === 'string' ? json.detail : `Part load failed (HTTP ${response.status})`)
    return json
  }
  const design = await request('/library/open-part', { method: 'POST', body: JSON.stringify({ path, name }) })
  const geometry = await request('/design/geometry?defer_corner_rebuild=true&wire_format=ndgb1')
  return { ...design, ...geometry }
}
