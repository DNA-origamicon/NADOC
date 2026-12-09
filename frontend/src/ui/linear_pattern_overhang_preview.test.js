import { describe, it, expect } from 'vitest'
import { createOverhangPatternDraft } from './linear_pattern_overhang_preview.js'
import { BDNA_RISE_PER_BP as R } from '../constants.js'

// Minimal topology records for the display planner; no authored document/export.
function fixture({ square = false, reverse = false } = {}) {
  const period = square ? 32 : 21, origin = reverse ? 2 : 0
  const base = 5 * period, bp = base + 7 + origin * period
  const helix = (id, cell, start, count) => ({ id, grid_pos: cell, bp_start: 100,
    length_bp: count, axis_start: { x: cell[1] * 2.25, y: 0, z: start * R },
    axis_end: { x: cell[1] * 2.25, y: 0, z: (start + count) * R } })
  // Site indices include a nonzero bp origin; phases remain canonical.
  const parent = helix('h', [0, 0], base, 300)
  parent.bp_start = base
  const cell = square ? [-1, 0] : [0, 1]
  const tip = helix('tip', cell, bp - 3, 4)
  const strands = [0, 1, 2].map(i => ({ id: `s${i}`, strand_type: 'staple', domains: [
    { helix_id: 'h', start_bp: base + 4 + i * period, end_bp: base + 7 + i * period, direction: 'FORWARD' },
  ] }))
  strands[origin].domains.push({ helix_id: 'tip', start_bp: 103, end_bp: 100, direction: 'REVERSE', overhang_id: 'o' })
  return { lattice_type: square ? 'SQUARE' : 'HONEYCOMB', helices: [parent, tip], strands,
    overhangs: [{ id: 'o', strand_id: `s${origin}` }] }
}
const params = { next_helical_period: true, instances: 3, direction: 'Z', overhang_ids: ['o'] }

describe('indexed overhang period preview', () => {
  it.each([false, true])('finds full-period sites without geometry (square=%s)', square => {
    const design = fixture({ square }), before = JSON.stringify(design)
    const result = createOverhangPatternDraft(design)(params)
    expect(result.cylinders).toHaveLength(2)
    expect(result.cylinders[0].end[2] - result.cylinders[0].start[2]).toBeCloseTo(4 * R)
    expect(result.cylinders[0].end[2]).toBeCloseTo((7 + 6 * (square ? 32 : 21) + .5) * R)
    expect(JSON.stringify(design)).toBe(before)
  })
  it('searches backwards and skips missing arrow sites', () => {
    const design = fixture({ reverse: true })
    design.strands = design.strands.filter(s => s.id !== 's1')
    const result = createOverhangPatternDraft(design)({ ...params, direction: 'Custom', vector: [0, 0, -1] })
    expect(result.cylinders).toHaveLength(1)
    expect(result.cylinders[0].end[2]).toBeCloseTo((105 + 7.5) * R)
  })
  it('rejects occupancy inside the span even when the attachment bp is free', () => {
    const design = fixture()
    design.strands.push({ id: 'obstacle', domains: [{ helix_id: 'tip', start_bp: 122, end_bp: 122 }] })
    const result = createOverhangPatternDraft(design)(params)
    expect(result.cylinders).toHaveLength(1)
    expect(result.cylinders[0].end[2]).toBeCloseTo((105 + 49.5) * R)
  })
  it('reserves preview spans across sources', () => {
    const design = fixture()
    expect(createOverhangPatternDraft(design)({ ...params, overhang_ids: ['o', 'o'] }).cylinders).toHaveLength(2)
  })
  it('falls back for unsupported poses, mixed selections, or non-axial directions', () => {
    expect(createOverhangPatternDraft({ ...fixture(), deformations: [{}] })(params)).toBeNull()
    const draft = createOverhangPatternDraft(fixture())
    expect(draft({ ...params, strand_ids: ['s1'] })).toBeNull()
    expect(draft({ ...params, direction: 'X' })).toBeNull()
  })
})
