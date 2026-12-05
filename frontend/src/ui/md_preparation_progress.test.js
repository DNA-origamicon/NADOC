import { afterEach, expect, it, vi } from 'vitest'
import { admitMdPreparation } from './md_preparation_admission.js'
afterEach(() => { document.body.replaceChildren(); vi.useRealTimers() })
it('updates the sizing operation instead of leaking another popup, without closing concurrent work', async () => {
  vi.resetModules(); vi.useFakeTimers()
  document.body.innerHTML = ['op-progress', 'op-progress-label', 'op-progress-header', 'op-progress-meta', 'op-progress-fill'].map(id => `<div id="${id}"></div>`).join('')
  const { beginMdPreparationProgress } = await import('./md_preparation_progress.js')
  const { showOpProgress, hideOpProgress, buildOpProgressReport } = await import('./op_progress.js')
  const progress = beginMdPreparationProgress(true)
  await admitMdPreparation({}, { plan: async () => ({ ready: true, detail: 'Capacity verified' }), progress: progress.update, notify: vi.fn() })
  expect(buildOpProgressReport()).toContain('Active operations: 1')
  expect(buildOpProgressReport()).toContain('Status: Capacity verified')
  const other = showOpProgress('Other', 'Independent task')
  progress.close(); progress.close()
  expect(buildOpProgressReport()).toContain('Active operations: 1')
  expect(buildOpProgressReport()).not.toContain('Operation: Relax')
  hideOpProgress(other)
  expect(document.getElementById('op-progress').classList.contains('visible')).toBe(false)
})
