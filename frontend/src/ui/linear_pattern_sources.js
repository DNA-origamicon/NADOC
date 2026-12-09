import { el } from './primitives/dom.js'
import { linearPatternSection } from './linear_pattern_controls.js'
import { createSelectionController } from '../scene/selection_controller.js'
import { canonicalSelection } from '../scene/selection_model.js'

export const sourceKinds = { cluster: 'Clusters', strand: 'Strands', domain: 'Domains', protein: 'Proteins', nanoparticle: 'Nanoparticles', overhang: 'Overhangs' }

export function linearSources(design, kind) {
  const label = (item, index, noun) => item.name || item.label || `${noun} ${index + 1}`
  if (kind === 'domain') return (design.strands ?? []).filter(s => !s.is_reference).flatMap((s, si) => s.domains.map((d, i) => ({
    key: `${s.id}/${i}`, ref: { kind, strandId: s.id, domainIndex: i },
    label: `${label(s, si, 'Strand')} · Domain ${i + 1}`,
  })))
  const field = { cluster: 'cluster_transforms', strand: 'strands', protein: 'protein_attachments', nanoparticle: 'nanoparticles', overhang: 'overhangs' }[kind]
  return (design[field] ?? []).filter(item => !item.is_reference && !item.auxiliary_endpoint).map((item, index) => ({
    key: item.id, ref: { kind, id: item.id }, label: label(item, index, sourceKinds[kind].slice(0, -1)),
  }))
}

export function linearSourceParams(refs, placement) {
  const body = { cluster_ids: [], strand_ids: [], domains: [], protein_ids: [], nanoparticle_ids: [], overhang_ids: [], dna_placement: placement }
  for (const ref of refs) {
    if (ref.kind === 'domain') body.domains.push({ strand_id: ref.strandId, domain_index: ref.domainIndex })
    else body[`${ref.kind}_ids`].push(ref.id)
  }
  return body
}

export function createLinearSourceControls(state, onChange, store = null) {
  const key = ref => `${ref.kind}:${ref.kind === 'domain' ? `${ref.strandId}/${ref.domainIndex}` : ref.id}`
  const available = new Map(Object.keys(sourceKinds).flatMap(kind => linearSources(state.currentDesign, kind)).map(row => [key(row.ref), row]))
  const selected = new Map()
  let syncing = false, disposed = false
  const controller = store ? createSelectionController({ store }) : null
  const placement = el('select', { className: 'input input--sm', attrs: { 'aria-label': 'DNA placement' }, children: [
    el('option', { text: 'Independent translated DNA', attrs: { value: 'independent' } }),
    el('option', { text: 'Valid positions on existing helices', attrs: { value: 'existing' } }),
  ] })
  const list = el('div', { className: 'lp-source-list tool-scroll-list', attrs: { role: 'group', 'aria-label': 'Pattern sources', tabindex: 0 } })
  const hint = el('p', { className: 'lp-help', text: 'Select strands, domains, clusters, proteins, nanoparticles or overhangs in the scene. Sources stay highlighted until removed below or the tool closes.' })
  const element = linearPatternSection('Sources', [list, el('label', { children: ['DNA placement', placement] }), hint])
  function sync() {
    if (!controller || syncing || disposed) return
    syncing = true
    controller.replace([...selected.values()])
    syncing = false
  }
  function render() {
    const table = el('table')
    for (const [id, ref] of selected) {
      const label = `${sourceKinds[ref.kind].slice(0, -1)} · ${available.get(id).label}`
      table.append(el('tr', { attrs: { 'data-key': id, 'data-hl': '1' }, children: [
        el('td', { text: label, attrs: { title: label } }),
        el('td', { children: [el('button', { text: '×', attrs: { type: 'button', 'aria-label': `Remove ${label}` }, on: { click: () => {
          selected.delete(id); sync(); render(); onChange()
        } } })] }),
      ] }))
    }
    list.replaceChildren(...(selected.size ? [table] : []))
    placement.parentElement.hidden = ![...selected.values()].some(ref => ['strand', 'domain'].includes(ref.kind))
  }
  function collect(next, notify = true) {
    if (syncing || disposed || next.currentDesign !== state.currentDesign) return
    const before = selected.size
    for (const ref of canonicalSelection(next).items) if (available.has(key(ref))) selected.set(key(ref), ref)
    if (JSON.stringify(canonicalSelection(next).items) !== JSON.stringify([...selected.values()])) sync()
    if (selected.size !== before) { render(); if (notify) onChange() }
  }
  collect(state, false); render()
  const unsubscribe = store?.subscribe(next => collect(next))
  placement.addEventListener('change', onChange)
  return { element, params: () => linearSourceParams([...selected.values()], placement.value), count: () => selected.size,
    dispose: () => { disposed = true; unsubscribe?.(); controller?.clear() } }
}
