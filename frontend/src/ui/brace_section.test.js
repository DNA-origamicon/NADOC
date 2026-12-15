import { expect, it, vi } from 'vitest'
import { Matrix4 } from 'three'
import { createBraceSection, paintedCylinders } from './brace_section.js'
import { BDNA_RISE_PER_BP, HONEYCOMB_COL_PITCH, HONEYCOMB_LATTICE_RADIUS } from '../constants.js'

it('uses the last rigid frame for partial footprints without moving the hosts', () => {
  const pose = {
    stock_matrix: new Matrix4()
      .makeRotationZ(Math.PI / 2)
      .setPosition(1, 2, 3)
      .toArray(),
    stock_bp: 100,
    cylinders: [
      [0, [4, 5, 6], [4, 5, 7]],
      [1, [0, 0, 0], [1, 1, 1]],
    ],
  }
  const square = paintedCylinders(
    pose,
    [
      [1, 0],
      [0, 0],
    ],
    'SQUARE'
  )
  expect(square.cylinders).toHaveLength(3)
  expect(square.cylinders[0]).toEqual(pose.cylinders[0])
  expect(square.cylinders[1][1]).toEqual([-1.25, 2, 3])
  expect(square.cylinders[1][2][2]).toBeCloseTo(3 + 100 * BDNA_RISE_PER_BP)
  const honey = paintedCylinders(pose, [[0, -1]], 'HONEYCOMB')
  expect(honey.cylinders[1][1][0]).toBeCloseTo(1 - HONEYCOMB_LATTICE_RADIUS)
  expect(honey.cylinders[1][1][1]).toBeCloseTo(2 - HONEYCOMB_COL_PITCH)
  expect(pose.cylinders).toHaveLength(2)
  expect(paintedCylinders(pose, [], 'SQUARE').cylinders).toEqual([pose.cylinders[0]])
})

it('uses directional boxes, toggle, paint, pan, fit and restore in the popup', () => {
  const ctx = new Proxy({}, { get: () => () => {} })
  const mock = vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(ctx)
  const el = document.createElement('fieldset')
  document.body.append(el)
  try {
    const edits = vi.fn()
    const editor = createBraceSection(el, edits)
    const q = (s) => el.querySelector(s)
    const canvas = q('canvas')
    const event = (name, x, y, button = 0) =>
      canvas.dispatchEvent(new MouseEvent('pointer' + name, { clientX: x, clientY: y, button }))
    function drag(a, b, button) {
      event('down', ...a, button)
      event('move', ...b, button)
      event('up', ...b, button)
    }
    const initial = [[0, 0]]
    editor.open(initial, { source: 0, cells: initial }, 'SQUARE')
    drag([130, 115], [130, 115])
    expect(edits).toHaveBeenLastCalledWith([])
    drag([94, 115], [166, 115])
    expect(edits).toHaveBeenLastCalledWith([
      [0, -1],
      [0, 0],
      [0, 1],
    ])
    q('[data-clear]').click()
    canvas.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab' }))
    expect(q('[data-mode=box]').getAttribute('aria-pressed')).toBe('true')
    drag([108, 95], [157, 135])
    expect(edits).toHaveBeenLastCalledWith([[0, 0]])
    drag([157, 135], [108, 95])
    expect(edits).toHaveBeenLastCalledWith([
      [0, 0],
      [0, -1],
      [0, 1],
    ])
    q('[data-restore]').click()
    expect(edits).toHaveBeenLastCalledWith(initial)
    drag([130, 115], [166, 115], 1)
    drag([166, 115], [166, 115])
    expect(edits).toHaveBeenLastCalledWith([])
    q('[data-fit]').click()
    drag([130, 115], [130, 115])
    expect(edits).toHaveBeenLastCalledWith([[0, 0]])
    canvas.dispatchEvent(new WheelEvent('wheel', { clientX: 130, clientY: 115, deltaY: -Math.log(2) / 0.002 }))
    drag([202, 115], [202, 115])
    expect(edits).toHaveBeenLastCalledWith([
      [0, 0],
      [0, 1],
    ])
    expect(initial).toEqual([[0, 0]])
  } finally {
    el.remove()
    mock.mockRestore()
  }
})
