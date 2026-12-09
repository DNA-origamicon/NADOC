import { showChoice } from './primitives/confirm.js'

// Only known metadata/sequence operations are transparent. New or unknown
// operations must invalidate the check rather than hide a necessary realization.
const METADATA_SNAPSHOTS = new Set([
  'assign-scaffold-sequence', 'assign-staple-sequences', 'strand-sequence',
])
const METADATA_MINOR = new Set(['helix-label', 'helix-reorder', 'strands-color-bulk'])
const STRAND_METADATA = new Set(['strand_id', 'name', 'color', 'notes', 'sequence'])

function metadataOnly(entry) {
  if (METADATA_MINOR.has(entry.op_subtype)) return true
  return entry.op_subtype === 'strand-patch' && entry.params != null
    && Object.keys(entry.params).every(key => STRAND_METADATA.has(key))
}

/** Read only the active history suffix, never geometry, snapshots or the server.
 * Returns the visible, one-based F number of the latest still-valid check.
 * No cache: undo/redo, seek, document switches and history edits are immediate.
 */
export function checkedLoopSkipFeature(design) {
  const log = design?.feature_log ?? []
  const cursor = design?.feature_log_cursor ?? -1
  const end = cursor === -1 ? log.length - 1 : Math.min(cursor, log.length - 1)
  for (let i = end; i >= 0; --i) {
    const entry = log[i]
    if (entry.suppressed) continue
    if (entry.feature_type === 'routing-cluster') {
      const children = entry.children ?? []
      const sub = i === cursor ? design.feature_log_sub_cursor : null
      const last = sub == null || sub === -1 ? children.length - 1 : sub
      for (let j = Math.min(last, children.length - 1); j >= 0; --j) {
        if (!children[j].suppressed && !metadataOnly(children[j])) return null
      }
      continue
    }
    if (entry.feature_type === 'snapshot') {
      if (entry.op_kind === 'apply-loop-skips') return i + 1
      if (METADATA_SNAPSHOTS.has(entry.op_kind)) continue
    }
    return null
  }
  return null
}

/** Synchronous guard: the informational popup opens before the caller returns. */
export function showLoopSkipAlreadyChecked(design, popup = showChoice) {
  const feature = checkedLoopSkipFeature(design)
  if (feature == null) return false
  void popup({
    title: 'Add loops/skips',
    message: `no new geometry requires loops and skips. Feature log already has loops and skips checks at F[${feature}]`,
    choices: [{ label: 'OK', value: true }],
    vr: true,
  })
  return true
}
