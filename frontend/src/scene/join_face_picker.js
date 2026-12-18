/** Join's staged cluster/face selector uses the same Hull Prism mesh as the editor. */
import { braceSurfaceGeometry, braceSurfaceHit } from './brace_surface.js'
import * as THREE from 'three'
import { buildBundleGeometry, buildPanelSurface, buildPrismGeometry } from './joint_renderer.js'

export function previewJoinCluster(event, manager, catalog, design, excluded) {
  const hidden = new Set(design?.visibility_state?.hidden_cluster_ids ?? [])
  const ids = catalog.filter(c => c.eligible && c.cluster_id !== excluded && !hidden.has(c.cluster_id))
    .map(c => c.cluster_id)
  return manager?.previewToolCluster?.(event.clientX, event.clientY, ids)
}

/** The honeycomb face catalog owns its supporting prism, including 30° faces. */
export function catalogPrismGeometry({start, end}) {
  const a=start.map(p=>new THREE.Vector3(...p)), b=end.map(p=>new THREE.Vector3(...p))
  const center=a.reduce((sum,p)=>sum.add(p),new THREE.Vector3()).divideScalar(a.length)
  const axis=b[0].clone().sub(a[0]).normalize(), positions=[], normals=[]
  const triangle=(p,q,r,n)=>{ positions.push(...p,...q,...r); for(let i=0;i<3;i++) normals.push(...n) }
  for(let i=0;i<a.length;i++) {
    const j=(i+1)%a.length, normal=new THREE.Vector3().crossVectors(a[j].clone().sub(a[i]),axis).normalize()
    if(normal.dot(a[i].clone().sub(center))<0) normal.negate()
    triangle(a[i],a[j],b[j],normal); triangle(a[i],b[j],b[i],normal)
  }
  for(let i=1;i<a.length-1;i++) {
    triangle(a[0],a[i],a[i+1],axis.clone().negate())
    triangle(b[0],b[i],b[i+1],axis)
  }
  const geometry=new THREE.BufferGeometry()
  geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3))
  geometry.setAttribute('normal',new THREE.Float32BufferAttribute(normals,3))
  return geometry
}

export function createJoinFacePicker({ scene, canvas, getCamera, getState, onPick, includePoint = false }) {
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
      const entry = catalog.find(e => e.cluster_id === c.id)
      if (entry.curvedBrace) {
        const mesh = new THREE.Mesh(braceSurfaceGeometry(entry.curvedBrace), materials)
        mesh.userData = { clusterId: c.id, surface: entry.curvedBrace }
        root.add(mesh)
        paint(mesh, null)
        continue
      }
      const hull = entry.selection_hull
      const shape = hull ? null : buildBundleGeometry(c, state.currentHelixAxes, state.currentGeometry, 4, undefined, undefined, 'SQUARE')
      if (!shape && !hull) continue
      const raw = hull ? catalogPrismGeometry(hull) : shape.panels?.length >= 3 ? buildPanelSurface(shape.panels, shape.corners, shape.halfLen) : buildPrismGeometry(shape.corners, shape.halfLen)
      const geometry = raw.index ? raw.toNonIndexed() : raw
      if (geometry !== raw) raw.dispose()
      const mesh = new THREE.Mesh(geometry, materials)
      if (shape) { mesh.position.copy(shape.bundleMid); mesh.quaternion.copy(shape.rotQ) }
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
      const sides = mesh.userData.surface?.sides
      const face = sides ? { id: sides[Math.floor(i / 6) % sides.length] }
        : faceFor(mesh, new THREE.Vector3().fromBufferAttribute(normals, i))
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
    if (mesh.userData.surface && stage === 'side-face') {
      const face = braceSurfaceHit(mesh.userData.surface, intersection.faceIndex, intersection.point)
      if (mesh.userData.surface.radial && !mesh.userData.surface.radial.includes(face.id)) return null
      return { cluster_id: mesh.userData.clusterId, mesh, face, point: intersection.point }
    }
    // Hull panels store outward normals independently of triangle winding.
    const face = !mesh.userData.surface && faceFor(mesh, new THREE.Vector3().fromBufferAttribute(mesh.geometry.getAttribute('normal'), intersection.face.a))
    if (stage.endsWith('cluster')) return { cluster_id: mesh.userData.clusterId, mesh, face: null }
    if (!face || face.kind !== (stage === 'side-face' ? 'side' : 'end')) return null
    return { cluster_id: mesh.userData.clusterId, mesh, face, point: intersection.point }
  }
  return {
    configure, clear,
    hover(event) {
      const value = hit(event)
      for (const mesh of root.children) paint(mesh, value?.mesh === mesh ? value.face?.id ?? '*' : null)
      canvas.style.cursor = value ? 'crosshair' : ''
      return !!value
    },
    pick(event) {
      const value = hit(event)
      if (!value) return false
      if (includePoint && value.point) onPick(value.cluster_id, value.face.id, value.point.toArray(), value.face.bp)
      else onPick(value.cluster_id, value.face?.id)
      return true
    },
    dispose() { clear(); scene.remove(root); materials.forEach(m => m.dispose()) },
  }
}
