/**
 * Regression pin for the strand spreadsheet's context menu.
 *
 * The menu used to arm `document.addEventListener('pointerdown', _removeCtxMenu,
 * {once:true})` with NO containment check, so a real pointerdown ON AN ITEM
 * detached the menu before mouseup — the item's `click` then fired on a
 * disconnected node and its action never ran. Every item in that menu ("Clear
 * sequence", "Set binder sequence…", "Go to strand", and now "Edit sequence…")
 * was dead to a real mouse; only a synthetic `el.click()` worked. Found while
 * verifying the sequence editor in the running app.
 *
 * ⚠ jsdom CANNOT reproduce the original failure: it dispatches a `click` to a
 * detached node just fine, so the handler still runs there. Proven in a real
 * browser instead (Playwright, "Clear sequence" on the fixture design): before
 * the fix 25 sequenced strands → 25 after (item never fired); after the fix
 * 25 → 24. What IS pinned below in jsdom is the same root cause's other half —
 * `{once: true}` meant an inside press CONSUMED the listener, so the menu could
 * no longer be dismissed by a later outside click. That test fails against the
 * old code; the "real pointerdown+click" one does not, and is kept only as a
 * wiring check.
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mountIds } from '../test-helpers/factory_dom.js'
import { createMockStore } from '../test-helpers/mock_store.js'
import { junctionFixture } from '../test-helpers/strand_junction_fixture.js'

vi.mock('../api/client.js', () => new Proxy({}, {
  get: () => vi.fn(async () => ({})),
}))
vi.mock('./toast.js', () => ({ showToast: vi.fn() }))
vi.mock('../state/store.js', () => ({ pushGroupUndo: vi.fn() }))

import { initSpreadsheet, getStapleColorOrder } from './spreadsheet.js'
import { STAPLE_PALETTE, buildStapleColorMap, _resetStapleColorPins }
  from '../scene/helix_renderer/palette.js'

const DESIGN = {
  helices: [{ id: 'h0', loop_skips: [] }],
  overhangs: [],
  extensions: [],
  crossovers: [],
  strands: [
    { id: 'scaf', strand_type: 'scaffold', sequence: 'AAAACCCC',
      domains: [{ helix_id: 'h0', start_bp: 0, end_bp: 7, direction: 'FORWARD' }] },
    { id: 'stap', strand_type: 'staple', sequence: 'GGGGTTTT',
      domains: [{ helix_id: 'h0', start_bp: 7, end_bp: 0, direction: 'REVERSE' }] },
  ],
}

function mount() {
  return mountIds({
    'spreadsheet-panel': 'div', 'spreadsheet-body': 'div',
    'spreadsheet-thead-row': 'tr', 'spreadsheet-tbody': 'tbody',
    'spreadsheet-col-toggles': 'div', 'sheet-edge': 'div', 'sheet-toggle': 'button',
  })
}

/** Right-click a cell the way a browser does: contextmenu, then the menu appears. */
function rightClick(el) {
  el.dispatchEvent(new MouseEvent('contextmenu', {
    bubbles: true, cancelable: true, clientX: 10, clientY: 10,
  }))
}

/** Press on an element the way a real mouse does: pointerdown, then click. */
function realClick(el) {
  el.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))
  el.dispatchEvent(new MouseEvent('click', { bubbles: true }))
}

let store
beforeEach(() => {
  vi.clearAllMocks()
  vi.useFakeTimers()
  // The panel persists its open/closed state; without this the 2nd test's
  // toggle() would CLOSE it and the table would never render.
  localStorage.clear()
  // Seed EMPTY: the panel only rebuilds when `currentDesign` changes identity,
  // so the design must arrive via setState after init.
  store = createMockStore({ currentDesign: null })
})

