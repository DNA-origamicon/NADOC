import * as THREE from 'three'
import { deferrableContextMenu } from './right_click_menu.js'

export const LOCATION_PICK_RADIUS_PX = 18

/** Closest visible projected arrow segment, measured in CSS pixels. */
export function nearestLocationArrow(entries, camera, rect, x, y, radius = LOCATION_PICK_RADIUS_PX) {
  if (!camera || !rect.width || !rect.height) return null
  camera.updateMatrixWorld()
  const start = new THREE.Vector3(), end = new THREE.Vector3()
  let best = null, distance = radius * radius, depth = Infinity
  for (const entry of entries) {
    const arrow = entry.arrow
    let visible = true
    for (let node = arrow; node; node = node.parent) visible &&= node.visible
    if (!visible) continue
    arrow.updateWorldMatrix(true, false)
    start.set(0, 0, 0).applyMatrix4(arrow.matrixWorld).project(camera)
    end.set(0, entry.length, 0).applyMatrix4(arrow.matrixWorld).project(camera)
    // Do not select arrows behind the camera or outside the clipping planes.
    if (start.z < -1 || start.z > 1 || end.z < -1 || end.z > 1) continue
    const ax = rect.left + (start.x + 1) * rect.width / 2
    const ay = rect.top + (1 - start.y) * rect.height / 2
    const dx = (end.x - start.x) * rect.width / 2
    const dy = (start.y - end.y) * rect.height / 2
    const lengthSq = dx * dx + dy * dy
    const t = lengthSq ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / lengthSq)) : 0
    const d = (x - ax - t * dx) ** 2 + (y - ay - t * dy) ** 2
    const z = start.z + t * (end.z - start.z)
    if (d < distance || (d === distance && z < depth)) {
      best = entry; distance = d; depth = z
    }
  }
  return best
}

/** Shared part/assembly priority routing, behind the existing right-drag gate. */
export function initOverhangLocationPicker({ canvas, getCamera, locations, onPick, controls }) {
  let pointer = null
  function update() {
    const entry = pointer && locations.nearestAt(pointer.x, pointer.y, getCamera(), canvas)
    locations.setHovered(entry || null)
  }
  function move(event) {
    if (event.buttons) { leave(); return }
    pointer = { x: event.clientX, y: event.clientY }
    update()
  }
  function leave() { pointer = null; locations.setHovered(null) }
  const context = deferrableContextMenu(canvas, event => {
    const entry = locations.nearestAt(event.clientX, event.clientY, getCamera(), canvas)
    if (!entry) return
    locations.setHovered(entry)
    event.stopImmediatePropagation()
    onPick(entry, event.clientX, event.clientY)
  })
  canvas.addEventListener('pointermove', move)
  canvas.addEventListener('pointerleave', leave)
  canvas.addEventListener('pointercancel', leave)
  canvas.addEventListener('contextmenu', context, true)
  controls?.addEventListener('change', update)
  return { dispose() {
    leave()
    canvas.removeEventListener('pointermove', move)
    canvas.removeEventListener('pointerleave', leave)
    canvas.removeEventListener('pointercancel', leave)
    canvas.removeEventListener('contextmenu', context, true)
    controls?.removeEventListener('change', update)
  } }
}
