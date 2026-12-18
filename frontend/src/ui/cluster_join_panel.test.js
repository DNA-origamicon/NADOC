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
  expect(onParameters).toHaveBeenLastCalledWith(expect.objectContaining({ min_bridge_nt: 8 }))
  panel.render({ method: 'standard', params: { min_bridge_nt: 10, max_bridge_nt: 20 } })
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
  expect(onParameters).toHaveBeenLastCalledWith(expect.objectContaining({ method: 'end_to_end' }))
  panel.render({ method: 'standard', params: { method: 'end_to_end' }, preview: { valid: true, terminal_adjustments: [
    { helix_id: 'private-id', old_bp: 48, new_bp: 50, delta_bp: 2 },
  ] } })
  expect(panel.panel.querySelector('[data-join-terminal-options]').hidden).toBe(false)
  expect(panel.panel.querySelector('[data-join-adjustments]').textContent).toBe('Helix 12: bp 48 → 50 · extend 2 bp')
  panel.render({ method: 'standard', params: { method: 'flexible' } })
  expect(panel.panel.querySelector('[data-join-terminal-options]').hidden).toBe(true)
  expect(panel.panel.querySelector('[data-join-adjustments]').hidden).toBe(true)
})


it('defaults to whole-face Corner-style joining with direct seams allowed', () => {
  panel = createClusterJoinPanel()
  panel.render({method:'standard'})
  expect(panel.panel.querySelector('[name=method]').value).toBe('corner')
  expect(panel.panel.querySelector('[name=min_bridge_nt]').min).toBe('0')
  expect(panel.panel.querySelector('[data-join-terminal-options]').hidden).toBe(false)
})

it('offers only Phase-Aware and Attachment-Site Join', () => {
  const onParameters = vi.fn()
  panel = createClusterJoinPanel({ onParameters, helixLabel: id => id === 'h' ? '4' : '9' })
  panel.render({})
  expect(panel.panel.querySelector('#join-method').value).toBe('phase_join')
  panel.render({ method: 'phase_join', params: { phaseAware:true, corner_depth: 2, max_bridge_nt: 8 }, preview: {
    valid: true, cuts: [{ host_helix_id: 'h', host_bp: 40, shaft_helix_id: 's', shaft_bp: 60 }],
  } })
  expect(panel.panel.querySelector('[data-join-t-depth]').hidden).toBe(false)
  expect([...panel.panel.querySelector('#join-method').options].map(o=>o.text)).toEqual(['Phase-Aware Join','Attachment-Site Join'])
  expect(panel.panel.querySelector('[data-join-standard]').hidden).toBe(true)
  expect(panel.panel.querySelector('[data-join-bridge-lengths]').hidden).toBe(true)
  expect(panel.panel.querySelector('[data-join-adjustments]').textContent).toContain('Helix 4 bp 40 ↔ Helix 9 bp 60')
  const depth = panel.panel.querySelector('#join-corner-depth')
  depth.value = '0'; depth.dispatchEvent(new Event('input'))
  expect(depth.validity.valid).toBe(true)
  expect(onParameters).toHaveBeenLastCalledWith(expect.objectContaining({ corner_depth: 0 }))
  depth.value = '1'; depth.dispatchEvent(new Event('input'))
  expect(onParameters).toHaveBeenLastCalledWith(expect.objectContaining({ corner_depth: 1 }))
})

it('reports the signed lateral adjustment only on a shifted Join', () => {
  panel = createClusterJoinPanel()
  const render = offset => panel.render({method:'phase_join', params:{phaseAware:true, corner_depth:2},
    preview:{valid:true, roll_deg:0, lateral_offset_nm:offset, cuts:[]}})
  render(-.7143)
  const status = panel.panel.querySelector('[data-join-status]')
  expect(status.textContent).toContain('Lateral shift -0.714 nm')
  render(0)
  expect(status.textContent).not.toContain('Lateral shift')
})

it('keeps honeycomb depth guidance in tooltips and returns to whole steps for square',()=>{
  panel=createClusterJoinPanel()
  panel.render({method:'phase_join',faceCatalog:[{cluster_id:'h',lattice_type:'HONEYCOMB',depth_step:.5,faces:[]}],
    params:{phaseAware:true,corner_depth:.5,quarter_turns:0},first:{cluster_id:'h'}})
  const input=panel.panel.querySelector('#join-corner-depth')
  expect(input.step).toBe('0.5');expect(input.min).toBe('0.5');expect(input.value).toBe('0.5')
  expect(input.title).toContain('Each 0.5 layer')
  expect(panel.panel.querySelector('[data-join-t-help]').hidden).toBe(true)
  panel.render({method:'phase_join',faceCatalog:[{cluster_id:'h',depth_step:1,faces:[]}],params:{phaseAware:true,corner_depth:1,quarter_turns:0}})
  expect(input.step).toBe('1');expect(input.min).toBe('0')
  expect(input.title).toContain('Square-lattice')
})
