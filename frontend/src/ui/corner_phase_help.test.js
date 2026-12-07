// @vitest-environment jsdom
import { it, expect, vi } from 'vitest'
import { showCornerPhaseHelp } from './corner_phase_help.js'
const seam = { labels: [0, 6], keys: [['a']], xyz: [[0, 0, 0]], alternatives: 1 }
const data = { frames: [{ bp: 84, phase: 0, period: 21, seams: [seam] }, { bp: 85, phase: 1, period: 21, seams: [seam] }] }
const catalog = { datasets: [{ id: 'hc-6hb-a90-d0', family: 'hc', size: '6hb', angle: 90, direction: 0 }] }
const flush = () => new Promise(resolve => setTimeout(resolve, 0))
it('loads recorded cases, steps and scrubs, and disposes its isolated viewer', async () => {
  const viewer = { show: vi.fn(), fit: vi.fn(), dispose: vi.fn() }
  const modal = showCornerPhaseHelp({ viewerFactory: () => viewer, fetchJson: async url => url.endsWith('catalog') ? catalog : data })
  await flush()
  expect(modal.body.textContent).toContain('case 1/2')
  expect(modal.body.querySelector('[data-field=direction]').selectedOptions[0].textContent).toBe('0°')
  modal.body.querySelector('[data-action=next]').click()
  expect(modal.body.textContent).toContain('bp 84 → 85')
  const blend = modal.body.querySelector('[data-field=blend]'); blend.value = '.5'; blend.dispatchEvent(new Event('input'))
  expect(modal.body.textContent).toContain('Visual transition 50%')
  expect(showCornerPhaseHelp()).toBe(modal)
  modal.close(); expect(viewer.dispose).toHaveBeenCalledOnce()
})
it('reports missing datasets and ignores responses after close', async () => {
  const viewer = { show: vi.fn(), fit: vi.fn(), dispose: vi.fn() }
  const modal = showCornerPhaseHelp({ viewerFactory: () => viewer, fetchJson: async () => { throw new Error('Results not installed') } })
  await flush(); expect(modal.body.textContent).toContain('Results not installed'); modal.close()
  let resolve
  const second = showCornerPhaseHelp({ viewerFactory: () => viewer, fetchJson: () => new Promise(r => { resolve = r }) })
  second.close(); resolve(catalog); await flush()
  expect(second.isOpen()).toBe(false)
})
