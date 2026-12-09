import { selectionRefKey } from '../scene/selection_ref.js'

import { featureFootprints } from '../features/feature_footprints.js'
export { featureFootprints } from '../features/feature_footprints.js'

export function selectFeatureRows(selected, anchor, key, order, event) {
  const toggle = event.ctrlKey || event.metaKey
  if (event.shiftKey && order.includes(anchor)) {
    const a = order.indexOf(anchor), b = order.indexOf(key)
    return { selected: new Set([...(toggle ? selected : []), ...order.slice(Math.min(a, b), Math.max(a, b) + 1)]), anchor }
  }
  const next = toggle ? new Set(selected) : new Set()
  if (toggle && next.has(key)) next.delete(key)
  else next.add(key)
  return { selected: next, anchor: key }
}

/** Row gestures are independent of history seeking and never request geometry. */
export function createFeatureLogSelection({ list, getContext, onHighlight = () => {}, onDelete, onError }) {
  list.setAttribute('role', 'listbox')
  list.setAttribute('aria-label', 'Feature log')
  list.setAttribute('aria-multiselectable', 'true')
  let selected = new Set(), anchor = null, source = null, footprints = new Map(), rows = new Map(), busy = false
  const paint = () => { for (const [key, row] of rows) {
    const value = selected.has(key)
    if (row.getAttribute('aria-selected') === String(value)) continue
    row.setAttribute('aria-selected', String(value))
    row.style.backgroundColor = value ? '#21446b' : ''
  } }
  function clear() {
    anchor = null
    if (!selected.size) return
    selected.clear(); paint(); onHighlight([], getContext())
  }
  function clickAway(event) {
    if (event.button > 0) return
    const row = event.target.closest?.('[data-fl-row]')
    if (row && list.contains(row) && rows.has(row.dataset.flRow)) return
    clear()
  }
  // Capture before viewport tools consume the event. Keep row gestures intact,
  // including Ctrl/Shift selection and their edit/expand controls.
  const document = list.ownerDocument
  document.addEventListener('pointerdown', clickAway, true)
  document.addEventListener('click', clickAway, true)
  function refresh(design) {
    // The host assigns its layout cssText after creating this controller.
    // Apply here so Shift-click cannot leave native text-selection highlights.
    list.style.userSelect = 'none'
    if (source !== design) {
      const hadSelection = selected.size > 0
      selected.clear(); anchor = null; footprints = featureFootprints(design); source = design
      if (hadSelection) onHighlight([], getContext())
    }
    rows = new Map([...list.querySelectorAll('[data-fl-row]')]
      .filter(row => row.dataset.flRow !== '0').map(row => [row.dataset.flRow, row]))
    for (const row of rows.values()) { row.tabIndex = 0; row.setAttribute('role', 'option') }
    paint()
  }
  list.addEventListener('click', event => {
    if (event.target.closest('button,input,select,a,[data-fl-action]') || getContext().pickMode || getContext().configurations) return
    const row = event.target.closest('[data-fl-row]'), key = row?.dataset.flRow
    if (!rows.has(key)) return
    event.stopPropagation()
    const started = performance.now()
    ;({ selected, anchor } = selectFeatureRows(selected, anchor, key, [...rows.keys()], event))
    // Native mouse activation focuses this tabIndex=0 row before click. Calling
    // focus after paint here forces layout on large logs and delays the halo.
    paint()
    const refs = new Map()
    for (const id of selected) for (const ref of footprints.get(id) ?? []) refs.set(ref.kind === 'instance' ? `instance:${ref.id}` : selectionRefKey(ref), ref)
    onHighlight([...refs.values()], { ...getContext(), featureKeys: [...selected] })
    list.dataset.selectionMs = String(performance.now() - started)
  }, true)
  list.addEventListener('keydown', async event => {
    if (event.key === 'Escape' && selected.size) {
      clear()
      event.preventDefault(); event.stopImmediatePropagation(); return
    }
    if (event.key !== 'Delete' || event.target.closest('input,textarea,select,[contenteditable="true"]')) return
    event.preventDefault(); event.stopImmediatePropagation()
    if (busy || !selected.size || getContext().configurations || getContext().pickMode) return
    busy = true
    const started = performance.now(), context = getContext()
    const targets = [...selected].map(key => {
      const [index, child] = key.split('.')
      return { index: Number(index) - 1, ...(child === undefined ? {} : { sub_index: Number(child) }) }
    }).filter(target => target.sub_index === undefined || !selected.has(String(target.index + 1)))
    try { await onDelete(targets, context); list.dataset.deletionMs = String(performance.now() - started) }
    catch (error) { onError?.(error) }
    finally { busy = false }
  }, true)
  return { refresh, get selected() { return selected }, dispose() {
    document.removeEventListener('pointerdown', clickAway, true)
    document.removeEventListener('click', clickAway, true)
    clear()
  } }
}
