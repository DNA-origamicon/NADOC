import * as THREE from 'three'

// Display projection only. Round caps preserve the wide-line end/join coverage;
// every selected segment is retained, including overlapping crossing windows.
const template = new THREE.CapsuleGeometry(1, 1, 2, 8)
export const ionPathTraceVertices = template.attributes.position.count
export const ionPathTraceTriangles = template.index.count / 3

export function ionPathSegmentCount(line) {
  if (!line.material?.visible || line.material.opacity <= 0 || line.material.linewidth <= 0) return 0
  return Math.max(0, Math.min(line.geometry.instanceCount,
    line.geometry.attributes.instanceStart?.count || 0, line.geometry.attributes.instanceEnd?.count || 0))
}

/** Bake screen-sized wide lines into world-space, colored, lit capsules. */
export function* traceIonPathGeometry(line, camera, viewHeight) {
  const count = ionPathSegmentCount(line), n = count * ionPathTraceVertices
  const positions = new Float32Array(n * 3), normals = new Float32Array(n * 3)
  const colors = new Float32Array(n * 4), uv = new Float32Array(n * 2)
  const indices = new Uint32Array(count * template.index.count)
  const attrs = line.geometry.attributes, material = line.material
  const start = new THREE.Vector3(), end = new THREE.Vector3(), direction = new THREE.Vector3()
  const point = new THREE.Vector3(), normal = new THREE.Vector3(), view = new THREE.Vector3()
  const rotation = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0)
  const a = new THREE.Color(), b = new THREE.Color(), color = new THREE.Color()
  const radius = point => {
    if (material.worldUnits) return material.linewidth / 2
    view.copy(point).applyMatrix4(camera.matrixWorldInverse)
    const worldPerPixel = camera.isOrthographicCamera
      ? (camera.top - camera.bottom) / camera.zoom / viewHeight
      : 2 * Math.max(camera.near, -view.z) / camera.projectionMatrix.elements[5] / viewHeight
    return material.linewidth * worldPerPixel / 2
  }
  for (let i = 0; i < count; i++) {
    start.fromBufferAttribute(attrs.instanceStart, i).applyMatrix4(line.matrixWorld)
    end.fromBufferAttribute(attrs.instanceEnd, i).applyMatrix4(line.matrixWorld)
    direction.subVectors(end, start)
    rotation.setFromUnitVectors(up, direction.lengthSq() > 0 ? direction.normalize() : up)
    const r0 = radius(start), r1 = radius(end)
    a.setRGB(1, 1, 1); b.copy(a)
    if (material.vertexColors && attrs.instanceColorStart && attrs.instanceColorEnd) {
      a.fromBufferAttribute(attrs.instanceColorStart, i)
      b.fromBufferAttribute(attrs.instanceColorEnd, i)
    }
    for (let j = 0; j < ionPathTraceVertices; j++) {
      const k = i * ionPathTraceVertices + j
      point.fromBufferAttribute(template.attributes.position, j)
      const t = THREE.MathUtils.clamp(point.y + .5, 0, 1)
      point.y -= t - .5
      point.multiplyScalar(THREE.MathUtils.lerp(r0, r1, t)).applyQuaternion(rotation)
      point.addScaledVector(start, 1 - t).addScaledVector(end, t).toArray(positions, k * 3)
      normal.fromBufferAttribute(template.attributes.normal, j).applyQuaternion(rotation).toArray(normals, k * 3)
      color.copy(a).lerp(b, t).toArray(colors, k * 4); colors[k * 4 + 3] = 1
    }
    for (let j = 0; j < template.index.count; j++) indices[i * template.index.count + j] = i * ionPathTraceVertices + template.index.getX(j)
    if ((i + 1) % 256 === 0) yield (i + 1) / count
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3))
  geometry.setAttribute('normal', new THREE.BufferAttribute(normals, 3))
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 4))
  geometry.setAttribute('uv', new THREE.BufferAttribute(uv, 2))
  geometry.setIndex(new THREE.BufferAttribute(indices, 1))
  return geometry
}
