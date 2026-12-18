import * as THREE from 'three'
import { surfaceRanges } from './bounded_mesh_draws.js'

// Opt in only ordinary design meshes. Photo, picking, shadows and offscreen
// passes keep the original scene, including its instance and triangle IDs.
const registered = new WeakSet()
const identity = new THREE.Matrix4()
export function registerDetailMesh(mesh) { registered.add(mesh) }

// Instances and surface triangles are generally emitted in spatially local
// runs. Bound runs once, preserving submission order even for transparent faces.
function buildBounds(mesh, count, step) {
  const g = mesh.geometry, p = g.attributes.position, index = g.index?.array
  // Millions of atoms would otherwise retain hundreds of thousands of
  // Box3/Vector3 objects. Store six coordinates per run.
  const boxes = new Float64Array(Math.ceil(count / step) * 6)
  const bounds = new THREE.Box3(), box = new THREE.Box3(), v = new THREE.Vector3()
  const center = new THREE.Vector3(), extent = new THREE.Vector3(), half = new THREE.Vector3()
  const matrix = new THREE.Matrix4(), unit = new THREE.Box3()
  const radius = mesh.material.userData.impostorRadius
  if (mesh.isInstancedMesh) {
    unit.setFromBufferAttribute(p)
    unit.getCenter(center)
    unit.getSize(half).multiplyScalar(.5)
  }
  for (let start = 0; start < count; start += step) {
    bounds.makeEmpty()
    const end = Math.min(count, start + step)
    for (let i = start; i < end; i++) {
      if (!mesh.isInstancedMesh) {
        bounds.expandByPoint(v.fromBufferAttribute(p, index ? index[i] : i))
      } else {
        mesh.getMatrixAt(i, matrix)
        if (radius) {
          // The shader rotates its quad to face the camera in view space.
          v.setFromMatrixPosition(matrix)
          box.set(v, v).expandByScalar(radius * matrix.getMaxScaleOnAxis() * Math.SQRT2)
        } else {
          // A transformed box has half-extents |linear(matrix)| * half.
          const e = matrix.elements
          v.copy(center).applyMatrix4(matrix)
          extent.set(
            Math.abs(e[0]) * half.x + Math.abs(e[4]) * half.y + Math.abs(e[8]) * half.z,
            Math.abs(e[1]) * half.x + Math.abs(e[5]) * half.y + Math.abs(e[9]) * half.z,
            Math.abs(e[2]) * half.x + Math.abs(e[6]) * half.y + Math.abs(e[10]) * half.z,
          )
          box.set(v, v).expandByVector(extent)
        }
        bounds.union(box)
      }
    }
    bounds.expandByScalar(0.0001)
    bounds.min.toArray(boxes, start / step * 6)
    bounds.max.toArray(boxes, start / step * 6 + 3)
  }
  return boxes
}

function visibleRanges(boxes, frustum, step, count, surface) {
  const ranges = []
  let last
  const box = new THREE.Box3()
  for (let i = 0; i < boxes.length; i += 6) {
    box.min.fromArray(boxes, i)
    box.max.fromArray(boxes, i + 3)
    if (!frustum.intersectsBox(box)) continue
    const start = i / 6 * step
    if (!last || start !== last.end) {
      last = { start }
      ranges.push(last)
    }
    last.end = Math.min(count, start + step)
  }
  // Fragmented surfaces use one compact index unless it would be too
  // large to stream on each camera move. Keep giant surfaces zero-copy.
  const compactIndex = surface && ranges.length > 8 && count <= 6000000
  // Marching cubes may sweep straight across the viewport many times.
  // Merge progressively larger gaps only when a surface is fragmented.
  for (let gap = step; surface && !compactIndex && ranges.length > 32; gap *= 2) {
    let n = 0
    for (const range of ranges) {
      if (n && range.start - ranges[n - 1].end <= gap) ranges[n - 1].end = range.end
      else ranges[n++] = range
    }
    ranges.length = n
  }
  const size = ranges.reduce((n, r) => n + r.end - r.start, 0)
  return size > count * 0.8 ? null : { ranges, size, compactIndex }
}

