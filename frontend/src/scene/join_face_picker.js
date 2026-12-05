/** Join's staged cluster/face selector uses the same Hull Prism mesh as the editor. */
import * as THREE from 'three'
import { buildBundleGeometry, buildPanelSurface, buildPrismGeometry } from './joint_renderer.js'

export function createJoinFacePicker({ scene, canvas, getCamera, getState, onPick }) {
  const root = new THREE.Group(); root.name = 'join-face-selector'; scene.add(root)
  const ray = new THREE.Raycaster()
  let catalog = [], stage = 'side-cluster', selected = null, excluded = null
  const materials = [new THREE.MeshBasicMaterial({ color: 0x51bce3, side: THREE.DoubleSide, transparent: true, opacity: .13, depthWrite: false }),
    new THREE.MeshBasicMaterial({ color: 0x64d7ff, side: THREE.DoubleSide, transparent: true, opacity: .55, depthWrite: false }),
    new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, transparent: true, opacity: 0, depthWrite: false, colorWrite: false })]
  function clear() {
    for (const mesh of [...root.children]) { mesh.geometry.dispose(); root.remove(mesh) }
  }
  function configure(entries, nextStage, clusterId, excludedId) {
    clear(); catalog = entries; stage = nextStage; selected = clusterId; excluded = excludedId
    if (stage === 'review') return
    const state = getState(), hidden = new Set(state.currentDesign?.visibility_state?.hidden_cluster_ids ?? [])
    for (const c of state.currentDesign?.cluster_transforms ?? []) {
      if (hidden.has(c.id) || c.id === excluded || (selected && selected !== c.id) || !catalog.find(e => e.cluster_id === c.id)?.eligible) continue
      const shape = buildBundleGeometry(c, state.currentHelixAxes, state.currentGeometry, 4, undefined, undefined, 'SQUARE')
      if (!shape) continue
      const raw = shape.panels?.length >= 3 ? buildPanelSurface(shape.panels, shape.corners, shape.halfLen) : buildPrismGeometry(shape.corners, shape.halfLen)
      const geometry = raw.index ? raw.toNonIndexed() : raw
      if (geometry !== raw) raw.dispose()
      const mesh = new THREE.Mesh(geometry, materials)
      mesh.position.copy(shape.bundleMid); mesh.quaternion.copy(shape.rotQ)
      mesh.userData.clusterId = c.id; root.add(mesh)
      paint(mesh, null)
    }
    root.updateMatrixWorld(true)
  }
  function faceFor(mesh, normal) {
    const world = normal.clone().applyQuaternion(mesh.quaternion)
    return catalog.find(e => e.cluster_id === mesh.userData.clusterId)?.faces.find(f => world.dot(new THREE.Vector3(...f.normal)) > .98)
  }
  function paint(mesh, faceId) {
    const g = mesh.geometry, normals = g.getAttribute('normal')
    g.clearGroups()
    for (let i = 0; i < normals.count; i += 3) {
      const face = faceFor(mesh, new THREE.Vector3().fromBufferAttribute(normals, i))
      g.addGroup(i, 3, stage.endsWith('cluster') ? 2 : faceId && (faceId === '*' || face?.id === faceId) ? 1 : 0)
    }
  }
  function hit(event) {
    if (!root.children.length) return null
    const rect = canvas.getBoundingClientRect()
    ray.setFromCamera(new THREE.Vector2((event.clientX-rect.left)/rect.width*2-1, 1-(event.clientY-rect.top)/rect.height*2), getCamera())
    const intersection = ray.intersectObjects(root.children, false)[0]
    if (!intersection) return null
    const mesh = intersection.object
    // Hull panels store outward normals independently of triangle winding.
    const face = faceFor(mesh, new THREE.Vector3().fromBufferAttribute(mesh.geometry.getAttribute('normal'), intersection.face.a))
    if (stage.endsWith('cluster')) return { cluster_id: mesh.userData.clusterId, mesh, face: null }
    if (!face || face.kind !== (stage === 'side-face' ? 'side' : 'end')) return null
    return { cluster_id: mesh.userData.clusterId, mesh, face }
  }
  return {
    configure, clear,
    hover(event) {
      const value = hit(event)
      for (const mesh of root.children) paint(mesh, value?.mesh === mesh ? value.face?.id ?? '*' : null)
      canvas.style.cursor = value ? 'crosshair' : ''
      return !!value
    },
    pick(event) { const value = hit(event); if (!value) return false; onPick(value.cluster_id, value.face?.id); return true },
    dispose() { clear(); scene.remove(root); materials.forEach(m => m.dispose()) },
  }
}
