import { expect, it, vi } from 'vitest'
import { createBracePlacement } from './brace_placement.js'

const packet = {
  field: 'lateral_layer',
  lanes: [
    { offset: -0.5, span: 2, width: 2, ranges: [[24, 80], [88, 136]] },
    { offset: 0.5, span: 2, width: 2, ranges: [[24, 136]] },
  ],
}

it('snaps across cut gaps, preserves the other end and limits motion at both boundaries', async () => {
  const el = document.createElement('fieldset')
  const move = vi.fn()
  const tool = createBracePlacement(el, async () => packet, move)
  await tool.open(1, { attachment_bp: 80 }, 24, 136, -0.5)
  const svg = el.querySelector('svg')
  const key = key => svg.dispatchEvent(new KeyboardEvent('keydown', { key }))
  key('ArrowRight')
  expect(move).toHaveBeenLastCalledWith(1, 88, 'lateral_layer', -0.5)
  key('ArrowLeft')
  key('ArrowUp')
  expect(move).toHaveBeenLastCalledWith(1, 80, 'lateral_layer', 0.5)
  tool.sync(1, 136)
  key('ArrowRight')
  key('ArrowUp')
  expect(move).toHaveBeenCalledTimes(3)
  tool.sync(1, 24)
  key('ArrowLeft')
  expect(move).toHaveBeenCalledTimes(3)
  el.querySelector('select').value = ''
  el.querySelector('select').dispatchEvent(new Event('change'))
  expect(move).toHaveBeenLastCalledWith(1, 24, 'lateral_layer', null)
})

it('ignores late lane lists after switching faces or closing', async () => {
  const el = document.createElement('fieldset')
  let finish
  const tool = createBracePlacement(el, i => i ? packet : new Promise(resolve => { finish = resolve }), vi.fn())
  const pending = tool.open(0, { attachment_bp: 100 }, 24, 136)
  await tool.open(1, { attachment_bp: 70 }, 24, 136)
  finish(packet)
  await pending
  expect(el.querySelector('output').textContent).toContain('70 bp')
  tool.close()
  expect(el.hidden).toBe(true)
})