function openSheet(opts = {}) {
  mount()
  const sheet = initSpreadsheet(store, { goToStrand: vi.fn(), ...opts })
  sheet.toggle()                                   // _rebuildTable no-ops while closed
  store.setState({ currentDesign: DESIGN })
  vi.runOnlyPendingTimers()
  return sheet
}

function sequenceCellOf(rowIndex) {
  const rows = document.querySelectorAll('#spreadsheet-tbody tr')
  return rows[rowIndex]?.querySelector('td[data-col="sequence"]')
}

describe('Base-selection synchronization', () => {
  it('selects unassigned bases on an unrouted strand independently of whole rows', () => {
    openSheet()
    const design = { ...DESIGN, strands: DESIGN.strands.map(s => ({ ...s, sequence: null })),
      helices: [{ id: 'h0', loop_skips: [{ bp_index: 1, delta: 1 }, { bp_index: 2, delta: -1 }] }] }
    store.setState({ currentDesign: design })
    realClick(sequenceCellOf(1).parentElement.querySelector('[data-col=id]'))
    const span = sequenceCellOf(0).querySelector('.sheet-seq')
    expect(span.textContent).toBe('NNNNNNNN')
    const text = document.getSelection()
    text.setBaseAndExtent(span.firstChild, 1, span.firstChild, 4)
    document.dispatchEvent(new Event('selectionchange'))
    realClick(span)
    expect(store.getState().selection.items.map(r => r.key)).toEqual(['h0:1:FORWARD', 'h0:1:FORWARD:1', 'h0:3:FORWARD'])
    expect(document.querySelector('.sheet-selected')).toBeNull()
    expect(text.toString()).toBe('NNN')
    expect(design.strands[0].sequence).toBeNull()
    sequenceCellOf(1).parentElement.querySelector('[data-col=id]').dispatchEvent(
      new MouseEvent('click', { bubbles: true, ctrlKey: true }))
    expect(store.getState().selection.items).toEqual([{ kind: 'strand', id: 'stap' }])
    expect(document.querySelectorAll('.sheet-selected')).toHaveLength(1)
  })

  it('keeps a backward text drag copyable and prevents the trailing click selecting the whole strand', () => {
    openSheet()
    const span = sequenceCellOf(1).querySelector('.sheet-seq')
    const text = document.getSelection()
    text.setBaseAndExtent(span.firstChild, 5, span.firstChild, 2)
    document.dispatchEvent(new Event('selectionchange'))
    const bases = [5, 4, 3].map(bp => ({ kind: 'base', key: `h0:${bp}:REVERSE` }))
    expect(store.getState().selection.items).toEqual(bases)
    realClick(span)
    expect(text.toString()).toBe('GGT')
    expect(store.getState().selection.items).toEqual(bases)
    text.removeAllRanges()
    realClick(span)
    expect(store.getState().selection.items).toEqual([{ kind: 'strand', id: 'stap' }])
  })

  it('maps nested text across a junction and ignores extension labels', () => {
    openSheet()
    const { design } = junctionFixture(true)
    design.extensions = [{ id: 'e', strand_id: 's', end: 'five_prime', sequence: 'CT', modification: 'cy3' }]
    store.setState({ currentDesign: design })
    const span = sequenceCellOf(0).querySelector('.sheet-seq')
    const text = document.getSelection()
    text.setBaseAndExtent(span.firstChild, 1, span.querySelector('.sheet-seq-extra').firstChild, 2)
    realClick(span)
    expect(store.getState().selection.items.map(r => r.key)).toEqual([
      '__ext_e:1:FORWARD', '__ext_e:0:FORWARD', 'a:0:FORWARD', 'a:1:FORWARD', 'a:2:FORWARD',
      '__xb__:fl:1:0', '__xb__:fl:1:1',
    ])
    text.removeAllRanges()
  })

  it('selects overhang letters without replacing the active editor', () => {
    openSheet()
    const { design, strand } = junctionFixture()
    strand.domains[0].overhang_id = 'oh'
    design.overhangs = [{ id: 'oh', strand_id: strand.id, sequence: 'ACG' }]
    store.setState({ currentDesign: design })
    const input = document.querySelector('[data-overhang-sequence="oh"]')
    input.focus()
    input.setSelectionRange(1, 3)
    input.dispatchEvent(new Event('select', { bubbles: true }))
    expect(store.getState().selection.items.map(r => r.key)).toEqual(['a:1:FORWARD', 'a:2:FORWARD'])
    expect(document.activeElement).toBe(input)
  })

  it('updates exact sections when selection changes from domain to crossover to clear', () => {
    Element.prototype.scrollIntoView = vi.fn()
    openSheet()
    store.setState({ currentDesign: junctionFixture().design })
    store.setState({ selection: { items: [{ kind: 'domain', strandId: 's', domainIndex: 1 }] } })
    const marked = () => [...sequenceCellOf(0).querySelectorAll('.sheet-seq-selected-base')].map(el => el.textContent).join('')
    expect(marked()).toBe('GCA')
    expect(document.querySelector('.sheet-overhang-selection')).toBeNull()
    store.setState({ selection: { items: [{ kind: 'crossover', id: 'xo' }] } })
    expect(marked()).toBe('GATTTTTG')
    store.setState({ selection: { items: [] } })
    expect(marked()).toBe('')
  })

  it('includes forced-ligation sequence, preserves arcs through search, and highlights inserted bases', () => {
    Element.prototype.scrollIntoView = vi.fn()
    openSheet()
    const { design } = junctionFixture(true)
    store.setState({ currentDesign: design })
    vi.runOnlyPendingTimers()
    const cell = sequenceCellOf(0)
    expect(cell.dataset.searchSequence).toBe('ACGATTTTTGCA')
    expect(cell.querySelector('.sheet-seq').textContent).toBe('ACGATTTTTGCA')
    const search = document.getElementById('spreadsheet-sequence-search')
    search.value = 'GATT'
    search.dispatchEvent(new Event('input'))
    vi.runOnlyPendingTimers()
    expect(cell.querySelector('.sheet-seq-extra').textContent).toBe('ATTTTT')
    expect([...cell.querySelectorAll('.sheet-search-highlight')].map(el => el.textContent).join('')).toBe('GATT')
    store.setState({ selection: { items: [{ kind: 'base', key: '__xb__:fl:1:0' }] } })
    const row = document.querySelector('tr[data-strand-id="s"]')
    expect(row.classList.contains('sheet-selected')).toBe(true)
    expect(row.querySelector('.sheet-seq-extra .sheet-seq-selected-base').textContent).toBe('A')
    expect(row.querySelector('td[data-col="length"]').textContent).toBe('12')
  })

  it('scrolls to the owning strand and highlights selected letters while open', () => {
    const scrollIntoView = vi.fn()
    Element.prototype.scrollIntoView = scrollIntoView
    openSheet()
    store.setState({
      currentGeometry: [
        { helix_id: 'h0', bp_index: 6, direction: 'REVERSE', strand_id: 'stap' },
        { helix_id: 'h0', bp_index: 4, direction: 'REVERSE', strand_id: 'stap' },
      ],
      selection: { items: [
        { kind: 'base', key: 'h0:6:REVERSE' },
        { kind: 'base', key: 'h0:4:REVERSE' },
      ] },
    })
    const row = document.querySelector('tr[data-strand-id="stap"]')
    expect(row.classList.contains('sheet-selected')).toBe(true)
    expect([...row.querySelectorAll('.sheet-seq-selected-base')].map(el => el.textContent)).toEqual(['G', 'G'])
    expect(scrollIntoView).toHaveBeenCalled()

    store.setState({ selection: { items: [] } })
    expect(document.querySelector('.sheet-seq-selected-base')).toBeNull()
  })

  it('does not render or scroll for base selection while collapsed', () => {
    mount()
    initSpreadsheet(store)
    const scrollIntoView = vi.fn()
    Element.prototype.scrollIntoView = scrollIntoView
    store.setState({ currentDesign: DESIGN, currentGeometry: [
      { helix_id: 'h0', bp_index: 6, direction: 'REVERSE', strand_id: 'stap' },
    ], selection: { items: [{ kind: 'base', key: 'h0:6:REVERSE' }] } })
    expect(document.querySelector('.sheet-seq-selected-base')).toBeNull()
    expect(scrollIntoView).not.toHaveBeenCalled()
  })
})

