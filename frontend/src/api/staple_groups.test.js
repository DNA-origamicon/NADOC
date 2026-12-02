import { expect, it } from 'vitest'
import { sidebarStapleGroups } from './staple_groups.js'

it('retains membership when the displayed strand collection omits its owners', () => {
  const design = { strands: [], staple_groups: [{ id: 'np', name: 'NP-1', strand_ids: ['handle'] }] }
  const groups = sidebarStapleGroups(design)
  expect(groups).toEqual([{ id: 'np', name: 'NP-1', color: null, strandIds: ['handle'] }])
  groups[0].strandIds.length = 0
  expect(design.staple_groups[0].strand_ids).toEqual(['handle'])
})
