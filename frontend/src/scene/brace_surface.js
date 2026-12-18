import * as THREE from 'three'

// One strip per lattice face. The triangle index retains the face and station
// even on opposite sides of the ring where identical world normals recur.
export function braceSurfaceGeometry({ sections, sides }) {
  const vertices = []
  for (let i = 1; i < sections.length; ++i) {
    const a = sections[i - 1], b = sections[i]
    for (let j = 0; j < sides.length; ++j) {
      const k = (j + 1) % sides.length
      vertices.push(...a[j], ...a[k], ...b[k], ...a[j], ...b[k], ...b[j])
    }
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3))
  geometry.computeVertexNormals()
  return geometry
}

export function braceSurfaceHit({ sections, sides, stations }, triangle, point) {
  const quad = Math.floor(triangle / 2)
  const i = Math.floor(quad / sides.length), j = quad % sides.length
  const axis = new THREE.Vector3().fromArray(sections[i + 1][j])
    .sub(new THREE.Vector3().fromArray(sections[i][j]))
  const offset = point.clone().sub(new THREE.Vector3().fromArray(sections[i][j]))
  const t = THREE.MathUtils.clamp(offset.dot(axis) / axis.lengthSq(), 0, 1)
  return { id: sides[j], bp: Math.round(stations[i] + t * (stations[i + 1] - stations[i])) }
}

// Phase-Aware Join takes only a radial host face. Keep Brace's full surface
// for picking, including its station interpolation across the closing arc.
export function phaseSurfaceEntry(entry) {
  const surface = entry.phase_surface
  if (!surface) return entry
  const last = surface.stations.at(-1)
  return { ...entry, eligible:true, reason:'', curvedBrace:surface, lattice_type:'SQUARE',
    min_bp:0, max_bp:last, midpoint_bp:Math.round(last / 2),
    faces:surface.radial.map(id => ({id,kind:'side'})) }
}

export function surfacePivot({sections, stations, sides}, face, bp, shift) {
  const j = sides.indexOf(face)
  const i = Math.max(1, stations.findIndex(s => s >= bp))
  const t = (bp - stations[i-1]) / (stations[i] - stations[i-1])
  const corner = k => new THREE.Vector3(...sections[i-1][k]).lerp(new THREE.Vector3(...sections[i][k]), t)
  const a = corner(j), b = corner((j+1) % 4)
  const lateral = a.clone().sub(b).normalize()
  return a.lerp(b, .5).addScaledVector(lateral, shift * 2.25)
}
