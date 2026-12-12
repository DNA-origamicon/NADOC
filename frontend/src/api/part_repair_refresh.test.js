import { expect, it, vi } from 'vitest'
import { createPartRepairEndpoints } from './part_repair_endpoints.js'

const context = { docId: 'original-doc', designId: 'part', loadoutId: 'main', revision: 4 }
const receipt = { job_id: 'job', status: 'committed', design_id: 'part', revision: 5 }
it.each([false, true])('negotiates a private baseline and falls back on malformed deltas (%s)', async malformed => {
  const h = setup(), path = '/design?include_geometry=true&compact_geometry=true'
  const first = 'a'.repeat(64), next = 'b'.repeat(64)
  h.values.set(path, { ...h.design, revision: 4, geometry_key: first, nucleotides_compact: {}, helix_axes: [] })
  await h.api.prepareGeometryBaseline({ context })
  const complete = { ...h.design, geometry_key: next, nucleotides_compact: {}, helix_axes: [] }
  h.values.set(path, complete)
  h.values.set(path + '&geometry_base_key=' + first, { ...complete, geometry_delta: {
    version: 1, base_key: malformed ? next : first, target_key: next, changed_helix_ids: ['h'], has_straight: false } })
  h.request.mockClear()
  const result = await h.api.refreshCommitted(receipt, { context })
  expect(result.nucleotides).toEqual([])
  expect(result.geometry_delta).toBeUndefined()
  expect(h.request.mock.calls[0][1]).toBe(path + '&geometry_base_key=' + first)
  expect(h.request.mock.calls.filter(([, p]) => p === path)).toHaveLength(malformed ? 1 : 0)
  expect(h.apply).not.toHaveBeenCalled()
})
function setup() {
  const design = { design: { id: 'part', active_loadout_id: 'main' }, revision: 5, repair_draft: { generation: 0 } }
  const geometry = { nucleotides: [{ position: [0, 0, 0] }], helix_axes: [],
    straight_positions_by_helix: {}, straight_helix_axes: [] }
  const revision = { design_id: 'part', doc_id: 'original-doc', revision: 5, has_design: true }
  const status = { job_id: 'job', status: 'committed', revision: 5, stale: false, source_busy: false }
  const values = new Map([['/design?include_geometry=true&compact_geometry=true', design], ['/design/geometry', geometry],
    ['/design/revision', revision], ['/design/features/evaluation/jobs/job', status]])
  const request = vi.fn(async (_method, path) => values.get(path)), apply = vi.fn(), acknowledge = vi.fn()
  return { api: createPartRepairEndpoints({ request, apply, acknowledge }), request, apply, acknowledge,
    values, design, geometry, revision, status }
}

it('collects a committed design and geometry privately and checks revision/session before returning one response', async () => {
  const h = setup(), abort = new AbortController()
  expect(await h.api.refreshCommitted(receipt, { context, signal: abort.signal })).toEqual({ ...h.design, ...h.geometry })
  expect(h.request.mock.calls.map(([method, path]) => [method, path])).toEqual([
    ['GET', '/design?include_geometry=true&compact_geometry=true'], ['GET', '/design/geometry'], ['GET', '/design/revision'], ['GET', '/design/features/evaluation/jobs/job'],
  ])
  for (const [, , , options] of h.request.mock.calls) expect(options).toMatchObject({
    docId: 'original-doc', signal: abort.signal, protectedRetry: false, suppressBusy: true,
  })
  expect(h.apply).not.toHaveBeenCalled(); expect(h.acknowledge).not.toHaveBeenCalled()
})

it('matches the explicit server default identity without changing the null request context', async () => {
  const h = setup(), defaultContext = { ...context, docId: null }
  h.revision.doc_id = '__default__'
  expect(await h.api.refreshCommitted(receipt, { context: defaultContext })).toEqual({ ...h.design, ...h.geometry })
  expect(h.request).toHaveBeenCalledTimes(4)
  for (const [, , , options] of h.request.mock.calls) expect(options.docId).toBeNull()
  expect(defaultContext.docId).toBeNull()
  expect(h.apply).not.toHaveBeenCalled(); expect(h.acknowledge).not.toHaveBeenCalled()
})

