// Firefox rejects a draw above webgl.max-vert-ids-per-draw (30 million
// by default). Detailed surfaces can exceed that without exceeding GPU memory.
// Batch submissions, not geometry: keep buffers, materials, picking and every
// triangle unchanged. Eight million triangles leave headroom below that limit.
export const MAX_MESH_DRAW_INDICES = 24_000_000
const installed = new WeakSet()
export const surfaceRanges = new WeakMap()

export function installBoundedMeshDraws(renderer) {
  if (installed.has(renderer)) return
  installed.add(renderer)
  const draw = renderer.renderBufferDirect
  renderer.renderBufferDirect = function (camera, scene, geometry, material, object, group) {
    // BatchedMesh owns its own multi-draw ranges; drawRange does not partition it.
    if (!object.isMesh || object.isBatchedMesh) return draw.call(this, camera, scene, geometry, material, object, group)
    const range = geometry.drawRange
    const start = Math.max(0, range.start, group?.start ?? 0)
    const end = Math.min(range.start + range.count,
      group ? group.start + group.count : Infinity,
      geometry.index?.count ?? geometry.attributes.position?.count ?? 0)
    // Three expands each wireframe triangle into six line indices.
    const limit = MAX_MESH_DRAW_INDICES / (material.wireframe ? 2 : 1)
    const ranges = surfaceRanges.get(object)
    if (!ranges && end - start <= limit) return draw.call(this, camera, scene, geometry, material, object, group)
    const savedStart = range.start, savedCount = range.count
    try {
      for (const run of ranges ?? [{ start, end }]) {
        const stop = Math.min(end, run.end)
        for (let offset = Math.max(start, run.start); offset < stop; offset += limit) {
          geometry.setDrawRange(offset, Math.min(limit, stop - offset))
          draw.call(this, camera, scene, geometry, material, object, group)
        }
      }
    } finally {
      geometry.setDrawRange(savedStart, savedCount)
    }
  }
}
