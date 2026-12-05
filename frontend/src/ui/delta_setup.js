import { el } from './primitives/dom.js'

const GUIDE = 'https://docs.ncsa.illinois.edu/systems/delta/en/latest/user_guide/'

/** Offline preparation only: never changes the job target or opens an SSH session. */
export function renderDeltaSetup() {
  const panel = el('details', {
    id: 'wiz-delta-setup',
    attrs: { style: 'border:1px solid #30363d;border-radius:6px;padding:10px;margin:8px 0;font-size:12px;color:#8b949e' },
  })
  panel.appendChild(el('summary', {
    text: 'Delta (NCSA / ACCESS) — setup pending',
    attrs: { style: 'cursor:pointer;color:#c9d1d9;font-weight:600' },
  }))
  panel.appendChild(el('p', {
    text: 'Allocation approval and integration testing are required before Delta can run jobs. This checklist does not change your selected run target.',
  }))
  const list = el('ul')
  for (const text of [
    'NCSA username and enrolled NCSA Duo. Login host: login.delta.ncsa.illinois.edu. Enter passwords only in the login dialog once Delta connection support is enabled.',
    'Approved GPU allocation: obtain the exact Slurm account and local project code using accounts after login.',
    'Confirm writable project and work directories, storage quota, and the local destination for results.',
    'Verify a GPU-resident NAMD build and its modules on Delta before running a molecular test.',
    'Validate upload, submission, progress, cancellation, checkpoint resume, download, and playback against Alpine.',
  ]) list.appendChild(el('li', { text, attrs: { style: 'margin-bottom:6px' } }))
  panel.appendChild(list)
  panel.appendChild(el('p', {
    text: 'Proposed first test: one NVIDIA A100 on gpuA100x4, with a short wall time. Partition access, resource limits, and allocation charging must be verified after approval. No Delta speed or cost estimate is available yet.',
  }))
  for (const [label, page] of [
    ['Login requirements', 'login.html'],
    ['Queues and job submission', 'running_jobs.html'],
    ['Storage', 'data_mgmt.html'],
  ]) {
    panel.appendChild(el('a', {
      text: label,
      attrs: { href: GUIDE + page, target: '_blank', rel: 'noopener noreferrer', style: 'display:inline-block;margin:0 12px 6px 0' },
    }))
  }
  return panel
}
