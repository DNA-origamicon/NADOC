import { afterEach, expect, it, vi } from 'vitest'
import { prepareLibraryPart } from './prepared_part.js'
vi.mock('./doc_id.js', () => ({ docHeaders: () => ({ 'X-NADOC-Doc': 'early-tab' }) }))
afterEach(() => vi.unstubAllGlobals())
it('waits for the canonical open before fetching geometry in the same document', async () => {
  let opened
  const fetcher = vi.fn().mockImplementationOnce(() => new Promise(resolve => { opened = resolve }))
    .mockResolvedValueOnce({ ok: true, json: async () => ({ nucleotides: [1], straight_positions_by_helix: { h: [] } }) })
  vi.stubGlobal('fetch', fetcher)
  const pending = prepareLibraryPart('folder/part.nadoc')
  expect(fetcher).toHaveBeenCalledTimes(1)
  opened({ ok: true, json: async () => ({ design: { id: 'part' }, revision: 9 }) })
  expect(await pending).toEqual({ design: { id: 'part' }, revision: 9, nucleotides: [1], straight_positions_by_helix: { h: [] } })
  expect(fetcher.mock.calls.map(([url]) => url)).toEqual(['/api/library/open-part', '/api/design/geometry?defer_corner_rebuild=true&wire_format=ndgb1'])
  for (const [, options] of fetcher.mock.calls) expect(options.headers['X-NADOC-Doc']).toBe('early-tab')
})
it('surfaces a rejected open without requesting geometry or retrying the mutation', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, json: async () => ({ detail: 'Part missing' }) })))
  await expect(prepareLibraryPart('missing.nadoc')).rejects.toThrow('Part missing')
  expect(fetch).toHaveBeenCalledTimes(1)
})
