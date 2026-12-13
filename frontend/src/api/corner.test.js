// @vitest-environment jsdom
import { expect, it, vi } from 'vitest'
import { readCornerStream, applyCorner } from './corner.js'
import { _request } from './client.js'

vi.mock('./client.js', () => ({ _request: vi.fn(async () => ({ corner: { reused_preview: true } })),
  _syncFromDesignResponse: vi.fn(), currentRevisionWatermark: () => 3, lastErrorMessage: () => null }))

function response(parts) {
  const encoder = new TextEncoder()
  return new Response(new ReadableStream({ start(controller) {
    for (const part of parts) controller.enqueue(encoder.encode(part))
    controller.close()
  } }), { status: 200 })
}
it('reads split NDJSON records in order and accepts a final record without newline', async () => {
  const events = []
  await readCornerStream(response(['{"type":"gu', 'ide","guide":{}}\n{"type":"progress","percent":50}\n',
    '{"type":"ready","candidate":{}}']), event => events.push(event))
  expect(events.map(event => event.type)).toEqual(['guide', 'progress', 'ready'])
})
it('does not mistake an interrupted stream or a server rejection for a ready preview', async () => {
  await expect(readCornerStream(response(['{"type":"progress","percent":50}\n']), vi.fn())).rejects.toThrow('before the Full geometry')
  await expect(readCornerStream(response(['{"type":"error","message":"No duplex at plane"}\n']), vi.fn())).rejects.toThrow('No duplex at plane')
  await expect(readCornerStream(new Response('{"detail":"Source changed"}', { status: 409 }), vi.fn())).rejects.toThrow('Source changed')
})

it.each([undefined, 'feature-1'])('sends the ready-preview token when applying %s', async featureId => {
  const source = { docId: 'test-doc', featureId, expected_design_id: 'part', expected_revision: 3 }
  const parameters = { cluster_id: 'c', position_bp: 84, angle_deg: 90, direction_deg: 15 }
  const progress = []
  const result = await applyCorner(source, parameters, 'prepared-token', { onProgress: event => progress.push(event) })
  expect(_request).toHaveBeenLastCalledWith(featureId ? 'PATCH' : 'POST',
    featureId ? '/design/corner/feature-1' : '/design/corner',
    { ...parameters, expected_design_id: 'part', expected_revision: 3, preview_token: 'prepared-token' },
    { docId: 'test-doc' })
  expect(result.corner.reused_preview).toBe(true)
  expect(progress.map(event => event.percent)).toEqual([25, 75, 100])
})

it('sends miter edits to the same recorded feature for preview and commit', async () => {
  const { previewPhaseMiter, applyPhaseMiter } = await import('./corner.js')
  const { getDocId } = await import('../shared/doc_id.js')
  const source = { docId: getDocId(), featureId: 'feature 1', expected_design_id: 'part', expected_revision: 3 }
  const parameters = { cluster_id: 'c', position_bp: 84, angle_deg: 90, direction_deg: 0 }
  const signal = new AbortController().signal
  const fetch = vi.fn(async () => Response.json({ preview_token: 'prepared' }))
  vi.stubGlobal('fetch', fetch)
  try {
    const prepared = await previewPhaseMiter(source, parameters, { signal })
    expect(fetch).toHaveBeenCalledWith('/api/design/phase-miter/preview?feature_id=feature%201',
      expect.objectContaining({ signal, method: 'POST' }))
    await applyPhaseMiter(source, { ...parameters, ...prepared, assignment: 'TT' })
    expect(_request).toHaveBeenLastCalledWith('PATCH', '/design/phase-miter/feature%201',
      expect.objectContaining({ preview_token: 'prepared', expected_revision: 3 }),
      expect.objectContaining({ docId: source.docId }))
  } finally { vi.unstubAllGlobals() }
})
