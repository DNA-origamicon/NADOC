// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { createCornerPopup } from './corner_popup.js'

let popup
afterEach(() => { popup?.dispose(); document.body.replaceChildren() })
function setup() {
  const handlers = { onChange: vi.fn(), onCancel: vi.fn(), onApply: vi.fn(), onSelect: vi.fn() }
  popup = createCornerPopup(handlers)
  popup.open('standard')
  return handlers
}
function input(id, value) {
  const node = document.getElementById(`corner-${id}`)
  node.value = String(value)
  node.dispatchEvent(new Event('input', { bubbles: true }))
  return node
}

it('starts awaiting a cluster and uses the shared NADOC popup and buttons', () => {
  const handlers = setup()
  expect(document.querySelector('.tool-popup__header h2').textContent).toBe('Corner')
  expect(document.querySelector('fieldset').disabled).toBe(true)
  expect(document.querySelector('.def-btn.primary').disabled).toBe(true)
  document.querySelector('[aria-label="Close Corner"]').click()
  expect(handlers.onCancel).toHaveBeenCalledOnce()
})

it.each([['SQUARE', 8, 2.672], ['HONEYCOMB', 7, 2.338]])('links position units and increments for %s', (lattice, step, nm) => {
  const handlers = setup()
  popup.selected('Selected cluster', lattice, { positionBp: 40, angleDeg: 90, directionDeg: 0 })
  expect(document.getElementById('corner-positionBp').step).toBe(String(step))
  expect(Number(document.getElementById('corner-positionNm').step)).toBeCloseTo(nm)
  expect(document.getElementById('corner-angleDeg').step).toBe('15')
  expect(document.getElementById('corner-directionDeg').step).toBe('15')
  input('positionNm', 2.672)
  expect(handlers.onChange).toHaveBeenLastCalledWith({ positionBp: 8, angleDeg: 90, directionDeg: 0 })
  input('directionDeg', -15)
  expect(handlers.onChange).toHaveBeenLastCalledWith({ positionBp: 8, angleDeg: 90, directionDeg: 345 })
})

it('disables Apply for a stale or invalid preview and shows only reported progress', () => {
  const handlers = setup()
  popup.selected('Cluster', 'SQUARE', { positionBp: 40, angleDeg: 90, directionDeg: 0 })
  popup.ready('Full preview ready')
  expect(document.querySelector('.def-btn.primary').disabled).toBe(false)
  input('angleDeg', 180)
  expect(handlers.onChange).not.toHaveBeenCalled()
  expect(document.querySelector('.def-btn.primary').disabled).toBe(true)
  popup.ready('Obsolete result')
  expect(document.querySelector('.def-btn.primary').disabled).toBe(true)
  popup.calculating(35, 'Routing staples')
  expect(document.querySelector('progress').value).toBe(35)
  expect(document.querySelector('[role=status]').textContent).toBe('35% — Routing staples')
  popup.calculating(null, 'Preparing')
  expect(document.querySelector('progress').hasAttribute('value')).toBe(false)
  popup.error('AGENT_PROCESS_REQUIRED: junction authoring path is unavailable')
  expect(document.querySelector('progress').hidden).toBe(true)
  expect(document.querySelector('.def-btn.primary').disabled).toBe(true)
})

it.each([['HONEYCOMB', 7], ['SQUARE', 8]])('steps from an arbitrary typed position and angle for %s', (lattice, step) => {
  const handlers = setup()
  popup.selected('Cluster', lattice, { positionBp: 83, angleDeg: 85, directionDeg: 7 })
  function spin(name, up = true) {
    const node = document.getElementById(`corner-${name}`)
    if (up) node.stepUp()
    else node.stepDown()
    node.dispatchEvent(new Event('input', { bubbles: true }))
  }
  spin('positionBp')
  expect(handlers.onChange).toHaveBeenLastCalledWith({ positionBp: 83 + step, angleDeg: 85, directionDeg: 7 })
  spin('positionNm', false)
  expect(handlers.onChange).toHaveBeenLastCalledWith({ positionBp: 83, angleDeg: 85, directionDeg: 7 })
  spin('angleDeg')
  spin('directionDeg')
  expect(handlers.onChange).toHaveBeenLastCalledWith({ positionBp: 83, angleDeg: 100, directionDeg: 22 })
  input('angleDeg', 5)
  spin('angleDeg', false)
  expect(document.getElementById('corner-angleDeg').value).toBe('5')
  input('positionBp', 82)
  spin('positionBp', false)
  expect(handlers.onChange).toHaveBeenLastCalledWith({ positionBp: 82 - step, angleDeg: 5, directionDeg: 22 })
})

