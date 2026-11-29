import { initOxdnaFrameCount } from './oxdna_frame_count.js'
/** Selection reveals settings; only an explicit Load starts trajectory I/O. */
export function initOxdnaVisualizationOptions({ root = document, reset, abort, load, onError, supportsSampling = () => true, getJobId, getMetadata }) {
  const byId = name => root.querySelector(`#oxdna-jobs-${name}`)
  const trajectory = byId('traj-toggle'), strain = byId('strain-toggle')
  const options = byId('traj-options'), strainOptions = byId('strain-options')
  const button = byId('traj-load'), interval = byId('traj-interval'), chain = byId('traj-chain')
  const counts=initOxdnaFrameCount({output:byId('traj-count'),interval,chain,
    selected:()=>!!trajectory?.checked && !trajectory.disabled && supportsSampling(),getJobId,getMetadata})
  let busy = false, generation = 0
  function sync() {
    counts.sync()
    if (!trajectory?.checked && busy) { generation++; busy = false }
    if (options) options.hidden = !trajectory?.checked
    if (strainOptions) strainOptions.hidden = !strain?.checked
    if (button) { button.hidden = !trajectory?.checked; button.style.display = trajectory?.checked ? '' : 'none'; button.textContent = busy ? 'Cancel' : 'Load'; button.disabled = !busy && !!trajectory?.disabled }
    for (const input of [interval, chain]) if (input) input.disabled = busy || !supportsSampling()
  }
  function invalidate() {
    const selected = trajectory?.checked
    generation++; busy = false
    reset?.()
    if (trajectory) trajectory.checked = !!selected
    sync()
  }
  async function run() {
    if (busy) { invalidate(); return }
    if (!trajectory?.checked || trajectory.disabled) return
    const stride = Number(interval?.value ?? 1)
    if (supportsSampling() && (!Number.isSafeInteger(stride) || stride < 1 || stride > 100_000_000)) {
      onError?.('Frame interval must be a positive whole number.'); return
    }
    invalidate()
    const ticket = ++generation
    const current = () => ticket === generation && trajectory.checked
    busy = true; sync()
    try { await load(chain?.checked ? 'lineage' : 'job', stride, current) }
    catch (error) { if (current()) onError?.(error.message || 'Could not load trajectory') }
    finally { if (current()) { busy = false; sync() } }
  }
  trajectory?.addEventListener('change', () => { if (trajectory.checked) invalidate(); else sync() })
  for (const radio of root.querySelectorAll('input[name="oxdna-viz"]')) radio.addEventListener('change', () => {
    if (radio !== trajectory && busy) { generation++; busy = false; abort?.() }
    sync()
  }, true)
  for (const input of [interval, chain]) input?.addEventListener('change', invalidate)
  button?.addEventListener('click', run)
  sync()
  return { sync, invalidate }
}