function release(entry) {
  if (entry.surface) {
    // The source owns every vertex buffer. Only the index is ours.
    entry.surface.attributes = {}
    entry.surface.dispose()
  }
  entry.proxy?.dispose()
  entry.proxy?.geometry.dispose()
  entry.proxy = null
}

function compactSurface(entry, changed) {
  const { geometry, visible: { size, ranges } } = entry
  if (!entry.surface) {
    entry.surface = new THREE.BufferGeometry()
    entry.surface.setIndex(new THREE.BufferAttribute(new Uint32Array(entry.count), 1)
      .setUsage(THREE.DynamicDrawUsage))
  }
  const surface = entry.surface
  surface.attributes = geometry.attributes
  surface.boundingSphere = geometry.boundingSphere
  if (changed) {
    const index = surface.index
    let offset = 0
    for (const { start, end } of ranges) {
      if (geometry.index) {
        index.array.set(geometry.index.array.subarray(start, end), offset)
        offset += end - start
      } else {
        for (let i = start; i < end; i++) index.array[offset++] = i
      }
    }
    index.clearUpdateRanges()
    index.addUpdateRange(0, size)
    index.needsUpdate = true
    surface.setDrawRange(0, size)
  }
  return surface
}

function instanceColumns(mesh) {
  const columns = { instanceMatrix: mesh.instanceMatrix }
  if (mesh.instanceColor) columns.instanceColor = mesh.instanceColor
  for (const [name, attr] of Object.entries(mesh.geometry.attributes)) {
    if (attr.isInstancedBufferAttribute) columns[name] = attr
  }
  return columns
}

function compact(mesh, entry, changed) {
  const { ranges, size } = entry.visible
  const columns = instanceColumns(mesh)
  const keys = Object.keys(columns)
  if (keys.some(k => columns[k].meshPerAttribute !== 1 || columns[k].count < mesh.count)) return mesh
  if (!entry.proxy || entry.capacity < size || keys.length !== entry.keys.length ||
      keys.some(k => entry.sources[k] !== columns[k])) {
    release(entry)
    const capacity = Math.min(mesh.count, 2 ** Math.ceil(Math.log2(size)))
    const g = new THREE.BufferGeometry()
    g.setIndex(mesh.geometry.index?.clone() ?? null)
    for (const [name, attr] of Object.entries(mesh.geometry.attributes)) {
      if (!attr.isInstancedBufferAttribute) g.setAttribute(name, attr.clone())
    }
    const proxy = new THREE.InstancedMesh(g, mesh.material, capacity)
    proxy.matrixAutoUpdate = proxy.frustumCulled = false
    for (const [name, src] of Object.entries(columns)) {
      if (name === 'instanceMatrix') continue
      const dst = new THREE.InstancedBufferAttribute(new src.array.constructor(capacity * src.itemSize),
        src.itemSize, src.normalized)
      if (name === 'instanceColor') proxy.instanceColor = dst
      else g.setAttribute(name, dst)
    }
    Object.assign(entry, { proxy, capacity, keys, sources: columns, targets: instanceColumns(proxy), versions: {} })
  }
  const proxy = entry.proxy
  for (const key of keys) {
    const src = columns[key], dst = entry.targets[key]
    if (!changed && entry.versions[key] === src.version) continue
    let offset = 0
    for (const { start, end } of ranges) {
      dst.array.set(src.array.subarray(start * src.itemSize, end * src.itemSize), offset)
      offset += (end - start) * src.itemSize
    }
    dst.clearUpdateRanges()
    dst.addUpdateRange(0, offset)
    dst.needsUpdate = true
    entry.versions[key] = src.version
  }
  proxy.count = size
  proxy.matrix.copy(mesh.matrix)
  proxy.material = mesh.material
  proxy.layers.mask = mesh.layers.mask
  proxy.renderOrder = mesh.renderOrder
  // Three sorts transparent objects by the original sphere centre.
  if (!mesh.boundingSphere) mesh.computeBoundingSphere()
  proxy.boundingSphere = mesh.boundingSphere
  return proxy
}

