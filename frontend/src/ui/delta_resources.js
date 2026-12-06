/** Live Delta GPU selection, isolated from Alpine measurements and session events. */
import { gpuChoiceHeader, gpuChoiceRow } from './cluster_gpu_choices.js'
import { formatWait } from './cluster_availability_rows.js'
import { el } from './primitives/dom.js'

export function initDeltaResources({ mount, fetchImpl = fetch, onChange = () => {}, initialSelection = null } = {}) {
  let selection = initialSelection
  let rows = []
  let disposed = false
  let busy = false
  let generation = 0
  const status = el('p', { text: 'Connect to Delta to view GPUs.' })
  const refresh = el('button', { text: 'Re-check GPU availability', attrs: { type: 'button' } })
  const list = el('div')
  const account = el('input', { attrs: { placeholder: 'Exact Delta GPU Slurm account', 'aria-label': 'Delta Slurm account' } })
  const walltime = el('input', { attrs: { value: '01:00:00', 'aria-label': 'Delta wall time', placeholder: 'HH:MM:SS' } })
  if (initialSelection?.account) account.value = initialSelection.account
  if (initialSelection?.walltime) walltime.value = initialSelection.walltime
  const walltimeLabel = el('label', { text: 'Wall time ' })
  walltimeLabel.appendChild(walltime)
  const accountLabel = el('label', { text: 'Slurm account ' })
  accountLabel.appendChild(account)
  const emit = () => onChange(selection ? { ...selection, account: account.value.trim(), walltime: walltime.value.trim(), gpus: 1 } : null)
  account.addEventListener('input', emit)
  walltime.addEventListener('input', emit)
  mount.append(refresh, status, el('div', { html: gpuChoiceHeader() }), list, accountLabel, walltimeLabel)

  function paint() {
    list.innerHTML = rows.map(row => gpuChoiceRow({
      partition: row.partition, gpuModel: row.gpu_model || 'GPU',
      free: `${row.gpus_free} / ${row.gpus_total}`, wait: formatWait(row.wait_min),
      waitBasis: row.wait_basis || 'No scheduler estimate available',
      speed: '', note: !row.cuda ? 'CUDA unavailable' : row.state !== 'UP' ? row.state : 'unknown',
      selectable: row.selectable, maxTime: row.max_time,
    }, selection?.partition === row.partition)).join('')
    for (const [index, button] of [...list.children].entries()) {
      const row = rows[index]
      button.onclick = () => {
        if (!row.selectable) return
        selection = { partition: row.partition, gpu_model: row.gpu_model, maxTime: row.max_time }; paint(); emit()
      }
      button.onkeydown = event => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); button.click() }
      }
    }
  }

  async function load(force = true) {
    if (busy || disposed) return
    const requestGeneration = generation
    busy = true; refresh.disabled = true; status.textContent = 'Checking Delta scheduler…'
    try {
      const response = await fetchImpl(`/api/delta/availability?force=${force}`)
      const data = await response.json()
      if (!response.ok) throw new Error(data.detail || 'Could not query Delta')
      if (disposed || requestGeneration !== generation) return
      rows = data.partitions || []
      if (!account.value && data.accounts?.length === 1) account.value = data.accounts[0]
      if (selection) {
        const row = rows.find(row => row.partition === selection.partition && row.selectable)
        selection = row ? { ...selection, gpu_model: row.gpu_model, maxTime: row.max_time } : null
      }
      status.textContent = `Updated ${new Date(data.checked_at).toLocaleTimeString()}`
      status.title = data.note || ''
      paint(); emit()
    } catch (error) {
      if (disposed || requestGeneration !== generation) return
      rows = []; selection = null; paint(); emit()
      status.textContent = error.message
    } finally {
      busy = false; if (!disposed) refresh.disabled = false
    }
  }
  refresh.onclick = () => load(true)
  const stateChanged = event => {
    if (event.detail?.state === 'connected') void load(false)
    else {
      generation++
      rows = []; selection = null; paint(); emit()
      status.textContent = 'Connect to Delta to view GPUs.'
    }
  }
  window.addEventListener('nadoc:delta-state-change', stateChanged)
  return {
    refresh: load,
    getSelection: () => selection ? { ...selection, account: account.value.trim(), walltime: walltime.value.trim(), gpus: 1 } : null,
    dispose() { disposed = true; window.removeEventListener('nadoc:delta-state-change', stateChanged); mount.replaceChildren() },
  }
}
