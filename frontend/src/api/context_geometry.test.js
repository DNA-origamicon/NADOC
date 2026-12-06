import { expect, it } from 'vitest'
import { createContextGeometryCache } from './context_geometry.js'
const part = { id: 'part', strands: [] }
const instance = id => ({ id, source: { type: 'file', path: 'part.nadoc', revision: part, revision_sha256: 'a'.repeat(64) } })
it('hands off matching shared sources and rejects later revisions and document switches', () => {
  const assembly = { id: 'assembly', instances: [instance('a'), instance('b')] }
  const context = { docId: 'doc', assembly }
  const cache = createContextGeometryCache(() => context)
  const data = { design: part, nucleotides: [{}] }
  cache.prime(assembly, ['a', 'b'], data)
  expect(cache.get('a')).toBe(data); expect(cache.get('b')).toBe(data)
  assembly.instances[0].source.revision_sha256 = 'b'.repeat(64)
  expect(cache.get('a')).toBeNull()
  context.docId = 'other'
  expect(cache.get('b')).toBeNull()
})
it('falls back for pose overrides, reference strands and mismatched part identities', () => {
  const assembly = { id: 'a', instances: [instance('i')] }
  const cache = createContextGeometryCache(() => ({ docId: 'd', assembly }))
  for (const design of [{ id: 'other' }, { ...part, strands: [{ is_reference: true }] }]) {
    cache.prime(assembly, ['i'], { design, nucleotides: [{}] })
    expect(cache.get('i')).toBeNull()
  }
  assembly.instances[0].cluster_transform_overrides = [{}]
  cache.prime(assembly, ['i'], { design: part, nucleotides: [{}] })
  expect(cache.get('i')).toBeNull()
})
