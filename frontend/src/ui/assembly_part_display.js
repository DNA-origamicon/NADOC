import { getSectionCollapsed, setSectionCollapsed } from './section_collapse_state.js'
import { createAssemblyConnectorSection } from './assembly_connector_section.js'
import { coloringOptionStates } from '../scene/coloring_modes.js'
import { showConfirm } from './primitives/confirm.js'

export const PART_REPRESENTATIONS = [
  { value: 'full', label: 'Full (CG)' },
  { value: 'beads', label: 'Beads' },
  { value: 'cylinders', label: 'Cylinders' },
  { value: 'hull-prism', label: 'Hull Prism' },
  { value: 'surface', label: 'Quick Surface' },
  { value: 'vdw', label: 'VDW / Space-fill' },
  { value: 'ballstick', label: 'Ball & Stick' },
  { value: 'stick', label: 'Stick' },
  { value: 'surface-detail', label: 'Detailed Surface' },
  ...[['mrdna-coarse', 'mrDNA Coarse'], ['mrdna-fine', 'mrDNA Fine'], ['oxdna', 'oxDNA']]
    .map(([value, label]) => ({ value, label: `${label} — part tab only`, disabled: true })),
]
const expensive = new Set(['surface', 'surface-detail', 'vdw', 'ballstick', 'stick'])
const paths = {
  editBtn: '<path d="m12 3 3 3M3 12l9-9 3 3-9 9H3z"/>',
  dupBtn: '<rect x="6" y="6" width="9" height="9" rx="1.5"/><path d="M11 3H3v8"/>',
  delBtn: '<path d="M3 5h12M6 5V3h6v2M5 5l1 10h6l1-10M8 8v4M10 8v4"/>',
}
const svg = path => `<svg width="15" height="15" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`
const buttonStyle = 'width:24px;height:24px;flex:0 0 24px;display:inline-flex;align-items:center;justify-content:center;padding:3px;border:1px solid #303d4c;border-radius:5px;background:#18212b;color:#aab9ca;cursor:pointer'

export function polishPartHeader(row, name, buttons) {
  row.style.gap = '4px'
  row.style.minHeight = '34px'
  row.style.border = '1px solid #30363d'
  row.style.marginTop = '5px'
  row.style.fontFamily = 'inherit'
  name.style.fontSize = 'var(--text-sm, 12px)'
  name.style.fontWeight = '500'
  name.style.minWidth = '0'
  name.title = name.textContent
  for (const [key, button] of Object.entries(buttons)) {
    button.type = 'button'
    button.style.cssText = buttonStyle
    button.setAttribute('aria-label', button.title)
    if (paths[key]) button.innerHTML = svg(paths[key])
    if (key === 'delBtn') button.style.color = '#db9393'
    button.addEventListener('pointerenter', () => { button.style.background = '#26384b'; button.style.borderColor = '#587590' })
    button.addEventListener('pointerleave', () => { button.style.background = '#18212b'; button.style.borderColor = '#303d4c'; button.style.color = key === 'delBtn' ? '#db9393' : '#aab9ca' })
  }
}

export function createPartDisplayControls(inst, joints, { store, api, rows }) {
  const details = document.createElement('div')
  details.className = 'assembly-part-details'
  details.style.cssText = 'padding:8px 8px 8px 26px;border:1px solid #30363d;border-top:0;border-radius:0 0 6px 6px;background:#101720'
  const scope = `assembly:${store.getState().currentAssembly?.id}:part:${inst.id}`
  let collapsed = getSectionCollapsed('scene', scope, true)
  const disclosure = document.createElement('button')
  disclosure.type = 'button'
  disclosure.style.cssText = buttonStyle + ';width:18px;flex-basis:18px;border-color:transparent;background:transparent'
  const paint = () => {
    details.hidden = collapsed
    disclosure.innerHTML = svg(collapsed ? '<path d="m7 4 5 5-5 5"/>' : '<path d="m4 7 5 5 5-5"/>')
    disclosure.title = `${collapsed ? 'Expand' : 'Collapse'} part details`
    disclosure.setAttribute('aria-label', `${disclosure.title}: ${inst.name}`)
    disclosure.setAttribute('aria-expanded', String(!collapsed))
  }
  disclosure.addEventListener('click', event => {
    event.stopPropagation(); collapsed = !collapsed
    setSectionCollapsed('scene', scope, collapsed); paint()
  })
  paint()
  function select(labelText, options, value) {
    const label = document.createElement('label')
    label.style.cssText = 'display:grid;grid-template-columns:92px minmax(0,1fr);align-items:center;gap:6px;margin-bottom:6px;font:inherit;font-size:var(--text-xs,11px);color:#aab9ca'
    label.append(document.createTextNode(labelText))
    const control = document.createElement('select')
    control.setAttribute('aria-label', `${labelText}: ${inst.name}`)
    control.style.cssText = 'min-width:0;width:100%;font:inherit;color:#d9e3ee;background:#18212b;border:1px solid #3a4858;border-radius:5px;padding:5px'
    for (const option of options) {
      const el = new Option(option.label, option.value)
      el.disabled = !!option.disabled
      control.append(el)
    }
    control.value = value
    label.append(control); details.append(label)
    return control
  }
  const repr = select('Representation', PART_REPRESENTATIONS, inst.representation ?? 'full')
  const colors = select('Coloring', [], '')
  const syncColors = instance => {
    colors.replaceChildren(new Option('Follow assembly', 'inherit'))
    for (const option of coloringOptionStates(instance.representation ?? 'full', true, instance.coloring_mode)) {
      const el = new Option(option.label, option.mode)
      el.disabled = !option.enabled
      colors.append(el)
    }
    colors.value = instance.coloring_mode ?? 'inherit'
  }
  syncColors(inst)
  rows.register(inst.id, repr, syncColors)
  const current = () => store.getState().currentAssembly?.instances?.find(item => item.id === inst.id) ?? inst
  repr.addEventListener('change', async () => {
    const value = repr.value
    if (expensive.has(value) && !await showConfirm({ title: 'Apply detailed representation', vr: true,
      message: 'Computing this representation can take longer for large parts. Apply?', confirmLabel: 'Apply' })) {
      repr.value = current().representation ?? 'full'; return
    }
    repr.disabled = true
    try { await api.patchInstance(inst.id, { representation: value }) }
    finally { repr.disabled = false; repr.value = current().representation ?? 'full'; syncColors(current()) }
  })
  colors.addEventListener('change', async () => {
    colors.disabled = true
    try { await api.patchInstance(inst.id, { coloring_mode: colors.value }) }
    finally { colors.disabled = false; syncColors(current()) }
  })
  details.append(createAssemblyConnectorSection(inst, joints, { api }))
  return { details, disclosure }
}
