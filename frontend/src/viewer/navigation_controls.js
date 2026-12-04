/** Shared camera navigation for the standard viewport and comparison panes. */
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { TrackballControls } from 'three/addons/controls/TrackballControls.js'
import { makeMultiscaleControls } from '../scene/multiscale_controls.js'
import { screenPlaneCameraUp } from '../scene/camera_basis.js'
import { fovPanScale } from '../scene/fov_pan.js'
import { configureMouseBindings, attachMouseBindings } from './mouse_bindings.js'

function _makeOrbitControls(camera, canvas, target) {
  const c = new OrbitControls(camera, canvas)
  configureMouseBindings(c)
  c.enableDamping = false
  c.zoomToCursor = true        // zoom toward cursor position, not just target
  c.screenSpacePanning = true  // pan moves in screen plane (better for arbitrary 3-D views)
  if (target) c.target.copy(target)
  return c
}

function _makeTrackballControls(camera, canvas, target) {
  const c = new TrackballControls(camera, canvas)
  configureMouseBindings(c)
  c.rotateSpeed = 3.0
  c.zoomSpeed   = 1.2
  c.panSpeed    = 0.8
  c.staticMoving = true
  if (target) c.target.copy(target)
  const innerUpdate = c.update.bind(c)
  c.update = () => {
    camera.up.copy(screenPlaneCameraUp(camera.position, c.target, camera.up))
    return innerUpdate()
  }
  c.update()
  return c
}

export function makeViewportControls(camera, element, target, mode = 'multiscale', getSegments) {
  const controls = mode === 'multiscale' ? makeMultiscaleControls(camera, element, target, getSegments)
    : mode === 'trackball' ? _makeTrackballControls(camera, element, target)
      : _makeOrbitControls(camera, element, target)
  configureMouseBindings(controls)
  return controls
}

export function applyNavigationPreferences(controls, values) {
  const trackball = controls instanceof TrackballControls
  controls.rotateSpeed = (trackball ? 3 : 1) * values.rotateSpeed
  controls.zoomSpeed = (trackball ? 1.2 : 1) * values.zoomSpeed
  controls.panSpeed = (trackball ? .8 : 1) * values.panSpeed
  controls.zoomToCursor = values.zoomToCursor
}

/** Shared modifier handling, including lens-normalized pan and Shift acceleration. */
export function attachNavigationGestures(element, getControls, camera, getPreferences) {
  const detach = attachMouseBindings(element, getControls)
  const frames = new Set()
  const zoom = event => {
    if (!event.shiftKey) return
    const controls = getControls(), trackball = controls instanceof TrackballControls
    controls.zoomSpeed = (trackball ? 4.8 : 4) * getPreferences().zoomSpeed
    const frame = requestAnimationFrame(() => {
      frames.delete(frame)
      controls.zoomSpeed = (trackball ? 1.2 : 1) * getPreferences().zoomSpeed
    })
    frames.add(frame)
  }
  const pan = event => {
    const controls = getControls(), trackball = controls instanceof TrackballControls
    const base = trackball ? .8 * fovPanScale(camera.fov) : 1
    controls.panSpeed = base * (event.shiftKey && event.buttons !== 0 ? 4 : 1) * getPreferences().panSpeed
  }
  element.addEventListener('wheel', zoom, { capture: true, passive: true })
  element.addEventListener('pointermove', pan, { capture: true, passive: true })
  return () => {
    detach()
    element.removeEventListener('wheel', zoom, true)
    element.removeEventListener('pointermove', pan, true)
    for (const frame of frames) cancelAnimationFrame(frame)
    frames.clear()
  }
}
