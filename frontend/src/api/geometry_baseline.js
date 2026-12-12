/** One private native projection. Scene/animation arrays never become evidence. */
const fields = ['nucleotides_compact', 'helix_axes', 'straight_positions_by_helix', 'straight_helix_axes']
const keyValid = key => typeof key === 'string' && /^[a-f0-9]{64}$/.test(key)
const sameOwner = (a, b) => a?.docId === b?.docId && a?.designId === b?.designId && a?.loadoutId === b?.loadoutId
const buckets = value => value && typeof value === 'object' && !Array.isArray(value)

export function createGeometryBaseline() {
  let entry = null
  return {
    capture(context) { return sameOwner(entry?.context, context) && entry.context.revision === context.revision ? entry : null },
    remember(packet, context) {
      if (!keyValid(packet.geometry_key) || !buckets(packet.nucleotides_compact) || !Array.isArray(packet.helix_axes)) return
      if (sameOwner(entry?.context, context) && entry.context.revision > context.revision) return
      const projection = Object.fromEntries(fields.filter(field => Object.hasOwn(packet, field)).map(field => [field, packet[field]]))
      const { docId, designId, loadoutId, revision } = context
      entry = { key: packet.geometry_key, context: { docId, designId, loadoutId, revision }, projection: structuredClone(projection) }
    },
    resolve(packet, baseline) {
      const delta = packet.geometry_delta
      if (!delta) return packet
      if (!baseline || Object.hasOwn(packet, 'nucleotides') || delta.version !== 1 || delta.base_key !== baseline.key
          || !keyValid(delta.target_key) || packet.geometry_key !== delta.target_key
          || !Array.isArray(delta.changed_helix_ids) || !delta.changed_helix_ids.length
          || delta.changed_helix_ids.some(id => typeof id !== 'string' || !id)
          || typeof delta.has_straight !== 'boolean') throw new Error('Geometry patch baseline is unavailable or invalid')
      const changed = new Set(delta.changed_helix_ids)
      if (changed.size !== delta.changed_helix_ids.length) throw new Error('Geometry patch repeats a helix')
      const mergeBuckets = (before, patch) => {
        if (!buckets(patch) || Object.keys(patch).some(id => !changed.has(id))) throw new Error('Geometry patch has an undeclared bucket')
        return { ...Object.fromEntries(Object.entries(before ?? {}).filter(([id]) => !changed.has(id))), ...patch }
      }
      const mergeAxes = (before, patch) => {
        if (!Array.isArray(patch) || patch.some(a => !changed.has(a?.helix_id))) throw new Error('Geometry patch has an undeclared axis')
        return [...(before ?? []).filter(a => !changed.has(a.helix_id)), ...patch]
      }
      const base = baseline.projection
      const projection = { nucleotides_compact: mergeBuckets(base.nucleotides_compact, packet.nucleotides_compact),
        helix_axes: mergeAxes(base.helix_axes, packet.helix_axes) }
      if (delta.has_straight) {
        // The server requires an exact straight baseline for posed sources.
        // A source without a pose cannot safely infer the thin straight codec here.
        if (!base.straight_positions_by_helix || !base.straight_helix_axes) throw new Error('Straight geometry baseline is unavailable')
        projection.straight_positions_by_helix = mergeBuckets(base.straight_positions_by_helix, packet.straight_positions_by_helix)
        projection.straight_helix_axes = mergeAxes(base.straight_helix_axes, packet.straight_helix_axes)
      }
      const { geometry_delta: _delta, straight_positions_by_helix: _straight, straight_helix_axes: _axes, ...rest } = packet
      // Own every returned array: concurrent refreshes may still hold baseline.
      return { ...rest, ...structuredClone(projection) }
    },
  }
}
