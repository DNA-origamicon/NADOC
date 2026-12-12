import { createLinearPatternPreview } from '../scene/linear_pattern_preview.js'
import { overhangPatternAxis } from './linear_pattern_overhang_axis.js'
import { createRigidPatternDraft } from './linear_pattern_rigid_preview.js'
import { createOverhangPatternDraft } from './linear_pattern_overhang_preview.js'
import { el } from './primitives/dom.js'
import { createLinearPatternControls, linearPatternDefaults, linearPatternSection } from './linear_pattern_controls.js'
import { linearPatternOffsets } from './linear_pattern_math.js'
import { createLinearSourceControls } from './linear_pattern_sources.js'

/** Draft-only generalized selection UI, sharing the native commit/history path. */
export function createGeneralLinearPanel({ panel, state, store, scene, validatePattern, commitPattern, context, onClose, onBusy }) {
  let params = { ...linearPatternDefaults }, generation = 0, disposed = false, validated = false, busy = false
  const preview = createLinearPatternPreview(scene)
  const rigidDraft = createRigidPatternDraft(state.currentDesign, state.currentGeometry ?? [])
  const overhangDraft = createOverhangPatternDraft(state.currentDesign)
  let timer, overhangKey = null
  const readout = el('p', { className: 'lp-help', attrs: { 'aria-live': 'polite' } })
  const sources = createLinearSourceControls(state, invalidate, store)
  const controls = createLinearPatternControls(params, next => { params = next; invalidate() })
  const body = () => ({ ...params, ...sources.params() })
  const validate = el('button', { className: 'btn btn--sm', text: 'Validate positions', on: { click: runPreview } })
  async function runPreview() {
    clearTimeout(timer)
    if (!sources.count() || !linearPatternOffsets(params) || disposed || busy) return
    const token = ++generation
    validated = false; refresh(); readout.textContent = 'Checking source and destination positions…'
    try {
      const result = await validatePattern(body(), context)
      if (disposed || token !== generation) return
      preview.update(result)
      const skipped = result.reports.reduce((sum, r) => sum + (r.skipped?.length ?? 0), 0)
      validated = true
      readout.textContent = `Valid pattern. ${result.new_strands} new strands, ${result.new_overhangs} overhangs, ${result.new_proteins} proteins, ${result.new_nanoparticles} nanoparticles.${skipped ? ` ${skipped} invalid overhang positions skipped.` : ''}`
      refresh()
    } catch (error) { if (!disposed && token === generation) { preview.clear(); readout.textContent = error.message; refresh() } }
  }
  const confirm = el('button', { className: 'btn btn--sm btn--primary', text: 'Confirm', on: { click: async () => {
    if (!validated || busy) return
    busy = true; onBusy(true); refresh()
    try {
      const result = await commitPattern(body(), context)
      if (disposed) return
      if (result == null) throw new Error('The pattern was not accepted. Your draft is unchanged.')
      busy = false; onBusy(false); onClose()
    } catch (error) {
      if (disposed) return
      busy = false; onBusy(false); readout.textContent = error.message; refresh()
    }
  } } })
  function refresh() {
    panel.querySelectorAll('input, select, button').forEach(node => { node.disabled = busy })
    validate.disabled = busy || !sources.count() || !linearPatternOffsets(params)
    confirm.disabled = busy || !validated
    controls.setDisabled(busy)
  }
  function invalidate() {
    const ids = sources.params().overhang_ids
    const key = JSON.stringify(ids)
    if (key !== overhangKey) {
      overhangKey = key
      const axis = overhangPatternAxis(state.currentDesign, ids)
      if (axis) { params = { ...params, ...axis }; controls.setValues(params) }
      controls.setHelicalAvailable(ids.length > 0)
      params = controls.getValues()
    }
    generation++; validated = false
    const local = overhangDraft(body()) ?? rigidDraft(body())
    if (local) preview.update(local); else preview.clear()
    clearTimeout(timer)
    readout.textContent = local ? 'Preview updated. Checking source and destination positions…' : sources.count() ? 'Updating preview…' : 'Select sources to preview the pattern.'
    if (sources.count()) timer = setTimeout(runPreview, 180)
    refresh()
  }
  const cancel = el('button', { className: 'btn btn--sm', text: 'Cancel', on: { click: onClose } })
  controls.element.prepend(sources.element)
  controls.element.append(el('p', { className: 'lp-help', text: 'Next helical period: searches valid staple ends every 21 bp (honeycomb) or 32 bp (square), skipping unavailable periods. Instances include the original. Choose a negative custom axis to search backwards.' }))
  controls.element.append(linearPatternSection('Result', [readout]), el('div', { className: 'cp-actions', children: [cancel, validate, confirm] }))
  panel.replaceChildren(el('div', { className: 'cp-panel-body ox-card__body', children: [controls.element] }))
  invalidate()
  return () => { disposed = true; clearTimeout(timer); sources.dispose(); generation++; preview.dispose() }
}
