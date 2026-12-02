/** Canonical membership survives partial responses and historical displays. */
export function sidebarStapleGroups(design) {
  return (design.staple_groups ?? []).map(group => ({
    id: group.id, name: group.name, color: group.color ?? null,
    strandIds: [...(group.strand_ids ?? [])],
  }))
}
