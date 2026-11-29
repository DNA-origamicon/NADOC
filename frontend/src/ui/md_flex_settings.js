import './md_flex_settings.css'
import { defaultFlexRange, validateFlexRange } from './md_flex_range.js'
export { defaultFlexRange, validateFlexRange, flexRangeQuery } from './md_flex_range.js'

/** Own drafts separately from applied per-job settings. Cancel never starts work. */
export function initMdFlexSettings({ button, getJobId, getCounts, onApply }) {
  const applied = new Map()
  let dialog = null, generation = 0
  const close = () => { generation++; dialog?.remove(); dialog = null }
  async function open() {
    close()
    const epoch = generation, jobId = getJobId()
    if (!jobId) return
    button.disabled = true
    let counts
    try { counts = await getCounts(jobId, { refetch: true }) } catch { counts = null } finally { button.disabled = false }
    if (epoch !== generation || jobId !== getJobId()) return
    const total = counts?.reduce((sum, count) => sum + count, 0) || 0
    const values = applied.get(jobId) || defaultFlexRange(total)
    dialog = document.createElement('dialog')
    dialog.id = 'md-flex-settings-dialog'
    dialog.setAttribute('aria-label', 'Flexibility map settings')
    dialog.className = 'modal modal--sm md-flex-settings'
    dialog.innerHTML = `<form>
      <div class="modal__header"><span class="modal__title">Flexibility map settings</span>
        <button class="modal__close" type="button" data-close aria-label="Close">×</button></div>
      <div class="modal__body">
        <p class="md-flex-settings__hint" id="md-flex-range-help">Frames are numbered from 1; End is included.<br>Available frames: <span data-total></span></p>
        ${['start', 'end', 'interval'].map(key => `<label class="md-flex-settings__field">${key[0].toUpperCase() + key.slice(1)}
          <input class="input input--sm" name="${key}" aria-label="${key[0].toUpperCase() + key.slice(1)}" aria-describedby="md-flex-range-help" type="number" min="1" step="1" required></label>`).join('')}
        <p class="md-flex-settings__error" data-error role="alert"></p>
      </div>
      <div class="modal__actions"><button class="btn btn--sm" type="button" data-cancel>Cancel</button><button class="btn btn--sm btn--primary" type="submit" data-apply>Apply</button></div></form>`
    dialog.querySelector('[data-total]').textContent = total.toLocaleString()
    for (const [key, value] of Object.entries(values)) dialog.querySelector(`[name="${key}"]`).value = value
    for (const key of ['start', 'end']) dialog.querySelector(`[name="${key}"]`).max = total
    dialog.querySelector('[data-apply]').disabled = total < 1
    if (!total) dialog.querySelector('[data-error]').textContent = 'No trajectory frames available.'
    dialog.querySelector('[data-cancel]').onclick = close
    dialog.querySelector('[data-close]').onclick = close
    dialog.addEventListener('cancel', event => { event.preventDefault(); close() })
    dialog.querySelector('form').onsubmit = event => {
      event.preventDefault()
      if (jobId !== getJobId()) { close(); return }
      let range
      try { range = validateFlexRange(Object.fromEntries(new FormData(event.currentTarget)), total) }
      catch (error) { dialog.querySelector('[data-error]').textContent = error.message; return }
      applied.set(jobId, range)
      close()
      onApply(range)
    }
    document.body.append(dialog)
    dialog.showModal()
    dialog.querySelector('[name="start"]').focus()
  }
  button?.addEventListener('click', open)
  return { range: jobId => applied.get(jobId) || null, reset: jobId => applied.delete(jobId), open, close,
    dispose() { close(); button?.removeEventListener('click', open) } }
}

/** A rendered preliminary map is already usable for color-scale editing. */
export function showMappedFlexScale(result, scale, viz) {
  if (!Number.isFinite(result?.min) || !Number.isFinite(result?.max)) return
  if (scale?.isVisible?.()) { scale.updateRange?.(result.min, result.max); return }
  scale?.show?.({ title: 'RMSF (nm)', min: result.min, max: result.max, mapType: 'flex',
    onRecolor: (lo, hi, cmap) => viz?.recolorRmsf?.(lo, hi, cmap) })
}
