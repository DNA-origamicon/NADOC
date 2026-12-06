import * as THREE from 'three'

/** A welded miter tube. Material groups allow a sharp color boundary at each turn. */
export function miterCylinderGeometry(points, radius = 1.125, colors = [], capped = false) {
  const stations = points.map((v, index) => ({point:v.isVector3 ? v.clone() : new THREE.Vector3(...v), index}))
    .filter((v, i, all) => !i || v.point.distanceToSquared(all[i - 1].point) > 1e-12)
  const p = stations.map(v=>v.point)
  if (p.length < 2) return null
  const dirs = p.slice(1).map((v, i) => v.clone().sub(p[i]).normalize())
  let normal = new THREE.Vector3()
  for (let i = 1; i < dirs.length && normal.lengthSq() < 1e-8; i++) normal.crossVectors(dirs[i - 1], dirs[i])
  if (normal.lengthSq() < 1e-8) normal.crossVectors(dirs[0], Math.abs(dirs[0].y) < .9 ? new THREE.Vector3(0,1,0) : new THREE.Vector3(1,0,0))
  normal.normalize()
  const positions = [], rgb = [], indices = [], groups = [], sides = 24
  for (let i = 0; i < p.length; i++) {
    const before = dirs[Math.max(0,i-1)], after = dirs[Math.min(i,dirs.length-1)]
    const tangent = before.clone().add(after).normalize(), cosine = tangent.dot(before)
    if (cosine < 1e-5) return null // a reversal is not a finite miter
    const n = normal.clone().addScaledVector(tangent, -normal.dot(tangent)).normalize()
    const across = new THREE.Vector3().crossVectors(n,tangent).normalize()
    const color = new THREE.Color(colors[i] ?? colors.at(-1) ?? 0xffffff)
    for (let j = 0; j < sides; j++) {
      const angle = j * 2 * Math.PI / sides
      const vertex = p[i].clone().addScaledVector(n,radius*Math.cos(angle))
        .addScaledVector(across,radius*Math.sin(angle)/cosine)
      positions.push(...vertex.toArray()); rgb.push(...color.toArray())
      if (i) {
        const a=(i-1)*sides+j,b=(i-1)*sides+(j+1)%sides,c=i*sides+j,d=i*sides+(j+1)%sides
        indices.push(a,c,b,b,c,d)
      }
    }
    if (i) groups.push({start:indices.length-sides*6, count:sides*6, materialIndex:stations[i].index-1})
  }
  if (capped) for (const i of [0,p.length-1]) {
    const start=indices.length
    const center=positions.length/3; positions.push(...p[i].toArray())
    rgb.push(...new THREE.Color(colors[i] ?? colors.at(-1) ?? 0xffffff).toArray())
    for(let j=0;j<sides;j++) {
      const a=i*sides+j,b=i*sides+(j+1)%sides
      indices.push(...(i===0?[center,a,b]:[center,b,a]))
    }
    groups.push({start, count:indices.length-start, materialIndex:stations[i===0?1:i].index-1})
  }
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3))
  geometry.setAttribute('color',new THREE.Float32BufferAttribute(rgb,3))
  geometry.setIndex(indices); geometry.computeVertexNormals()
  geometry.groups=groups
  return geometry
}

/** Intersect two outward terminal rays; no connector for skew or reversed rays. */
export function cornerIntersection(a, u, b, v) {
  const w=b.clone().sub(a), dot=u.dot(v), denominator=1-dot*dot
  if (denominator < 1e-4) return null
  const t=(w.dot(u)-dot*w.dot(v))/denominator
  const s=(dot*w.dot(u)-w.dot(v))/denominator
  const left=a.clone().addScaledVector(u,t), right=b.clone().addScaledVector(v,s)
  if (left.distanceTo(right) > .15 || t < -.05 || s < -.05 || t > 12 || s > 12) return null
  return left.add(right).multiplyScalar(.5)
}
