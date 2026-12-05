import { expect, it } from 'vitest'
import { initClusterJobConnection, jobWizardTarget } from './cluster_job_connection.js'
it('keeps Delta job controls independent of the Alpine session', async () => {
  const sessions = initClusterJobConnection({ getAlpineState: () => 'connected', getDeltaStatus: async () => ({ state: 'disconnected' }) })
  await Promise.resolve()
  expect(sessions.state({ cluster_name: 'delta' })).toBe('disconnected')
  expect(sessions.state({ cluster_name: 'alpine' })).toBe('connected')
  window.dispatchEvent(new CustomEvent('nadoc:delta-state-change', { detail: { state: 'connected' } }))
  expect(sessions.state({ cluster_name: 'delta' })).toBe('connected')
  expect(jobWizardTarget({ execution_target: 'alpine', cluster_name: 'delta' })).toBe('delta')
  sessions.dispose()
})
