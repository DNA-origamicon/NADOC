/** Active entries and their GPU writer while a structural replacement is live. */
export function structuralEntryOwnership(base, replacement, helixIds) {
  const changed = new Set(helixIds), owners = new WeakMap(), result = {}
  for (const field of ['backboneEntries', 'slabEntries', 'coneEntries']) {
    const retained = (base[field] ?? []).filter(e =>
      ![e.nuc, e.fromNuc, e.toNuc].some(n => n && changed.has(n.helix_id)))
    const added = replacement[field] ?? []
    result[field] = [...retained, ...added]
    for (const e of retained) owners.set(e, base)
    for (const e of added) owners.set(e, replacement)
  }
  return { ...result, owner: entry => owners.get(entry) ?? null }
}
