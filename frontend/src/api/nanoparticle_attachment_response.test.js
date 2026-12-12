import { expect, it, vi } from 'vitest'
import { decodeNanoparticleAttachmentUpdate } from './nanoparticle_attachment_response.js'
import { createPartRepairEndpoints } from './part_repair_endpoints.js'

function fixture() {
  const context = { docId: 'doc', designId: 'part', loadoutId: null, revision: 4 }
  const design = { id: 'part', feature_log_cursor: -1, feature_log: [{ id: 'first', params: { retained: true } }],
    helices: [{ id: 'moving' }, { id: 'keep' }], strands: [], nanoparticles: [{ id: 'np' }],
    metadata: { name: 'retained' }, recipe_root: { retained: true } }
  const state = { docId: 'doc', revision: 4, design, geometry: [{ helix_id: 'keep' }], straightGeometry: [] }
  const bucket = { bp: [1], bb: [[1, 2, 3]], bs: [[2, 3, 4]], bn: [[1, 0, 0]], at: [[0, 0, 1]],
    sp: [[2, 3, 4]], sq: [[0, 0, 0, 1]], pv: ['native-full-o5-v1'], sid: ['surface'] }
  const update = { version: 1, kind: 'nanoparticle-attach-overhang', doc_id: 'doc', design_id: 'part',
    base_revision: 4, revision: 5, design_patch: { fields: { feature_log_cursor: -1 }, collections: {
      helices: { upsert: [{ id: 'moving', native: true }, { id: 'new' }], remove: [] },
    } }, feature_log_append: [{ id: 'attached', op_kind: 'nanoparticle-attach-overhang', params: { target: 'oh' } }],
    partial_geometry: true, changed_helix_ids: ['moving', 'new'],
    nucleotides_compact: { moving: { FORWARD: bucket } }, helix_axes: [{ helix_id: 'moving' }] }
  const receipt = { job_id: 'job', status: 'committed', design_id: 'part', revision: 5, local_update: update }
  return { context, design, state, update, receipt }
}

it('adopts exact native changes while retaining unchanged authoring references and complete history', () => {
  const f = fixture(), result = decodeNanoparticleAttachmentUpdate(f.receipt, f.context, f.state)
  expect(result.design.helices.map(h => h.id)).toEqual(['moving', 'keep', 'new'])
  expect(result.design.helices[1]).toBe(f.design.helices[1])
  expect(result.design.nanoparticles).toBe(f.design.nanoparticles)
  expect(result.design.metadata).toBe(f.design.metadata)
  expect(result.design.feature_log[0]).toBe(f.design.feature_log[0])
  expect(result.design.feature_log[1]).toBe(f.update.feature_log_append[0])
  expect(result.nucleotides[0]).toMatchObject({ helix_id: 'moving', backbone_position: [1, 2, 3],
    slab_quaternion: [0, 0, 0, 1], placement_source: 'native-full-o5-v1' })
  expect(result.partial_geometry).toBe(true)
  expect(result.native_attachment_source.sourceDesign).toBe(f.state.design)
  expect(result.native_attachment_source.sourceGeometry).toBe(f.state.geometry)
  expect(result.native_attachment_source.sourceStraightGeometry).toBe(f.state.straightGeometry)
  expect(result.native_attachment_source).toMatchObject({ baseRevision: 4, revision: 5 })
  expect(f.design.helices).toEqual([{ id: 'moving' }, { id: 'keep' }])
})

it('preserves explicit native collection order and deletions', () => {
  const f = fixture()
  f.update.design_patch.collections.helices = { upsert: [{ id: 'new' }], remove: ['moving'], order: ['new', 'keep'] }
  const result = decodeNanoparticleAttachmentUpdate(f.receipt, f.context, f.state)
  expect(result.design.helices.map(h => h.id)).toEqual(['new', 'keep'])
  expect(result.design.helices[1]).toBe(f.design.helices[1])
})

it.each([
  f => { f.state.revision = 5 },
  f => { f.state.docId = 'other' },
  f => { f.update.base_revision = 3 },
  f => { f.update.design_patch.fields.id = 'other' },
  f => { f.update.design_patch.fields.recipe_root = {} },
  f => { f.update.design_patch.collections.helices.order = ['moving', 'new', 'new'] },
  f => { f.update.design_patch.collections.helices.upsert.push({ id: 'moving' }) },
  f => { f.update.feature_log_append[0].id = 'first' },
  f => { f.update.helix_axes.push({ helix_id: 'undeclared' }) },
  f => { f.update.nucleotides_compact.moving.FORWARD.sp = [] },
  f => { f.state.geometry = null },
])('rejects a stale, incomplete or malformed native update without mutating its source', mutate => {
  const f = fixture(), before = structuredClone(f.design)
  mutate(f)
  expect(() => decodeNanoparticleAttachmentUpdate(f.receipt, f.context, f.state)).toThrow()
  expect(f.design).toEqual(before)
})

it('requires the straight baseline before adopting a posed partial update', () => {
  const f = fixture()
  Object.assign(f.update, { straight_geometry_partial: true, straight_positions_by_helix: {}, straight_helix_axes: [] })
  expect(decodeNanoparticleAttachmentUpdate(f.receipt, f.context, f.state).straight_geometry_partial).toBe(true)
  f.state.straightGeometry = null
  expect(() => decodeNanoparticleAttachmentUpdate(f.receipt, f.context, f.state)).toThrow('straight geometry')
})

it('uses the committed native receipt without whole-design refresh or baseline cloning', async () => {
  const f = fixture(), request = vi.fn(), apply = vi.fn()
  const api = createPartRepairEndpoints({ request, apply, attachmentState: () => f.state })
  const result = await api.refreshCommitted(f.receipt, { context: f.context })
  expect(result.native_attachment_update).toBe(true)
  expect(request).not.toHaveBeenCalled()
  expect(apply).not.toHaveBeenCalled()
})
