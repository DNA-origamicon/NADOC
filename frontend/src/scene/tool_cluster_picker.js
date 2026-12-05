/** Tool-owned cluster hover, using the selection manager's ordinary snap resolver. */
export function createToolClusterPicker({ getDesign, exact, nearest, entries, position, show, clear }) {
  return {
    clear,
    pick(clientX, clientY, allowedIds) {
      const allowed = new Set(allowedIds)
      const design = getDesign()
      const clusters = (design?.cluster_transforms ?? []).filter(c => allowed.has(c.id))
      const owners = new Map(clusters.flatMap(c => c.helix_ids.map(id => [id,c.id])))
      const eligible = entry => owners.has(entry.nuc.helix_id)
      const hit = exact(clientX,clientY)
      const entry = hit && eligible(hit) ? hit : nearest(clientX,clientY,eligible)
      if (!entry) { clear(); return null }
      const id = owners.get(entry.nuc.helix_id)
      show(entries().filter(e => owners.get(e.nuc.helix_id) === id).map(e => ({...e,pos:position(e)})))
      return id
    },
  }
}
