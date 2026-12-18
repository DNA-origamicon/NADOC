import { it, expect, vi } from 'vitest'
import { Scene } from 'three'
import { createBraceSweep } from './brace_sweep.js'

it('opens on demand, inserts between locked faces and discards edits', () => {
  const root = document.createElement('div')
  const scene = new Scene()
  const change = vi.fn()
  const tool = createBraceSweep(root, scene, {}, change)
  const click = text => [...root.querySelectorAll('button')].find(b => b.textContent === text).click()
  tool.reset()
  tool.fitted({ chord_nm: 40, origin_nm: [1,2,3], point_rotation: [[1,0,0],[0,1,0],[0,0,1]] })
  expect(root.querySelector('fieldset').hidden).toBe(true)
  click('Modify sweep path')
  const x = root.querySelector('[aria-label="Point X (nm)"]')
  expect(x.disabled).toBe(true)
  click('+ Add point')
  expect(x.disabled).toBe(false)
  x.value = '4'
  x.dispatchEvent(new Event('input'))
  expect(tool.parameters().sweep_path[0].xyz).toEqual([4,0,20])
  click('+ Add point')
  expect(tool.parameters().sweep_path[1].xyz).toEqual([2,0,30])
  expect(root.querySelectorAll('[aria-label^="Delete point"]')).toHaveLength(2)
  click('Done')
  expect(scene.children).toHaveLength(0)
  click('Modify sweep path')
  x.value = '6'
  x.dispatchEvent(new Event('input'))
  click('Discard')
  expect(tool.parameters().sweep_path[0].xyz).toEqual([4,0,20])
  expect(change).toHaveBeenCalled()
  tool.reset()
  expect(tool.parameters()).toEqual({})
})

it('inserts a point between non-collinear fixed sections and keeps the actual end locked', () => {
  const root = document.createElement('div')
  const scene = new Scene()
  const tool = createBraceSweep(root, scene, {}, vi.fn())
  tool.reset()
  tool.fitted({ chord_nm: 13, endpoint_nm: [3,4,12], origin_nm: [0,0,0],
    point_rotation: [[1,0,0],[0,1,0],[0,0,1]], end_rotation: [[0,0,1],[0,1,0],[-1,0,0]] })
  root.querySelector('button').click()
  root.querySelector('[aria-label="Add sweep point"]').click()
  expect(tool.parameters().sweep_path[0].xyz).toEqual([1.5,2,6])
  root.querySelectorAll('[role=option]')[2].click()
  expect(root.querySelector('[aria-label="Point X (nm)"]').disabled).toBe(true)
  expect(scene.getObjectByName('sweep-point-2').position.toArray()).toEqual([3,4,12])
  tool.reset()
})
