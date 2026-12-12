const sameReferences = (a, b) => a === b || Array.isArray(a) && Array.isArray(b)
  && a.length === b.length && a.every((item, i) => sameReferences(item, b[i]))
const changed = (a, b) => !sameReferences(a, b) && JSON.stringify(a) !== JSON.stringify(b)

const grouped = (rows, key) => {
  const result = new Map()
  for (const row of rows ?? []) {
    const id = row[key]
    if (!result.has(id)) result.set(id, [])
    result.get(id).push(row)
  }
  return result
}

/** Return molecular owners whose native display inputs changed. Unrelated DNA
 * never forces a coating/material rebuild. Fresh identical autosave objects are
 * still accepted, while local publications preserve the fast identity checks.
 */
export function changedNanoparticleIds(next, previous) {
  const a = next.currentDesign, b = previous.currentDesign
  if (next.currentGeometry === previous.currentGeometry && (a === b ||
      ['nanoparticles', 'nanoparticle_conjugations', 'nanoparticle_connection_versions', 'cluster_transforms']
        .every(key => a?.[key] === b?.[key]))) return new Set()
  const particles = [a, b].map(d => new Map((d?.nanoparticles ?? []).map(p => [p.id, p])))
  const owners = [a, b].map(d => grouped(d?.nanoparticle_conjugations, 'nanoparticle_id'))
  const versions = [a, b].map(d => grouped(d?.nanoparticle_connection_versions, 'nanoparticle_id'))
  const result = new Set()
  const unknownOwnerChanged = ['nanoparticle_conjugations', 'nanoparticle_connection_versions'].some(key =>
    changed((a?.[key] ?? []).filter(row => !row.nanoparticle_id),
      (b?.[key] ?? []).filter(row => !row.nanoparticle_id)))
  const geometryChanged = next.currentGeometry !== previous.currentGeometry
  let geometry = null
  const ownedGeometry = (index, particle, conjugations) => {
    if (!geometry) geometry = [next, previous].map(s => ({
      strands: grouped(s.currentGeometry, 'strand_id'), helices: grouped(s.currentGeometry, 'helix_id'),
    }))
    const strands = conjugations.flatMap(c => (c.surface_strands ?? []).map(r => r.strand_id))
    const helices = (particle?.biotin_dna ?? []).map(d => d.helix_id)
    return [...strands.map(id => geometry[index].strands.get(id) ?? []),
      ...helices.map(id => geometry[index].helices.get(id) ?? [])]
  }
  for (const id of new Set([...particles[0].keys(), ...particles[1].keys()])) {
    const p = particles.map(m => m.get(id)), c = owners.map(m => m.get(id) ?? [])
    const v = versions.map(m => m.get(id) ?? [])
    if (unknownOwnerChanged || changed(p[0], p[1]) || changed(c[0], c[1]) || changed(v[0], v[1])) {
      result.add(id); continue
    }
    if (!c[0].length && !v[0].length && !p[0]?.biotin_dna?.length) continue
    const links = new Set(v.flat().map(row => row.overhang_id))
    const helices = new Set([...c.flatMap(rows => rows.flatMap(row =>
      (row.surface_strands ?? []).map(r => r.helix_id))), ...p.flatMap(row =>
      (row?.biotin_dna ?? []).map(d => d.helix_id))])
    const clusters = [a, b].map(d => (d?.cluster_transforms ?? []).filter(cluster =>
      links.has(cluster.overhang_duplex_driver_id) || (cluster.helix_ids ?? []).some(h => helices.has(h))))
    if (changed(clusters[0], clusters[1]) || geometryChanged &&
        changed(ownedGeometry(0, p[0], c[0]), ownedGeometry(1, p[1], c[1]))) result.add(id)
  }
  return result
}

/** Autosave returns fresh objects; only rendering inputs warrant a rebuild. */
export function nanoparticleRenderInputsChanged(next, previous) {
  return changedNanoparticleIds(next, previous).size > 0
}
