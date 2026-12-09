import { expect, it } from 'vitest'
import { dimensionLayout, DIMENSION_LABEL_HEIGHT } from './dimension_layout.js'

it('stacks larger true distances above smaller ones without label/rail overlap', () => {
  const rows = dimensionLayout([2, 20, 5].map(distance => ({ id: String(distance), distance,
    a: { x: 300, y: 300 }, b: { x: 300, y: 300 } })), 800, 600)
  expect(rows.map(r => r.distance)).toEqual([20, 5, 2])
  for (let i = 1; i < rows.length; i++) {
    expect(rows[i].label.y - DIMENSION_LABEL_HEIGHT / 2).toBeGreaterThan(rows[i-1].railY + 4)
  }
  expect(rows.every(r => Math.abs(r.railB - r.railA) >= 112)).toBe(true)
})

it('keeps anchors intact, responds to camera projections, without pinning labels to the viewport', () => {
  const item = { id: 'a', distance: 10, a: { x: -100, y: 10 }, b: { x: -50, y: 20 } }
  const [row] = dimensionLayout([item], 800, 600)
  expect(row.a).toEqual(item.a)
  expect(row.b).toEqual(item.b)
  expect(row.label.x).toBe(-75)
  expect(row.label.y).toBe(-38)
  const [moved] = dimensionLayout([{ ...item, a: { x: 400, y: 400 }, b: { x: 500, y: 400 } }], 800, 600)
  expect(moved.label).toEqual({ x: 450, y: 352 })
  expect(dimensionLayout([], 800, 600)).toEqual([])
})


it('translates every rail and label exactly with a pan, even across viewport edges', () => {
  const items = [2, 20, 5].map(distance => ({ id: String(distance), distance,
    a: { x: 300, y: 300 }, b: { x: 500, y: 320 } }))
  const before = dimensionLayout(items, 800, 600)
  for (const [dx, dy] of [[-600, -500], [900, 700], [20, -5]]) {
    const after = dimensionLayout(items.map(item => ({ ...item,
      a: { x: item.a.x + dx, y: item.a.y + dy }, b: { x: item.b.x + dx, y: item.b.y + dy } })), 800, 600)
    after.forEach((row, i) => {
      expect(row.label.x - before[i].label.x).toBe(dx)
      expect(row.label.y - before[i].label.y).toBe(dy)
      expect(row.railY - before[i].railY).toBe(dy)
      expect(row.railA - before[i].railA).toBe(dx)
      expect(row.railB - before[i].railB).toBe(dx)
    })
  }
})

it('reserves larger lanes and label bounds when text is enlarged', () => {
  const items = [10,20].map(distance=>({id:String(distance),distance,a:{x:100,y:300},b:{x:400,y:300}}))
  const rows = dimensionLayout(items,800,600,2)
  expect(rows[0].labelWidth).toBe(224)
  expect(rows[0].labelHeight).toBe(56)
  expect(rows[1].label.y-28).toBeGreaterThan(rows[0].railY+4)
})