describe('Sequence-cell context menu', () => {
  it('renders an "Edit sequence…" item when a handler is supplied', () => {
    openSheet({ onEditSequence: vi.fn() })
    rightClick(sequenceCellOf(1))
    const labels = [...document.querySelectorAll('.ctx-item')].map(e => e.textContent)
    expect(labels).toContain('Edit sequence…')
  })

  it('hides the item when no handler is supplied', () => {
    openSheet()
    rightClick(sequenceCellOf(1))
    const labels = [...document.querySelectorAll('.ctx-item')].map(e => e.textContent)
    expect(labels).not.toContain('Edit sequence…')
  })

  // Wiring check only — see the ⚠ note at the top: this passes against the old
  // code too, because jsdom still dispatches click to a detached node.
  it('routes the item to onEditSequence with the row strand id', () => {
    const onEditSequence = vi.fn()
    openSheet({ onEditSequence })
    rightClick(sequenceCellOf(1))
    vi.runOnlyPendingTimers()          // arms the outside-dismiss listener

    const item = [...document.querySelectorAll('.ctx-item')]
      .find(e => e.textContent === 'Edit sequence…')
    realClick(item)

    expect(onEditSequence).toHaveBeenCalledWith('stap')
  })

  it('still dismisses on a pointerdown OUTSIDE the menu', () => {
    openSheet({ onEditSequence: vi.fn() })
    rightClick(sequenceCellOf(1))
    vi.runOnlyPendingTimers()
    expect(document.querySelector('.ctx-menu')).toBeTruthy()

    document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))
    expect(document.querySelector('.ctx-menu')).toBeNull()
  })

  it('closes the menu once an item has run', () => {
    openSheet({ onEditSequence: vi.fn() })
    rightClick(sequenceCellOf(1))
    vi.runOnlyPendingTimers()
    const item = [...document.querySelectorAll('.ctx-item')]
      .find(e => e.textContent === 'Edit sequence…')
    realClick(item)
    expect(document.querySelector('.ctx-menu')).toBeNull()
  })

  it('re-arms dismissal for the next menu (the listener is not consumed)', () => {
    openSheet({ onEditSequence: vi.fn() })
    rightClick(sequenceCellOf(1))
    vi.runOnlyPendingTimers()
    // Press inside — menu survives, and the listener must still be live.
    document.querySelector('.ctx-item')
      .dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))
    expect(document.querySelector('.ctx-menu')).toBeTruthy()
    document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))
    expect(document.querySelector('.ctx-menu')).toBeNull()
  })
})

