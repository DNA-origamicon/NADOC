// @vitest-environment jsdom
import { it, expect, vi } from 'vitest'
import { initOxdnaVisualizationOptions } from './oxdna_visualization_options.js'

function setup(load = vi.fn(async () => {})) {
  document.body.innerHTML = `
    <input id="oxdna-jobs-traj-toggle" name="oxdna-viz" type="radio">
    <input id="oxdna-jobs-strain-toggle" name="oxdna-viz" type="radio">
    <input id="off" name="oxdna-viz" type="radio" checked>
    <div id="oxdna-jobs-strain-options"></div><div id="oxdna-jobs-traj-options">
      <input id="oxdna-jobs-traj-interval" type="number" value="1">
      <input id="oxdna-jobs-traj-chain" type="checkbox"><button id="oxdna-jobs-traj-load">Load</button>
    </div>`
  const get = name => document.querySelector(`#oxdna-jobs-${name}`)
  const reset = vi.fn(), abort = vi.fn(), onError = vi.fn()
  const panel = initOxdnaVisualizationOptions({ reset, abort, load, onError })
  return { get, reset, abort, load, onError, panel }
}
it('reveals only selected options and waits for Load with the chosen scope and interval', async () => {
  const { get, load } = setup()
  expect(get('strain-options').hidden).toBe(true)
  expect(get('traj-options').hidden).toBe(true)
  expect(get('traj-load').hidden).toBe(true)
  get('strain-toggle').click()
  expect(get('strain-options').hidden).toBe(false)
  get('traj-toggle').click()
  expect(get('strain-options').hidden).toBe(true)
  expect(get('traj-options').hidden).toBe(false)
  expect(get('traj-load').hidden).toBe(false)
  expect(get('traj-chain').checked).toBe(false)
  get('traj-interval').value = '10'
  get('traj-interval').dispatchEvent(new Event('change'))
  expect(load).not.toHaveBeenCalled()
  get('traj-load').click()
  expect(load).toHaveBeenCalledWith('job', 10, expect.any(Function))
  await vi.waitFor(() => expect(get('traj-load').textContent).toBe('Load'))
  get('traj-chain').click()
  expect(load).toHaveBeenCalledTimes(1)
  get('traj-load').click()
  expect(load).toHaveBeenLastCalledWith('lineage', 10, expect.any(Function))
})
it('cancels a pending load and makes its late result stale even after a retry', async () => {
  const requests = []
  const { get, reset } = setup((scope, interval, current) => new Promise(resolve => requests.push({ current, resolve })))
  get('traj-toggle').click(); get('traj-load').click()
  expect(get('traj-load').textContent).toBe('Cancel')
  expect(get('traj-interval').disabled).toBe(true)
  get('traj-load').click()
  expect(reset).toHaveBeenCalledTimes(3)
  expect(get('traj-toggle').checked).toBe(true)
  expect(get('traj-load').textContent).toBe('Load')
  expect(requests[0].current()).toBe(false)
  get('traj-load').click()
  requests[0].resolve(); await Promise.resolve()
  expect(get('traj-load').textContent).toBe('Cancel')
  expect(requests[1].current()).toBe(true)
  requests[1].resolve()
  await vi.waitFor(() => expect(get('traj-load').textContent).toBe('Load'))
})
it('aborts before another visualization starts and rejects invalid intervals without loading', () => {
  const { get, abort, load, onError } = setup(vi.fn(() => new Promise(() => {})))
  get('traj-toggle').click(); get('traj-interval').value = '0'; get('traj-load').click()
  expect(onError).toHaveBeenCalled(); expect(load).not.toHaveBeenCalled()
  get('traj-interval').value = '2'; get('traj-load').click()
  get('strain-toggle').addEventListener('change', () => expect(abort).toHaveBeenCalledOnce())
  get('strain-toggle').click()
  expect(get('traj-options').hidden).toBe(true)
  expect(get('traj-load').hidden).toBe(true)
  expect(get('strain-options').hidden).toBe(false)
})
