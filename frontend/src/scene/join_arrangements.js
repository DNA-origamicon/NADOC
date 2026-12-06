/** Server-owned topology plans; bp/seam edits reuse the same polarity catalog. */
export function createJoinArrangements(api) {
  const catalogs = new Map(), checks = new Map()
  const key = b => JSON.stringify(['expected_design_id','expected_revision','fixed_cluster_id','moving_cluster_id','side_face','end_face','quarter_turns','rotation_deg','corner_depth','algorithm_version','attachment_bp','intersection_angle_deg'].map(k=>b[k]))
  const checkKey = b => JSON.stringify([key(b), b.arrangement_id, b.attachment_bp, b.max_bridge_nt])
  return {
    peek: body => catalogs.get(key(body)),
    async load(body, signal) {
      const cached = catalogs.get(key(body)); if (cached) return cached
      const result = await api.getClusterJoinArrangements(body,{signal})
      if (!result || result.design_id !== body.expected_design_id || result.revision !== body.expected_revision) throw new Error('Arrangement catalog is stale. Refresh sites.')
      if (!result.valid) throw new Error((result.errors??[]).join(' · ') || 'Arrangement search failed.')
      if (!signal?.aborted) catalogs.set(key(body),result)
      return result
    },
    record(body,result) { checks.set(checkKey(body),result.valid ? 'fully checked' : 'not feasible') },
    options(body) { return (catalogs.get(key(body))?.arrangements??[]).map(a=>({...a,validation:checks.get(checkKey({...body,arrangement_id:a.id}))??'polarity compatible'})) },
    clear() { catalogs.clear(); checks.clear() },
  }
}
