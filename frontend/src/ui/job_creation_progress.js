import { el } from './primitives/index.js'
import '../styles/job_creation_progress.css'

/** Progress counts completed creation steps, not elapsed time or simulation work. */
export function initJobCreationProgress({ modal, button }) {
  const bar = el('progress', { attrs: { max: 100, value: 0, 'aria-label': 'Job creation' } })
  const label = el('div', { attrs: { role: 'status', 'aria-live': 'polite' } })
  const root = el('div', { className: 'job-creation-progress', children: [label, bar] })
  root.hidden = true
  modal.root.append(root)
  function update(percent, message) {
    root.hidden = false
    bar.value = percent
    label.textContent = `${percent}% — ${message}`
  }
  return {
    start() {
      button.classList.add('job-creation-busy')
      button.setAttribute('aria-busy', 'true')
      update(0, 'Preparing settings…')
    },
    saving() { update(50, 'Settings ready; waiting for job to save…') },
    complete() { update(100, 'Job saved') },
    reset() {
      root.hidden = true
      bar.value = 0
      button.classList.remove('job-creation-busy')
      button.removeAttribute('aria-busy')
    },
  }
}
