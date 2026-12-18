/** Cell coordinates are local to a lattice frame, including Sweep segments. */
export function crossoverCellKey(helix, row, col) {
  return JSON.stringify([helix?.lattice_frame_id ?? null, row, col])
}

/** Older braces reuse the wheel's unframed grid. Keep every segment so the
 * per-bp coverage checks can select it, and disambiguate reused coordinates
 * by cluster on both sides. A unique cell pair can still span a cluster split.
 */
export function indexCrossoverNeighbors(rows, helices, clusters = []) {
  const owner = new Map()
  for (const c of clusters) for (const hid of c.helix_ids) owner.set(hid, c.id)
  const cells = new Map()
  const sourceKeys = new Map()
  for (const [hid, info] of rows) {
    const key = crossoverCellKey(helices.get(hid), info.cell.row, info.cell.col)
    sourceKeys.set(hid, key)
    if (!cells.has(key)) cells.set(key, [])
    cells.get(key).push({ hid, info })
  }
  return (hid, row, col) => {
    const targets = cells.get(crossoverCellKey(helices.get(hid), row, col))
    if (!targets) return []
    if (targets.length === 1 && cells.get(sourceKeys.get(hid)).length === 1) return targets
    return targets.filter(target => owner.get(hid) === owner.get(target.hid))
  }
}
