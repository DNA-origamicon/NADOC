import { domainLineKey, domainEndKey, xoverKey, forcedLigKey, loopSkipKey } from './element_keys.js'
import { selectionRefKey } from '../scene/selection_ref.js'
import { clusterMemberFilter } from '../scene/cluster_entries.js'

/** Resolve feature refs to exact cadnano elements on document updates. */
export function featureElementIndex(design) {
  const index = new Map(), domains = []
  for (const strand of design?.strands ?? []) {
    const all = []
    strand.domains.forEach((domain, domainIndex) => {
      const keys = [domainLineKey(domain), domainEndKey(domain, '5p'), domainEndKey(domain, '3p')]
      index.set(selectionRefKey({ kind: 'domain', strandId: strand.id, domainIndex }), keys)
      all.push(...keys)
      domains.push({ domain, domainIndex, strandId: strand.id, keys })
      for (const kind of ['overhang', 'extension']) if (domain[`${kind}_id`]) {
        const key = selectionRefKey({ kind, id: domain[`${kind}_id`] })
        index.set(key, [...(index.get(key) ?? []), ...keys])
      }
    })
    index.set(selectionRefKey({ kind: 'strand', id: strand.id }), all)
  }
  for (const cluster of design?.cluster_transforms ?? []) {
    const matches = clusterMemberFilter(cluster, design), keys = []
    for (const { domain, domainIndex, strandId, keys: domainKeys } of domains) {
      const lo = Math.min(domain.start_bp, domain.end_bp), hi = Math.max(domain.start_bp, domain.end_bp)
      for (let bp = lo; bp <= hi; bp++) if (matches?.({ helix_id: domain.helix_id, direction: domain.direction,
        strand_id: strandId, domain_index: domainIndex, bp_index: bp })) { keys.push(...domainKeys); break }
    }
    index.set(selectionRefKey({ kind: 'cluster', id: cluster.id }), keys)
  }
  for (const xo of design?.crossovers ?? [])
    index.set(selectionRefKey({ kind: 'crossover', id: xo.id }), [xoverKey(xo)])
  for (const fl of design?.forced_ligations ?? [])
    index.set(selectionRefKey({ kind: 'crossover', id: fl.id, subtype: 'forced_ligation' }), [forcedLigKey(fl)])
  return index
}

export function createFeatureHighlights(store, pathview) {
  let index = featureElementIndex(store.getState().design)
  store.subscribe((next, previous) => { if (next.design !== previous.design) index = featureElementIndex(next.design) })
  return refs => pathview.setFeatureHighlightKeys(refs.flatMap(ref => ref.kind === 'feature-loop-skip'
    ? [loopSkipKey(ref.helixId, ref.bpIndex, ref.delta)] : index.get(selectionRefKey(ref)) ?? []),
  refs.filter(ref => ref.kind === 'feature-loop-skip'))
}
