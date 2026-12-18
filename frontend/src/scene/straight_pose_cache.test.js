import { mergeGeometry } from '../viewer/geometry_merge.js'
import { expect, it } from 'vitest'
import positions from './fixtures/native_animation_positions.json'
import { createStraightPoseCache } from './straight_pose_cache.js'
import { nativeMapPosition, validateNativePoseMap } from '../viewer/native_placement.js'

const nuc = (helix, shift = 0, copy = 0) => ({ ...structuredClone(positions[copy % 2]),
  helix_id: helix, copy_k: copy, direction: 'FORWARD',
  backbone_position: [shift, 1, 2], slab_position: [shift + 1, 2, 3] })
const axis = x => ({ start: [x, 0, 0], end: [x, 0, 10], segments: [{ start: [x, 0, 0], end: [x, 0, 3] }] })
function baseline() {
  return { currentDesign: { id: 'design' }, currentGeometry: [],
    straightGeometry: [nuc('fixed'), nuc('moving'), nuc('moving', 1, 1), nuc('deleted')],
    straightHelixAxes: { fixed: axis(0), moving: axis(1), deleted: axis(2) } }
}
function attachment(previous, revision = 1) {
  const changedHelixIds = ['moving', 'deleted', 'new'], straightNucleotides = [nuc('moving', 10), nuc('moving', 11, 1), nuc('new', 12)]
  const straightAxes = { moving: axis(10), new: axis(12) }
  const next = { currentDesign: { id: 'design' }, currentGeometry: [],
    straightGeometry: [...previous.straightGeometry.filter(n => !changedHelixIds.includes(n.helix_id)), ...straightNucleotides],
    straightHelixAxes: { fixed: previous.straightHelixAxes.fixed, ...straightAxes } }
  next.nativeAttachmentUpdate = { sourceDesign: previous.currentDesign, sourceGeometry: previous.currentGeometry,
    sourceStraightGeometry: previous.straightGeometry, sourceStraightHelixAxes: previous.straightHelixAxes,
    design: next.currentDesign, geometry: next.currentGeometry, straightGeometry: next.straightGeometry,
    straightHelixAxes: next.straightHelixAxes, baseRevision: revision, revision: revision + 1,
    changedHelixIds, straightNucleotides, straightAxes }
  return next
}
function update(cache, state, previousState) {
  const context = { state, previousState }
  cache.updateGeometry(state.straightGeometry, context)
  cache.updateAxes(state.straightHelixAxes, context)
}
function assertFresh(cache, state) {
  const fresh = createStraightPoseCache({ baseVectors: true })
  update(fresh, state)
  expect([...cache.positions.keys()].sort()).toEqual([...fresh.positions.keys()].sort())
  for (const [key, point] of fresh.positions) {
    const result = cache.positions.get(key)
    expect(result.nativeCopies.map(p => p.toArray())).toEqual(point.nativeCopies.map(p => p.toArray()))
    expect(result.nativeCopies.map(p => p.nativePlacement)).toEqual(point.nativeCopies.map(p => p.nativePlacement))
  }
  expect(cache.normals).toEqual(fresh.normals)
  expect(cache.bases).toEqual(fresh.bases)
  expect(cache.axes).toEqual(fresh.axes)
  expect(() => validateNativePoseMap(cache.positions)).not.toThrow()
}

it('replaces only indexed changed carriers and retains complete copied native poses across consecutive attachments', () => {
  const cache = createStraightPoseCache({ baseVectors: true })
  let previous = baseline()
  update(cache, previous)
  const fixed = cache.positions.get('fixed:0:FORWARD'), fixedAxis = cache.axes.get('fixed')
  for (const revision of [1, 2]) {
    const next = attachment(previous, revision)
    update(cache, next, previous)
    expect(cache.positions.get('fixed:0:FORWARD')).toBe(fixed)
    expect(cache.axes.get('fixed')).toBe(fixedAxis)
    expect(cache.positions.has('deleted:0:FORWARD')).toBe(false)
    expect(cache.axes.has('deleted')).toBe(false)
    expect(cache.positions.get('moving:0:FORWARD').nativeCopies).toHaveLength(2)
    const input = next.nativeAttachmentUpdate.straightNucleotides[1]
    const copy = nativeMapPosition(cache.positions, input, 1)
    expect(copy.nativePlacement.slab_quaternion).not.toBe(input.slab_quaternion)
    assertFresh(cache, next)
    previous = next
  }
})

