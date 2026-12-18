// A curved domain's capped cylinder depends only on its sampled spline and
// radius. Cache CPU templates, never live GPU buffers, materials or picking IDs.
const templates = new Map()
let bytes = 0
const capacity = 32 * 1024 * 1024

function independentCopy(template) {
  const copy = template.clone()
  // BufferGeometry.copy shares userData. Draw ranges and sweep flags can
  // subsequently change on individual live cylinder objects.
  copy.userData = { ...template.userData }
  return copy
}

export function domainTube(points, radius, build) {
  const components = [radius]
  for (const p of points) components.push(p.x, p.y, p.z)
  const key = components.map(x => Object.is(x, -0) ? '-0' : String(x)).join(',')
  const hit = templates.get(key)
  if (hit) {
    templates.delete(key)
    templates.set(key, hit)
    return independentCopy(hit.template)
  }
  const geometry = build()
  if (geometry.type !== 'BufferGeometry') return geometry
  const size = 1024 + key.length * 2 + (geometry.index?.array.byteLength ?? 0)
    + Object.values(geometry.attributes).reduce((sum, a) => sum + a.array.byteLength, 0)
  if (size <= capacity) {
    templates.set(key, { template: independentCopy(geometry), size })
    bytes += size
    while (bytes > capacity) {
      const oldest = templates.keys().next().value
      bytes -= templates.get(oldest).size
      templates.delete(oldest)
    }
  }
  return geometry
}
