/** Cluster identity follows saved jobs; sessions never substitute for each other. */
export const jobClusterName = job => job?.cluster_name || 'alpine'
export const jobClusterLabel = job => jobClusterName(job) === 'delta' ? 'Delta' : 'Alpine'
export const jobWizardTarget = job => job?.execution_target === 'alpine' ? jobClusterName(job) : job?.execution_target || 'local'

export function initClusterJobConnection({ getAlpineState, getDeltaStatus, onChange = () => {} }) {
  let deltaState = 'disconnected'
  const changed = event => { deltaState = event.detail?.state || 'disconnected'; onChange() }
  window.addEventListener('nadoc:delta-state-change', changed)
  Promise.resolve(getDeltaStatus?.()).then(status => {
    if (status) { deltaState = status.state; onChange() }
  }).catch(() => {})
  return {
    state: job => jobClusterName(job) === 'delta' ? deltaState : getAlpineState?.() || 'disconnected',
    dispose: () => window.removeEventListener('nadoc:delta-state-change', changed),
  }
}
