import { expect, it } from 'vitest'
import { attachmentExclusions, attachmentSequenceChoice, excludedAttachmentNucleotide, excludedAttachmentRef } from './nanoparticle_attachment_selection.js'

const design = {
  overhangs: [{ id: 'surface', strand_id: 's1' }, { id: 'free' }],
  nanoparticle_conjugations: [
    { nanoparticle_id: 'np1', sequence: 'ACTG', surface_strands: [{ strand_id: 's1', bound_overhang_id: 'occupied' }, { strand_id: 's2' }] },
    { nanoparticle_id: 'np2', sequence: 'AAAA', surface_strands: [{ strand_id: 's3' }] },
  ],
}
it('excludes the selected particle surface strands and occupied targets, preserving other free targets', () => {
  const filters = { nanoparticleAttachmentExclusions: attachmentExclusions(design, 'np1') }
  expect(excludedAttachmentRef(filters, { kind: 'strand', id: 's1' })).toBe(true)
  expect(excludedAttachmentRef(filters, { kind: 'overhang', id: 'occupied' })).toBe(true)
  expect(excludedAttachmentNucleotide(filters, { overhang_id: 'surface' })).toBe(true)
  expect(excludedAttachmentRef(filters, { kind: 'overhang', id: 'free' })).toBe(false)
  expect(excludedAttachmentRef(filters, { kind: 'strand', id: 's3' })).toBe(false)
})
it('computes the reverse complement for the selected particle and respects free-handle availability', () => {
  expect(attachmentSequenceChoice(design, 'np1', { sequence: 'AAAA' })).toEqual({ sequence: 'CAGT', mismatch: true })
  expect(attachmentSequenceChoice(design, 'np1', { sequence: 'cagt' }).mismatch).toBe(false)
  expect(() => attachmentSequenceChoice({ ...design, nanoparticle_connection_versions: [{ strand_id: 's2', applied: true }] }, 'np1', {})).toThrow('No free')
})
