import { proteinOvoidSpec } from '../scene/protein_trace_renderer.js'
import { linearPatternOffsets } from './linear_pattern_math.js'

/** Local display draft only. Publication still requires the native validated command. */
export function createRigidPatternDraft(design) {
  const particles = new Map((design.nanoparticles ?? []).map(p => [p.id, p]))
  const proteins = new Map((design.protein_attachments ?? []).map(p => [p.id, p]))
  const assets = new Map((design.protein_assets ?? []).map(a => [a.id, a]))
  const conjugated = new Set((design.nanoparticle_conjugations ?? []).map(c => c.nanoparticle_id))
  const bounds = new Map()
  const pose = item => {
    const v = item.pose?.values
    return Array.isArray(v) && v.length === 16 && v.every(Number.isFinite)
      ? [v.slice(0, 4), v.slice(4, 8), v.slice(8, 12), v.slice(12, 16)] : null
  }
  return params => {
    if (['cluster_ids', 'strand_ids', 'domains', 'overhang_ids'].some(k => params[k]?.length)) return null
    const offsets = linearPatternOffsets(params)
    if (!offsets) return null
    const templates = []
    for (const id of params.nanoparticle_ids ?? []) {
      const p = particles.get(id), transform = p && pose(p)
      if (!transform || conjugated.has(id) || p.biotin_dna?.length || !(p.diameter_nm > 0)) return null
      templates.push({ kind: 'nanoparticle', center: [0, 0, 0], radii: [p.diameter_nm / 2, p.diameter_nm / 2, p.diameter_nm / 2], transform })
    }
    for (const id of params.protein_ids ?? []) {
      const p = proteins.get(id), transform = p && pose(p), asset = assets.get(p?.asset_id)
      if (!transform || p.target?.kind !== 'free' || p.binder_strand_id || !asset?.atoms?.length) return null
      if (!bounds.has(asset.id)) bounds.set(asset.id, proteinOvoidSpec(asset.atoms))
      const spec = bounds.get(asset.id)
      templates.push({ kind: 'protein', center: spec.center.toArray(), radii: spec.radii.toArray(), transform })
    }
    if (!templates.length) return null
    return { cylinders: [], ellipsoids: offsets.slice(1).flatMap(offset => templates.map(spec => ({ ...spec,
      transform: spec.transform.map((row, i) => row.map((v, j) => j === 3 && i < 3 ? v + offset[i] : v)),
    }))) }
  }
}
