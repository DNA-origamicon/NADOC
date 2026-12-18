// Weak keys on both ends avoid retaining the previous scene or an undo chain.
const receipts = new WeakMap()
export function mergedRows(previous, geometry) {
  return receipts.get(previous)?.get(geometry)
}

// A missing axis list means the operation preserves axes. An explicit list
// replaces the changed scope, including deletions and synthetic carriers.
export function mergeGeometry(previous, axes, ids, rows, replacementAxes) {
  const changed = new Set(ids)
  const geometry = previous.filter(n => !changed.has(n.helix_id)).concat(rows)
  if (rows.every(n => changed.has(n.helix_id))) {
    if (!receipts.has(previous)) receipts.set(previous, new WeakMap())
    receipts.get(previous).set(geometry, { changed, rows })
  }
  if (replacementAxes === undefined) return { geometry, axes }
  const retained = { ...axes }
  for (const id of changed) delete retained[id]
  return { geometry, axes: Object.assign(retained, replacementAxes) }
}

// The matrix patcher indexes one entry per site. Any repeated site or change
// of address needs structural replacement, even when counts happen to match.
export function patchSites(previous, next, changed) {
  const key = n => n.helix_id + ':' + n.bp_index + ':' + n.direction
  const sites = new Map()
  for (const n of previous) {
    if (!changed.has(n.helix_id)) continue
    const id = key(n)
    if (n.copy_k || sites.has(id)) return null
    sites.set(id, n)
  }
  const pairs = []
  for (const n of next) {
    if (!changed.has(n.helix_id)) continue
    const id = key(n)
    if (n.copy_k || !sites.has(id)) return null
    pairs.push([id, sites.get(id), n])
    sites.delete(id)
  }
  return sites.size ? null : pairs
}
