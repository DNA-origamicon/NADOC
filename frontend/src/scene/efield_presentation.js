import * as THREE from 'three'
import { shouldTearDownDisplays } from '../ui/display_tab_policy.js'

// An orthographically projected arrow with optional extruded sides. SVG keeps the
// viewport annotation crisp at any pixel density without another WebGL context.
const SHAPE = [[-12, -48], [12, -48], [12, 12], [30, 12], [0, 52], [-30, 12], [-12, 12]]
const UP = new THREE.Vector3(0, 1, 0)
export function arrowFaces(dir, camera, thick) {
  const direction = new THREE.Vector3(...dir).normalize()
  if (camera) direction.applyQuaternion(camera.getWorldQuaternion(new THREE.Quaternion()).invert())
  const rotation = new THREE.Quaternion().setFromUnitVectors(UP, direction)
  const depth = thick ? 12 : 0
  const layers = [-depth / 2, depth / 2].map(z => SHAPE.map(([x, y]) => new THREE.Vector3(x, y, z).applyQuaternion(rotation)))
  const faces = [{ vertices: layers[1], side: false }]
  if (thick) {
    // Both caps need outward winding; the rear cap faces -Z before rotation.
    faces.push({ vertices: layers[0].toReversed(), side: false })
    for (let i = 0; i < SHAPE.length; i++) {
      const j = (i + 1) % SHAPE.length
      faces.push({ vertices: [layers[0][i], layers[0][j], layers[1][j], layers[1][i]], side: true })
    }
  }
  if (!thick) return faces
  // The viewer looks along -Z. Rear/edge-on surfaces must not contribute strokes:
  // painting their edges creates false seams even when their fill is covered.
  const visible = faces.filter(({ vertices: v }) => {
    const normal = new THREE.Vector3().subVectors(v[1], v[0])
      .cross(new THREE.Vector3().subVectors(v[2], v[0])).normalize()
    return normal.z > 1e-8
  })
  const meanDepth = face => face.vertices.reduce((sum, v) => sum + v.z, 0) / face.vertices.length
  // For this straight extrusion the visible cap covers the side walls wherever
  // they overlap in projection. Its centroid can nevertheless be farther away
  // than a side's centroid, so a global average-depth sort is incorrect.
  return visible.sort((a, b) => Number(!a.side) - Number(!b.side) || meanDepth(a) - meanDepth(b))
}

/** Screen-fixed presentation overlay. No pointer handlers or simulation writes. */
export function initEfieldPresentation({ canvas, getCamera, addFrameCallback, removeFrameCallback, target = window }) {
  const overlay = document.createElement('div')
  overlay.className = 'efield-presentation-overlay'
  overlay.style.cssText = 'position:absolute;right:24px;top:24px;width:190px;pointer-events:none;z-index:5;text-align:center'
  overlay.innerHTML = '<svg viewBox="-70 -70 140 140" width="190" height="190" aria-label="E-field direction arrow" role="img"></svg><div style="font:600 16px sans-serif;color:#ffdf00;text-shadow:0 1px 3px #000,0 0 3px #000">E-field direction</div>'
  overlay.hidden = true
  canvas.parentElement.appendChild(overlay)
  const svg = overlay.querySelector('svg')
  const fields = new Map()
  let engine = 'oxdna', allowed = true, lastMarkup = ''
  function sync() {
    const field = fields.get(engine)
    overlay.hidden = !allowed || !field?.visible
    if (overlay.hidden) return
    const sideColor = `#${new THREE.Color(field.color).multiplyScalar(0.55).getHexString()}`
    const markup = arrowFaces(field.dir, getCamera?.(), field.style === 'thick').map(({ vertices, side }) =>
      `<polygon points="${vertices.map(v => `${v.x.toFixed(2)},${(-v.y).toFixed(2)}`).join(' ')}" fill="${side ? sideColor : field.color}" stroke="${field.outline}" stroke-width="1.5" stroke-linejoin="round"/>`).join('')
    if (markup !== lastMarkup) { svg.innerHTML = markup; lastMarkup = markup }
    overlay.lastElementChild.style.color = field.color
  }
  function onField({ detail }) { fields.set(detail.engine, detail); sync() }
  function onEngine({ detail }) { engine = detail.engine; sync() }
  function onTab({ detail }) {
    if (detail?.navigationOnly) return
    allowed = !shouldTearDownDisplays(detail?.activeTab)
    sync()
  }
  target.addEventListener('nadoc:efield-presentation', onField)
  target.addEventListener('nadoc:simulation-engine', onEngine)
  target.addEventListener('nadoc:left-tab-change', onTab)
  addFrameCallback?.(sync)
  return { dispose() {
    target.removeEventListener('nadoc:efield-presentation', onField)
    target.removeEventListener('nadoc:simulation-engine', onEngine)
    target.removeEventListener('nadoc:left-tab-change', onTab)
    removeFrameCallback?.(sync)
    overlay.remove()
  } }
}