it.each(['other-doc', undefined, null])('rejects an absent or different server document identity %s for the default document', async docId => {
  const h = setup()
  if (docId === undefined) delete h.revision.doc_id
  else h.revision.doc_id = docId
  await expect(h.api.refreshCommitted(receipt, { context: { ...context, docId: null } })).rejects.toMatchObject({ status: 409 })
  expect(h.request.mock.calls.map(([, path]) => path)).toEqual([
    '/design?include_geometry=true&compact_geometry=true', '/design/geometry', '/design/revision', '/design/features/evaluation/jobs/job',
  ])
  expect(h.apply).not.toHaveBeenCalled(); expect(h.acknowledge).not.toHaveBeenCalled()
})

it.each([
  ['/design?include_geometry=true&compact_geometry=true', { design: { id: 'other', active_loadout_id: 'main' }, revision: 5 }],
  ['/design/revision', { design_id: 'part', doc_id: 'original-doc', revision: 6, has_design: true }],
  ['/design/features/evaluation/jobs/job', { job_id: 'job', status: 'committed', revision: 5, stale: true, source_busy: false }],
  ['/design/features/evaluation/jobs/job', { job_id: 'job', status: 'committed', revision: 5, stale: false, source_busy: true }],
])('never exposes a private projection after an identity/revision/session guard fails at %s', async (path, value) => {
  const h = setup(); h.values.set(path, value)
  await expect(h.api.refreshCommitted(receipt, { context })).rejects.toThrow()
  expect(h.apply).not.toHaveBeenCalled(); expect(h.acknowledge).not.toHaveBeenCalled()
})

it('rejects an unrelated receipt before requesting design or geometry', async () => {
  const h = setup()
  await expect(h.api.refreshCommitted({ ...receipt, design_id: 'other' }, { context })).rejects.toThrow()
  expect(h.request).not.toHaveBeenCalled()
})

it('uses a combined projection without a duplicate geometry read and retains final guards', async () => {
  const h = setup()
  h.values.set('/design?include_geometry=true&compact_geometry=true', { ...h.design, ...h.geometry })
  expect(await h.api.refreshCommitted(receipt, { context })).toEqual({ ...h.design, ...h.geometry })
  expect(h.request.mock.calls.map(([, path]) => path)).toEqual([
    '/design?include_geometry=true&compact_geometry=true', '/design/revision', '/design/features/evaluation/jobs/job',
  ])
})

it('decodes compact geometry privately, retaining native placement and ownership', async () => {
  const h = setup()
  const bucket = { bp: [7], bb: [[1, 2, 3]], bs: [[2, 3, 4]], bn: [[1, 0, 0]], at: [[0, 0, 1]],
    sp: [[2, 3, 4]], sq: [[0, 0, 0, 1]], pv: ['native-full-o5-v1'],
    sid: ['handle'], stype: ['STAPLE'], is5: [true], is3: [true], ohid: ['target'], base: ['A'] }
  h.values.set('/design?include_geometry=true&compact_geometry=true', { ...h.design,
    nucleotides_compact: { carrier: { FORWARD: bucket } }, helix_axes: [] })
  const result = await h.api.refreshCommitted(receipt, { context })
  expect(result.nucleotides).toHaveLength(1)
  expect(result.nucleotides[0]).toMatchObject({ helix_id: 'carrier', bp_index: 7,
    backbone_position: [1, 2, 3], slab_position: [2, 3, 4], slab_quaternion: [0, 0, 0, 1],
    placement_source: 'native-full-o5-v1', strand_id: 'handle', overhang_id: 'target', nucleobase: 'A' })
  expect(result).not.toHaveProperty('nucleotides_compact')
  expect(h.request.mock.calls.some(([, path]) => path === '/design/geometry')).toBe(false)
  expect(h.apply).not.toHaveBeenCalled()
})

it('rejects malformed compact placement before exposing the private result', async () => {
  const h = setup()
  h.values.set('/design?include_geometry=true&compact_geometry=true', { ...h.design,
    nucleotides_compact: { carrier: { FORWARD: { bp: [7] } } }, helix_axes: [] })
  await expect(h.api.refreshCommitted(receipt, { context })).rejects.toThrow()
  expect(h.apply).not.toHaveBeenCalled()
})

it('does not mistake missing geometry for an empty part', async () => {
  const h = setup()
  h.values.set('/design/geometry', { helix_axes: [] })
  await expect(h.api.refreshCommitted(receipt, { context })).rejects.toMatchObject({status: 422})
})
