/**
 * Regression: the GPU availability popup said "Could not reach the backend." for
 * every HTTP error, because the job-JSON transport returned null on any non-OK
 * status. getClusterAvailability now opts into throwing, so a 409 (no live Alpine
 * session) or 502 (SSH failure) reaches the popup with its status and detail.
 */
import { beforeEach, describe, it, expect, vi } from 'vitest'
import * as api from './client.js'

function respond(status, body) {
  global.fetch = vi.fn(async () => ({
    ok: status >= 200 && status < 300,
    status,
    statusText: 'err',
    json: async () => body,
  }))
}

describe('getClusterAvailability HTTP errors', () => {
  beforeEach(() => { delete global.fetch })

  it('throws with the status on 409 instead of resolving null', async () => {
    respond(409, { detail: 'not connected to a cluster' })
    await expect(api.getClusterAvailability()).rejects.toMatchObject({
      status: 409,
      message: expect.stringContaining('not connected to a cluster'),
    })
  })

  it('carries the backend detail on 502', async () => {
    respond(502, { detail: 'channel open failed' })
    await expect(api.getClusterAvailability({ force: true })).rejects.toMatchObject({ status: 502 })
  })

  it('still resolves the JSON on success', async () => {
    respond(200, { partitions: [] })
    await expect(api.getClusterAvailability()).resolves.toEqual({ partitions: [] })
  })

  it('leaves other job-JSON endpoints on the null-on-error contract', async () => {
    respond(409, { detail: 'nope' })
    await expect(api.getClusterStatus()).resolves.toBe(null)
  })
})
