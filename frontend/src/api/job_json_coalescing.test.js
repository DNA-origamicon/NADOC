import { VR_REPRESENTATIONS } from '../scene/vr_representations.js'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../state/store.js', () => ({
  store: { getState: () => ({}), setState: vi.fn(), subscribe: () => () => {} },
}))

import {
  enginesStatus, getVRStatus, getMdJob, getMdTrajectory, getSystemResources,
  launchNativeVR, listActiveJobs, listLibraryFiles, listSimJobs, listSimJobSnapshot,
  refreshNativeVRJobs, refreshNativeVRVisualization, sendVRTrajectoryFeedback,
} from './client.js'
import { docKey } from '../shared/doc_id.js'

function deferredResponse(payload = { ok: true }) {
  let release
  const wait = new Promise(resolve => { release = resolve })
  return {
    wait,
    release: () => release({
      ok: true, status: 200,
      json: async () => payload,
    }),
  }
}

describe('job JSON GET coalescing', () => {
  it('keeps fast snapshots independent of slow status requests', async () => {
    const slow = deferredResponse([])
    global.fetch = vi.fn(url => url.includes('snapshot=true')
      ? Promise.resolve({ ok: true, status: 200, json: async () => [{ job_id: 'saved' }] })
      : slow.wait)
    const pending = listSimJobs('part.nadoc', false, { waitForIdle: false })
    expect(await listSimJobSnapshot('part.nadoc')).toEqual([{ job_id: 'saved' }])
    slow.release()
    await pending
    expect(global.fetch).toHaveBeenCalledTimes(2)
  })

  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('shares one in-flight identical GET and releases the key after completion', async () => {
    const first = deferredResponse({ available: true })
    global.fetch = vi.fn(() => first.wait)

    const a = enginesStatus()
    const b = enginesStatus()
    // Assembly preparation is awaited before transport, even for part requests.
    await vi.waitFor(() => expect(global.fetch).toHaveBeenCalledTimes(1))
    first.release()
    await expect(Promise.all([a, b])).resolves.toEqual([
      { available: true }, { available: true },
    ])

    global.fetch.mockResolvedValueOnce({
      ok: true, status: 200, json: async () => ({ available: false }),
    })
    await expect(enginesStatus()).resolves.toEqual({ available: false })
    expect(global.fetch).toHaveBeenCalledTimes(2)
  })

  it('does not merge different paths', async () => {
    global.fetch = vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) }))
    await Promise.all([getMdJob('a'), getMdJob('b')])
    expect(global.fetch).toHaveBeenCalledTimes(2)
  })

  it('does not merge requests with independent abort signals', async () => {
    global.fetch = vi.fn(async () => ({ ok: true, status: 200, json: async () => ({}) }))
    const a = new AbortController()
    const b = new AbortController()
    await Promise.all([
      getMdTrajectory('a', a.signal),
      getMdTrajectory('a', b.signal),
    ])
    expect(global.fetch).toHaveBeenCalledTimes(2)
  })

  it('coalesces shared active-job and same-device resource probes', async () => {
    const jobs = deferredResponse([])
    const resources = deferredResponse({ cpu_pct: 10 })
    global.fetch = vi.fn(url => url.endsWith('/jobs/active') ? jobs.wait : resources.wait)

    const calls = [
      listActiveJobs(), listActiveJobs(),
      getSystemResources('0'), getSystemResources('0'),
    ]
    await vi.waitFor(() => expect(global.fetch).toHaveBeenCalledTimes(2))
    jobs.release()
    resources.release()
    await expect(Promise.all(calls)).resolves.toEqual([
      [], [], { cpu_pct: 10 }, { cpu_pct: 10 },
    ])
  })

  it('coalesces the library and unified simulation lists seen during design load', async () => {
    const library = deferredResponse([])
    const simulations = deferredResponse([])
    global.fetch = vi.fn(url => url.includes('/simulate/jobs') ? simulations.wait : library.wait)
    const calls = [
      listLibraryFiles(), listLibraryFiles(),
      listSimJobs('VoltronCoreArm.nadoc'), listSimJobs('VoltronCoreArm.nadoc'),
    ]
    await vi.waitFor(() => expect(global.fetch).toHaveBeenCalledTimes(2))
    library.release()
    simulations.release()
    await expect(Promise.all(calls)).resolves.toEqual([[], [], [], []])
  })

  it('launches native VR without the archived native job-list fetch', async () => {
    let launchBody = null
    global.fetch = vi.fn(async (_url, options = {}) => {
      launchBody = JSON.parse(options.body)
      return { ok: true, status: 200, json: async () => ({ running: true }) }
    })

    await expect(launchNativeVR({
      representation: 'full', coloring: 'cluster',
      active_job_engine: 'cando', active_job_id: 'run-1',
      visualization_mode: 'namd_display',
      visualization_points: [{ owner_token: 'base-token', position: [1, 2, 3] }],
    }))
      .resolves.toEqual({ running: true })
    expect(global.fetch).toHaveBeenCalledTimes(1)
    expect(global.fetch.mock.calls[0][0]).toBe('/api/vr/launch')
    expect(launchBody).toEqual(expect.objectContaining({
      representation: 'full',
      coloring: 'cluster',
      active_job_engine: null,
      active_job_id: null,
      jobs_snapshot_available: false,
      jobs_snapshot_total: 0,
      jobs: [],
      visualization_mode: 'namd_display',
      visualization_points: [{ owner_token: 'base-token', position: [1, 2, 3] }],
    }))
  })

  it.each(VR_REPRESENTATIONS)('publishes %s without fetching the archived job list', async representation => {
    let body = null
    global.fetch = vi.fn(async (url, options = {}) => {
      body = JSON.parse(options.body)
      return { ok: true, status: 200, json: async () => ({
        acknowledged: true, visualization_sequence: 3,
      }) }
    })
    await expect(refreshNativeVRVisualization({
      representation, coloring: 'cpk',
      visualization_mode: 'oxdna_rmsf',
      visualization_points: [{ owner_token: 'base-token', position: [1, 2, 3], color: 9 }],
    })).resolves.toEqual({ acknowledged: true, visualization_sequence: 3 })
    expect(global.fetch).toHaveBeenCalledTimes(1)
    expect(global.fetch.mock.calls[0][0]).toBe('/api/vr/visualization-feedback')
    expect(body).toEqual({
      representation,
      coloring: 'cpk',
      visualization_mode: 'oxdna_rmsf',
      visualization_points: [{ owner_token: 'base-token', position: [1, 2, 3], color: 9 }],
    })
  })

  it('publishes trajectory coordinates as compact float32 binary with query state', async () => {
    let request = null
    global.fetch = vi.fn(async (url, options = {}) => {
      request = { url, options }
      return { ok: true, status: 200, json: async () => ({ acknowledged: true }) }
    })
    const coordinates = new Float32Array([1, 2, 3, 4, 5, 6])
    await expect(sendVRTrajectoryFeedback({
      coordinates, active: true, frame_idx: 7, n_frames: 100,
      playing: true, loop: false, live: false, speed: 0.5, stride: 2,
    })).resolves.toEqual({ acknowledged: true })
    expect(request.url).toContain('/api/vr/trajectory-feedback?')
    expect(request.url).toContain('frame_idx=7')
    expect(request.url).toContain('playing=true')
    expect(request.options.headers['Content-Type']).toBe('application/octet-stream')
    expect(request.options.body).toBe(coordinates)
    expect(request.options.body.byteLength).toBe(24)
  })

  it('surfaces a failed trajectory publication to telemetry/coalescing callers', async () => {
    global.fetch = vi.fn(async () => ({ ok: false, status: 503 }))
    await expect(sendVRTrajectoryFeedback({
      coordinates: new Float32Array([1, 2, 3]), n_frames: 1,
    })).rejects.toThrow('HTTP 503')
  })

  it('publishes successful unified-list refreshes to the native live feed', async () => {
    localStorage.setItem(docKey('nadoc:workspace-path'), 'Parts/Bundle.nadoc')
    let feedbackBody = null
    global.fetch = vi.fn(async (url, options = {}) => {
      if (url.includes('/simulate/jobs')) {
        return { ok: true, status: 200, json: async () => [{
          job_id: 'run-2', engine: 'oxdna', status: 'running', created_at: 2,
          design_name: 'Relax', progress_fraction: 0.25,
        }] }
      }
      feedbackBody = JSON.parse(options.body)
      return { ok: true, status: 200, json: async () => ({
        acknowledged: true, sequence: 7,
      }) }
    })

    await expect(refreshNativeVRJobs({
      active_job_engine: 'oxdna', active_job_id: 'run-2',
      representation: 'stick', coloring: 'base',
      visualization_mode: 'oxdna_rmsf',
      visualization_points: [{ owner_token: 'base-token', position: [1, 2, 3], color: 0x123456 }],
    })).resolves.toEqual({
      acknowledged: true, sequence: 7,
    })
    expect(global.fetch.mock.calls[1][0]).toBe('/api/vr/jobs-feedback')
    expect(feedbackBody).toEqual({
      jobs_snapshot_total: 1,
      active_job_engine: 'oxdna',
      active_job_id: 'run-2',
      representation: 'stick',
      coloring: 'base',
      visualization_mode: 'oxdna_rmsf',
      visualization_points: [{ owner_token: 'base-token', position: [1, 2, 3], color: 0x123456 }],
      jobs: [expect.objectContaining({
        job_id: 'run-2', engine: 'oxdna', status: 'running',
        progress_permille: 250,
      })],
    })
  })
})

it('coalesces overlapping VR status probes and permits a fresh later probe', async () => {
  const pending = deferredResponse({ running: false })
  global.fetch = vi.fn(() => pending.wait)
  const a = getVRStatus(), b = getVRStatus()
  await vi.waitFor(() => expect(global.fetch).toHaveBeenCalledTimes(1))
  pending.release()
  await expect(Promise.all([a, b])).resolves.toEqual([{ running: false }, { running: false }])
  await getVRStatus()
  expect(global.fetch).toHaveBeenCalledTimes(2)
})
