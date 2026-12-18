import { it, expect, vi } from 'vitest'
import { baseHighlight, drawBaseHighlight } from './base_highlight.js'
import { junctionFixture } from '../../test-helpers/strand_junction_fixture.js'
import { BP_W, CELL_H } from './layout.js'

it('paints only selected cells on the correct tracks, keeping skipped positions clear', () => {
  const highlight = baseHighlight({}, ['a:0:FORWARD', 'a:0:FORWARD:1', 'a:2:FORWARD', 'b:2:REVERSE', 'b:1:REVERSE'])
  const ctx = { save: vi.fn(), restore: vi.fn(), fillRect: vi.fn(), strokeRect: vi.fn() }
  const rows = new Map([['a', { fwdY: 10, revY: 25 }], ['b', { fwdY: 60, revY: 75 }]])
  drawBaseHighlight(ctx, highlight, rows, bp => 40 + BP_W * bp, 1)
  expect(ctx.fillRect.mock.calls).toEqual([
    [40, 10 - CELL_H / 2, BP_W, CELL_H],
    [40 + 2 * BP_W, 10 - CELL_H / 2, BP_W, CELL_H],
    [40 + BP_W, 75 - CELL_H / 2, 2 * BP_W, CELL_H],
  ])
})

it('keeps inserted and extension bases off the main strand and respects reversed half order', () => {
  const { design } = junctionFixture()
  const highlight = baseHighlight(design, ['__xb__:xo:0', '__ext_tail:3:FORWARD'])
  expect(highlight.ranges).toEqual([])
  expect(highlight.tickSelected(design.crossovers[0], 5)).toBe(true)
  expect(highlight.tickSelected(design.crossovers[0], 0)).toBe(false)
  expect(highlight.extensions.get('tail')).toEqual(new Set([3]))
})
