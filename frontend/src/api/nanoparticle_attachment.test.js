import { afterEach, expect, it, vi } from 'vitest'
import { attachNanoparticleToOverhang, prepareNanoparticleAttachment, _request,
  _syncFromDesignResponse, resetRevisionWatermark } from './client.js'
import { store } from '../state/store.js'
import { createPartRepairEndpoints } from './part_repair_endpoints.js'

afterEach(() => {
  vi.unstubAllGlobals()
  resetRevisionWatermark()
  store.setState({ currentDesign: null, lastError: null })
})

it('starts picker preparation while a passive readiness read is still pending', async () => {
  store.setState({ assemblyActive: false, featureSeekPending: false })
  await _syncFromDesignResponse({ revision: 7, design: {
    id: 'attachment-test', helices: [], strands: [], feature_log: [],
  } }, { skipGeometry: true })
  let releaseRead, readStarted
  const started = new Promise(resolve => { readStarted = resolve })
  const response = json => ({ ok: true, status: 200, headers: new Headers(), json: async () => json })
  vi.stubGlobal('fetch', vi.fn(url => {
    if (url.endsWith('/design/readiness')) {
      readStarted()
      return new Promise(resolve => { releaseRead = () => resolve(response({})) })
    }
    return Promise.resolve(response({ warmup_id: 'picker-worker', status: 'warming' }))
  }))
  const background = _request('GET', '/design/readiness', undefined, { suppressBusy: true })
  await started
  const preparation = prepareNanoparticleAttachment('particle')
  try {
    expect(fetch.mock.calls.map(([url]) => url)).toContain(
      '/api/design/nanoparticles/particle/attach-overhang/prepare')
    expect(await preparation).toMatchObject({ warmup_id: 'picker-worker' })
  } finally {
    releaseRead()
    await Promise.allSettled([background, preparation])
  }
})

it('propagates an attachment rejection instead of reporting a successful selection', async () => {
  store.setState({ assemblyActive: false, featureSeekPending: false })
  await _syncFromDesignResponse({ revision: 7, design: {
    id: 'attachment-test', helices: [], strands: [], feature_log: [],
  } }, { skipGeometry: true })
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: false, status: 422, headers: new Headers(),
    json: async () => ({ detail: 'This overhang is already occupied.' }),
  })))
  await expect(attachNanoparticleToOverhang('particle', 'target')).rejects.toThrow('already occupied')
  const body = JSON.parse(fetch.mock.calls[0][1].body)
  expect(body.expected_design_id).toBe('attachment-test')
  expect(body.overhang_id).toBe('target')
})

it('waits and commits an attachment without waiting for a passive readiness response', async () => {
  store.setState({ assemblyActive: false, featureSeekPending: false })
  let releaseRead, readStarted
  const started = new Promise(resolve => { readStarted = resolve })
  const response = json => ({ ok: true, status: 200, headers: new Headers(), json: async () => json })
  vi.stubGlobal('fetch', vi.fn(url => {
    if (url.endsWith('/design/readiness')) {
      readStarted()
      return new Promise(resolve => { releaseRead = () => resolve(response({})) })
    }
    return Promise.resolve(response({ job_id: 'attachment', status: url.endsWith('/commit') ? 'committed' : 'complete' }))
  }))
  const background = _request('GET', '/design/readiness', undefined, { suppressBusy: true })
  await started
  const api = createPartRepairEndpoints({ request: _request }), context = { docId: 'origin' }
  let waiting, committing
  try {
    waiting = api.waitAttachment('attachment', { context })
    expect(fetch.mock.calls.map(([url]) => url)).toContain(
      '/api/design/features/evaluation/jobs/attachment/attachment-completion?wait_ms=1000')
    await waiting
    committing = api.commit('attachment', { context, interactive: true })
    for (let i = 0; i < 8; i++) await Promise.resolve()
    expect(fetch.mock.calls.map(([url]) => url)).toContain(
      '/api/design/features/evaluation/jobs/attachment/commit')
    expect(await committing).toMatchObject({ status: 'committed' })
  } finally {
    releaseRead()
    await Promise.allSettled([background, waiting, committing])
  }
})

it('atomically replaces native posed and straight geometry axes while retaining unchanged records', async () => {
  const design = { id: 'attachment-test', helices: [], strands: [], feature_log: [] }
  const nuc = helix_id => ({ helix_id, backbone_position: [1, 2, 3] })
  const keep = nuc('keep'), moving = nuc('moving')
  const axis = helix_id => ({ helix_id, start: [0, 0, 0], end: [0, 0, 1] })
  const bucket = { FORWARD: { bp: [1], bb: [[1, 2, 3]], bs: [[2, 3, 4]], bn: [[1, 0, 0]],
    at: [[0, 0, 1]], sp: [[2, 3, 4]], sq: [[0, 0, 0, 1]], pv: ['native-full-o5-v1'] } }
  await _syncFromDesignResponse({ revision: 7, design, nucleotides: [keep, moving],
    helix_axes: [axis('keep'), axis('moving')],
    straight_positions_by_helix: { keep: bucket, moving: bucket },
    straight_helix_axes: [axis('keep'), axis('moving')] })
  const source = store.getState(), straightKeep = source.straightGeometry[0]
  await _syncFromDesignResponse({ revision: 8, design: { ...design, feature_log: [{ id: 'attachment' }] },
    native_attachment_source: { sourceDesign: source.currentDesign, sourceGeometry: source.currentGeometry,
      sourceStraightGeometry: source.straightGeometry, sourceStraightHelixAxes: source.straightHelixAxes,
      baseRevision: 7, revision: 8 },
    native_attachment_update: true, partial_geometry: true, changed_helix_ids: ['moving'],
    nucleotides: [], helix_axes: [], straight_geometry_partial: true,
    straight_positions_by_helix: {}, straight_helix_axes: [] })
  const state = store.getState()
  expect(state.currentGeometry).toEqual([keep])
  expect(state.currentGeometry[0]).toBe(keep)
  expect(Object.keys(state.currentHelixAxes)).toEqual(['keep'])
  expect(state.straightGeometry).toEqual([straightKeep])
  expect(state.straightGeometry[0]).toBe(straightKeep)
  expect(Object.keys(state.straightHelixAxes)).toEqual(['keep'])
  expect(state.nativeAttachmentUpdate.design).toBe(state.currentDesign)
  expect(state.nativeAttachmentUpdate.geometry).toBe(state.currentGeometry)
  expect(state.nativeAttachmentUpdate.sourceDesign).toBe(source.currentDesign)
  expect(state.nativeAttachmentUpdate.sourceGeometry).toBe(source.currentGeometry)
  expect(state.nativeAttachmentUpdate.sourceStraightGeometry).toBe(source.straightGeometry)
  expect(state.nativeAttachmentUpdate.sourceStraightHelixAxes).toBe(source.straightHelixAxes)
  expect(state.nativeAttachmentUpdate.straightGeometry).toBe(state.straightGeometry)
  expect(state.nativeAttachmentUpdate.straightHelixAxes).toBe(state.straightHelixAxes)
  expect(state.nativeAttachmentUpdate).toMatchObject({ baseRevision: 7, revision: 8,
    changedHelixIds: ['moving'], straightNucleotides: [], straightAxes: {} })
})
