import { it, expect } from 'vitest'
import { MOUSE, PerspectiveCamera, Vector3 } from 'three'
import { makeMultiscaleControls } from './multiscale_controls.js'
import { attachMouseBindings } from '../viewer/mouse_bindings.js'

it('keeps an idle oblique camera exactly stable while correcting a changed pan basis', () => {
  const canvas = document.createElement('canvas'), camera = new PerspectiveCamera(35, 1912 / 1185, .1, 2000)
  camera.position.set(-17.53329604780619, 15.150513425916278, 3.3223355484898054)
  camera.up.set(.042066950499517426, .9958614522516052, .08056264391760905)
  const controls = makeMultiscaleControls(camera, canvas,
    new Vector3(-3.1369699771874773, 13.659682618594967, 14.233737581816875), () => new Float64Array())
  try {
    for (let pose = 0; pose < 2; pose++) {
      if (pose) camera.position.x += 2
      controls.update(); camera.updateMatrixWorld()
      const matrix = camera.matrixWorld.clone()
      expect(Math.abs(camera.up.dot(camera.position.clone().sub(controls.target).normalize()))).toBeLessThan(1e-12)
      for (let i = 0; i < 120; i++) {
        controls.update(); camera.updateMatrixWorld()
        expect(camera.matrixWorld.equals(matrix)).toBe(true)
      }
    }
  } finally { controls.dispose() }
})

function navigate(distance, remapped) {
  const canvas = document.createElement('canvas')
  canvas.setPointerCapture = () => {}; canvas.releasePointerCapture = () => {}
  canvas.getBoundingClientRect = () => ({ left: 0, top: 0, width: 200, height: 200 })
  Object.defineProperties(canvas, { clientWidth: { value: 200 }, clientHeight: { value: 200 } })
  const camera = new PerspectiveCamera(55, 1, .1, 2000)
  camera.position.set(distance, 0, 5); camera.lookAt(0, 0, 5); camera.updateMatrixWorld()
  const controls = makeMultiscaleControls(camera, canvas, new Vector3(0, 0, 5),
    () => new Float64Array([0, 0, 0, 0, 0, 10]))
  // Stock Trackball bindings used before the remap: right = PAN, middle = DOLLY.
  controls.mouseButtons.RIGHT = MOUSE.PAN
  const detach = remapped ? attachMouseBindings(canvas, () => controls) : () => {}
  const beforePan = camera.position.clone()
  for (const [type, x] of [['pointerdown', 50], ['pointermove', 90], ['pointerup', 90]]) {
    const e = new MouseEvent(type, { button: remapped ? 1 : 2, clientX: x, clientY: 50 })
    Object.defineProperties(e, { pointerId: { value: 1 }, pointerType: { value: 'mouse' } })
    canvas.dispatchEvent(e); controls.update(); camera.updateMatrixWorld()
  }
  const afterPan = camera.position.clone(), beforeWheel = camera.position.clone()
  canvas.dispatchEvent(new WheelEvent('wheel', { deltaY: -100, clientX: 100, clientY: 100, cancelable: true }))
  controls.update()
  const afterWheel = camera.position.clone()
  detach(); controls.dispose()
  return { afterPan, afterWheel, panDistance: beforePan.distanceTo(afterPan), wheelDistance: beforeWheel.distanceTo(afterWheel) }
}

it.each([.5, 5, 50])('preserves old pan and wheel movement after remapping at distance %s', distance => {
  const old = navigate(distance, false), current = navigate(distance, true)
  expect(current.afterPan.distanceTo(old.afterPan)).toBeLessThan(1e-10)
  expect(current.afterWheel.distanceTo(old.afterWheel)).toBeLessThan(1e-10)
  expect(current.panDistance).toBeGreaterThan(0)
  expect(current.wheelDistance).toBeGreaterThan(0)
})

it('documents the existing local-scale slowdown near a helix independently of bindings', () => {
  const near = navigate(.5, true), far = navigate(50, true)
  expect(far.panDistance / near.panDistance).toBeGreaterThan(30)
  expect(far.wheelDistance / near.wheelDistance).toBeGreaterThan(30)
})

