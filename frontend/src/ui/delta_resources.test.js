import { afterEach, expect, it, vi } from 'vitest'
import { initDeltaResources } from './delta_resources.js'
let panel
const mount = () => { const node = document.createElement('div'); document.body.append(node); return node }
afterEach(() => { panel?.dispose(); document.body.replaceChildren() })
const response = { checked_at: '2026-12-04T22:00:00Z', partitions: [
  { partition: 'gpuA100x4', gpu_model: 'a100', gpus_free: 2, gpus_total: 4, selectable: true, cuda: true, state: 'UP', max_time: '2-00:00:00', wait_min: 10 },
  { partition: 'gpuMI100x8', gpu_model: 'mi100', gpus_free: 8, gpus_total: 8, selectable: false, cuda: false, state: 'UP' },
] }
it('shows live counts, selects a CUDA partition and account, and clears on logout', async () => {
  const node = mount(), changed = vi.fn()
  const fetchImpl = vi.fn(async () => ({ ok: true, json: async () => response }))
  panel = initDeltaResources({ mount: node, fetchImpl, onChange: changed })
  await panel.refresh()
  const buttons = node.querySelectorAll('.wiz-part-row')
  expect(buttons[0].textContent).toContain('2 / 4 free')
  expect(buttons[1].getAttribute('aria-disabled')).toBe('true')
  expect(buttons[0].textContent).toContain('10 min')
  expect(buttons[1].textContent).toContain('unknown')
  buttons[1].click()
  expect(panel.getSelection()).toBeNull()
  buttons[0].dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }))
  const input = node.querySelector('input')
  input.value = 'project-gpu'; input.dispatchEvent(new Event('input'))
  expect(panel.getSelection()).toEqual({ partition: 'gpuA100x4', gpu_model: 'a100', maxTime: '2-00:00:00', account: 'project-gpu', walltime: '01:00:00', gpus: 1 })
  window.dispatchEvent(new CustomEvent('nadoc:delta-state-change', { detail: { state: 'disconnected' } }))
  expect(panel.getSelection()).toBeNull()
  expect(changed).toHaveBeenLastCalledWith(null)
})
it('does not retain stale availability after a query failure', async () => {
  const node = mount()
  panel = initDeltaResources({ mount: node, fetchImpl: async () => ({ ok: false, json: async () => ({ detail: 'Connect to Delta first' }) }) })
  await panel.refresh()
  expect(node.textContent).toContain('Connect to Delta first')
  expect(panel.getSelection()).toBeNull()
})

it('ignores scheduler results that arrive after logout', async () => {
  const node = mount()
  let release
  panel = initDeltaResources({ mount: node, fetchImpl: () => new Promise(resolve => { release = resolve }) })
  const pending = panel.refresh()
  window.dispatchEvent(new CustomEvent('nadoc:delta-state-change', { detail: { state: 'disconnected' } }))
  release({ ok: true, json: async () => response })
  await pending
  expect(node.textContent).not.toContain('2 / 4 free')
  expect(panel.getSelection()).toBeNull()
})
