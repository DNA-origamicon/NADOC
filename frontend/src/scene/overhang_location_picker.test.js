import { describe, it, expect, vi } from 'vitest'
import * as THREE from 'three'
import { nearestLocationArrow, initOverhangLocationPicker } from './overhang_location_picker.js'

const rect = { left: 20, top: 30, width: 200, height: 200 }
function fixture() {
  const camera = new THREE.OrthographicCamera(-5, 5, 5, -5, 0.1, 100)
  camera.position.z = 10
  camera.updateMatrixWorld()
  const group = new THREE.Group()
  const entry = x => {
    const arrow = new THREE.ArrowHelper(new THREE.Vector3(0, 1, 0), new THREE.Vector3(x, 0, 0), 2)
    group.add(arrow)
    return { arrow, length: 2 }
  }
  return { camera, group, entries: [entry(0), entry(2)] }
}

describe('nearest location arrow', () => {
  it('picks the nearest shaft or tip in CSS pixels, inside a bounded radius', () => {
    const { camera, entries } = fixture()
    expect(nearestLocationArrow(entries, camera, rect, 132, 110)).toBe(entries[0])
    expect(nearestLocationArrow(entries, camera, rect, 154, 110)).toBe(entries[1])
    expect(nearestLocationArrow(entries, camera, rect, 120, 78)).toBe(entries[0])
    expect(nearestLocationArrow(entries, camera, rect, 140, 110)).toBeNull()
  })
  it('uses assembly parent transforms and rejects hidden or clipped arrows', () => {
    const { camera, group, entries } = fixture()
    group.position.x = 1
    expect(nearestLocationArrow(entries, camera, rect, 140, 110)).toBe(entries[0])
    group.visible = false
    expect(nearestLocationArrow(entries, camera, rect, 140, 110)).toBeNull()
    group.visible = true
    group.position.z = 11
    expect(nearestLocationArrow(entries, camera, rect, 140, 110)).toBeNull()
  })
})

function pointer(canvas, type, x, y, buttons = 0) {
  canvas.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true,
    clientX: x, clientY: y, button: 2, buttons }))
}

it('highlights and prioritizes the same nearest target; misses and disabled tools fall through', () => {
  const canvas = document.createElement('canvas')
  const target = {}, onPick = vi.fn(), fallback = vi.fn(), setHovered = vi.fn()
  let enabled = true
  const locations = { setHovered, nearestAt: vi.fn(x => enabled && x < 18 ? target : null) }
  canvas.addEventListener('contextmenu', fallback)
  const picker = initOverhangLocationPicker({ canvas, getCamera: () => null, locations, onPick })
  pointer(canvas, 'pointermove', 10, 5)
  expect(setHovered).toHaveBeenLastCalledWith(target)
  pointer(canvas, 'contextmenu', 10, 5)
  expect(onPick).toHaveBeenCalledWith(target, 10, 5)
  expect(fallback).not.toHaveBeenCalled()
  pointer(canvas, 'pointerleave', 10, 5)
  expect(setHovered).toHaveBeenLastCalledWith(null)
  pointer(canvas, 'contextmenu', 30, 5)
  expect(fallback).toHaveBeenCalledTimes(1)
  enabled = false
  pointer(canvas, 'contextmenu', 10, 5)
  expect(fallback).toHaveBeenCalledTimes(2)
  expect(onPick).toHaveBeenCalledTimes(1)
  picker.dispose()
})

it('defers Linux press-time menus and never consumes a right-drag pan', async () => {
  const canvas = document.createElement('canvas')
  document.body.append(canvas)
  const onPick = vi.fn()
  const picker = initOverhangLocationPicker({ canvas, getCamera: () => null, onPick,
    locations: { nearestAt: () => ({}), setHovered: vi.fn() } })
  pointer(canvas, 'pointerdown', 10, 10, 2)
  pointer(canvas, 'contextmenu', 10, 10, 2)
  expect(onPick).not.toHaveBeenCalled()
  pointer(canvas, 'pointerup', 10, 10)
  await Promise.resolve()
  expect(onPick).toHaveBeenCalledTimes(1)
  pointer(canvas, 'pointerdown', 10, 10, 2)
  pointer(canvas, 'contextmenu', 10, 10, 2)
  pointer(canvas, 'pointermove', 30, 10, 2)
  pointer(canvas, 'pointerup', 10, 10)
  await Promise.resolve()
  expect(onPick).toHaveBeenCalledTimes(1)
  picker.dispose(); canvas.remove()
})
