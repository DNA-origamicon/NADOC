import { afterEach, expect, it, vi } from 'vitest'
import { createClusterJoinPanel } from './cluster_join_panel.js'

let panel
afterEach(() => { panel?.dispose(); document.body.replaceChildren() })

it('reports per-bridge nucleotide bounds and restores recorded control values', () => {
  const onParameters = vi.fn()
  panel = createClusterJoinPanel({ onParameters })
  const minimum = panel.panel.querySelector('[name=min_bridge_nt]')
  const maximum = panel.panel.querySelector('[name=max_bridge_nt]')
  expect(minimum.value).toBe('0')
  expect(maximum.value).toBe('8')
  minimum.value = '8'
  minimum.dispatchEvent(new Event('input'))
  expect(onParameters).toHaveBeenLastCalledWith(expect.objectContaining({ min_bridge_nt: 8, max_bridge_nt: 8 }))
  panel.render({ params: { min_bridge_nt: 10, max_bridge_nt: 20 } })
  expect(minimum.value).toBe('10')
  expect(maximum.value).toBe('20')
  maximum.value = ''
  maximum.dispatchEvent(new Event('input'))
  expect(onParameters.mock.lastCall[0].max_bridge_nt).toBeNaN()
})


it('selects terminal adjustment and shows labeled per-helix changes', () => {
  const onParameters = vi.fn()
  panel = createClusterJoinPanel({ onParameters, helixLabel: () => '12' })
  const method = panel.panel.querySelector('[name=method]')
  method.value = 'end_to_end'
  method.dispatchEvent(new Event('change'))
  expect(onParameters).toHaveBeenLastCalledWith(expect.objectContaining({ method: 'end_to_end', max_trim_bp: 8, max_extend_bp: 8 }))
  panel.render({ params: { method: 'end_to_end' }, preview: { valid: true, terminal_adjustments: [
    { helix_id: 'private-id', old_bp: 48, new_bp: 50, delta_bp: 2 },
  ] } })
  expect(panel.panel.querySelector('[data-join-terminal-options]').hidden).toBe(false)
  expect(panel.panel.querySelector('[data-join-adjustments]').textContent).toBe('Helix 12: bp 48 → 50 · extend 2 bp')
  panel.render({ params: { method: 'flexible' } })
  expect(panel.panel.querySelector('[data-join-terminal-options]').hidden).toBe(true)
  expect(panel.panel.querySelector('[data-join-adjustments]').hidden).toBe(true)
})


it('defaults to whole-face Corner-style joining with direct seams allowed', () => {
  panel = createClusterJoinPanel()
  panel.render({})
  expect(panel.panel.querySelector('[name=method]').value).toBe('corner')
  expect(panel.panel.querySelector('[name=min_bridge_nt]').min).toBe('0')
  expect(panel.panel.querySelector('[data-join-terminal-options]').hidden).toBe(false)
})
