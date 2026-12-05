import { afterEach, expect, it } from 'vitest'
import { syncWizardClusterSelection } from './wizard_cluster_selection.js'
afterEach(() => document.body.replaceChildren())
it('mirrors the wizard GPU and time limit to the corresponding cluster pane, replacing stale information', () => {
  document.body.innerHTML = ['local', 'alpine', 'delta'].map(target => `<input type="radio" name="target" id="md-run-target-${target}"><div id="md-jobs-${target}-pane" hidden></div>`).join('')
  for (const radio of document.querySelectorAll('input')) radio.onchange = () => {
    for (const pane of document.querySelectorAll('div')) pane.hidden = pane.id !== radio.id.replace('run-target', 'jobs') + '-pane'
  }
  syncWizardClusterSelection({ target: 'delta', partition: 'gpuA100x4-interactive', gpu: { gpu_model: 'A100', maxTime: '01:00:00' } })
  expect(document.querySelector('#md-run-target-delta').checked).toBe(true)
  expect(document.querySelector('#md-jobs-delta-pane').hidden).toBe(false)
  expect(document.querySelector('[data-wizard-gpu-selection]').textContent).toContain('A100 · Time limit: 01:00:00')
  syncWizardClusterSelection({ target: 'alpine', partition: 'ah200', gpu: { gpuModel: 'H200', maxWalltimeH: 24 } })
  expect(document.querySelector('#md-run-target-alpine').checked).toBe(true)
  expect(document.querySelectorAll('[data-wizard-gpu-selection]')).toHaveLength(1)
  expect(document.querySelector('[data-wizard-gpu-selection]').textContent).toContain('H200 · Time limit: 24 h')
  syncWizardClusterSelection({ target: 'local' })
  expect(document.querySelectorAll('[data-wizard-gpu-selection]')).toHaveLength(0)
})