describe('Strand display IDs', () => {
  it('adds a fixed ID column using short type-specific ordinals', () => {
    openSheet()
    const headers = [...document.querySelectorAll('#spreadsheet-thead-row th')]
      .map(cell => cell.textContent)
    expect(headers[0]).toBe('ID')
    const ids = [...document.querySelectorAll('#spreadsheet-tbody td[data-col="id"]')]
      .map(cell => cell.textContent)
    expect(ids).toEqual(['X1', 'S1'])
  })
})

describe('Strand name editing', () => {
  it('allows uninterrupted typing and preserves the draft across table rebuilds', () => {
    openSheet()
    const selector = 'tr[data-strand-id="stap"] td[data-col="name"] input'
    const input = document.querySelector(selector)
    input.focus()
    for (const value of ['V', 'Vo', 'Vol', 'Volt', 'Voltron']) {
      input.value = value
      input.dispatchEvent(new Event('input', { bubbles: true }))
      expect(document.activeElement).toBe(input)
      expect(document.querySelector(selector)).toBe(input)
    }

    // An unrelated design response may rebuild the spreadsheet while editing;
    // the in-progress draft must be restored instead of reverting to blank.
    store.setState({ currentDesign: { ...DESIGN, metadata: { touched: true } } })
    expect(document.querySelector(selector).value).toBe('Voltron')
  })
})

