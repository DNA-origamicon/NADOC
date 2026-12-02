/** A retained numerical command needs the bounded history job transport. */
export function requiresRevertJob(design, index, subIndex = null) {
  if (!design?.recipe_root) return false
  const log = design.feature_log ?? []
  const retained = log.slice(0, index)
  if (subIndex != null && log[index]?.feature_type === 'routing-cluster')
    retained.push({ children: log[index].children.slice(0, subIndex) })
  return retained.some(row => (row.children ?? [row]).some(entry =>
    entry.params?.engine != null || entry.params?.placement_engine != null))
}
