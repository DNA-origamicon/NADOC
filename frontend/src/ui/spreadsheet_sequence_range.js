import { domainKeys, sequenceRangeKeys } from './strand_sequence_display.js'

/** Preserve native copying while both sheets translate ranges to base identities. */
export function wireSequenceRange(tbody, getDesign, selectBases) {
  const doc = tbody.ownerDocument
  tbody.addEventListener('mousedown', event => {
    if (event.button !== 0 || event.shiftKey || event.metaKey || event.ctrlKey) return
    // Start a fresh range even when the press lands inside the old one.
    const span = event.target.closest('.sheet-seq')
    const text = doc.getSelection()
    if (span && text && !text.isCollapsed && span.contains(text.anchorNode)) text.removeAllRanges()
  })
  function selectText(row = null) {
    const text = doc.getSelection()
    if (!text || text.isCollapsed || text.rangeCount !== 1 || !tbody.contains(text.anchorNode)) return false
    const range = text.getRangeAt(0)
    const node = range.commonAncestorContainer
    const span = (node.nodeType === 1 ? node : node.parentElement)?.closest('.sheet-seq')
    const owner = span?.closest('tr[data-strand-id]')
    if (!owner || owner.parentElement !== tbody || (row && owner !== row)) return false
    selectBases(sequenceRangeKeys(span, range))
    return true
  }
  doc.addEventListener('selectionchange', () => selectText())
  tbody.addEventListener('select', event => {
    const input = event.target
    if (!input.matches('input[data-overhang-sequence]') || input.selectionStart === input.selectionEnd) return
    const row = input.closest('tr[data-strand-id]')
    const design = getDesign()
    const strand = design?.strands.find(s => s.id === row?.dataset.strandId)
    const domain = strand?.domains.find(d => d.overhang_id === input.dataset.overhangSequence)
    if (domain) selectBases(domainKeys(domain, design).slice(input.selectionStart, input.selectionEnd))
  })
  return selectText
}