describe('Sequence search', () => {
  it('highlights and scrolls to the first matching sequence as the user types', () => {
    const scrollTo = vi.fn()
    openSheet()
    document.querySelector('#spreadsheet-body').scrollTo = scrollTo

    const input = document.querySelector('#spreadsheet-sequence-search')
    input.value = 'gggg'
    input.dispatchEvent(new Event('input', { bubbles: true }))

    const cell = document.querySelector('tr[data-strand-id="stap"] td[data-col="sequence"]')
    expect(cell.classList.contains('sheet-search-match')).toBe(true)
    expect([...cell.querySelectorAll('mark.sheet-search-highlight')]
      .map(mark => mark.textContent).join('')).toBe('GGGG')
    expect(document.querySelector('.sheet-search-status').textContent).toBe('1/1')
    expect(scrollTo).toHaveBeenCalled()
  })

  it('advances through every possible occurrence on repeated Enter presses', () => {
    openSheet()
    document.querySelector('#spreadsheet-body').scrollTo = vi.fn()

    const input = document.querySelector('#spreadsheet-sequence-search')
    input.value = 'g'
    input.dispatchEvent(new Event('input', { bubbles: true }))
    expect(document.querySelector('mark.sheet-search-highlight').dataset.searchStart).toBe('0')

    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }))
    expect(document.querySelector('mark.sheet-search-highlight').dataset.searchStart).toBe('1')
    expect(document.querySelector('.sheet-search-status').textContent).toBe('2/4')
  })

  it('moves to the next matching strand when Enter is pressed again', () => {
    openSheet()
    document.querySelector('#spreadsheet-body').scrollTo = vi.fn()
    store.setState({
      currentDesign: {
        ...DESIGN,
        strands: DESIGN.strands.map(strand =>
          strand.id === 'stap' ? { ...strand, sequence: 'CCCCGGGG' } : strand
        ),
      },
    })

    const input = document.querySelector('#spreadsheet-sequence-search')
    input.value = 'CCCC'
    input.dispatchEvent(new Event('input', { bubbles: true }))
    expect(document.querySelector('.sheet-search-match').closest('tr').dataset.strandId).toBe('scaf')

    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }))
    expect(document.querySelector('.sheet-search-match').closest('tr').dataset.strandId).toBe('stap')
    expect(document.querySelector('.sheet-search-status').textContent).toBe('2/2')
  })

  it('contains typed keys before document-level shortcuts can handle them', () => {
    openSheet()
    const globalShortcut = vi.fn()
    document.addEventListener('keydown', globalShortcut)

    document.querySelector('#spreadsheet-sequence-search')
      .dispatchEvent(new KeyboardEvent('keydown', { key: 'b', bubbles: true }))

    expect(globalShortcut).not.toHaveBeenCalled()
    document.removeEventListener('keydown', globalShortcut)
  })

  it('reports no matches and clears the highlight when the query is absent', () => {
    openSheet()

    const input = document.querySelector('#spreadsheet-sequence-search')
    input.value = 'ACGTACGT'
    input.dispatchEvent(new Event('input', { bubbles: true }))

    expect(document.querySelector('.sheet-search-match')).toBeNull()
    expect(document.querySelector('.sheet-search-status').textContent).toBe('No matches')
    expect(input.getAttribute('aria-invalid')).toBe('true')
  })
})

