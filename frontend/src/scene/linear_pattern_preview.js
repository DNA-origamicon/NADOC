import * as THREE from 'three'

/** Extrude-style display solids. Shared unit geometries keep large patterns light. */
export function createLinearPatternPreview(scene) {
  const root = new THREE.Group(); root.name = 'linearPatternPreview'; root.userData.displayOnly = true
  scene.add(root)
  const cylinder = new THREE.CylinderGeometry(1, 1, 1, 16, 1, true)
  const sphere = new THREE.SphereGeometry(1, 24, 16)
  const material = new THREE.MeshBasicMaterial({ color: 0x58a6ff, transparent: true, opacity: .28, depthWrite: false, side: THREE.DoubleSide })
  const solidMaterial = new THREE.MeshPhongMaterial({ color: 0x58a6ff, transparent: true, opacity: .38, depthWrite: false, shininess: 35 })
  const up = new THREE.Vector3(0, 1, 0)
  function batch(geometry, matrices, name, appearance = material) {
    let mesh = root.getObjectByName(name)
    if (!matrices.length) { mesh?.dispose(); mesh?.removeFromParent(); return }
    if (mesh && mesh.instanceMatrix.count < matrices.length) { mesh.dispose(); mesh.removeFromParent(); mesh = null }
    if (!mesh) {
      const capacity = Math.max(128, 2 ** Math.ceil(Math.log2(matrices.length)))
      mesh = new THREE.InstancedMesh(geometry, appearance, capacity)
      mesh.name = name; mesh.raycast = () => {}; root.add(mesh)
    }
    mesh.count = matrices.length
    matrices.forEach((matrix, i) => mesh.setMatrixAt(i, matrix))
    mesh.instanceMatrix.clearUpdateRanges()
    mesh.instanceMatrix.addUpdateRange(0, matrices.length * 16)
    mesh.instanceMatrix.needsUpdate = true
    mesh.computeBoundingSphere()
  }
  function clear() {
    root.children.forEach(mesh => mesh.dispose())
    root.clear()
  }
  function update({ cylinders = [], ellipsoids = [] }) {
    batch(cylinder, cylinders.map(({ start, end, radius }) => {
      const a = new THREE.Vector3(...start), b = new THREE.Vector3(...end), delta = b.clone().sub(a)
      return new THREE.Matrix4().compose(a.add(b).multiplyScalar(.5),
        new THREE.Quaternion().setFromUnitVectors(up, delta.clone().normalize()), new THREE.Vector3(radius, delta.length(), radius))
    }), 'linearPatternCylinders')
    batch(sphere, ellipsoids.map(({ center, radii, transform }) => {
      const local = new THREE.Matrix4().compose(new THREE.Vector3(...center), new THREE.Quaternion(), new THREE.Vector3(...radii))
      return new THREE.Matrix4().fromArray(transform.flat()).transpose().multiply(local)
    }), 'linearPatternEllipsoids', solidMaterial)
  }
  return { update, clear, dispose: () => { clear(); cylinder.dispose(); sphere.dispose(); material.dispose(); solidMaterial.dispose(); root.removeFromParent() } }
}
