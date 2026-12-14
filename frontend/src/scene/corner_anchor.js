import { Vector3 } from 'three'
import { clampRect, leaderPoints, MARGIN } from './annotation_layout.js'
import './annotation_overlay.css'

// A temporary viewport annotation. The pivot need not coincide with a base,
// so it is projected directly from the guide and never saved as a design target.
export function createCornerAnchor({ canvas, getRenderCamera, addFrameCallback, removeFrameCallback, labelText, avoid }) {
  const layer = document.createElement('div')
  layer.className = 'nadoc-anno-layer corner-anchor'
  layer.innerHTML = `
    <svg class="nadoc-anno-leaders" stroke="#ffe082" aria-hidden="true">
      <polyline/>
      <circle r="7" style="fill:#0d1117"/>
      <circle r="2" style="fill:#ffe082" stroke="none"/>
    </svg>
    <div class="nadoc-anno nadoc-anno--rounded" style="--anno-color:#ffe082">
      <div class="nadoc-anno__box"></div>
    </div>`
  if (labelText) layer.classList.add('join-pivot')
  const label = layer.querySelector('.nadoc-anno')
  const line = layer.querySelector('polyline'), rings = layer.querySelectorAll('circle')
  const pivot = new Vector3(), center = new Vector3(), point = new Vector3(), middle = new Vector3()
  let active = false, previous = ''

  function update() {
    const camera = getRenderCamera()
    camera.updateMatrixWorld()
    point.copy(pivot).project(camera)
    const visible = Math.max(Math.abs(point.x), Math.abs(point.y), Math.abs(point.z)) <= 1
    if (layer.hidden === visible) layer.hidden = !visible
    if (!visible) return
    middle.copy(center).project(camera)
    const width = layer.clientWidth, height = layer.clientHeight
    const x = (1 + point.x) * width / 2, y = (1 - point.y) * height / 2
    const w = label.offsetWidth, h = label.offsetHeight
    // Lead away from the bundle, flipping at the viewport edges.
    const obstacle = avoid?.()?.getBoundingClientRect()
    const edge = obstacle?.width ? obstacle.right - layer.getBoundingClientRect().left : 0
    const left = x >= edge + w + 60 + MARGIN && (point.x < middle.x || width - x < w + 60 + MARGIN)
    const up = y >= h + 48 + MARGIN && (point.y >= middle.y || height - y < h + 48 + MARGIN)
    const rect = clampRect({ x: left ? x - 60 - w : x + 60, y: up ? y - 48 - h : y + 48, w, h }, { width, height })
    const points = leaderPoints('elbow', rect, { x, y }).map(p => `${p.x},${p.y}`).join(' ')
    if (previous === points) return
    previous = points
    label.style.transform = `translate(${rect.x}px, ${rect.y}px)`
    line.setAttribute('points', points)
    for (const ring of rings) {
      ring.setAttribute('cx', x)
      ring.setAttribute('cy', y)
    }
  }

  function show(guide, bp) {
    pivot.fromArray(guide.anchor_nm ?? guide.center_nm)
    center.fromArray(guide.center_nm)
    layer.classList.toggle('join-direction-error', !!guide.directionError)
    label.firstElementChild.textContent = guide.directionError ? '5′–5′ / 3′–3′' : labelText ? labelText(bp, guide) : `Miter anchor · ${bp} bp`
    if (!active) {
      canvas.parentElement.append(layer)
      addFrameCallback(update)
      active = true
    }
    update()
  }

  function clear() {
    if (!active) return
    removeFrameCallback(update)
    layer.remove()
    active = false
  }
  return { show, clear }
}
