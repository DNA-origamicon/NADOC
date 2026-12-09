// Regression: the job "roll-design" client calls must APPLY the seeked design to the
// store (scene + feature-log cursor), not just return it. The bug was that
// rollOxdnaJobDesign/rollMdJobDesign used _request directly (which doesn't auto-sync),
// so the server seeked the design but the client never re-rendered it.
import { describe, it, expect, beforeEach, vi } from 'vitest'

import {
  rollOxdnaJobDesign, rollMdJobDesign, seekFeatures, rollbackLastFeature,
  wasLastDesignSyncTransient,
} from './client.js'
import { store } from '../state/store.js'

function rollResponse() {
  return {
    ok: true,
    status: 200,
    headers: { get: () => null },
    json: async () => ({
      design: { feature_log_cursor: 6, feature_log: [], strands: [], helices: [], loadouts: [] },
      validation: { results: [] },
      nucleotides: [],
      return_loadout_id: 'L1',
    }),
  }
}

describe('roll-design client calls apply the seeked design', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn())
    vi.stubGlobal('requestAnimationFrame', vi.fn(cb => { cb(); return 1 }))
    store.setState({ currentDesign: { feature_log_cursor: -1, strands: [], helices: [] }, currentGeometry: [{ x: 1 }] })
  })

  it('publishes backend freshness only after installing the matching geometry', async () => {
    const receipt = { oxdna: { job1: { out_of_date: false } } }
    const response = rollResponse()
    const data = await response.json()
    data.simulation_freshness = receipt
    response.json = async () => data
    fetch.mockResolvedValueOnce(response)
    const seen = []
    const listener = event => seen.push({ receipt: event.detail.simulation_freshness,
      geometry: store.getState().currentGeometry, cursor: store.getState().currentDesign.feature_log_cursor })
    window.addEventListener('nadoc:design-changed', listener)
    try { await rollOxdnaJobDesign('job1') } finally {
      window.removeEventListener('nadoc:design-changed', listener)
    }
    expect(seen).toEqual([{ receipt, geometry: [], cursor: 6 }])
  })

  it('rollOxdnaJobDesign syncs the seeked design (cursor moves) + returns the loadout id', async () => {
    fetch.mockResolvedValueOnce(rollResponse())
    const r = await rollOxdnaJobDesign('job1')
    expect(r.return_loadout_id).toBe('L1')                              // caller still gets it
    expect(store.getState().currentDesign.feature_log_cursor).toBe(6)   // design APPLIED (cursor moved)
  })

  it('rollMdJobDesign syncs the seeked design too', async () => {
    fetch.mockResolvedValueOnce(rollResponse())
    let autosaveSuppressedDuringApply = false
    const unsubscribe = store.subscribeSlice('design', () => {
      autosaveSuppressedDuringApply = wasLastDesignSyncTransient()
    })
    await rollMdJobDesign('md1')
    unsubscribe()
    expect(store.getState().currentDesign.feature_log_cursor).toBe(6)
    expect(autosaveSuppressedDuringApply).toBe(true)
  })

  it('shows immediate progress through the request and scene sync', async () => {
    const events = []
    const onProgress = e => events.push(e.detail)
    window.addEventListener('nadoc:op-progress', onProgress)
    document.body.innerHTML = `
      <div id="op-progress"><div id="op-progress-header"></div>
      <div id="op-progress-label"></div><div id="op-progress-track">
      <div id="op-progress-fill"></div></div><button id="op-progress-cancel"></button></div>`
    fetch.mockResolvedValueOnce(rollResponse())
    await rollMdJobDesign('md-progress')
    window.removeEventListener('nadoc:op-progress', onProgress)
    expect(events[0]).toMatchObject({ action: 'show', visible: true })
    expect(events.some(e => e.label.includes('Loading geometry'))).toBe(true)
    expect(events.at(-1)).toMatchObject({ action: 'hide', visible: false })
  })

  it.each([rollMdJobDesign, rollOxdnaJobDesign])('does not install a late rolled snapshot after closing the document', async roll => {
    let resolve
    fetch.mockImplementationOnce(() => new Promise(r => { resolve = r }))
    const pending = roll('late-job')
    await vi.waitFor(() => expect(resolve).toBeTypeOf('function'))
    window.dispatchEvent(new Event('nadoc:document-reset'))
    store.setState({ currentDesign: null })
    resolve(rollResponse())
    expect(await pending).toBeNull()
    expect(store.getState().currentDesign).toBeNull()
  })
  it.each([rollMdJobDesign, rollOxdnaJobDesign])('does not authorize follow-up actions after close during geometry sync', async roll => {
    let geometryStarted = false
    const response = rollResponse()
    response.json = async () => ({ design: { feature_log: [], strands: [], helices: [], loadouts: [] }, matches_job: true })
    fetch.mockResolvedValueOnce(response).mockImplementationOnce((_url, options) => new Promise((_resolve, reject) => {
      geometryStarted = true
      options.signal.addEventListener('abort', () => reject(options.signal.reason))
    }))
    const pending = roll('geometry-job')
    await vi.waitFor(() => expect(geometryStarted).toBe(true))
    window.dispatchEvent(new Event('nadoc:document-reset'))
    store.setState({ currentDesign: null })
    expect(await pending).toBeNull()
    expect(store.getState().currentDesign).toBeNull()
  })

})

describe('design syncs fire the in-page nadoc:design-changed event', () => {
  // The oxDNA + MD job panels listen to this to re-evaluate their out-of-date markers
  // — incl. when the user manually SEEKS the Feature Log back to a job's run position
  // (the panels' 1.5 s poll is paused off the Dynamics tab, so the event is the only
  // signal). Regression for "manual seek doesn't clear the ⚠".
  beforeEach(() => { vi.stubGlobal('fetch', vi.fn()) })

  it('seekFeatures dispatches nadoc:design-changed', async () => {
    fetch.mockResolvedValueOnce({
      ok: true, status: 200, headers: { get: () => null },
      json: async () => ({
        design: { feature_log_cursor: 6, feature_log: [], strands: [], helices: [] },
        validation: { results: [] },
        nucleotides: [],
      }),
    })
    const fired = vi.fn()
    window.addEventListener('nadoc:design-changed', fired)
    await seekFeatures(6)
    window.removeEventListener('nadoc:design-changed', fired)
    expect(fired).toHaveBeenCalled()
  })
})

describe('protected simulation loadout mutation retry', () => {
  beforeEach(() => { vi.stubGlobal('fetch', vi.fn()) })

  it('restores the editable loadout and retries the original design change', async () => {
    fetch
      .mockResolvedValueOnce({
        ok: false, status: 409, statusText: 'Conflict', headers: { get: () => null },
        json: async () => ({ detail: { code: 'protected_simulation_loadout', message: 'read-only' } }),
      })
      .mockResolvedValueOnce({
        ok: true, status: 200, headers: { get: () => null },
        json: async () => ({ design: { active_loadout_id: 'working', feature_log: [], strands: [], helices: [] }, nucleotides: [] }),
      })
      .mockResolvedValueOnce({
        ok: true, status: 200, headers: { get: () => null },
        json: async () => ({ design: { active_loadout_id: 'working', feature_log: [{ id: 'changed' }], strands: [], helices: [] }, nucleotides: [] }),
      })

    await rollbackLastFeature()
    expect(fetch).toHaveBeenCalledTimes(3)
    expect(fetch.mock.calls[1][0]).toContain('/design/loadouts/activate-editable')
    expect(fetch.mock.calls[2][0]).toContain('/design/features/last')
  })
})
