import { expect, it, vi } from 'vitest'
import { initDifferenceControls } from './multi_view_difference_controls.js'

it('mounts the slider only while enabled, cancels stale work, and reuses prepared data', async () => {
  const host = document.createElement('div'); document.body.append(host)
  const jobs = []
  const result = { maxDistance: 5, apply: vi.fn(async value => `threshold ${value}`), dispose: vi.fn(), hide: vi.fn() }
  const prepare = vi.fn((_scenes, signal) => new Promise((resolve, reject) => {
    jobs.push({ resolve, signal }); signal.addEventListener('abort', () => reject(signal.reason))
  }))
  const controls = initDifferenceControls({ document, host, prepare })
  expect(host.querySelector('input')).toBeNull()
  controls.setEnabled(true); controls.loading()
  const slider = host.querySelector('input'), spinner = host.querySelector('.mv-difference-spinner')
  expect(spinner.hidden).toBe(false)
  controls.setScenes([{ comparisonGeometry: {} }, { comparisonGeometry: {} }])
  slider.value = '.2'; slider.dispatchEvent(new Event('input'))
  expect(jobs[0].signal.aborted).toBe(true)
  await vi.waitFor(() => expect(jobs).toHaveLength(2))
  jobs[1].resolve(result)
  await vi.waitFor(() => expect(host.textContent).toContain('threshold 0.2'))
  expect(spinner.hidden).toBe(true)
  slider.value = '2'; slider.dispatchEvent(new Event('input'))
  expect(spinner.hidden).toBe(false)
  await vi.waitFor(() => expect(host.textContent).toContain('threshold 2'))
  expect(prepare).toHaveBeenCalledTimes(2)
  controls.setEnabled(false)
  expect(host.querySelector('input')).toBeNull()
  expect(result.dispose).toHaveBeenCalledOnce()
  controls.dispose(); host.remove()
})
it('disabling during preparation prevents stale completion and releases resources', async () => {
  const host = document.createElement('div'); let finish
  const result = { dispose: vi.fn(), apply: vi.fn() }
  const controls = initDifferenceControls({ document, host, prepare: () => new Promise(resolve => { finish = resolve }) })
  controls.setEnabled(true); controls.setScenes([{ comparisonGeometry: {} }, { comparisonGeometry: {} }])
  controls.setEnabled(false); finish(result)
  await vi.waitFor(() => expect(result.dispose).toHaveBeenCalledOnce())
  expect(result.apply).not.toHaveBeenCalled()
  expect(host.textContent).toBe('')
  controls.dispose()
})
