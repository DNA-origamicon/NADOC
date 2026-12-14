import * as THREE from 'three'
import { residualColor } from './join_preview_regions.js'

/** Display-only fitted ports in world nm. No atomistic topology is implied. */
export function phaseJoinDrag({ cylinders, backbones }) {
  const root = new THREE.Group()
  root.name = 'phase-join-drag'
  root.userData.provisional = true
  const up = new THREE.Vector3(0, 1, 0)
  function segments(rows, radius, color, opacity) {
    if (!rows.length) return
    const instances = new THREE.InstancedMesh(
      new THREE.CylinderGeometry(radius, radius, 1, 14),
      new THREE.MeshBasicMaterial({color, transparent: opacity < 1, opacity, depthWrite: opacity === 1}),
      rows.length,
    )
    const pose = new THREE.Object3D()
    let count = 0
    for (const [a, b] of rows) {
      const start = new THREE.Vector3(...a), delta = new THREE.Vector3(...b).sub(start)
      const length = delta.length()
      if (!(length > 1e-8)) continue
      pose.position.copy(start).addScaledVector(delta, .5)
      pose.scale.y = length
      pose.quaternion.setFromUnitVectors(up, delta.normalize())
      pose.updateMatrix()
      instances.setMatrixAt(count++, pose.matrix)
    }
    instances.count = count
    root.add(instances)
  }
  const colors = [0x318acb, 0xe7a346, residualColor]
  colors.forEach((color, role) => {
    segments(cylinders.filter(([k]) => k === role).map(([,a,b]) => [a,b]), 1.125, color, role === 2 ? .92 : .52)
  })
  segments(backbones.flatMap(path => path.slice(1).map((p,i) => [path[i],p])), .14, 0x43bfa9, 1)
  return root
}