/**
 * This file used to declare its OWN `STAPLE_PALETTE` with entirely different colours
 * (an editor syntax theme) under a comment claiming it mirrored helix_renderer. Because
 * `paletteColor` is the last-resort fallback in `effectiveColor`, every staple arriving
 * with `color === null` — the normal case; Full Autostaple stamps no colour — was painted
 * one hue in the spreadsheet and a different one in the 3D view (index 1: green vs yellow;
 * index 3: blue vs orange). `getStapleColorOrder` feeds `exportSequenceXlsx`, so the wrong
 * hues also reached the exported oligo order sheet.
 *
 * These assertions fail against the old code: it returned '#98c379' for index 1.
 */
describe('Staple colour fallback uses the canonical shared palette', () => {
  const asHex = (rgb) => '#' + rgb.toString(16).padStart(6, '0')

  it('colours an uncoloured staple from scene/helix_renderer/palette.js by array index', () => {
    // DESIGN.strands = [scaffold (idx 0), staple (idx 1)]; neither carries `color`.
    const { strandColors } = getStapleColorOrder({ currentDesign: DESIGN })
    expect(strandColors.stap).toBe(asHex(STAPLE_PALETTE[1]))
    expect(strandColors.stap).toBe('#ffd93d')          // literal pin: the 3D view's hue
  })

  it('excludes the scaffold and never emits the old syntax-theme colours', () => {
    const { strandColors, strandOrder } = getStapleColorOrder({ currentDesign: DESIGN })
    expect(strandOrder).toEqual(['stap'])
    expect(strandColors.scaf).toBeUndefined()
    const retired = ['#e06c75', '#98c379', '#d19a66', '#61afef']
    expect(retired).not.toContain(strandColors.stap)
  })

  it('still honours an explicit per-strand colour override', () => {
    const { strandColors } = getStapleColorOrder({
      currentDesign: DESIGN,
      strandColors: { stap: 0x123456 },
    })
    expect(strandColors.stap).toBe('#123456')
  })
})

/**
 * The OTHER half of the same bug (TD-02, 2026-07-31). Matching STAPLE_PALETTE only
 * fixed the colour LIST. The ASSIGNMENT still diverged: the 3D view pins a palette
 * slot per strand.id for the life of the design (`buildStapleColorMap`), while this
 * file re-derived `strandIndex % 12` — at three call sites, with three different
 * indexings (staples-only array position, `design.strands` position, sorted-row
 * position). So any edit that reshuffles `design.strands` (nick, forced-ligation
 * delete → fragments appended) silently recoloured untouched staples in the panel
 * and in the exported .xlsx while 3D kept them put.
 *
 * The first test below fails against the pre-fix code (index-based: s1 moves from
 * slot 1 to slot 2 when a strand is inserted ahead of it).
 */