it('orbits and zooms identically with a hidden arm and with that arm absent', async () => {
  const { navigationDesign } = await import('./reference_navigation.js')
  const { makeSegmentCache } = await import('./multiscale_nav.js')
  const core = { id: 'core', bp_start: 0, length_bp: 10,
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 9 } }
  const arm = { ...core, id: 'arm', axis_start: { x: 49, y: 0, z: 0 }, axis_end: { x: 49, y: 0, z: 999 }, length_bp: 1000 }
  const state = { currentDesign: { helices: [core, arm] }, currentGeometry: [
    ...Array.from({ length: 10 }, (_, bp_index) => ({ helix_id: 'core', bp_index, direction: 'FORWARD' })),
    { helix_id: 'arm', bp_index: 0, direction: 'FORWARD' },
  ] }
  const run = design => {
    const canvas = document.createElement('canvas')
    canvas.setPointerCapture = () => {}; canvas.releasePointerCapture = () => {}
    canvas.getBoundingClientRect = () => ({ left: 0, top: 0, width: 200, height: 200 })
    Object.defineProperties(canvas, { clientWidth: { value: 200 }, clientHeight: { value: 200 } })
    const camera = new PerspectiveCamera(55, 1, .1, 2000)
    camera.position.set(50, 0, 5); camera.lookAt(0, 0, 5); camera.updateMatrixWorld()
    const controls = makeMultiscaleControls(camera, canvas, new Vector3(0, 0, 5), makeSegmentCache(() => design))
    const scale = controls.probeNavScale().scale
    for (const [type, x] of [['pointerdown', 50], ['pointermove', 90], ['pointerup', 90]]) {
      const event = new MouseEvent(type, { button: 0, clientX: x, clientY: 50 })
      Object.defineProperties(event, { pointerId: { value: 1 }, pointerType: { value: 'mouse' } })
      canvas.dispatchEvent(event); controls.update(); camera.updateMatrixWorld()
    }
    canvas.dispatchEvent(new WheelEvent('wheel', { deltaY: -100, clientX: 100, clientY: 100, cancelable: true }))
    controls.update()
    const result = { scale, position: camera.position.toArray(), target: controls.target.toArray() }
    controls.dispose()
    return result
  }
  const expected = run({ helices: [core] })
  expect(run(state.currentDesign)).not.toEqual(expected)
  expect(run(navigationDesign(state, new Set(['arm:0:FORWARD'])))).toEqual(expected)
})

it('scales a quarter-width drag from the displayed needle in saved Pose 1', async () => {
  const { navigationDesign } = await import('./reference_navigation.js')
  const { makeSegmentCache } = await import('./multiscale_nav.js')
  const canvas = document.createElement('canvas')
  canvas.setPointerCapture = () => {}; canvas.releasePointerCapture = () => {}
  canvas.getBoundingClientRect = () => ({ left: 0, top: 0, width: 1200, height: 600 })
  const camera = new PerspectiveCamera(55, 2, .1, 2000)
  camera.position.set(-3.2979744, .2408155, 193.7244001)
  camera.up.set(.06240594, .99606529, .06292412)
  const target = new Vector3(-3.1851368, .4421332, 190.4257085)
  // A construction axis runs beside the camera. The closest displayed
  // material is the front of the shaft, approximately 170 nm away.
  const state = {
    currentDesign: { helices: [{ id: 'h', bp_start: 0, length_bp: 928,
      axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 310 } }] },
    currentHelixAxes: { h: { start: [-3.375, 1.125, -24.215], end: [-3.375, 1.125, 24.215] } },
  }
  const controls = makeMultiscaleControls(camera, canvas, target, makeSegmentCache(() => navigationDesign(state)))
  controls.mouseButtons.MIDDLE = MOUSE.PAN
  try {
    const before = camera.position.clone()
    const forward = camera.getWorldDirection(new Vector3())
    for (const [type, x] of [['pointerdown', 400], ['pointermove', 700], ['pointerup', 700]]) {
      const event = new MouseEvent(type, { button: 1, clientX: x, clientY: 300 })
      Object.defineProperties(event, { pointerId: { value: 1 }, pointerType: { value: 'mouse' } })
      canvas.dispatchEvent(event); controls.update()
    }
    expect(camera.position.distanceTo(before)).toBeCloseTo(33.902, 2)
    expect(camera.position.clone().sub(before).dot(forward)).toBeCloseTo(0, 10)
  } finally { controls.dispose() }
})
