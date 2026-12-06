import { prepareDifferenceFilter } from '../scene/multi_view_difference_filter.js'
import { DIFFERENCE_TOLERANCE_NM } from '../scene/multi_view_differences.js'

/** Owns cancel/restart, loading feedback and the cached state-pair overlay. */
export function initDifferenceControls({ document, host, prepare = prepareDifferenceFilter }) {
  const controls = document.createElement('div'); controls.className = 'mv-difference-controls'
  const label = document.createElement('label'); label.textContent = 'Difference limit '
  const output = document.createElement('output'); output.className = 'mv-difference-value'
  const slider = document.createElement('input'); slider.type = 'range'; slider.className = 'mv-difference-limit'
  slider.min = String(DIFFERENCE_TOLERANCE_NM); slider.max = '10'; slider.step = '0.001'; slider.value = slider.min
  slider.setAttribute('aria-label', 'Difference limit in nanometres')
  slider.title = 'Hide displacements at or below this distance. Added/removed geometry and changed bonds remain visible.'
  label.append(output, slider); controls.append(label)
  const spinner = document.createElement('span'); spinner.className = 'mv-difference-spinner'; spinner.hidden = true
  spinner.setAttribute('role', 'status'); spinner.setAttribute('aria-label', 'Calculating differences')
  controls.append(spinner)
  const status = document.createElement('div'); status.className = 'mv-difference-status'; status.setAttribute('role', 'status'); host.append(status)
  let enabled = false, scenes = null, prepared = null, controller = null, timer = null, loading = false
  const value = () => Number(slider.value)
  const showValue = () => { output.textContent = `${value().toFixed(3)} nm`; slider.setAttribute('aria-valuetext', output.textContent) }
  showValue()
  const busy = state => { spinner.hidden = !state; controls.setAttribute('aria-busy', String(state)) }
  const cancel = () => { clearTimeout(timer); controller?.abort(); controller = null }
  const clear = () => { cancel(); prepared?.dispose(); prepared = null; scenes = null; loading = false; busy(false); status.textContent = '' }
  const run = async () => {
    if (!enabled || !scenes) return
    cancel(); const current = controller = new AbortController(); busy(true)
    try {
      if (!prepared) {
        const result = await prepare(scenes, current.signal)
        if (current.signal.aborted) { result.dispose(); return }
        prepared = result
        slider.max = String(Math.max(value(), .001, Math.ceil(result.maxDistance * 1000) / 1000))
      }
      const summary = await prepared.apply(value(), current.signal)
      if (current.signal.aborted) return
      status.textContent = summary
    } catch (error) {
      if (!current.signal.aborted) status.textContent = `Differences unavailable: ${error.message}`
    } finally { if (controller === current) { controller = null; busy(false) } }
  }
  slider.addEventListener('input', () => {
    showValue(); cancel(); prepared?.hide()
    if (!enabled) return
    busy(loading || !!scenes)
    if (scenes) { status.textContent = 'Calculating differences…'; timer = setTimeout(() => { void run() }, 60) }
  })
  return {
    clear,
    isBusy: () => enabled && !spinner.hidden,
    setEnabled(next) {
      enabled = next
      if (enabled) { host.insertBefore(controls, status); showValue() }
      else { clear(); controls.remove() }
    },
    loading() { clear(); loading = enabled; if (enabled) { busy(true); status.textContent = 'Loading comparison geometry…' } },
    setScenes(next) {
      clear()
      if (!enabled || next.length < 2) return
      if (next.some(scene => !scene?.comparisonGeometry)) { status.textContent = 'Differences unavailable: a comparison state could not be loaded.'; return }
      scenes = next; void run()
    },
    dispose() { enabled = false; clear(); controls.remove(); status.remove() },
  }
}
