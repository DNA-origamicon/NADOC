import { wireSequenceRange } from '../ui/spreadsheet_sequence_range.js'
import { initSpreadsheetPanel } from '../ui/spreadsheet_panel.js'
import { createSequenceDraftGuard } from '../ui/sequence_draft_guard.js'
import { junctionIndex } from '../design/strand_junctions.js'
import { selectedSequenceKeys, highlightOverhangCell } from '../ui/sequence_selection.js'
import { strandSequenceDisplay, renderStrandSequence, strandLength } from '../ui/strand_sequence_display.js'
/**
 * strands_spreadsheet.js — Strand Spreadsheet Panel (cadnano editor)
 *
 * 1:1 port of frontend/src/ui/spreadsheet.js for the cadnano-editor page.
 * Same columns, same toggles, same cell builders, same sort order.
 *
 * Columns (all toggle-able except ID/Start/End):
 *   ID | Start | End | 5' Overhang | Sequence | 3' Overhang | Group | Color | Length | Notes
 */

import { patchStrand, patchOverhang, generateOverhangRandomSequence } from './api.js'
import { showToast } from '../ui/toast.js'
import { createContextMenu } from '../ui/primitives/context_menu.js'
import { ensureStapleColors, stapleColorOf } from './pathview/palette.js'
import { buildStrandDisplayIdMap } from '../ui/design_display_labels.js'
import { recordNameEdit } from '../ui/name_edit_audit.js'

// ── Column definitions ────────────────────────────────────────────────────

import { initSequenceSearch } from '../ui/sequence_search.js'
import { spreadsheetColumns } from '../ui/spreadsheet_schema.js'
import { createHairpinDimerIndexCache } from '../ui/hairpin_dimer_report.js'
import { prependStrandWarningIcon } from '../ui/hairpin_dimer_window.js'
import { DEFAULT_SPREADSHEET_SORT_ORDER, initSpreadsheetSort } from '../ui/spreadsheet_sort.js'

// ── Column definitions ────────────────────────────────────────────────────

const COLUMNS = spreadsheetColumns()

const LS_COLS_KEY    = 'editor_spreadsheet_cols'
const LS_SORT_KEY    = 'editor_spreadsheet_sort_order'


/** Format a strand endpoint as "label[bp]" using the 5' or 3' terminal domain. */
function strandEndpoint(strand, end, helixIndex) {
  if (!strand.domains?.length) return '—'
  const dom = end === '5p' ? strand.domains[0] : strand.domains[strand.domains.length - 1]
  const bp = end === '5p' ? dom.start_bp : dom.end_bp
  const label = helixIndex?.[dom.helix_id] ?? '?'
  return `${label}[${bp}]`
}

// ── Helpers ───────────────────────────────────────────────────────────────

function domainLength(domain) {
  return Math.abs(domain.end_bp - domain.start_bp) + 1
}

function terminalOverhang(strand, design, which) {
  const domain = which === '5p' ? strand.domains[0] : strand.domains[strand.domains.length - 1]
  if (!domain?.overhang_id) return null
  return (design.overhangs ?? []).find(o => o.id === domain.overhang_id) ?? null
}

function effectiveColor(strand) {
  // stapleColorOf handles scaffold (CLR_SCAFFOLD) + explicit strand.color + per-id
  // palette in one place, so pathview / sliceview / spreadsheet all agree.
  // Caller must have run ensureStapleColors(design) first (done in sortedStrands).
  return stapleColorOf(strand)
}

function sortedStrands(design, sortOrder = DEFAULT_SPREADSHEET_SORT_ORDER, index = junctionIndex(design), strands = design?.strands ?? []) {
  ensureStapleColors(design)   // pin per-id colours before sorting by colour
  const scaffold = strands.filter(s => s.strand_type === 'scaffold')
  const staples  = strands.filter(s => s.strand_type !== 'scaffold')
  const withMeta = staples.map((s) => ({
    strand: s,
    color:  effectiveColor(s),
    length: strandLength(s, design, index),
  }))
  withMeta.sort((a, b) => {
    for (const key of sortOrder) {
      let cmp = 0
      // The cadnano editor has no strand-group model, so every row is tied for
      // the shared Group priority and falls through to the next priority.
      if (key === 'color') cmp = a.color < b.color ? -1 : a.color > b.color ? 1 : 0
      else if (key === 'length') cmp = a.length - b.length
      if (cmp !== 0) return cmp
    }
    return 0
  })
  return [...scaffold, ...withMeta.map(m => m.strand)]
}

