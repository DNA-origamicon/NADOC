import { createDetailDraw } from './detail_draw.js'
import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

// Only the helix renderer's ordinary, opaque domain walls opt in. Keep
// individual mesh identities and local buffers for editing and raycasting.
const groups = new WeakSet()
export function registerCylinderGroup(group) { groups.add(group) }

const identity = new THREE.Matrix4()
function eligible(mesh) {
  const m = mesh.material, g = mesh.geometry
  if (!mesh.visible || mesh.children.length || mesh.layers.mask !== 1 || mesh.renderOrder ||
      mesh.onBeforeRender !== THREE.Object3D.prototype.onBeforeRender ||
      mesh.onAfterRender !== THREE.Object3D.prototype.onAfterRender ||
      !m?.isMeshLambertMaterial || !m.visible || m.transparent || m.opacity !== 1 ||
      m.side !== THREE.FrontSide || m.wireframe || m.vertexColors || m.map || m.clippingPlanes ||
      !m.depthWrite || !m.depthTest || !m.colorWrite || m.polygonOffset ||
      m.emissive.r || m.emissive.g || m.emissive.b || m.depthFunc !== THREE.LessEqualDepth ||
      m.blending !== THREE.NormalBlending || m.flatShading || !m.toneMapped || !m.fog ||
      m.alphaTest || m.stencilWrite || m.normalMap || m.envMap || m.emissiveMap ||
      m.lightMap || m.aoMap || m.alphaMap || m.bumpMap || m.displacementMap ||
      mesh.receiveShadow || mesh.castShadow ||
      m.onBeforeCompile !== THREE.Material.prototype.onBeforeCompile ||
      !g?.index || !g.attributes.normal || g.attributes.color || !g.attributes.uv ||
      Object.keys(g.attributes).length !== 3 ||
      g.drawRange.start !== 0 || g.drawRange.count < g.index.count) return false
  return mesh.matrix.equals(identity)
}

function disposeBatches(batches) {
  for (const batch of batches) {
    batch.geometry.dispose()
    batch.material.dispose()
  }
}

function build(children) {
  const batches = [], entries = []
  // Preserve spatial locality for frustum culling while panning and zooming.
  for (let i = 0; i < children.length; i += 128) {
    const slice = children.slice(i, i + 128)
    const geo = mergeGeometries(slice.map(mesh => mesh.geometry))
    if (!geo) {
      disposeBatches(batches)
      return null
    }
    const colors = new THREE.BufferAttribute(new Float32Array(geo.attributes.position.count * 3), 3)
    geo.setAttribute('color', colors)
    // Three sorts opaque objects by material ID, then depth. Separate
    // materials retain submission order at shared, coplanar domain caps
    // when the camera moves. All batches still share one shader program.
    const batch = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ vertexColors: true }))
    batches.push(batch)
    let offset = 0
    for (const mesh of slice) {
      const g = mesh.geometry, count = g.attributes.position.count
      entries.push({ mesh, g, position: g.attributes.position.version, normal: g.attributes.normal.version,
        index: g.index.version, colors, offset, count, color: new THREE.Color(-1,-1,-1) })
      offset += count
    }
  }
  return { entries, batches }
}

function matches(entry, mesh) {
  const g = mesh.geometry
  return entry.mesh === mesh && entry.g === g && entry.position === g.attributes.position.version &&
    entry.normal === g.attributes.normal.version && entry.index === g.index.version
}

function updateColors(entries) {
  for (const { mesh, color, colors, offset, count } of entries) {
    if (color.equals(mesh.material.color)) continue
    color.copy(mesh.material.color)
    for (let j = offset; j < offset + count; j++) colors.setXYZ(j, color.r, color.g, color.b)
    colors.needsUpdate = true
  }
}

export function createViewportDraw() {
  const cache = new Map()
  const detail = createDetailDraw()
  function release(group) {
    disposeBatches(cache.get(group).batches)
    cache.delete(group)
  }
  function draw(renderer, scene, camera) {
    const render = () => renderer.render(scene, camera)
    if (renderer.xr.isPresenting || scene.overrideMaterial || renderer.shadowMap?.enabled ||
        renderer.getRenderTarget?.()) return render()
    const active = new Set(), restore = []
    try {
      scene.traverseVisible(group => {
        detail.prepare(group, camera)
        if (!groups.has(group) || group.children.length < 32) return
        const children = group.children
        // Keep the source world matrices current even during a batched draw.
        group.updateWorldMatrix(true, true)
        if (!children.every(eligible)) return
        let saved = cache.get(group)
        if (saved && (saved.entries.length !== children.length ||
            !saved.entries.every((entry, i) => matches(entry, children[i])))) {
          release(group)
          saved = null
        }
        if (!saved) {
          saved = build(children)
          if (!saved) return
          for (const batch of saved.batches) batch.parent = group
          cache.set(group, saved)
        }
        active.add(group)
        updateColors(saved.entries)
        restore.push([group, children])
        group.children = saved.batches
      })
      for (const group of cache.keys()) if (!active.has(group)) release(group)
      return render()
    } finally {
      detail.finish()
      // Restore before silhouettes, controls, photo mode or exports run.
      for (const [group, children] of restore) group.children = children
    }
  }
  return { draw, dispose() {
    detail.dispose()
    for (const group of cache.keys()) release(group)
  } }
}
