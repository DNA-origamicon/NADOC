import * as THREE from 'three'

/** Display-only axes supplied by the same analytic Bend evaluator as creation. */
export function createRevolutePreview(scene) {
  const root = new THREE.Group()
  root.name = 'revolute-preview'
  scene.add(root)
  const material = new THREE.MeshBasicMaterial({ color: 0x58a6ff, transparent: true, opacity: 0.65 })
  function clear() {
    for (const mesh of [...root.children]) { mesh.geometry.dispose(); root.remove(mesh) }
  }
  return {
    update(paths) {
      clear()
      for (const path of paths) {
        if (path.length < 2) continue
        const curve = new THREE.CatmullRomCurve3(path.map(p => new THREE.Vector3(...p)))
        root.add(new THREE.Mesh(new THREE.TubeGeometry(curve, Math.min(512, Math.max(32, path.length)), 1, 8, false), material))
      }
    },
    bounds: () => root.children.length ? new THREE.Box3().setFromObject(root) : null,
    clear,
    dispose() { clear(); material.dispose(); scene.remove(root) },
  }
}
