import { selectionRefKey } from '../scene/selection_ref.js'

/** Build live entity footprints once per document update, never on a click. */
export function featureFootprints(design) {
  const entities = new Map(), helices = new Map()
  const add = (id, refs) => { if (id) entities.set(id, refs) }
  for (const strand of design?.strands ?? []) {
    add(strand.id, [{ kind: 'strand', id: strand.id }])
    strand.domains?.forEach((domain, domainIndex) => {
      const refs = helices.get(domain.helix_id) ?? []
      const ref = { kind: 'domain', strandId: strand.id, domainIndex }
      refs.push(ref); helices.set(domain.helix_id, refs)
      add(domain.id, [ref])
    })
  }
  for (const [id, refs] of helices) add(id, refs)
  for (const [field, kind] of [['overhangs', 'overhang'], ['extensions', 'extension'],
    ['proteins', 'protein'], ['nanoparticles', 'nanoparticle'], ['crossovers', 'crossover']])
    for (const entity of design?.[field] ?? []) add(entity.id, [{ kind, id: entity.id }])
  for (const cluster of design?.cluster_transforms ?? [])
    add(cluster.id, [{ kind: 'cluster', id: cluster.id }])
  for (const fl of design?.forced_ligations ?? []) add(fl.id, [{ kind: 'crossover', id: fl.id, subtype: 'forced_ligation' }])
  for (const deformation of design?.deformations ?? [])
    add(deformation.id, (deformation.affected_helix_ids ?? []).flatMap(id => helices.get(id) ?? []))
  for (const instance of design?.instances ?? []) add(instance.id, [{ kind: 'instance', id: instance.id }])
  const footprints = new Map()
  function footprint(entry) {
    const refs = new Map()
    const include = values => { for (const ref of values ?? []) refs.set(ref.kind === 'instance' ? `instance:${ref.id}` : selectionRefKey(ref), ref) }
    function visit(value) {
      if (typeof value === 'string') include(entities.get(value))
      else if (Array.isArray(value)) value.forEach(visit)
      else if (value && typeof value === 'object') Object.values(value).forEach(visit)
    }
    visit(entry.params); visit(entry.op_snapshot)
    visit(entry.cluster_id); visit(entry.overhang_ids); visit(entry.sub_domain_ids); visit(entry.deformation_id)
    // Fresh lattice extrusion inputs identify the authored cells. Resolve only
    // the original plane-qualified helices, not later coincident lattice frames.
    const p = entry.params ?? {}
    for (const cell of p.cells ?? []) include(helices.get(`h_${p.plane ?? 'XY'}_${cell[0]}_${cell[1]}`))
    if (entry.op_kind === 'assign-scaffold-sequence' && !p.strand_id && !p.cluster_id)
      for (const strand of design?.strands ?? []) if (strand.strand_type === 'scaffold') include(entities.get(strand.id))
    for (const child of entry.children ?? []) include(footprint(child))
    return [...refs.values()]
  }
  for (const [index, entry] of (design?.feature_log ?? []).entries()) {
    footprints.set(String(index + 1), footprint(entry))
    entry.children?.forEach((child, j) => footprints.set(`${index + 1}.${j}`, footprint(child)))
  }
  return footprints
}
