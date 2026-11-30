import {it, expect, vi} from 'vitest'
import {prefetchAnimationFrame, withFrameLookahead} from './animation_frame_ahead.js'

it('prepares bounded smooth endpoints without applying a future scene', async () => {
  const prefetchFrames = vi.fn(), seekTo = vi.fn(), trajectories = {prefetchFrames, seekTo}
  const schedule = [{transEnd: 1, endT: 5, trajectory: {frameStart: 0, frameEnd: 8, smooth: true, jobId: 'j', engine: 'oxdna'}}]
  await prefetchAnimationFrame(schedule, 2.25, trajectories)
  expect(prefetchFrames.mock.calls[0].slice(0, 3)).toEqual(['j', 'oxdna', [2, 3, 1, 4]])
  expect(seekTo).not.toHaveBeenCalled()
  await prefetchAnimationFrame(schedule, 3, trajectories, {signal: AbortSignal.abort()})
  expect(prefetchFrames).toHaveBeenCalledTimes(1)
})

it('joins the single lookahead even when rendering fails; optional preparation failures do not fail rendering', async () => {
  let release, joined = false
  const pending = new Promise(resolve => release = resolve)
  const player = {prefetchFrame: vi.fn(() => pending)}
  const work = withFrameLookahead(player, async () => {throw new Error('render failed')}, {nextTime: 1})
  const check = expect(work).rejects.toThrow('render failed')
  work.catch(() => {joined = true})
  await Promise.resolve(); await Promise.resolve()
  expect(player.prefetchFrame).toHaveBeenCalledTimes(1); expect(joined).toBe(false)
  release(); await check
  await expect(withFrameLookahead({prefetchFrame: () => Promise.reject(new Error('optional'))}, () => 42, {nextTime: 1})).resolves.toBe(42)
})
