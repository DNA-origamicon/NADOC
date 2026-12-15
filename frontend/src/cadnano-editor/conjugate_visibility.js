import { conjugateStrandRefs } from '../scene/element_clipboard.js'

// Only remove rows exclusively occupied by conjugates. Empty lattice rows and
// host helices shared with a bound strand are still editable.
export function editorViewDesign(design, showConjugates) {
  if (!design || showConjugates) return design
  const owners = [
    ...(design.protein_attachments ?? []).map(a => ({ kind: 'protein', id: a.id })),
    ...(design.nanoparticle_conjugations ?? []).map(c => ({ kind: 'nanoparticle', id: c.nanoparticle_id })),
    ...(design.nanoparticles ?? []).map(p => ({ kind: 'nanoparticle', id: p.id })),
  ]
  const hidden = new Set(conjugateStrandRefs(design, owners).map(ref => ref.id))
  if (!hidden.size) return design

  const hiddenHelices = new Set()
  const strands = design.strands.filter(s => {
    if (!hidden.has(s.id)) return true
    for (const domain of s.domains ?? []) hiddenHelices.add(domain.helix_id)
    return false
  })
  for (const strand of strands) {
    for (const domain of strand.domains ?? []) hiddenHelices.delete(domain.helix_id)
  }
  // An extruded lattice cell remains editable even if its only strand is hidden.
  for (const h of design.helices) if (h.grid_pos) hiddenHelices.delete(h.id)
  const helices = design.helices.flatMap((h, index) =>
    hiddenHelices.has(h.id) ? [] : [h.label == null ? { ...h, label: index } : h])
  const crossovers = (design.crossovers ?? []).filter(x =>
    !hiddenHelices.has(x.half_a?.helix_id) && !hiddenHelices.has(x.half_b?.helix_id))
  return { ...design, strands, helices, crossovers }
}

// Reorder commands need the full permutation. Keep hidden rows in their slots.
export function fullHelixOrder(helices, orderedIds) {
  if (helices.length === orderedIds.length) return orderedIds
  const visible = new Set(orderedIds)
  let i = 0
  return helices.map(h => visible.has(h.id) ? orderedIds[i++] : h.id)
}
