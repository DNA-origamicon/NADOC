/**
 * File → Save Selection as New Part…
 *
 * Writes a NEW .nadoc containing only the selected helices and the entities
 * that live entirely on them. Its feature history is the subset of the open
 * part's recorded features that produced the selection, rebuilt and proven by
 * independent replay on the server. The open part, its file and its session
 * are never changed.
 *
 * Flow: server dry run → (a) separable: choose a file name and save;
 * (b) needs a cut: explain where, with Continue disabled (cutting is not
 * supported yet); (c) any other refusal: explain which entity/feature blocks it.
 */
import { canonicalSelection } from '../scene/selection_model.js'
import { helixDisplayLabel, strandDisplayId } from './design_display_labels.js'
import { createButton } from './primitives/button.js'
import { el } from './primitives/dom.js'
import { createModal } from './primitives/modal.js'

export const CUT_UNSUPPORTED_TOOLTIP = 'Cutting a selection free is not supported yet. '
  + 'Select whole separable parts, or nick the boundary strands first.'

export function describeSaveSelectionResult(result) {
  const kept = result.retained?.length ?? 0
  const dropped = result.excluded?.length ?? 0
  const lines = [`Saved ${result.name}: ${result.helix_count} helices, ${result.strand_count} strands.`,
    `Features carried over: ${kept}; left behind: ${dropped}. History verified by independent replay.`]
  for (const note of result.notes ?? []) lines.push(`Note: ${note}`)
  return lines.join('\n')
}

/** Name an entity the way the viewer does; internal ids are never shown. */
function entityName(design, id) {
  if (design?.helices?.some(h => h.id === id)) return `Helix ${helixDisplayLabel(design, id)}`
  if (design?.strands?.some(s => s.id === id)) return `strand ${strandDisplayId(id, design)}`
  return null
}

export function describeSaveSelectionRefusal(error, design = null) {
  const detail = error?.detail
  if (!detail || typeof detail !== 'object') return error?.message ?? 'unknown error'
  const parts = [detail.detail ?? detail.code]
  if (detail.features?.length) parts.push(`Features: ${detail.features.map(f => f.label).join(', ')}.`)
  if (detail.entities?.length) {
    const named = detail.entities.map(id => entityName(design, id)).filter(Boolean)
    const other = detail.entities.length - named.length
    const shown = named.slice(0, 8).join(', ') + (named.length > 8 ? ', …' : '')
    if (named.length) parts.push(`Affects ${shown}${other ? ` and ${other} other item${other === 1 ? '' : 's'}` : ''}.`)
    else parts.push(`Affects ${other} item${other === 1 ? '' : 's'}.`)
  }
  return parts.join(' ')
}

const site = (design, side) => `Helix ${helixDisplayLabel(design, side?.helix_id)} bp ${side?.bp}`

/** One human line per required cut, using visible helix labels and strand display ids. */
export function describeCut(design, cut) {
  switch (cut?.kind) {
    case 'strand_junction':
      return `Strand ${strandDisplayId(cut.strand_id, design)}: ${site(design, cut.from)} → ${site(design, cut.to)}`
    case 'crossover':
      return `Crossover ${site(design, cut.from)} ↔ ${site(design, cut.to)}`
    case 'forced_ligation':
      return `Forced ligation ${site(design, cut.from)} → ${site(design, cut.to)}`
    case 'cluster':
      return `Posed cluster "${cut.name}" spans selected and unselected helices`
    default:
      return `${cut?.type ?? 'Item'} spans selected and unselected helices`
  }
}

/**
 * Real confirmation dialog for a selection that would need nicking/cutting.
 * Continue is shown but disabled until cutting is supported; resolves false.
 */
export function showCutRequiredDialog({ design, issue, maxLines = 12 }) {
  const cuts = issue?.cuts ?? []
  const total = issue?.cut_count ?? cuts.length
  const list = el('ul', { attrs: { style: 'margin:var(--space-2) 0 0;padding-left:var(--space-5);'
    + 'max-height:14em;overflow:auto;font-size:var(--text-sm)' } })
  for (const cut of cuts.slice(0, maxLines)) list.append(el('li', { text: describeCut(design, cut) }))
  if (total > Math.min(cuts.length, maxLines)) {
    list.append(el('li', { text: `…and ${total - Math.min(cuts.length, maxLines)} more` }))
  }
  const body = el('div', { attrs: { style: 'font-size:var(--text-md);line-height:var(--leading-normal)' }, children: [
    el('p', { attrs: { style: 'margin:0' },
      text: 'This selection needs to be nicked/cut to move to its own file. Proceed?' }),
    el('p', { attrs: { style: 'margin:var(--space-2) 0 0;color:var(--color-text-muted)' },
      text: `${total} cut${total === 1 ? '' : 's'} required where the selection meets unselected helices:` }),
    list,
    el('p', { attrs: { style: 'margin:var(--space-3) 0 0;color:var(--color-text-muted);font-size:var(--text-sm)' },
      text: 'Cutting is not supported yet. The open part is unchanged.' }),
  ] })
  return new Promise(resolve => {
    const cancel = createButton({ label: 'Cancel', onClick: () => modal.close() })
    const proceed = createButton({ label: 'Continue', variant: 'primary', disabled: true,
      title: CUT_UNSUPPORTED_TOOLTIP })
    proceed.dataset.testid = 'save-selection-cut-continue'
    const modal = createModal({ title: 'Selection needs to be cut', size: 'md', body,
      actions: [cancel, proceed], onClose: () => resolve(false) })
    modal.open()
    setTimeout(() => cancel.focus(), 0)
  })
}

export function initSaveSelectionAsPart({ api, store, showToast, openFileBrowser, getWorkspacePath,
  refreshLibrary = () => {}, showCutDialog = showCutRequiredDialog,
  button = globalThis.document?.getElementById('menu-file-save-selection-part') }) {
  const toast = (message, severity = 'info') => showToast(message, { severity })

  async function run() {
    const state = store.getState()
    const design = state.currentDesign
    if (!design || state.assemblyActive) { toast('Open a part to save a selection from it.', 'error'); return null }
    const refs = canonicalSelection(state).items
    if (!refs.length) { toast('Select clusters, strands, domains or bases first.', 'error'); return null }
    try {
      await api.previewSelectionAsPart({ selection: refs })
    } catch (error) {
      if (error?.detail?.code === 'selection_needs_cut') await showCutDialog({ design, issue: error.detail })
      else toast(`Selection cannot be saved: ${describeSaveSelectionRefusal(error, design)}`, 'error')
      return null
    }
    const original = getWorkspacePath()
    const stem = (original?.split('/').pop() ?? design.metadata?.name ?? 'Part').replace(/\.nadoc$/i, '')
    const dest = await openFileBrowser({ title: 'Save Selection as New Part', mode: 'save', fileType: 'part',
      suggestedName: `${stem} (selection)`, suggestedExt: '.nadoc', noOverwrite: true, api })
    if (!dest) return null
    if (original && dest.path === original) { toast('Choose a new file name; the open part is kept unchanged.', 'error'); return null }
    try {
      const result = await api.saveSelectionAsPart({ path: dest.path, selection: refs })
      toast(describeSaveSelectionResult(result))
      refreshLibrary()
      return result
    } catch (error) {
      toast(`Selection was not saved: ${describeSaveSelectionRefusal(error, design)}`, 'error')
      return null
    }
  }

  button?.addEventListener('click', () => { void run() })
  return { run }
}
