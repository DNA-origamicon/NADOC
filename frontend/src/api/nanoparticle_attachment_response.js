import { expandCompactNucleotides } from '../viewer/geometry_codec.js'

const forbidden = new Set(['id', 'active_loadout_id', 'feature_log', 'recipe_root', 'input_sources',
  '__proto__', 'prototype', 'constructor'])
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && value.length > 0
const require = (condition, message) => { if (!condition) throw new Error(message) }

function patchCollection(before, patch) {
  require(Array.isArray(before) && object(patch) && Array.isArray(patch.upsert)
    && Array.isArray(patch.remove), 'Invalid attachment entity patch')
  const removed = new Set(patch.remove), updated = new Map()
  require(removed.size === patch.remove.length && patch.remove.every(identity), 'Invalid removed entity identity')
  for (const entity of patch.upsert) {
    require(object(entity) && identity(entity.id) && !updated.has(entity.id)
      && !removed.has(entity.id), 'Invalid updated entity identity')
    updated.set(entity.id, entity)
  }
  const result = []
  for (const entity of before) {
    if (removed.has(entity.id)) continue
    result.push(updated.get(entity.id) ?? entity)
    updated.delete(entity.id)
  }
  result.push(...updated.values())
  if (Object.hasOwn(patch, 'order')) {
    const order = patch.order, byId = new Map(result.map(entity => [entity.id, entity]))
    require(Array.isArray(order) && order.length === result.length && new Set(order).size === order.length
      && order.every(id => byId.has(id)), 'Invalid attachment entity order')
    return order.map(id => byId.get(id))
  }
  return result
}

/** Consume only a host-published native attachment result. The receipt binds the
 * patch to the exact source revision; unchanged authoring and geometry remain
 * owned by the current document. The normal refresh is the caller's fallback.
 */
export function decodeNanoparticleAttachmentUpdate(receipt, context, state) {
  const update = receipt?.local_update, source = state?.design
  require(object(update) && update.version === 1 && update.kind === 'nanoparticle-attach-overhang',
    'Unsupported attachment update')
  require(receipt.status === 'committed' && identity(receipt.job_id)
    && receipt.design_id === context.designId && receipt.revision === context.revision + 1
    && update.doc_id === (context.docId ?? '__default__') && state.docId === context.docId
    && update.design_id === context.designId && source?.id === context.designId
    && (source.active_loadout_id ?? null) === context.loadoutId
    && update.base_revision === context.revision && state.revision === context.revision
    && update.revision === receipt.revision, 'Attachment update source is unavailable')
  require(Array.isArray(state.geometry) && (!source.strands?.some(s => s.domains?.length)
    || state.geometry.length > 0), 'Attachment geometry baseline is unavailable')
  const patch = update.design_patch
  require(object(patch) && object(patch.fields) && object(patch.collections), 'Invalid attachment design patch')
  const design = { ...source }
  for (const [key, value] of Object.entries(patch.fields)) {
    require(!forbidden.has(key) && !Object.hasOwn(patch.collections, key)
      && Object.hasOwn(source, key), 'Invalid attachment field replacement')
    design[key] = value
  }
  for (const [key, value] of Object.entries(patch.collections)) {
    require(!forbidden.has(key) && Object.hasOwn(source, key) && Array.isArray(source[key]),
      'Unsupported attachment collection')
    design[key] = patchCollection(source[key], value)
  }
  const rows = update.feature_log_append
  require(Array.isArray(source.feature_log) && Array.isArray(rows) && rows.length === 1
    && object(rows[0]) && identity(rows[0].id)
    && !source.feature_log.some(row => row.id === rows[0].id), 'Invalid attachment feature append')
  design.feature_log = [...source.feature_log, rows[0]]
  const ids = update.changed_helix_ids, changed = new Set(ids)
  require(update.partial_geometry === true && Array.isArray(ids) && ids.length > 0
    && changed.size === ids.length && ids.every(identity), 'Invalid attachment geometry scope')
  require(object(update.nucleotides_compact) && Array.isArray(update.helix_axes)
    && Object.keys(update.nucleotides_compact).every(id => changed.has(id))
    && update.helix_axes.every(axis => changed.has(axis?.helix_id)), 'Undeclared attachment geometry')
  const nucleotides = expandCompactNucleotides(update.nucleotides_compact)
  const hasStraight = Object.hasOwn(update, 'straight_positions_by_helix')
  if (hasStraight) require(update.straight_geometry_partial === true
    && Array.isArray(state.straightGeometry) && object(update.straight_positions_by_helix)
    && Array.isArray(update.straight_helix_axes)
    && Object.keys(update.straight_positions_by_helix).every(id => changed.has(id))
    && update.straight_helix_axes.every(axis => changed.has(axis?.helix_id)),
  'Attachment straight geometry baseline is unavailable')
  return { design, revision: receipt.revision, partial_geometry: true, changed_helix_ids: ids,
    nucleotides, helix_axes: update.helix_axes, native_attachment_update: true,
    // Keep exact local source ownership after the wire receipt has passed its
    // document/loadout/revision guards. Scene caches may consume only this delta.
    native_attachment_source: { sourceDesign: source, sourceGeometry: state.geometry,
      sourceStraightGeometry: state.straightGeometry, sourceStraightHelixAxes: state.straightHelixAxes,
      baseRevision: context.revision, revision: receipt.revision },
    ...(hasStraight ? { straight_geometry_partial: true,
      straight_positions_by_helix: update.straight_positions_by_helix,
      straight_helix_axes: update.straight_helix_axes } : {}),
    ...Object.fromEntries(['validation', 'unligated_crossover_ids', 'simulation_freshness', 'placement_warnings', 'history_body_digests']
      .filter(key => Object.hasOwn(update, key)).map(key => [key, update[key]])) }
}
