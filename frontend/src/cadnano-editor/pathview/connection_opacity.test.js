import { expect, it, vi } from 'vitest'
import { ROW_H } from './layout.js'
import { strokeConnection } from './connection_opacity.js'

function canvas(color = '#123456') {
  const gradient = { addColorStop: vi.fn() }
  const ctx = { strokeStyle: color, stroke: vi.fn(), createLinearGradient: vi.fn(() => gradient) }
  return { ctx, gradient }
}

it('fades along the endpoint axis over one rail spacing on both sides', () => {
  const { ctx, gradient } = canvas()
  const ticks = strokeConnection(ctx, 120, 160, 0, 0, 0.2)
  expect(ctx.createLinearGradient).toHaveBeenCalledWith(120, 160, 0, 0)
  expect(gradient.addColorStop.mock.calls).toEqual([
    [0, '#123456'], [ROW_H / 200, '#12345633'], [1 - ROW_H / 200, '#12345633'], [1, '#123456'],
  ])
  expect(ticks).toBe(gradient)
  expect(ctx.strokeStyle).toBe('#123456')
  expect(ctx.stroke).toHaveBeenCalledOnce()
})

it('leaves short, selected and full-opacity connections untouched', () => {
  const { ctx } = canvas()
  strokeConnection(ctx, 0, 0, 0, ROW_H + 12, 0.1)
  strokeConnection(ctx, 0, 0, 400, 0, 1)
  strokeConnection(ctx, 0, 0, 400, 0, 0.1, true)
  expect(ctx.createLinearGradient).not.toHaveBeenCalled()
  expect(ctx.stroke).toHaveBeenCalledTimes(3)
})
