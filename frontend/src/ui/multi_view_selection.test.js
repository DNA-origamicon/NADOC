import { expect, it, vi } from 'vitest'
import { JSDOM } from 'jsdom'
import { mountMultiViewSelection } from './multi_view_selection.js'

it('selects a branch-specific log and resets the cutoff when switching branches', async () => {
  const { window } = new JSDOM('<div id="row"></div>')
  const document = window.document, panel = { loadoutId: '', position: null }
  const source = { options: vi.fn(async p => ({ loadouts: [{ id: 'alternate', name: 'Without coating' }],
    features: [{ position: 0, label: p.loadoutId ? 'Alternate history' : 'Original history' }] })) }
  const onChange = vi.fn(), onError = vi.fn()
  const controller = mountMultiViewSelection({ document, row: document.getElementById('row'), panel, index: 0,
    store: { getState: () => ({}) }, source, onChange, onError })
  await vi.waitFor(() => expect(document.querySelector('.mv-history').disabled).toBe(false))
  const history = document.querySelector('.mv-history'), loadout = document.querySelector('.mv-loadout')
  history.value = '0'; history.dispatchEvent(new window.Event('change'))
  expect(panel.position).toBe(0)
  loadout.value = 'alternate'; loadout.dispatchEvent(new window.Event('change'))
  await vi.waitFor(() => expect(history.textContent).toContain('Alternate history'))
  expect(panel).toMatchObject({ loadoutId: 'alternate', position: null })
  expect(onChange).toHaveBeenCalledTimes(2)
  expect(onError).not.toHaveBeenCalled()
  controller.dispose()
})

it('ignores metadata responses arriving after controls are disposed', async () => {
  const { window } = new JSDOM('<div></div>'), document = window.document
  let resolve
  const controller = mountMultiViewSelection({ document, row: document.querySelector('div'), panel: {}, index: 1,
    store: { getState: () => ({ assemblyActive: true, currentAssembly: { instances: [{ id: 'one', name: 'Arm' }] } }) },
    source: { options: () => new Promise(r => { resolve = r }) }, onChange: vi.fn(), onError: vi.fn() })
  expect(document.querySelector('.mv-source').textContent).toContain('Arm')
  controller.dispose(); resolve({ loadouts: [], features: [{ position: 0, label: 'Stale' }] })
  await Promise.resolve()
  expect(document.querySelector('.mv-history').textContent).not.toContain('Stale')
})
