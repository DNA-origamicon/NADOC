import * as THREE from 'three'
import { BDNA_RISE_PER_BP, HELIX_RADIUS } from '../constants.js'

/** Cache display solids from the current posed grafts; never author DNA. */
export function conjugatePreviewTemplates(design, geometry) {
  const owners = new Map()
  for (const c of design.nanoparticle_conjugations ?? [])
    for (const r of c.surface_strands ?? []) owners.set(r.strand_id, c.nanoparticle_id)
  for (const p of design.nanoparticles ?? [])
    for (const r of p.biotin_dna ?? []) owners.set(r.strand_id, p.id)
  const axes = new Map(), seen = new Set(), templates = new Map()
  for (const n of geometry) {
    const owner = owners.get(n.strand_id)
    if (!owner) continue
    const point = n.helical_site?.axis_point ?? n.backbone_position
    if (!point?.every(Number.isFinite) || !n.axis_tangent?.every(Number.isFinite)) continue
    seen.add(n.strand_id)
    if (!axes.has(owner)) axes.set(owner, new Map())
    const helices = axes.get(owner)
    if (!helices.has(n.helix_id)) helices.set(n.helix_id, new Map())
    helices.get(n.helix_id).set(n.bp_index, {point, tangent:n.axis_tangent})
  }
  for (const [owner, helices] of axes) {
    const cylinders = []
    for (const sites of helices.values()) {
      const runs = []
      for (const bp of [...sites.keys()].sort((a,b)=>a-b)) {
        if (!runs.length || bp !== runs.at(-1).at(-1)+1) runs.push([])
        runs.at(-1).push(bp)
      }
      for (const run of runs) {
        const points = run.map(bp=>new THREE.Vector3(...sites.get(bp).point))
        points.unshift(points[0].clone().addScaledVector(new THREE.Vector3(...sites.get(run[0]).tangent), -BDNA_RISE_PER_BP/2))
        points.push(points.at(-1).clone().addScaledVector(new THREE.Vector3(...sites.get(run.at(-1)).tangent), BDNA_RISE_PER_BP/2))
        const simplified = [points[0]]
        for (let i=1;i<points.length-1;i++) {
          const a=points[i].clone().sub(simplified.at(-1)), b=points[i+1].clone().sub(points[i])
          if (a.dot(b)<=0 || a.cross(b).length()>1e-7) simplified.push(points[i])
        }
        simplified.push(points.at(-1))
        for (let i=1;i<simplified.length;i++) if(simplified[i].distanceTo(simplified[i-1])>1e-8)
          cylinders.push({start:simplified[i-1].toArray(),end:simplified[i].toArray(),radius:HELIX_RADIUS})
      }
    }
    templates.set(owner,cylinders)
  }
  // Incomplete render data must use the native preview rather than omit grafts.
  for (const [sid, owner] of owners) if (!seen.has(sid)) templates.set(owner,null)
  return templates
}
