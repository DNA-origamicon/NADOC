import { describe, it, expect } from 'vitest'
import { phaseTransition, phasePositions, bundleContextGeometry } from './corner_phase_math.js'
const seam = (xyz, keys = [[0, 0, 'FORWARD', 0, 'DT', "C1'"]]) => ({ labels: [0, 6], xyz, keys })
describe('corner phase correspondence', () => {
  it('interpolates only adjacent cases with identical ordered atom roles', () => {
    const [t] = phaseTransition({ bp: 84, seams: [seam([[0, 0, 0]])] }, { bp: 85, seams: [seam([[2, 0, 0]])] })
    expect(t.max).toBe(2); expect(phasePositions(t, 0.5)).toEqual([[1, 0, 0]])
    expect(phasePositions(t, 5)).toEqual([[2, 0, 0]])
  })
  it('keeps exact saved coordinates across topology changes and missing bp cases', () => {
    const old = { bp: 84, seams: [seam([[0, 0, 0]])] }
    for (const next of [{ bp: 86, seams: [seam([[2, 0, 0]])] }, { bp: 85, seams: [seam([[3, 0, 0]], [['new']])] }]) {
      const [t] = phaseTransition(old, next)
      expect(t.compatible).toBe(false); expect(t.max).toBeNull()
      expect(phasePositions(t, 0)).toEqual(next.seams[0].xyz)
    }
    expect(phaseTransition(old, old, '1/7')).toEqual([])
  })
})

it('clips duplex context without bridging gaps and keeps tip-relative correspondence', () => {
  const track = (direction, bases) => ({ label: 4, direction, tip_bp: 10, bases })
  const old = [track('FORWARD', [{ bp: 10, xyz: [0, 0, 0] }])]
  const tracks = [track('FORWARD', [{ bp: 8, xyz: [0, 0, -2] }, { bp: 10, xyz: [2, 0, 0] }, { bp: 11, xyz: [2, 0, 1] }]),
    track('REVERSE', [{ bp: 10, xyz: [4, 0, 0] }])]
  const result = bundleContextGeometry(tracks, old, 0.5, 1, true)
  expect(result.strands[0].bases).toHaveLength(2)
  expect(result.strands[0].bases[0].xyz).toEqual([1, 0, 0])
  expect(result.rungs).toEqual([[1, 0, 0], [4, 0, 0]])
  expect(bundleContextGeometry(tracks, [], 1, 3).strands[0].segments).toHaveLength(2)
  expect(bundleContextGeometry(tracks, old, 0, 1, false).strands[0].bases[0].xyz).toEqual([2, 0, 0])
})

it('keeps a moving duplex tip attached to its corresponding seam endpoint', () => {
  const previous = [{ label: 0, direction: 'FORWARD', tip_bp: 9, bases: [{ bp: 9, xyz: [0, 0, 0] }] }]
  const current = [{ label: 0, direction: 'FORWARD', tip_bp: 10, bases: [{ bp: 10, xyz: [2, 0, 0] }] }]
  expect(bundleContextGeometry(current, previous, 0.5, 16, true).strands[0].bases[0].xyz).toEqual([1, 0, 0])
})