it.each(['sourceDesign', 'sourceGeometry', 'sourceStraightGeometry', 'sourceStraightHelixAxes',
  'design', 'geometry', 'straightGeometry', 'straightHelixAxes', 'baseRevision', 'revision',
  'changedHelixIds', 'straightNucleotides', 'straightAxes'])('falls back to full authoritative maps on mismatched %s', field => {
  const cache = createStraightPoseCache({ baseVectors: true }), previous = baseline(), next = attachment(previous)
  update(cache, previous)
  const fixed = cache.positions.get('fixed:0:FORWARD')
  next.nativeAttachmentUpdate[field] = null
  update(cache, next, previous)
  expect(cache.positions.get('fixed:0:FORWARD')).not.toBe(fixed)
  assertFresh(cache, next)
})

it('does not scan the full geometry or axes on an exact admitted delta', () => {
  const cache = createStraightPoseCache(), previous = baseline(), next = attachment(previous)
  update(cache, previous)
  next.straightGeometry[Symbol.iterator] = () => { throw Error('Full geometry scanned') }
  const axes = new Proxy(next.straightHelixAxes, { ownKeys() { throw Error('Full axes scanned') } })
  next.straightHelixAxes = axes
  next.nativeAttachmentUpdate.straightHelixAxes = axes
  expect(() => update(cache, next, previous)).not.toThrow()
  expect(cache.positions.get('moving:0:FORWARD').x).toBe(10)
})

it('rebuilds after an uncached source, ordinary history change, or an undeclared delta carrier', () => {
  const cache = createStraightPoseCache({ baseVectors: true }), previous = baseline(), next = attachment(previous)
  update(cache, baseline())
  update(cache, next, previous)
  assertFresh(cache, next)
  const undo = baseline()
  update(cache, undo, next)
  assertFresh(cache, undo)
  const redo = attachment(undo)
  redo.nativeAttachmentUpdate.straightNucleotides.push(nuc('undeclared'))
  update(cache, redo, undo)
  assertFresh(cache, redo)
})

it('keeps the prior cache intact if a declared pose fails native validation', () => {
  const cache = createStraightPoseCache({ baseVectors: true }), previous = baseline(), next = attachment(previous)
  update(cache, previous)
  const fixed = cache.positions.get('fixed:0:FORWARD'), moving = cache.positions.get('moving:0:FORWARD')
  next.nativeAttachmentUpdate.straightNucleotides[1].slab_quaternion = [0, 0, 0, 0]
  expect(() => update(cache, next, previous)).toThrow()
  expect(cache.positions.get('fixed:0:FORWARD')).toBe(fixed)
  expect(cache.positions.get('moving:0:FORWARD')).toBe(moving)
  assertFresh(cache, previous)
})

it('retains unaffected straight positions only across the exact merged arrays', () => {
  const cache = createStraightPoseCache()
  const before = baseline().straightGeometry
  cache.updateGeometry(before)
  const initial = nativeMapPosition(cache.positions, before[0])
  const { geometry } = mergeGeometry(before, {}, ['moving','deleted'], [nuc('moving',5)])
  cache.updateGeometry(geometry)
  expect(nativeMapPosition(cache.positions, before[0])).toBe(initial)
  expect(nativeMapPosition(cache.positions, before[1]).x).toBe(5)
  expect(nativeMapPosition(cache.positions, before[3])).toBeUndefined()
  cache.updateGeometry(geometry.slice())
  expect(nativeMapPosition(cache.positions, before[0])).not.toBe(initial)
})
