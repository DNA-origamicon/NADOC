import { afterEach, expect, it, vi } from 'vitest'
import { initPartSync, expectPartResponse } from './part_sync.js'
import { holdPartRefresh, beginPartPublication, takePartPublication } from './part_refresh_ownership.js'

const controllers = []
afterEach(() => { controllers.splice(0).forEach(c => c.dispose()); vi.useRealTimers() })

function setup() {
  vi.useFakeTimers()
  const streams = []
  class Stream {
    constructor(url) { this.url = url; streams.push(this) }
    close = vi.fn()
  }
  const state = { revision: 3, doc: 'window-one', design: 'part' }
  const refresh = vi.fn(async () => { state.revision = 4 })
  const resetRevision = vi.fn(() => { state.revision = -1 })
  const controller = initPartSync({ EventSourceClass: Stream, getDocId: () => state.doc,
    getDesignId: () => state.design, getRevision: () => state.revision, resetRevision, refresh, onError: vi.fn() })
  controllers.push(controller)
  const send = (revision, owner = 'owner') => streams.at(-1).onmessage({
    data: JSON.stringify({ design_id: state.design, revision, owner_id: owner }),
  })
  return { controller, streams, state, refresh, resetRevision, send }
}

it('refreshes an API edit without another browser broadcast and skips acknowledged edits', async () => {
  const h = setup()
  h.send(3)
  await vi.advanceTimersByTimeAsync(150)
  expect(h.refresh).not.toHaveBeenCalled()
  h.send(4)
  await vi.advanceTimersByTimeAsync(150)
  expect(h.refresh).toHaveBeenCalledOnce()
  h.send(4)
  await vi.advanceTimersByTimeAsync(150)
  expect(h.refresh).toHaveBeenCalledOnce()
})

it('coalesces owned publication reads and still refreshes a newer external edit', async () => {
  const h = setup(), release = holdPartRefresh('window-one', 'part')
  h.send(4)
  await vi.advanceTimersByTimeAsync(150)
  expect(h.refresh).not.toHaveBeenCalled()
  h.state.revision = 4
  release()
  await vi.advanceTimersByTimeAsync(1)
  expect(h.refresh).not.toHaveBeenCalled()
  h.send(5)
  await vi.advanceTimersByTimeAsync(150)
  expect(h.refresh).toHaveBeenCalledOnce()
})

it('accepts a restarted owner even when its revision is lower', async () => {
  const h = setup()
  h.send(3)
  await vi.advanceTimersByTimeAsync(150)
  h.send(1, 'restarted')
  await vi.advanceTimersByTimeAsync(150)
  expect(h.resetRevision).toHaveBeenCalledOnce()
  expect(h.refresh).toHaveBeenCalledOnce()
})

it('closes streams on document handoff and disposal', async () => {
  const h = setup()
  h.state.doc = 'window-two'
  await vi.advanceTimersByTimeAsync(500)
  expect(h.streams[0].close).toHaveBeenCalledOnce()
  expect(h.streams[1].url).toContain('window-two')
  h.controller.dispose()
  expect(h.streams[1].close).toHaveBeenCalledOnce()
})

it('retries a failed refresh without waiting for another edit', async () => {
  const h = setup()
  h.refresh.mockRejectedValueOnce(new Error('temporary failure'))
  h.send(4)
  await vi.advanceTimersByTimeAsync(150)
  expect(h.refresh).toHaveBeenCalledOnce()
  await vi.advanceTimersByTimeAsync(1000)
  expect(h.refresh).toHaveBeenCalledTimes(2)
})

it('retries an explicit unsuccessful cadnano response even if its revision was acknowledged', async () => {
  const h = setup()
  h.refresh.mockImplementationOnce(async () => { h.state.revision = 4; return null })
  h.send(4)
  await vi.advanceTimersByTimeAsync(150)
  h.send(4)
  await vi.advanceTimersByTimeAsync(150)
  expect(h.refresh).toHaveBeenCalledTimes(2)
})

it('does not reload geometry while its own large response is being applied', async () => {
  const h = setup()
  const finish = expectPartResponse(h.state.doc, 'part', 4)
  await vi.advanceTimersByTimeAsync(4000)
  h.send(4)
  await vi.advanceTimersByTimeAsync(800)
  expect(h.refresh).not.toHaveBeenCalled()
  h.state.revision = 4
  finish()
  await vi.advanceTimersByTimeAsync(1)
  expect(h.refresh).not.toHaveBeenCalled()
  h.send(5)
  await vi.advanceTimersByTimeAsync(150)
  expect(h.refresh).toHaveBeenCalledOnce()
})

it.each([true, false])('recovers a missing local response on failure or timeout (released %s)', async released => {
  const h = setup()
  const finish = expectPartResponse(h.state.doc, 'part', 4)
  h.send(4)
  await vi.advanceTimersByTimeAsync(150)
  if (released) finish()
  await vi.advanceTimersByTimeAsync(released ? 1 : 3000)
  expect(h.refresh).toHaveBeenCalledOnce()
})

it('does not interpret the first acknowledged edit on a newly opened part as a restart', async () => {
  const h = setup()
  h.send(3)
  await vi.advanceTimersByTimeAsync(150)
  h.state.design = 'needle'
  const release = holdPartRefresh(h.state.doc, h.state.design)
  h.send(4, 'needle-owner')
  await vi.advanceTimersByTimeAsync(150)
  h.state.revision = 4
  release()
  await vi.advanceTimersByTimeAsync(1)
  expect(h.resetRevision).not.toHaveBeenCalled()
  expect(h.refresh).not.toHaveBeenCalled()
  h.send(5, 'needle-owner')
  await vi.advanceTimersByTimeAsync(150)
  expect(h.refresh).toHaveBeenCalledOnce()
})

it('waits for a slow local packet and its publication, then reads a newer external edit', async () => {
  const h = setup()
  const received = beginPartPublication(h.state.doc, 'part')
  h.send(4)
  await vi.advanceTimersByTimeAsync(8000)
  expect(h.refresh).not.toHaveBeenCalled()
  const packet = { design: { id: 'part' } }
  received(packet)
  const release = takePartPublication(packet)
  h.send(5)
  await vi.advanceTimersByTimeAsync(4000)
  expect(h.refresh).not.toHaveBeenCalled()
  h.state.revision = 4
  release()
  await vi.advanceTimersByTimeAsync(1)
  expect(h.refresh).toHaveBeenCalledOnce()
})

it.each([null, {design:{}}])('recovers after a failed or unconsumed response', async response => {
  const h = setup()
  const received = beginPartPublication(h.state.doc, 'part')
  h.send(4)
  await vi.advanceTimersByTimeAsync(200)
  expect(h.refresh).not.toHaveBeenCalled()
  received(response)
  await vi.advanceTimersByTimeAsync(1)
  expect(h.refresh).toHaveBeenCalledOnce()
})
