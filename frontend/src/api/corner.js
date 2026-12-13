import { expectPartResponse } from '../shared/part_sync.js'
import { docHeadersFor, getDocId } from '../shared/doc_id.js'
import { _request, _syncFromDesignResponse, currentRevisionWatermark, lastErrorMessage } from './client.js'

export function captureCornerSource(design) {
  return { docId: getDocId(), expected_design_id: design.id, expected_revision: currentRevisionWatermark() }
}

export async function readCornerStream(response, onEvent) {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(typeof body.detail === 'string' ? body.detail : `Corner preview failed (${response.status}).`)
  }
  if (!response.body) throw new Error('Corner preview stream is unavailable.')
  const reader = response.body.getReader(), decoder = new TextDecoder()
  let pending = '', ready = false
  function accept(line) {
    if (!line.trim()) return
    const event = JSON.parse(line)
    if (event.type === 'error') throw new Error(event.message)
    if (event.type === 'ready') ready = true
    onEvent(event)
  }
  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      pending += decoder.decode(value, { stream: true })
      let newline
      while ((newline = pending.indexOf('\n')) !== -1) {
        accept(pending.slice(0, newline)); pending = pending.slice(newline + 1)
      }
    }
    pending += decoder.decode()
    if (pending.trim()) accept(pending)
    if (!ready) throw new Error('Corner preview ended before the Full geometry was ready.')
  } finally { await reader.cancel().catch(() => {}); reader.releaseLock() }
}

export async function previewCorner(source, parameters, { signal, onEvent }) {
  const { docId, featureId, ...identity } = source
  const query = featureId ? `?feature_id=${encodeURIComponent(featureId)}` : ''
  const response = await fetch(`/api/design/corner/preview${query}`, { method: 'POST', signal,
    headers: { ...docHeadersFor(docId), 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...identity, ...parameters }) })
  return readCornerStream(response, onEvent)
}

export async function applyCorner(source, parameters, previewToken, { onProgress = () => {} } = {}) {
  const { docId, featureId, ...identity } = source
  onProgress({ percent: 25, stage: 'Committing Corner and feature history',
    detail: 'Reusing the prepared preview. Waiting for the server to confirm the change.' })
  const response = await _request(featureId ? 'PATCH' : 'POST',
    featureId ? `/design/corner/${encodeURIComponent(featureId)}` : '/design/corner',
    { ...identity, ...parameters, preview_token: previewToken }, { docId })
  if (!response) throw new Error(lastErrorMessage() || 'Corner could not be applied.')
  onProgress({ percent: 75, stage: 'Updating design and visualization',
    detail: 'Corner committed. Transferring the prepared display into the editor.' })
  if (getDocId() === docId) {
    await new Promise(resolve => setTimeout(resolve, 0))
    if (getDocId() === docId) await _syncFromDesignResponse(response, { persistAfterPaint: true })
  }
  onProgress({ percent: 100, stage: 'Corner applied', detail: 'Feature history and display updated.' })
  return response
}

export async function checkPhaseMiter({ docId, expected_design_id, expected_revision }, cluster_id, position_bp) {
  const response = await fetch('/api/design/phase-miter/check', { method: 'POST',
    headers: { ...docHeadersFor(docId), 'Content-Type': 'application/json' },
    body: JSON.stringify({ expected_design_id, expected_revision, cluster_id, position_bp }) })
  const result = await response.json()
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Cannot check this miter.')
  return result
}

export async function previewPhaseMiter({ docId, featureId, ...identity }, parameters, { signal }) {
  const query = featureId ? `?feature_id=${encodeURIComponent(featureId)}` : ''
  const response = await fetch(`/api/design/phase-miter/preview${query}`, { method: 'POST', signal,
    headers: { ...docHeadersFor(docId), 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...identity, ...parameters }) })
  const result = await response.json()
  if (!response.ok) {
    const detail = result.detail
    throw new Error(typeof detail === 'string' ? detail : detail?.message || 'Cannot preview this miter.')
  }
  return result
}

export async function applyPhaseMiter({ docId, featureId, expected_design_id, expected_revision }, parameters) {
  if (getDocId() !== docId) throw new Error('The active part changed.')
  const finish = expectPartResponse(docId, expected_design_id, expected_revision + 1)
  try {
    const response = await _request(featureId ? 'PATCH' : 'POST',
      featureId ? `/design/phase-miter/${encodeURIComponent(featureId)}` : '/design/phase-miter',
      { expected_design_id, expected_revision, ...parameters }, { docId, suppressBusy: true })
    if (!response) throw new Error(lastErrorMessage() || 'Phase-Aware Miter could not be applied.')
    if (getDocId() === docId) await _syncFromDesignResponse(response, { persistAfterPaint: true })
    return response
  } finally {
    finish()
  }
}
