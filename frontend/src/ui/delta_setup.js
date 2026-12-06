import { initDeltaResources } from './delta_resources.js'
import { initClusterConnection } from './cluster_connection.js'
import { el } from './primitives/dom.js'

/** Delta connection and Slurm resource selection. */
export function renderDeltaSetup({ connect = initClusterConnection, onChange = () => {}, initialSelection = null } = {}) {
  const panel = el('details', {
    id: 'wiz-delta-setup',
    attrs: { style: 'border:1px solid #30363d;border-radius:6px;padding:10px;margin:8px 0;font-size:12px;color:#8b949e' },
  })
  panel.appendChild(el('summary', {
    text: 'Delta (NCSA / ACCESS)',
    attrs: { style: 'cursor:pointer;color:#c9d1d9;font-weight:600' },
  }))
  let connection = null
  let resources = null
  const mount = el('div')
  panel.appendChild(mount)
  const onToggle = () => {
    if (panel.open && !connection) {
      const resourceMount = el('div')
      panel.appendChild(resourceMount)
      resources = initDeltaResources({ mount: resourceMount, onChange, initialSelection })
      connection = connect({ mount, clusterName: 'delta' })
    }
  }
  panel.addEventListener('toggle', onToggle)
  panel.dispose = () => {
    panel.removeEventListener('toggle', onToggle)
    connection?.dispose()
    resources?.dispose()
  }
  panel.getState = () => connection?.getState?.() || 'disconnected'
  panel.getSelection = () => resources?.getSelection() || null
  if (initialSelection) { panel.open = true; onToggle() }
  return panel
}