describe('Staple palette ASSIGNMENT follows the 3D view, not the array index', () => {
  const asHex = (rgb) => '#' + rgb.toString(16).padStart(6, '0')
  const dom   = () => [{ helix_id: 'h0', start_bp: 0, end_bp: 7, direction: 'FORWARD' }]
  const mkDesign = (strands) => ({
    id: 'drift-design', helices: [{ id: 'h0', loop_skips: [] }],
    overhangs: [], extensions: [], crossovers: [], strands,
  })
  const SCAF = { id: 'scaf', strand_type: 'scaffold', domains: dom() }
  const S1   = { id: 's1',   strand_type: 'staple',   domains: dom() }
  const S2   = { id: 's2',   strand_type: 'staple',   domains: dom() }
  const GEO  = [
    { strand_id: 'scaf', strand_type: 'scaffold' },
    { strand_id: 's1',   strand_type: 'staple' },
    { strand_id: 's2',   strand_type: 'staple' },
  ]

  beforeEach(() => { _resetStapleColorPins() })

  it('a mutation that reshuffles design.strands does not recolour untouched staples', () => {
    const before = getStapleColorOrder({
      currentDesign: mkDesign([SCAF, S1, S2]), currentGeometry: GEO,
    })
    expect(before.strandColors.s1).toBe(asHex(STAPLE_PALETTE[1]))
    expect(before.strandColors.s2).toBe(asHex(STAPLE_PALETTE[2]))

    // An edit inserts a fragment ahead of s1 — every later staple's array index shifts.
    const S0 = { id: 's0', strand_type: 'staple', domains: dom() }
    const after = getStapleColorOrder({
      currentDesign:   mkDesign([SCAF, S0, S1, S2]),
      currentGeometry: [...GEO, { strand_id: 's0', strand_type: 'staple' }],
    })
    expect(after.strandColors.s1).toBe(before.strandColors.s1)
    expect(after.strandColors.s2).toBe(before.strandColors.s2)
  })

  it('the exported colours ARE the renderer\'s pinned map, entry for entry', () => {
    const design = mkDesign([SCAF, S1, S2])
    const pinned = buildStapleColorMap(GEO, design)
    const { strandColors } = getStapleColorOrder({ currentDesign: design, currentGeometry: GEO })
    expect(pinned.size).toBe(2)
    for (const [sid, hex] of pinned) expect(strandColors[sid]).toBe(asHex(hex))
  })

  it('falls back to the array index when there is no geometry to pin against', () => {
    const { strandColors } = getStapleColorOrder({ currentDesign: mkDesign([SCAF, S1, S2]) })
    expect(strandColors.s1).toBe(asHex(STAPLE_PALETTE[1]))
    expect(strandColors.s2).toBe(asHex(STAPLE_PALETTE[2]))
  })
})


it('does not reindex junctions for row highlights and shares the table index across strands', () => {
  Element.prototype.scrollIntoView = vi.fn()
  mount()
  const sheet = initSpreadsheet(store)
  sheet.toggle()
  const { design, strand } = junctionFixture()
  design.strands = Array.from({ length: 40 }, (_, i) => ({ ...strand, id: 's' + i }))
  const crossovers = design.crossovers
  let reads = 0
  Object.defineProperty(design, 'crossovers', { get() { reads++; return crossovers } })
  store.setState({ currentDesign: design })
  expect(reads).toBeLessThan(10)
  const row = document.querySelector('tr[data-strand-id="s20"]')
  reads = 0
  store.setState({ selection: { items: [{ kind: 'strand', id: 's20' }] } })
  expect(reads).toBe(0)
  expect(document.querySelector('tr[data-strand-id="s20"]')).toBe(row)
  expect(row.classList.contains('sheet-selected')).toBe(true)
  store.setState({ selection: { items: [{ kind: 'domain', strandId: 's20', domainIndex: 1 }] } })
  expect(reads).toBeLessThan(10)
  expect(document.querySelectorAll('.sheet-seq-selected-base')).toHaveLength(3)
})

it('selects and toggles sorted rows without scrolling away from the clicked range', () => {
  Element.prototype.scrollIntoView = vi.fn()
  openSheet()
  const rows = [...document.querySelectorAll('#spreadsheet-tbody tr[data-strand-id]')]
  const click = (index, modifiers = {}) => rows[index].querySelector('[data-col="id"]').dispatchEvent(new MouseEvent('click', { bubbles: true, ...modifiers }))
  click(0); click(1, { shiftKey: true })
  expect(store.getState().selection.items.map(ref => ref.id)).toEqual(rows.map(row => row.dataset.strandId))
  expect(document.querySelectorAll('.sheet-selected')).toHaveLength(2)
  click(0, { ctrlKey: true })
  expect(store.getState().selection.items.map(ref => ref.id)).toEqual([rows[1].dataset.strandId])
  expect(document.querySelectorAll('.sheet-selected')).toHaveLength(1)
  expect(Element.prototype.scrollIntoView).not.toHaveBeenCalled()
})
