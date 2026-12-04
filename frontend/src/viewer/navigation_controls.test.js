import { expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { makeViewportControls, applyNavigationPreferences, attachNavigationGestures } from './navigation_controls.js'

it('shares speed preferences, Shift acceleration, lens-aware pan and modified right-drag bindings', () => {
  const element = document.createElement('div'); document.body.append(element)
  const camera = new THREE.PerspectiveCamera(55); camera.position.z = 20
  let controls
  const preferences = { panSpeed: 2, zoomSpeed: 3, rotateSpeed: 4, zoomToCursor: false }
  const detach = attachNavigationGestures(element, () => controls, camera, () => preferences)
  controls = makeViewportControls(camera, element, new THREE.Vector3(), 'trackball')
  applyNavigationPreferences(controls, preferences)
  expect(controls.rotateSpeed).toBe(12)
  expect(controls.zoomSpeed).toBeCloseTo(3.6)
  expect(controls.panSpeed).toBeCloseTo(1.6)
  expect(controls.zoomToCursor).toBe(false)
  // No live gesture is needed to verify the shared capture-phase modifier policy.
  controls.enabled = false
  element.dispatchEvent(new MouseEvent('pointerdown', { button: 2, ctrlKey: true }))
  expect(controls.mouseButtons.RIGHT).toBe(THREE.MOUSE.PAN)
  element.dispatchEvent(new MouseEvent('pointerdown', { button: 2 }))
  expect(controls.mouseButtons.RIGHT).toBe(THREE.MOUSE.ROTATE)
  element.dispatchEvent(new MouseEvent('pointermove', { shiftKey: true, buttons: 2 }))
  expect(controls.panSpeed).toBeCloseTo(6.4)
  camera.fov = 90
  element.dispatchEvent(new MouseEvent('pointermove', { buttons: 2 }))
  expect(controls.panSpeed).toBeCloseTo(1.6 / Math.tan(55 * Math.PI / 360))
  const cancel = vi.spyOn(globalThis, 'cancelAnimationFrame')
  element.dispatchEvent(new WheelEvent('wheel', { shiftKey: true, deltaY: 100 }))
  expect(controls.zoomSpeed).toBeCloseTo(14.4)
  detach(); expect(cancel).toHaveBeenCalled()
  controls.dispose(); element.remove(); cancel.mockRestore()
})
