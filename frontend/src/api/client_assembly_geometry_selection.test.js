import { afterEach, expect, it, vi } from 'vitest'
import { getAssemblyGeometry, _expandV2Assembly } from './client.js'
import { operationMetrics } from '../shared/operation_metrics.js'

afterEach(() => { vi.unstubAllGlobals(); operationMetrics.clear() })
it('preserves live geometry freshness independently of portable source identity', () => {
  const assembly = _expandV2Assembly({ format_version: 2,
    sources: { portable: { type: 'file', path: 'part.nadoc' } },
    instances_v2: [{ id: 'a', src_key: 'portable', geometry_source_key: 'f:/part.nadoc:123:',
      t12: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0] }] })
  expect(assembly.instances[0].geometrySourceKey).toBe('f:/part.nadoc:123:')
  expect(assembly.instances[0].source.path).toBe('part.nadoc')
  expect(JSON.stringify(assembly.instances[0])).not.toContain('geometrySourceKey')
})
it('posts selected IDs and retains the legacy whole-assembly GET', async () => {
  const payload = { sources: {}, instances: {}, errors: {} }
  const fetch = vi.fn(async () => ({ ok: true, status: 200, headers: new Headers(), json: async () => payload }))
  vi.stubGlobal('fetch', fetch)
  await getAssemblyGeometry(['a', 'b', 'c'])
  expect(fetch.mock.calls[0][1].method).toBe('POST')
  expect(JSON.parse(fetch.mock.calls[0][1].body)).toEqual({ instance_ids: ['a', 'b', 'c'] })
  await getAssemblyGeometry()
  expect(fetch.mock.calls[1][1].method).toBe('GET')
  expect(operationMetrics.snapshot().map(row => row.requested_instances)).toEqual([3, null])
})