export function createDetailDraw() {
  const cache = new Map(), active = new Set(), restore = []
  const clip = new THREE.Matrix4(), view = new THREE.Matrix4(), frustum = new THREE.Frustum()
  function prepare(mesh, camera) {
    if (!registered.has(mesh) || !mesh.parent || mesh.children.length || camera.isArrayCamera ||
        mesh.onBeforeRender !== THREE.Object3D.prototype.onBeforeRender ||
        mesh.onAfterRender !== THREE.Object3D.prototype.onAfterRender ||
        !mesh.material.visible || mesh.material.wireframe || mesh.morphTargetInfluences) return
    const g = mesh.geometry, p = g.attributes.position, index = g.index
    const instances = mesh.isInstancedMesh
    const count = instances ? mesh.count : (index ?? p).count
    if (count < (instances ? 128 : 3072) || g.drawRange.start || g.drawRange.count < (index ?? p).count) return
    if (!active.size) {
      camera.updateWorldMatrix(true, false)
      view.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)
    }
    mesh.updateWorldMatrix(true, false)
    const radius = mesh.material.userData.impostorRadius
    if (radius && !mesh.matrixWorld.equals(identity)) return
    clip.multiplyMatrices(view, mesh.matrixWorld)
    const step = instances ? 16 : count < 300000 ? 12 : 192
    let entry = cache.get(mesh)
    active.add(mesh)
    if (!entry || entry.geometry !== g || entry.p !== p || entry.index !== index ||
        entry.pVersion !== p.version || entry.indexVersion !== index?.version ||
        entry.matrices !== mesh.instanceMatrix || entry.version !== mesh.instanceMatrix?.version ||
        entry.count !== count || entry.radius !== radius) {
      if (entry) release(entry)
      entry = { geometry: g, p, index, pVersion: p.version, indexVersion: index?.version,
        matrices: mesh.instanceMatrix, version: mesh.instanceMatrix?.version, count, radius }
      cache.set(mesh, entry)
      // Defer indexing until buffers are stable, e.g. during a trajectory.
      return
    }
    const changed = !entry.clip?.equals(clip)
    if (changed) {
      frustum.setFromProjectionMatrix(clip)
      // In overview, Three already has a sphere for depth sorting. If it
      // fits, draw the whole mesh without building a spatial index. A stale
      // sphere can only skip the optimization; it never rejects geometry.
      const sphere = instances ? mesh.boundingSphere : g.boundingSphere
      if (!entry.boxes && sphere &&
          frustum.planes.every(plane => plane.distanceToPoint(sphere.center) >= sphere.radius)) return
      entry.boxes ??= buildBounds(mesh, count, step)
      entry.visible = visibleRanges(entry.boxes, frustum, step, count, !instances)
      entry.clip = clip.clone()
    }
    if (!entry.visible) return
    if (!entry.visible.size) {
      mesh.visible = false
      restore.push(() => { mesh.visible = true })
    } else if (entry.visible.compactIndex) {
      mesh.geometry = compactSurface(entry, changed)
      restore.push(() => { mesh.geometry = g })
    } else if (!instances) {
      surfaceRanges.set(mesh, entry.visible.ranges)
      restore.push(() => surfaceRanges.delete(mesh))
    } else {
      const proxy = compact(mesh, entry, changed)
      if (proxy === mesh) return
      const parent = mesh.parent, i = parent.children.indexOf(mesh)
      proxy.parent = parent
      parent.children[i] = proxy
      restore.push(() => { parent.children[i] = mesh; proxy.parent = null })
    }
  }
  function finish() {
    for (const undo of restore) undo()
    restore.length = 0
    for (const [mesh, entry] of cache) {
      if (!active.has(mesh)) {
        release(entry)
        cache.delete(mesh)
      }
    }
    active.clear()
  }
  return { prepare, finish, dispose() { active.clear(); finish() } }
}
