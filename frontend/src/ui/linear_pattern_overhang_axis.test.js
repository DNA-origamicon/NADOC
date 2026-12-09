import { expect, it } from 'vitest'
import { overhangPatternAxis } from './linear_pattern_overhang_axis.js'

it('uses the increasing-bp attachment axis, not the overhang or strand direction', () => {
  const design = { overhangs: [{ id: 'o', strand_id: 's' }], strands: [{ id: 's', domains: [
    { helix_id: 'h', direction: 'REVERSE' }, { overhang_id: 'o', helix_id: 'tip' },
  ] }], helices: [{ id: 'h', axis_start: { x: 0, y: 0, z: -5 }, axis_end: { x: 0, y: 0, z: 100 } }] }
  expect(overhangPatternAxis(design, ['o'])).toEqual({ direction: 'Z', vector: [0, 0, 1] })
  expect(overhangPatternAxis(design, [])).toBeNull()
  expect(overhangPatternAxis(design, ['missing'])).toBeNull()
  design.helices[0].axis_end.z = -100
  expect(overhangPatternAxis(design, ['o'])).toEqual({ direction: 'Custom', vector: [0, 0, -1] })
})
