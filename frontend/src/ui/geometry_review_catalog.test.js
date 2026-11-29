import { afterEach, expect, it, vi } from 'vitest'
import { gzipSync } from 'node:zlib'
import { geometryReviewCases } from './geometry_review_catalog.js'

const api = vi.hoisted(() => ({ request: vi.fn(), state: { currentDesign: { id: 'corner' } } }))
vi.mock('../api/client.js', () => ({ _request: api.request, currentRevisionWatermark: () => 7 }))
vi.mock('../state/store.js', () => ({ store: { getState: () => api.state } }))

afterEach(() => vi.unstubAllGlobals())
it.each([false, true])('loads identical evidence with static-server gzip=%s', async compressed => {
  const evidence = { read_only: true, current: { atoms: [{ x: 1.25 }] }, controls: {} }
  const json = JSON.stringify(evidence)
  const fetch = vi.fn(async () => new Response(compressed ? gzipSync(json) : json))
  vi.stubGlobal('fetch', fetch)
  const signal = new AbortController().signal
  expect(await geometryReviewCases[0].load({ signal })).toEqual(evidence)
  expect(fetch.mock.calls[0][1].signal).toBe(signal)
})

it('reports unavailable evidence rather than displaying an empty comparison', async () => {
  vi.stubGlobal('fetch', async () => new Response('', { status: 503 }))
  await expect(geometryReviewCases[0].load({})).rejects.toThrow('HTTP 503')
})

it.each([
  ['corner-exact-lookup', 'exact-lookup-v1'],
  ['corner-repair-piercing', 'repair-piercing-v1'],
])('executes the explicit read-only %s profile', async (id, profile) => {
  api.request.mockResolvedValue({ read_only: true })
  const signal = new AbortController().signal
  const result = await geometryReviewCases.find(row => row.id === id).load({ signal })
  expect(result.read_only).toBe(true)
  expect(api.request).toHaveBeenLastCalledWith('POST', '/design/corner/placement-review', {
    expected_design_id: 'corner', expected_revision: 7, profile,
  }, { signal })
})
