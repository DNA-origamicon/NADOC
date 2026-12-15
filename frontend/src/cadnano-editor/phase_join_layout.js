/** New Joins keep the original helix IDs. Only legacy Joins (v1–4)
 * need a map from the additional right arm to its original crossbar row.
 * Match within the recorded fixed cluster and frame, never by cell alone.
 */
export function legacyJoinArms(design) {
  const arms = new Map()
  if (!design?.helices?.some(h => h.phase_miter?.paired)) return arms
  const byId = new Map(design.helices.map(h => [h.id, h]))
  for (const entry of design.feature_log ?? []) {
    const params = entry.params
    if (entry.suppressed || entry.op_kind !== 'cluster-join' || params?.method !== 'phase_join' ||
        ![1,2,3,4].includes(params.phase_join_version)) continue
    const fixed = design.cluster_transforms?.find(c => c.id === params.fixed_cluster_id)
    const cells = new Map()
    for (const id of fixed?.helix_ids ?? []) {
      const h = byId.get(id)
      if (!h?.grid_pos || !h.phase_miter?.paired || h.phase_miter.moving || h.phase_miter_right) continue
      const key = JSON.stringify([h.lattice_frame_id, ...h.grid_pos])
      if (!cells.has(key)) cells.set(key, [])
      cells.get(key).push(h)
    }
    for (const pieces of cells.values()) {
      if (pieces.length !== 2) continue
      const left = pieces.find(h => h.phase_miter.paired.step === 1)
      const right = pieces.find(h => h.phase_miter.paired.step === -1)
      if (left && right && left.bp_start + left.length_bp <= right.bp_start) arms.set(right.id, left.id)
    }
  }
  return arms
}

/** Legacy Joins emitted the straight residuals first, then alternating arm
 * pairs. Restore cluster order until the user explicitly reorders rows. */
export function groupJoinRows(design, groups) {
  if (!design?.helices?.some(h => h.phase_miter?.paired)) return null
  const history = design.feature_log ?? []
  const join = history.findLastIndex(f => !f.suppressed && f.op_kind === 'cluster-join' &&
    f.params?.method === 'phase_join')
  if (join < 0 || history.slice(join + 1).some(f => !f.suppressed &&
      f.children?.some(c => !c.suppressed && c.op_subtype === 'helix-reorder'))) return null
  const { fixed_cluster_id, moving_cluster_id } = history[join].params
  const clusters = [fixed_cluster_id, moving_cluster_id].map(id =>
    design.cluster_transforms?.find(c => c.id === id))
  if (!clusters.every(c => c?.helix_ids?.length)) return null

  const byId = new Map(groups.map(g => [g[0].id, g]))
  const owners = new Map()
  const ordered = []
  for (const cluster of clusters) {
    for (const id of cluster.helix_ids) {
      if (!byId.has(id)) continue
      if (owners.has(id)) return null
      owners.set(id, cluster.id)
      ordered.push(byId.get(id))
    }
  }
  // Preserve any other rows added since the Join in their current slots.
  let i = 0
  for (let slot = 0; slot < groups.length; slot++) {
    if (owners.has(groups[slot][0].id)) groups[slot] = ordered[i++]
  }
  return owners
}
