import { mergedRows } from '../viewer/geometry_merge.js'
import { Vector3 } from 'three'
import { setNativePoseMap } from '../viewer/native_placement.js'

// Attachment updates also have a dedicated revision-checked receipt.
function attachmentDelta(state, previousState) {
  const update = state?.nativeAttachmentUpdate
  if (!update || !previousState
      || update.sourceDesign !== previousState.currentDesign
      || update.sourceGeometry !== previousState.currentGeometry
      || update.sourceStraightGeometry !== previousState.straightGeometry
      || update.sourceStraightHelixAxes !== previousState.straightHelixAxes
      || update.design !== state.currentDesign || update.geometry !== state.currentGeometry
      || update.straightGeometry !== state.straightGeometry
      || update.straightHelixAxes !== state.straightHelixAxes
      || !Number.isSafeInteger(update.baseRevision) || update.baseRevision < 0
      || update.revision !== update.baseRevision + 1
      || !Array.isArray(update.changedHelixIds) || !update.changedHelixIds.length
      || !Array.isArray(update.straightNucleotides)
      || !update.straightAxes || typeof update.straightAxes !== 'object'
      || Array.isArray(update.straightAxes)) return null
  const changed = new Set(update.changedHelixIds)
  if (changed.size !== update.changedHelixIds.length
      || update.changedHelixIds.some(id => typeof id !== 'string' || !id)
      || update.straightNucleotides.some(nuc => !changed.has(nuc?.helix_id))
      || Object.keys(update.straightAxes).some(id => !changed.has(id))) return null
  return { update, changed }
}

function nucleotideMaps(geometry, baseVectors) {
  const positions = new Map(), normals = new Map(), bases = new Map(), helixKeys = new Map()
  for (const nuc of geometry ?? []) {
    const key = `${nuc.helix_id}:${nuc.bp_index}:${nuc.direction}`
    setNativePoseMap(positions, new Vector3(...nuc.backbone_position), nuc)
    if (!helixKeys.has(nuc.helix_id)) helixKeys.set(nuc.helix_id, new Set())
    helixKeys.get(nuc.helix_id).add(key)
    if (baseVectors) {
      normals.set(key, new Vector3(...nuc.base_normal))
      if (nuc.base_position) bases.set(key, new Vector3(...nuc.base_position))
    }
  }
  return { positions, normals, bases, helixKeys }
}

function axisMap(axes) {
  return new Map(Object.entries(axes ?? {}).map(([id, ax]) => [id, {
    start: new Vector3(...ax.start), end: new Vector3(...ax.end),
    // Native per-domain endpoints are needed for curved multi-segment axes.
    segments: ax.segments ?? null,
  }]))
}

/** A controller-owned native pose map, indexed by carrier for exact local edits.
 * Complete native records/copies still pass the normal placement validator.
 * Geometry remains authoritative; this cache never derives molecular poses.
 */
export function createStraightPoseCache({ baseVectors = false } = {}) {
  let sourceGeometry, sourceAxes, maps = nucleotideMaps(null, baseVectors), axes = new Map()
  return {
    get positions() { return maps.positions },
    get normals() { return maps.normals },
    get bases() { return maps.bases },
    get axes() { return axes },
    updateGeometry(geometry, { state, previousState, force = false } = {}) {
      if (!force && geometry === sourceGeometry) return
      const attachment = attachmentDelta(state, previousState)
      const delta = !force && mergedRows(sourceGeometry, geometry) ||
        (attachment && sourceGeometry === attachment.update.sourceStraightGeometry
          && Array.isArray(sourceGeometry) && geometry === attachment.update.straightGeometry
          ? { changed: attachment.changed, rows: attachment.update.straightNucleotides } : null)
      if (delta) {
        // Build and validate all replacements before altering the live maps.
        const replacements = nucleotideMaps(delta.rows, baseVectors)
        for (const id of delta.changed) {
          for (const key of maps.helixKeys.get(id) ?? []) {
            maps.positions.delete(key); maps.normals.delete(key); maps.bases.delete(key)
          }
          maps.helixKeys.delete(id)
        }
        for (const name of ['positions', 'normals', 'bases', 'helixKeys']) {
          for (const [key, value] of replacements[name]) maps[name].set(key, value)
        }
      } else maps = nucleotideMaps(geometry, baseVectors)
      sourceGeometry = geometry
    },
    updateAxes(value, { state, previousState, force = false } = {}) {
      if (!force && value === sourceAxes) return
      const delta = attachmentDelta(state, previousState)
      if (delta && sourceAxes === delta.update.sourceStraightHelixAxes
          && value === delta.update.straightHelixAxes) {
        const replacements = axisMap(delta.update.straightAxes)
        for (const id of delta.changed) axes.delete(id)
        for (const [id, axis] of replacements) axes.set(id, axis)
      } else axes = axisMap(value)
      sourceAxes = value
    },
  }
}
