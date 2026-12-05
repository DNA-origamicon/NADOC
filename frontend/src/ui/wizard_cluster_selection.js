import { gpuTimeLimit } from './cluster_gpu_choices.js'

export function syncWizardClusterSelection({ target, partition, gresType, gpu }, { root = document, prefix = 'md' } = {}) {
  const radio = root.querySelector(`#${prefix}-run-target-${target}`)
  if (!radio) return
  radio.checked = true
  radio.dispatchEvent(new Event('change', { bubbles: true }))
  paintClusterSelection({ target, partition, gresType, gpu }, { root, prefix })
}

export function paintClusterSelection({ target, partition, gresType, gpu, walltime, slurmJobId }, { root = document, prefix = 'md' } = {}) {
  root.querySelectorAll(`[id^="${prefix}-jobs-"] [data-wizard-gpu-selection]`).forEach(node => node.remove())
  const pane = root.querySelector(`#${prefix}-jobs-${target}-pane`)
  if (pane && partition) {
    const summary = document.createElement('div')
    summary.dataset.wizardGpuSelection = target
    summary.style.cssText = 'font-size:11px;color:#c9d1d9;margin:6px 0'
    summary.textContent = [partition, gpu?.gpuModel || gpu?.gpu_model || gresType,
      walltime ? `Wall time: ${walltime}` : `Time limit: ${gpuTimeLimit(gpu || {})}`,
      slurmJobId ? `Slurm ${slurmJobId}` : null].filter(Boolean).join(' · ')
    pane.prepend(summary)
  }
}
