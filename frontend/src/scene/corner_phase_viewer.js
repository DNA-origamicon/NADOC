/** Independent read-only scene; does not access the design store. */
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { phasePositions, bundleContextGeometry } from '../ui/corner_phase_math.js'

export function createCornerPhaseViewer(host, onHover = () => {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: true })
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
  renderer.setClearColor(0x101923)
  renderer.domElement.tabIndex = 0
  renderer.domElement.setAttribute('aria-label', 'Corner seam geometry: drag to orbit, scroll to zoom')
  host.append(renderer.domElement)
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(40, 1, 0.01, 2000)
  const controls = new OrbitControls(camera, renderer.domElement)
  const group = new THREE.Group()
  scene.add(group)
  let points = [], hoverLabels = [], disposed = false
  function clear() {
    for (const object of [...group.children]) {
      object.geometry.dispose(); object.material.dispose(); group.remove(object)
    }
    points = []; hoverLabels = []
  }
  function geometry(xyz) {
    return new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(xyz.flat(), 3))
  }
  function lines(xyz, color, opacity = 1) {
    if (!xyz.length) return
    const object = new THREE.LineSegments(geometry(xyz), new THREE.LineBasicMaterial({ color, transparent: true, opacity, depthWrite: opacity === 1 }))
    group.add(object)
  }
  function show(transitions, fraction, ghost, options = {}) {
    clear()
    let armCount = 0
    for (const t of transitions) {
      if (options.context !== false) {
        const context = bundleContextGeometry(t.context, t.previousContext, fraction, options.radius ?? 16, t.compatible)
        for (const strand of context.strands) lines(strand.segments, strand.direction === 'FORWARD' ? 0x55d9ed : 0xffb46b, 0.8)
        lines(context.rungs, 0x95b6c7, 0.35)
        armCount += context.axes.length
        for (const axis of context.axes) {
          const start = new THREE.Vector3(...axis.start), end = new THREE.Vector3(...axis.end)
          const delta = end.clone().sub(start)
          if (delta.length() < 0.01) continue
          const cylinder = new THREE.Mesh(new THREE.CylinderGeometry(0.72, 0.72, delta.length(), 12),
            new THREE.MeshBasicMaterial({ color: 0x7ca0b4, transparent: true, opacity: 0.12, depthWrite: false }))
          cylinder.position.copy(start).add(end).multiplyScalar(0.5)
          cylinder.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), delta.normalize())
          group.add(cylinder)
        }
      }
      const xyz = phasePositions(t, fraction)
      const colors = t.next.keys.flatMap(k => new THREE.Color(k[2] === 'FORWARD' ? 0x55d9ed : 0xffb46b).toArray())
      const g = geometry(xyz)
      g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
      const object = new THREE.Points(g, new THREE.PointsMaterial({ size: 0.07, vertexColors: true }))
      group.add(object); points.push(object)
      const labels = []
      t.next.bases.forEach(b => b.atoms.forEach(i => { labels[i] = `${b.label} · ${t.next.keys[i].at(-1)}` }))
      hoverLabels.push(labels)
      lines(t.next.bonds.flatMap(([a, b]) => [xyz[a], xyz[b]]), 0xd4dce8)
      if (ghost && t.before) {
        lines(t.before.bonds.flatMap(([a, b]) => [t.before.xyz[a], t.before.xyz[b]]), 0x7b8b9f, 0.48)
        if (t.compatible) lines(t.next.bases.map(b => b.atoms.find(i => t.next.keys[i].at(-1) === "C1'")).filter(i => i != null)
          .flatMap(i => [t.before.xyz[i], t.next.xyz[i]]), 0xa7ed83, 0.7)
      }
    }
    host.dataset.contextArms = String(armCount)
    renderer.render(scene, camera)
  }
  function fit(frames, pair = 'all', options = {}) {
    const box = new THREE.Box3()
    for (const f of frames) for (const s of f.seams) {
      if (pair !== 'all' && s.labels.join('/') !== pair) continue
      for (const p of s.xyz) box.expandByPoint(new THREE.Vector3(...p))
      if (options.context !== false) for (const c of f.context || []) {
        if (!s.labels.includes(c.label)) continue
        for (const b of c.bases) if (Math.abs(b.bp - c.tip_bp) <= (options.radius ?? 16)) box.expandByPoint(new THREE.Vector3(...b.xyz))
      }
    }
    if (box.isEmpty()) return
    const center = box.getCenter(new THREE.Vector3()), radius = Math.max(1, box.getSize(new THREE.Vector3()).length() / 2)
    controls.target.copy(center)
    // Look mostly normal to the recorded bend plane so the two arms remain
    // distinguishable, and fit projected extents rather than a loose sphere.
    const direction = new THREE.Vector3(0.25, 1, 0.35).normalize()
    const right = new THREE.Vector3().crossVectors(new THREE.Vector3(0, 0, 1), direction).normalize()
    const up = new THREE.Vector3().crossVectors(direction, right).normalize()
    camera.up.set(0, 0, 1)
    let distance = 1
    const tangent = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))
    for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y]) for (const z of [box.min.z, box.max.z]) {
      const p = new THREE.Vector3(x, y, z).sub(center)
      distance = Math.max(distance, Math.abs(p.dot(up)) / tangent + p.dot(direction),
        Math.abs(p.dot(right)) / (tangent * camera.aspect) + p.dot(direction))
    }
    camera.position.copy(center).addScaledVector(direction, distance * 1.1)
    camera.near = Math.max(0.001, radius / 1000); camera.far = radius * 30
    camera.updateProjectionMatrix(); controls.update(); renderer.render(scene, camera)
  }
  function resize() {
    const width = Math.max(1, host.clientWidth), height = Math.max(1, host.clientHeight)
    renderer.setSize(width, height); camera.aspect = width / height; camera.updateProjectionMatrix()
    renderer.render(scene, camera)
  }
  const observer = new ResizeObserver(resize); observer.observe(host)
  const render = () => { if (!disposed) renderer.render(scene, camera) }
  controls.addEventListener('change', render)
  const ray = new THREE.Raycaster(); ray.params.Points.threshold = 0.1
  function hover(event) {
    const box = renderer.domElement.getBoundingClientRect()
    ray.setFromCamera(new THREE.Vector2((event.clientX - box.left) / box.width * 2 - 1, -(event.clientY - box.top) / box.height * 2 + 1), camera)
    const hit = ray.intersectObjects(points)[0]
    onHover(hit ? hoverLabels[points.indexOf(hit.object)][hit.index] : 'Hover over an atom for its base and helix label.')
  }
  renderer.domElement.addEventListener('pointermove', hover)
  resize()
  return { show, fit, dispose() {
    disposed = true; observer.disconnect(); controls.dispose(); clear()
    renderer.domElement.removeEventListener('pointermove', hover)
    renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove()
  } }
}
