import { expect, it } from 'vitest'
import { structuralEntryOwnership } from './structural_entry_ownership.js'

it('routes retained and replacement selection entries to their exact writer', () => {
  const entry = id => ({ nuc: { helix_id: id } })
  const keep = entry('h'), old = entry('__np__a'), next = entry('__np__a')
  const seam = { fromNuc: { helix_id: 'h' }, toNuc: { helix_id: '__np__a' } }
  const base = { backboneEntries: [keep, old], slabEntries: [old], coneEntries: [seam] }
  const patch = { backboneEntries: [next], slabEntries: [next], coneEntries: [] }
  const view = structuralEntryOwnership(base, patch, ['__np__a'])
  expect(view.backboneEntries).toEqual([keep, next])
  expect(view.slabEntries).toEqual([next])
  expect(view.coneEntries).toEqual([])
  expect(view.owner(keep)).toBe(base)
  expect(view.owner(next)).toBe(patch)
  expect(view.owner(old)).toBeNull()
  expect(view.owner(seam)).toBeNull()
  expect(base.backboneEntries).toEqual([keep, old])
})