// ── Context menu ──────────────────────────────────────────────────────────

let _activeCtxMenu = null

function _removeCtxMenu() {
  if (_activeCtxMenu) { _activeCtxMenu.remove(); _activeCtxMenu = null }
}

// ── Module init ───────────────────────────────────────────────────────────

/**
 * @param {object} opts
 * @param {function} opts.onSelectStrand  — (strandId) => void; select strand in pathview
 * @param {function} opts.onSelectionChange — (strandIds) => void; broadcast selection
 */
export function initStrandsSpreadsheet({ onSelectStrand, onSelectBases, onEditSequence = null, getHairpinDimerReport = () => null } = {}) {
  const panel       = document.getElementById('spreadsheet-panel')
  const body        = document.getElementById('spreadsheet-body')
  const theadRow    = document.getElementById('spreadsheet-thead-row')
  const tbody       = document.getElementById('spreadsheet-tbody')
  const sequenceDraftGuard = createSequenceDraftGuard(tbody)
  const toggleBar   = document.getElementById('spreadsheet-col-toggles')
  const nameDrafts = new Map()
  const nameCommits = new Map()

  if (!panel || !body) return { update() {}, setSelectedStrands() {}, toggle() {} }

  const { order: sortOrder, element: sortWrap } = initSpreadsheetSort({
    toolbar: toggleBar.parentNode,
    before: toggleBar,
    storageKey: LS_SORT_KEY,
    onChange: () => _rebuildTable(),
  })

  // ── Track selected strand IDs (from pathview) ──────────────────
  let _selectedStrandIds = new Set()
  let _selectionRefs = []
  let _renderedSelectedBases = new Map()
  let _design = null
  let _visibleStrands = []
  const selectText = wireSequenceRange(tbody, () => _design, keys => {
    if (!keys.length || !onSelectBases) return
    if (tbody.classList.contains('sheet-text-selection') && keys.length === _selectionRefs.length
        && keys.every((key, i) => key === _selectionRefs[i].key)) return
    _selectionRefs = keys.map(key => ({ kind: 'base', key }))
    _selectedStrandIds.clear()
    tbody.classList.add('sheet-text-selection')
    _applyHighlights()
    onSelectBases(keys)
  })
  const hairpinDimerIndex = createHairpinDimerIndexCache()

  // ── Persistent column visibility ──────────────────────────────────
  let hiddenCols = new Set()
  try {
    const saved = JSON.parse(localStorage.getItem(LS_COLS_KEY) ?? '[]')
    hiddenCols = new Set(saved)
  } catch (_) { /* ignore */ }

  function saveHiddenCols() {
    localStorage.setItem(LS_COLS_KEY, JSON.stringify([...hiddenCols]))
  }

  // ── Build column toggle checkboxes in tab ─────────────────────────
  for (const col of COLUMNS) {
    if (!col.toggleable) continue
    const label = document.createElement('label')
    label.className = 'sheet-col-toggle'
    const cb = document.createElement('input')
    cb.type    = 'checkbox'
    cb.checked = !hiddenCols.has(col.key)
    cb.addEventListener('change', () => {
      if (cb.checked) hiddenCols.delete(col.key)
      else            hiddenCols.add(col.key)
      saveHiddenCols()
      _rebuildTable()
    })
    label.appendChild(cb)
    label.appendChild(document.createTextNode(col.label))
    toggleBar.appendChild(label)
  }

  const sequenceSearch = initSequenceSearch({
    toolbar: toggleBar.parentNode,
    before: sortWrap,
    tbody,
    scrollContainer: body,
  })

  const sheetPanel = initSpreadsheetPanel(panel, {
    storageKey: 'editor_spreadsheet',
    reservedHeight: 32 + 22 + 100,  // menu, editor controls and minimum workspace
    onOpen: () => _rebuildTable(),
  })
  if (sheetPanel.isOpen) _rebuildTable()

  // ── Build table header ────────────────────────────────────────────
  function _rebuildHeader() {
    theadRow.innerHTML = ''
    for (const col of COLUMNS) {
      if (col.toggleable && hiddenCols.has(col.key)) continue
      const th = document.createElement('th')
      th.textContent = col.label
      th.dataset.col = col.key
      if (col.key === 'id') th.className = 'sheet-col-id'
      if (col.key === 'start' || col.key === 'end') th.className = 'sheet-col-endpoint'
      theadRow.appendChild(th)
    }
  }

  // ── Build table body ──────────────────────────────────────────────
  function _rebuildTable(changedIds = null, selectedBases = null) {
    sequenceDraftGuard(_design?.id, deferred => _rebuildTableContents(deferred ? null : changedIds, selectedBases))
  }
  function _rebuildTableContents(changedIds = null, selectedBases = null) {
    if (!sheetPanel.isOpen) return
    selectedBases ??= selectedSequenceKeys(_design, _selectionRefs)
    tbody.classList.remove('sheet-text-selection')
    _renderedSelectedBases = selectedBases
    if (!changedIds) _rebuildHeader()

    const design = _design
    const index = junctionIndex(design)
    recordNameEdit('editor-rebuild', { activeStrandId: document.activeElement?.closest?.('tr')?.dataset?.strandId ?? null })
    const existingRows = changedIds ? new Map([...tbody.children].map(row => [row.dataset.strandId, row])) : null
    if (!changedIds) tbody.innerHTML = ''
    if (!design?.strands?.length) {
      sequenceSearch.refresh()
      return
    }

    const strands = changedIds ? _visibleStrands.filter(s => changedIds.has(s.id)) : sortedStrands(design, sortOrder, index, _visibleStrands)
    const displayIds = buildStrandDisplayIdMap(design.strands)
    const hdReport = getHairpinDimerReport()
    const hdIndex = hairpinDimerIndex.get(hdReport, design)
    const helixIndex = Object.fromEntries((design.helices ?? []).map((h, i) => [h.id, h.label ?? i]))

    strands.forEach((strand) => {
      const isScaffold = strand.strand_type === 'scaffold'
      const isOhBinder = strand.strand_type === 'oh_binder'
      const color      = effectiveColor(strand)
      const ovhg5p     = terminalOverhang(strand, design, '5p')
      const ovhg3p     = terminalOverhang(strand, design, '3p')

      const tr = document.createElement('tr')
      tr.dataset.strandId = strand.id
      if (isScaffold)                          tr.classList.add('sheet-scaffold')
      if (isOhBinder)                          tr.classList.add('sheet-oh-binder')
      if (_selectedStrandIds.has(strand.id))   tr.classList.add('sheet-selected')

      // Left-click → select strand in pathview
      tr.addEventListener('click', e => {
        if (e.target.closest('input, button') || selectText(tr)) return
        onSelectStrand?.(strand.id)
      })

      for (const col of COLUMNS) {
        if (col.toggleable && hiddenCols.has(col.key)) continue
        if (changedIds && !['sequence', 'ovhg_5p', 'ovhg_3p'].includes(col.key)) continue
        const td = document.createElement('td')
        td.dataset.col = col.key

        switch (col.key) {
          case 'id': {
            td.className = 'sheet-col-id'
            td.textContent = displayIds.get(strand.id) ?? '—'
            td.title = strand.id
            prependStrandWarningIcon(td, hdIndex, strand.id, design, hdReport, {
              title: [displayIds.get(strand.id), strand.name].filter(Boolean).join(' '),
            })
            break
          }
          case 'name': {
            td.appendChild(_makeNameCell(strand, ovhg5p ?? ovhg3p))
            break
          }
          case 'start': {
            td.className = 'sheet-col-endpoint'
            td.textContent = strandEndpoint(strand, '5p', helixIndex)
            const typeLabel = isScaffold ? 'scaffold'
              : isOhBinder ? 'OH binder'
              : strand.strand_type === 'linker' ? 'linker' : 'staple'
            td.title = `${strand.id} · ${typeLabel}`
            break
          }
          case 'end': {
            td.className = 'sheet-col-endpoint'
            td.textContent = strandEndpoint(strand, '3p', helixIndex)
            break
          }
          case 'ovhg_5p': {
            const d5 = strand.domains[0]
            if (ovhg5p?.sequence) td.dataset.searchSequence = ovhg5p.sequence
            td.appendChild(_makeOverhangCell(ovhg5p, d5 ? domainLength(d5) : 0))
            highlightOverhangCell(td, d5, design, selectedBases.get(strand.id))
            break
          }
          case 'sequence': {
            const display = strandSequenceDisplay(strand, design, selectedBases.get(strand.id), index, { showUnassigned: true })
            const displaySeq = display.text
            if (displaySeq) {
              const span = document.createElement('span')
              span.className = 'sheet-seq sheet-search-text'
              renderStrandSequence(span, display, selectedBases.get(strand.id))
              span.title = displaySeq
              td.dataset.searchSequence = displaySeq
              td.appendChild(span)
            } else {
              const len = strandLength(strand, design, index)
              const span = document.createElement('span')
              span.className = 'sheet-seq-none'
              span.textContent = `N\xd7${len}`
              td.appendChild(span)
            }
            // Right-click → hand-edit / clear the strand's own sequence. Mirrors
            // the 3D spreadsheet's Sequence-cell menu.
            td.addEventListener('contextmenu', e => {
              e.preventDefault()
              e.stopPropagation()
              const items = []
              if (onEditSequence) {
                items.push({ label: 'Edit sequence…', onClick: () => onEditSequence(strand.id) })
              }
              if (strand.sequence != null) {
                if (items.length) items.push({ type: 'separator' })
                items.push({
                  label: 'Clear sequence',
                  onClick: () => patchStrand(strand.id, { sequence: null }),
                })
              }
              if (items.length) createContextMenu({ x: e.clientX, y: e.clientY, items })
            })
            break
          }
          case 'ovhg_3p': {
            const d3 = strand.domains[strand.domains.length - 1]
            if (ovhg3p?.sequence) td.dataset.searchSequence = ovhg3p.sequence
            td.appendChild(_makeOverhangCell(ovhg3p, d3 ? domainLength(d3) : 0))
            highlightOverhangCell(td, d3, design, selectedBases.get(strand.id))
            break
          }
          case 'group': {
            // Group column — display-only in the editor (no group system in editorStore)
            td.textContent = '—'
            break
          }
          case 'color': {
            td.className = 'sheet-col-color'
            td.appendChild(_makeColorCell(strand, color))
            break
          }
          case 'length': {
            td.textContent = strandLength(strand, design, index)
            break
          }
          case 'notes': {
            td.appendChild(_makeNotesCell(strand))
            break
          }
        }

        tr.appendChild(td)
      }

      if (existingRows?.has(strand.id)) {
        const row = existingRows.get(strand.id)
        for (const cell of [...tr.children]) {
          // Only the base-marked readouts change; preserve name/notes/color editors.
          row.querySelector(`td[data-col="${cell.dataset.col}"]`)?.replaceWith(cell)
        }
      } else tbody.appendChild(tr)
    })
    sequenceSearch.refresh()
  }

  // ── Color picker cell ─────────────────────────────────────────────
  // The <input type="color"> value setter silently falls back to #000000 for
  // anything that isn't a 7-char lowercase #rrggbb, so normalise first.
  function _normaliseHex(c) {
    if (!c) return '#000000'
    let s = String(c).trim().toLowerCase()
    if (!s.startsWith('#')) s = '#' + s
    if (/^#[0-9a-f]{3}$/.test(s)) return '#' + s[1]+s[1] + s[2]+s[2] + s[3]+s[3]
    if (/^#[0-9a-f]{6}$/.test(s)) return s
    return '#000000'
  }

  function _makeColorCell(strand, currentColor) {
    const input = document.createElement('input')
    input.type      = 'color'
    input.className = 'sheet-color-input'
    const startHex  = _normaliseHex(currentColor)
    input.value     = startHex
    // Paint the input itself so the cell shows the strand color even when the
    // native swatch chrome doesn't fill the input (browser-dependent).
    input.style.backgroundColor = startHex
    input.title     = 'Click to change strand color'

    input.addEventListener('click', e => e.stopPropagation())

    input.addEventListener('change', async () => {
      const hex = input.value
      input.style.backgroundColor = hex
      await patchStrand(strand.id, { color: hex })
    })

    return input
  }

  // ── Overhang editable cell ────────────────────────────────────────
  function _makeOverhangCell(ovhg, overhangLen) {
    if (!ovhg) {
      const span = document.createElement('span')
      span.className   = 'sheet-seq-none'
      span.textContent = 'not available'
      return span
    }

    function _isUnseq(val) { return !val || /^n+$/i.test(val.trim()) }

    // ── Sequenced overhang: editable input + Gen button ─────────────
    if (ovhg.sequence != null) {
      const wrap = document.createElement('span')
      wrap.style.cssText = 'display:flex;align-items:center;gap:4px'

      const input = document.createElement('input')
      input.type      = 'text'
      input.className = 'sheet-cell-input'
      input.dataset.overhangSequence = ovhg.id
      input.value     = ovhg.sequence
      let lastVal     = input.value

      async function save() {
        const val = input.value.trim().toUpperCase()
        if (val === lastVal) return
        lastVal = val
        await patchOverhang(ovhg.id, { sequence: val || null })
      }

      input.addEventListener('blur', save)
      input.addEventListener('keydown', e => {
        if (e.key === 'Enter') { e.preventDefault(); input.blur() }
        if (e.key === 'Escape') { input.value = lastVal; input.blur() }
      })

      const btn = document.createElement('button')
      btn.textContent = 'Gen'
      btn.title       = 'Regenerate sequence'
      btn.className   = 'sheet-gen-btn'
      btn.addEventListener('click', async e => {
        e.stopPropagation()
        btn.disabled = true
        showToast('Using Johnson et al. overhang algorithm — DOI: 10.1021/acs.nanolett.9b02786')
        await generateOverhangRandomSequence(ovhg.id)
      })

      function _syncBtn() { btn.style.display = _isUnseq(input.value) ? '' : 'none' }
      _syncBtn()
      input.addEventListener('input', _syncBtn)

      wrap.appendChild(input)
      wrap.appendChild(btn)
      return wrap
    }

    // ── Unsequenced overhang: N×len label + inline edit + Gen button ─
    const wrap = document.createElement('span')
    wrap.style.cssText = 'display:flex;align-items:center;gap:4px'

    const label = document.createElement('span')
    label.className   = 'sheet-seq-none'
    label.textContent = overhangLen ? `N\xd7${overhangLen}` : 'N×?'
    label.title       = 'Click to enter a custom sequence'
    label.style.cursor = 'text'

    const editInput = document.createElement('input')
    editInput.dataset.overhangSequence = ovhg.id
    editInput.type        = 'text'
    editInput.className   = 'sheet-cell-input'
    editInput.placeholder = overhangLen ? `N\xd7${overhangLen}` : 'sequence…'
    editInput.style.cssText = 'display:none;min-width:60px'

    label.addEventListener('click', e => {
      e.stopPropagation()
      label.style.display     = 'none'
      editInput.style.display = ''
      editInput.focus()
    })

    async function commitEdit() {
      const val = editInput.value.trim().toUpperCase()
      if (!val) {
        editInput.style.display = 'none'
        label.style.display     = ''
      } else {
        await patchOverhang(ovhg.id, { sequence: val })
      }
    }

    editInput.addEventListener('blur', commitEdit)
    editInput.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); editInput.blur() }
      if (e.key === 'Escape') { editInput.value = ''; editInput.blur() }
    })

    const btn = document.createElement('button')
    btn.textContent = 'Gen'
    btn.title       = 'Generate random sequence'
    btn.className   = 'sheet-gen-btn'
    btn.addEventListener('click', async e => {
      e.stopPropagation()
      btn.disabled = true
      showToast('Using Johnson et al. overhang algorithm — DOI: 10.1021/acs.nanolett.9b02786')
      await generateOverhangRandomSequence(ovhg.id)
    })

    wrap.appendChild(label)
    wrap.appendChild(editInput)
    wrap.appendChild(btn)
    return wrap
  }

  function _makeNameCell(strand, overhang) {
    const input = document.createElement('input')
    input.type = 'text'
    input.className = 'sheet-cell-input'
    input.dataset.strandNameInput = 'true'
    input.value = nameDrafts.has(strand.id) ? nameDrafts.get(strand.id) : (strand.name ?? overhang?.label ?? '')
    let lastVal = strand.name ?? overhang?.label ?? ''
    async function save() {
      const val = input.value.trim()
      if (val === lastVal) return
      lastVal = val
      nameDrafts.set(strand.id, val)
      recordNameEdit('editor-commit-start', { strandId: strand.id, value: val })
      const previous = nameCommits.get(strand.id) ?? Promise.resolve()
      const commit = previous.catch(() => {}).then(() => patchStrand(strand.id, { name: val || null }))
      nameCommits.set(strand.id, commit)
      const result = await commit
      if (nameCommits.get(strand.id) === commit) nameCommits.delete(strand.id)
      if (result && nameDrafts.get(strand.id) === val) nameDrafts.delete(strand.id)
      recordNameEdit(result ? 'editor-commit-success' : 'editor-commit-failure', { strandId: strand.id, value: val })
    }
    input.addEventListener('focus', () => recordNameEdit('editor-focus', { strandId: strand.id }))
    input.addEventListener('input', () => {
      nameDrafts.set(strand.id, input.value)
      recordNameEdit('editor-input', { strandId: strand.id, value: input.value })
    })
    input.addEventListener('blur', save)
    input.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); input.blur() }
      if (e.key === 'Escape') { input.value = lastVal; input.blur() }
    })
    return input
  }

  // ── Notes editable cell ───────────────────────────────────────────
  function _makeNotesCell(strand) {
    const input = document.createElement('input')
    input.type        = 'text'
    input.className   = 'sheet-cell-input'
    input.value       = strand.notes ?? ''
    input.placeholder = 'Add note…'

    let lastVal = input.value

    async function save() {
      const val = input.value
      if (val === lastVal) return
      lastVal = val
      await patchStrand(strand.id, { notes: val || null })
    }

    input.addEventListener('blur', save)
    input.addEventListener('keydown', e => {
      if (e.key === 'Enter') { e.preventDefault(); input.blur() }
      if (e.key === 'Escape') { input.value = lastVal; input.blur() }
    })

    return input
  }

  // ── Highlight selected rows ───────────────────────────────────────
  function _applyHighlights() {
    if (!_design?.strands?.length) return
    for (const row of tbody.children) {
      row.classList.toggle('sheet-selected', _selectedStrandIds.has(row.dataset.strandId))
    }
  }

  return {
    /** Update with a new design — rebuilds all rows. */
    update(design, visibleStrands = design?.strands ?? []) {
      _design = design
      _visibleStrands = visibleStrands
      _rebuildTable()
    },

    /** Set which strand IDs are highlighted (from pathview selection). */
    setSelectedStrands(strandIds, refs = []) {
      tbody.classList.remove('sheet-text-selection')
      const sectionsChanged = _selectionRefs.length || refs.length
      _selectionRefs = refs
      const activeName = document.activeElement?.matches?.('[data-strand-name-input="true"]')
        ? document.activeElement : null
      const activeStrandId = activeName?.closest('tr')?.dataset.strandId
      if (activeName && activeStrandId && !strandIds.includes(activeStrandId)) activeName.blur()
      _selectedStrandIds = new Set(strandIds)
      if (!sheetPanel.isOpen) return
      if (sectionsChanged) {
        const selectedBases = selectedSequenceKeys(_design, refs)
        const changed = new Set([..._renderedSelectedBases.keys(), ...selectedBases.keys()].filter(id => {
          const before = _renderedSelectedBases.get(id), after = selectedBases.get(id)
          return before?.size !== after?.size || [...(before ?? [])].some(key => !after?.has(key))
        }))
        if (changed.size) _rebuildTable(changed, selectedBases)
      }
      _applyHighlights()
      // Scroll the first selected row into view
      if (strandIds.length > 0 || refs.length) {
        const row = [...tbody.children].find(row => _selectedStrandIds.has(row.dataset.strandId)
          || _renderedSelectedBases.has(row.dataset.strandId))
        row?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
      }
    },

    toggle: sheetPanel.toggle,
  }
}
