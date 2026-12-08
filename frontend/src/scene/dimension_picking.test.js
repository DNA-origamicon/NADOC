import { expect, it, vi } from 'vitest'
import { dimensionLayout } from './dimension_layout.js'
import { bindDimensionPicking, pickDimension } from './dimension_picking.js'

it('picks enlarged labels, rails and leaders with a bounded pixel tolerance', () => {
  const rows = dimensionLayout([{id:'a', distance:10, a:{x:200,y:300}, b:{x:400,y:300}}], 800,600,2)
  const row = rows[0]
  expect(pickDimension(rows,{x:row.label.x+100,y:row.label.y})).toBe('a')
  expect(pickDimension(rows,{x:row.railA,y:row.railY+3})).toBe('a')
  expect(pickDimension(rows,{x:200,y:280})).toBe('a')
  expect(pickDimension(rows,{x:10,y:10})).toBeNull()
  expect(pickDimension([],{x:300,y:300})).toBeNull()
})

it('selects on clicks, leaves pan/modifier gestures alone, and removes listeners', () => {
  const canvas = document.createElement('canvas'), select = vi.fn(), bubble = vi.fn()
  const dispose = bindDimensionPicking(canvas, () => 'a', select)
  canvas.addEventListener('pointerdown', bubble)
  const fire = (type, options = {}) => canvas.dispatchEvent(new MouseEvent(type,{bubbles:true,cancelable:true,clientX:20,clientY:20,...options}))
  fire('pointerdown'); fire('pointerup')
  expect(select).toHaveBeenCalledWith('a'); expect(bubble).not.toHaveBeenCalled()
  select.mockClear()
  fire('pointerdown',{button:1}); fire('pointerup',{button:1})
  fire('pointerdown',{ctrlKey:true}); fire('pointerup',{ctrlKey:true})
  expect(bubble).toHaveBeenCalledTimes(2); expect(select).not.toHaveBeenCalled()
  fire('pointerdown'); fire('pointermove',{clientX:80}); fire('pointerup')
  expect(select).not.toHaveBeenCalled()
  dispose(); fire('pointerdown'); fire('pointerup')
  expect(bubble).toHaveBeenCalledTimes(3); expect(select).not.toHaveBeenCalled()
})
