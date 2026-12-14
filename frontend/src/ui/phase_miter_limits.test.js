import { expect, it } from 'vitest'
import { miterLimits } from './phase_miter_limits.js'

function part(lattice, cells, length = 673) {
  return { lattice_type: lattice, helices: cells.map(grid_pos => ({ grid_pos, length_bp: length })) }
}
it('limits the true staggered depth, occupied sites and shorter arm', () => {
  const a = part('HONEYCOMB', [[-2, 1], [5, 0]])
  expect(miterLimits(a, 336)).toEqual({ continuous: true, max: 154.48 })
  expect(miterLimits(a, 100).max).toBe(106.92)
  expect(miterLimits(a, 572).max).toBe(106.92)
  expect(miterLimits(a, 672).max).toBe(0)
  a.helices[1].grid_pos[1] = 1
  expect(miterLimits(a, 336).max).toBeGreaterThan(154.48)
  a.helices[1].length_bp = 352
  expect(miterLimits(a, 336).max).toBeLessThan(30)
})
it('keeps finite reference limits for a single row and preserves grid-only modes', () => {
  const a = part('SQUARE', [[0, 0], [0, 1]], 101)
  expect(miterLimits(a, 50).max).toBeLessThan(180)
  expect(miterLimits(a, 50).max).toBeGreaterThan(170)
  a.strands = [{ sequence: 'TACG' }]
  expect(miterLimits(a, 50)).toEqual({ max: 150, continuous: false })
  expect(miterLimits(part('SQUARE', [[0, 0], [8, 0]]), 336).continuous).toBe(false)
})

it('uses the actual projected span for square diagonals and honeycomb stagger', () => {
  const cells = Array.from({ length: 64 }, (_, i) => [i >> 3, i % 8])
  const sq = part('SQUARE', cells)
  const hc = part('HONEYCOMB', cells)
  for (const a of [0, 90, 180, 270]) {
    expect(miterLimits(sq, 336, a).max).toBe(163.24)
    expect(miterLimits(sq, 336, a + 45).max).toBe(156.86)
  }
  expect(miterLimits(hc, 336, 25).max).toBe(151.98)
  expect(miterLimits(hc, 336, 45).max).toBe(152.95)
  expect(miterLimits(hc, 336, 90).max).toBe(165.32)
  expect(miterLimits(part('SQUARE', [[0, 0], [7, 7]]), 336, 45).max).toBeGreaterThan(175)
})

it('tracks the projected depth at fractional directions without snapping to a 5° donor', () => {
  const cells = Array.from({ length: 64 }, (_, i) => [i >> 3, i % 8])
  for (const [lattice, a, b, first, second] of [
    ['SQUARE', 21.718294, 299.87893, 158.62, 157.61],
    ['HONEYCOMB', 155.750237, 221.726179, 151.98, 152.61],
  ]) {
    const design = part(lattice, cells)
    expect(miterLimits(design, 336, a).max).toBe(first)
    expect(miterLimits(design, 336, b).max).toBe(second)
    expect(miterLimits(design, 336, a + 360).max).toBe(first)
    expect(miterLimits(design, 100, a).max).toBeLessThan(first)
  }
})