it('links slider, number and method without enabling a diagnostic commit', () => {
  const handlers = setup()
  popup.selected('Bundle', 'SQUARE', { positionBp: 256, angleDeg: 90, directionDeg: 0 })
  const slider = document.getElementById('corner-angle-slider')
  expect(slider.value).toBe('90')
  input('angleDeg', 75)
  expect(slider.value).toBe('75')
  input('angle-slider', 60)
  expect(document.getElementById('corner-angleDeg').value).toBe('60')
  const select = document.getElementById('corner-method')
  select.value = 'phase'
  select.dispatchEvent(new Event('change'))
  expect(slider.step).toBe('0.01')
  input('angle-slider', 105)
  expect(handlers.onChange).toHaveBeenLastCalledWith({ method: 'phase', positionBp: 256, angleDeg: 105, directionDeg: 0 })
  popup.ready('stale')
  document.querySelector('.def-btn.primary').click()
  expect(handlers.onApply).not.toHaveBeenCalled()
  select.value = 'standard'
  select.dispatchEvent(new Event('change'))
  expect(handlers.onChange).toHaveBeenLastCalledWith({ positionBp: 256, angleDeg: 105, directionDeg: 0 })
  popup.setEditing(true)
  expect(select.disabled).toBe(true)
})


it('defaults to Phase-Aware Miter, keeping the method fixed during history edits', () => {
  setup()
  popup.open()
  expect(popup.method()).toBe('phase')
  expect(document.querySelector('#corner-method option[value=standard]').textContent).toBe('Routed Corner')
  expect(document.getElementById('corner-directionDeg').step).toBe('0.01')
  expect(document.querySelector('.corner-score').hidden).toBe(true)
  popup.setEditing(true)
  popup.selected('Bundle', 'SQUARE', { positionBp: 128, angleDeg: 70, directionDeg: 0 })
  popup.guide('Full preview', '', true)
  expect(document.querySelector('.def-btn.primary').disabled).toBe(false)
  expect(document.querySelector('#corner-method').disabled).toBe(true)
  popup.setBusy(true)
  popup.hide()
  popup.setBusy(false)
  popup.setEditing(false)
  popup.open()
  expect(document.querySelector('.corner-target button').disabled).toBe(false)
  expect(document.querySelector('#corner-method').disabled).toBe(false)
})

it('updates the red zone and clamps the selected angle before previewing the new direction', () => {
  const handlers = setup()
  popup.open()
  const helices = [[0, 0], [7, 0], [0, 7], [7, 7]].map(grid_pos => ({ grid_pos, length_bp: 673 }))
  const values = { positionBp: 336, angleDeg: 160, directionDeg: 0 }
  popup.selected('Bundle', 'SQUARE', values, { helices, lattice_type: 'SQUARE' })
  const slider = document.getElementById('corner-angle-slider')
  expect(slider.max).toBe('163.24')
  input('direction-slider', 45)
  expect(slider.max).toBe('156.86')
  expect(document.getElementById('corner-angleDeg').value).toBe('156.86')
  expect(handlers.onChange).toHaveBeenLastCalledWith({ ...values, method: 'phase', angleDeg: 156.86, directionDeg: 45 })
  input('directionDeg', 21.718294)
  expect(slider.max).toBe('158.62')
  expect(handlers.onChange).toHaveBeenLastCalledWith(expect.objectContaining({ directionDeg: 21.718294 }))
  input('direction-slider', 359.99)
  expect(handlers.onChange).toHaveBeenLastCalledWith(expect.objectContaining({ directionDeg: 359.99 }))
  input('directionDeg', 360)
  expect(handlers.onChange).toHaveBeenLastCalledWith(expect.objectContaining({ directionDeg: 0 }))
  input('directionDeg', -90)
  expect(slider.max).toBe('163.24')
  expect(document.getElementById('corner-direction-slider').value).toBe('270')
  popup.selected('Grid mode', 'SQUARE', values, { helices, continuous: false })
  expect(document.getElementById('corner-direction-slider').disabled).toBe(true)
})
