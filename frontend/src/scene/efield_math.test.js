import { describe, it, expect } from 'vitest'
import {
  OXDNA_FORCE_PN, DEFAULT_Q_EFF,
  pnToOxdna, oxdnaToPn, fieldVpmToPn, pnToFieldVpm,
  vecLen, scaleVec, normalize, rayPlaneVector,
  arrowLenForPn, pnForArrowLen, EFIELD_MAX_LEN_NM, EFIELD_MIN_LEN_NM, EFIELD_NM_PER_PN,
  resolveSelectionAnchors, anchorSelectionState, highlightedAnchors, anchorKey, anchorLabel, dedupeAnchors, addAnchors, removeAnchor,
  partitionBaseKeys, unsupportedBaseKeys,
  anchorsToSelection, makeAnchorLabeller,
  atomNamesFromValue, anchorAtoms, hasAnchorAtoms, anchorAtomsKey,
  withAnchorAtoms, withAllAnchorAtoms, commonAnchorAtomsKey, atomOptionByKey,
  buildFieldSpec, fieldSpecReady,
  fieldColorHex, fieldZone, EFIELD_PN_LOW, EFIELD_PN_GOOD, EFIELD_PN_DISRUPT,
  anchorAmplification, anchorTensionPn, safePnFor, disruptPnFor,
  nmPerPnFor, nmPerPnForN, fieldZoneFor, fieldColorForHex,
  EFIELD_ANCHOR_SAFE_PN, EFIELD_ANCHOR_DISRUPT_PN, EFIELD_REF_NT,
} from './efield_math.js'

const selected = (items, state = {}) => ({ ...state, selection: { items } })

describe('force-unit conversions', () => {
  it('pN ⇄ oxDNA force units round-trips through 48.63', () => {
    expect(pnToOxdna(OXDNA_FORCE_PN)).toBeCloseTo(1, 9)
    expect(oxdnaToPn(1)).toBeCloseTo(OXDNA_FORCE_PN, 9)
    expect(oxdnaToPn(pnToOxdna(12.3))).toBeCloseTo(12.3, 9)
  })
  it('non-numeric input is treated as 0', () => {
    expect(pnToOxdna(undefined)).toBe(0)
    expect(oxdnaToPn(NaN)).toBe(0)
  })
})

describe('field ⇄ force conversion', () => {
  it('F = q_eff·e·E gives ~0.04005 pN at 1e6 V/m, q_eff=0.25', () => {
    expect(fieldVpmToPn(1e6, 0.25)).toBeCloseTo(0.0400544, 6)
  })
  it('defaults to the Manning q_eff', () => {
    expect(fieldVpmToPn(1e6)).toBeCloseTo(fieldVpmToPn(1e6, DEFAULT_Q_EFF), 12)
  })
  it('inverts cleanly', () => {
    expect(pnToFieldVpm(fieldVpmToPn(5e5, 0.3), 0.3)).toBeCloseTo(5e5, 3)
  })
  it('zero q_eff cannot invert (guards /0)', () => {
    expect(pnToFieldVpm(1, 0)).toBe(0)
  })
})

describe('vector helpers', () => {
  it('vecLen / normalize / scaleVec', () => {
    expect(vecLen([3, 4, 0])).toBeCloseTo(5)
    expect(normalize([0, 0, 5])).toEqual([0, 0, 1])
    expect(scaleVec([1, 2, 3], 2)).toEqual([2, 4, 6])
  })
  it('normalize of a ~zero vector returns zero (no NaN)', () => {
    expect(normalize([0, 0, 0])).toEqual([0, 0, 0])
  })
})

describe('rayPlaneVector', () => {
  it('returns the in-plane offset from the plane point to the hit', () => {
    // ray straight down -Z from (1,2,10); plane z=0 with normal +Z through origin.
    const v = rayPlaneVector([1, 2, 10], [0, 0, -1], [0, 0, 1], [0, 0, 0])
    expect(v[0]).toBeCloseTo(1)
    expect(v[1]).toBeCloseTo(2)
    expect(v[2]).toBeCloseTo(0)
  })
  it('null when the ray is parallel to the plane', () => {
    expect(rayPlaneVector([0, 0, 5], [1, 0, 0], [0, 0, 1], [0, 0, 0])).toBeNull()
  })
  it('null when the hit is behind the ray origin', () => {
    expect(rayPlaneVector([0, 0, 10], [0, 0, 1], [0, 0, 1], [0, 0, 0])).toBeNull()
  })
})

describe('arrow length ⇄ magnitude', () => {
  it('floors at the minimum so direction stays visible at 0 pN', () => {
    expect(arrowLenForPn(0)).toBe(2)
    expect(pnForArrowLen(2)).toBe(0)
  })
  it('round-trips above the floor', () => {
    expect(pnForArrowLen(arrowLenForPn(3))).toBeCloseTo(3, 9)
  })
  it('caps at the maximum length', () => {
    expect(arrowLenForPn(1e9)).toBe(EFIELD_MAX_LEN_NM)
  })
})

describe('anchor descriptors', () => {
  it('keys distinguish kind + id, and domain by strand/index', () => {
    expect(anchorKey({ kind: 'overhang', id: 'o1' })).toBe('overhang:o1')
    expect(anchorKey({ kind: 'cluster', id: 'c1' })).toBe('cluster:c1')
    expect(anchorKey({ kind: 'domain', strandId: 's1', domainIndex: 3 })).toBe('domain:s1:3')
    expect(anchorKey({ kind: 'strand', id: 's7' })).toBe('strand:s7')
    expect(anchorKey({ kind: 'base', helixId: 'h2', bp: 5, direction: 'forward' })).toBe('base:h2:5:forward')
  })
  it('labels degrade to flagged ids when there is no design to resolve against', () => {
    // Without a design there is no helix NUMBER, so the label says so (`?`) instead of
    // inventing one — an unresolved anchor must never look like a resolved one.
    expect(anchorLabel({ kind: 'overhang', id: 'o1' })).toBe('OH?o1')
    expect(anchorLabel({ kind: 'strand', id: 's7' })).toBe('S?s7')
    expect(anchorLabel({ kind: 'base', helixId: 'h2', bp: 5, direction: 'REVERSE' }))
      .toBe('H?h2:bp5 Rev')
  })
  it('synthetic kinds key distinctly, with a wildcard for the whole run/tail', () => {
    expect(anchorKey({ kind: 'extra_base', crossoverId: 'xo1', k: 2 })).toBe('extra_base:xo1:2')
    expect(anchorKey({ kind: 'extra_base', crossoverId: 'xo1' })).toBe('extra_base:xo1:*')
    expect(anchorKey({ kind: 'extension', extensionId: 'e1', k: 0 })).toBe('extension:e1:0')
    expect(anchorKey({ kind: 'extension', extensionId: 'e1' })).toBe('extension:e1:*')
    expect(anchorLabel({ kind: 'extra_base', crossoverId: 'xo1', k: 2 })).toBe('XB?xo1+2')
    expect(anchorLabel({ kind: 'extra_base', crossoverId: 'xo1' })).toBe('XB?xo1+*')
    expect(anchorLabel({ kind: 'extension', extensionId: 'e1', k: 0 })).toBe('EX?e1›0')
    expect(anchorLabel({ kind: 'extension', extensionId: 'e1' })).toBe('EX?e1›*')
  })
  it('a whole-run scope and its index-0 member are DIFFERENT anchors (no dedupe collision)', () => {
    const a = addAnchors([{ kind: 'extra_base', crossoverId: 'xo1' }],
                         [{ kind: 'extra_base', crossoverId: 'xo1', k: 0 }])
    expect(a).toHaveLength(2)
  })
  it('dedupe keeps first-seen order', () => {
    const out = dedupeAnchors([
      { kind: 'overhang', id: 'o1' },
      { kind: 'overhang', id: 'o1' },
      { kind: 'cluster', id: 'c1' },
    ])
    expect(out.map(anchorKey)).toEqual(['overhang:o1', 'cluster:c1'])
  })
  it('restores API base anchors on different helices without collapsing the grip', () => {
    const saved = ['h1', 'h2'].map(helix_id => ({ kind: 'base', helix_id, bp: 0, direction: 'FORWARD' }))
    const out = dedupeAnchors([...saved, { kind: 'base', helixId: 'h1', bp: 0, direction: 'FORWARD' }])
    expect(out.map(anchorKey)).toEqual(['base:h1:0:FORWARD', 'base:h2:0:FORWARD'])
    expect(anchorsToSelection(out).bases).toEqual([['h1', 0, 'FORWARD'], ['h2', 0, 'FORWARD']])
    expect(saved[0].helix_id).toBe('h1')
  })
  it('add merges without dupes; remove drops by key', () => {
    let a = addAnchors([{ kind: 'overhang', id: 'o1' }], [{ kind: 'overhang', id: 'o1' }, { kind: 'cluster', id: 'c1' }])
    expect(a.map(anchorKey)).toEqual(['overhang:o1', 'cluster:c1'])
    a = removeAnchor(a, 'overhang:o1')
    expect(a.map(anchorKey)).toEqual(['cluster:c1'])
  })
})

describe('partitionBaseKeys — one descriptor kind per bead family', () => {
  const design = {
    helices: [{ id: 'h1' }, { id: 'h2' }, { id: '__lnk__c1' }],
    crossovers: [{ id: 'xo1' }],
    extensions: [{ id: 'e1' }, { id: '9f3a-2b_11' }],
  }
  const helixIds = {
    helixIds:     new Set(design.helices.map(h => h.id)),
    crossoverIds: new Set(design.crossovers.map(x => x.id)),
    extensionIds: new Set(design.extensions.map(e => e.id)),
  }

  it('real nucleotides become kind:base', () => {
    const { anchors, unsupported } = partitionBaseKeys(['h1:12:FORWARD', 'h2:3:REVERSE'], helixIds)
    expect(unsupported).toEqual([])
    expect(anchors).toEqual([
      { kind: 'base', helixId: 'h1', bp: 12, direction: 'FORWARD' },
      { kind: 'base', helixId: 'h2', bp: 3,  direction: 'REVERSE' },
    ])
  })

  // These two families have helix_id/bp/direction = None in the backend strand walk, so
  // they cannot be a kind:'base'; they are matched on their key tuple instead.
  it('extra crossover bases become kind:extra_base, keyed by crossover + insert index', () => {
    expect(partitionBaseKeys(['__xb__:xo1:2'], helixIds).anchors)
      .toEqual([{ kind: 'extra_base', crossoverId: 'xo1', k: 2 }])
  })

  it('extension-tail bases become kind:extension, keyed by extension + bead index', () => {
    expect(partitionBaseKeys(['__ext_e1:3:FORWARD'], helixIds).anchors)
      .toEqual([{ kind: 'extension', extensionId: 'e1', k: 3 }])
  })

  it('an extension id containing underscores survives the prefix strip', () => {
    expect(partitionBaseKeys(['__ext_9f3a-2b_11:0:FORWARD'], helixIds).anchors[0].extensionId)
      .toBe('9f3a-2b_11')
  })

  // Data-driven, not prefix-based: a synthetic helix that IS in the design is a real base.
  it('an ss-linker base is a plain base when its __lnk__ helix exists', () => {
    const { anchors, unsupported } = partitionBaseKeys(['__lnk__c1:0:FORWARD'], helixIds)
    expect(unsupported).toEqual([])
    expect(anchors).toEqual([{ kind: 'base', helixId: '__lnk__c1', bp: 0, direction: 'FORWARD' }])
  })

  // Every family's owner is checked, because the backend resolves a stale descriptor to
  // zero particles silently — an anchor that looks added and holds nothing.
  it('a stale key is unsupported whatever its family', () => {
    expect(partitionBaseKeys(
      ['gone:1:FORWARD', '__xb__:xoGone:0', '__ext_eGone:0:FORWARD', 'junk'], helixIds))
      .toEqual({ anchors: [],
                 unsupported: ['gone:1:FORWARD', '__xb__:xoGone:0', '__ext_eGone:0:FORWARD', 'junk'] })
  })

  it('an omitted id set means "cannot tell" and keeps the key', () => {
    expect(partitionBaseKeys(['__xb__:anything:0'], {}).anchors)
      .toEqual([{ kind: 'extra_base', crossoverId: 'anything', k: 0 }])
  })

  it('unsupportedBaseKeys reads the pool straight off a state snapshot', () => {
    expect(unsupportedBaseKeys(selected([
      { kind: 'base', key: 'h1:1:FORWARD' }, { kind: 'base', key: '__xb__:xo1:0' },
      { kind: 'base', key: '__ext_e1:0:FORWARD' },
    ], { currentDesign: design }))).toEqual([])
    expect(unsupportedBaseKeys(selected([
      { kind: 'base', key: 'gone:1:FORWARD' }, { kind: 'base', key: '__xb__:xoGone:0' },
      { kind: 'base', key: '__ext_eGone:0:FORWARD' },
    ], { currentDesign: design }))).toEqual(['gone:1:FORWARD', '__xb__:xoGone:0', '__ext_eGone:0:FORWARD'])
  })
})

describe('resolveSelectionAnchors — base-level pool', () => {
  const design = {
    helices: [{ id: 'h1' }, { id: 'h2' }],
    crossovers: [{ id: 'xo1' }],
    extensions: [{ id: 'e1' }],
  }

  it('turns multiSelectedBaseKeys into base anchors', () => {
    const out = resolveSelectionAnchors(selected([
      { kind: 'base', key: 'h1:12:FORWARD' }, { kind: 'base', key: 'h2:3:REVERSE' },
    ], { currentDesign: design }))
    expect(out).toEqual([
      { kind: 'base', helixId: 'h1', bp: 12, direction: 'FORWARD' },
      { kind: 'base', helixId: 'h2', bp: 3,  direction: 'REVERSE' },
    ])
  })

  it('emits the right kind for each family, all three from one pool', () => {
    const out = resolveSelectionAnchors(selected([
      { kind: 'base', key: 'h1:1:FORWARD' }, { kind: 'base', key: '__xb__:xo1:0' },
      { kind: 'base', key: '__ext_e1:2:FORWARD' },
    ], { currentDesign: design }))
    expect(out).toEqual([
      { kind: 'base', helixId: 'h1', bp: 1, direction: 'FORWARD' },
      { kind: 'extra_base', crossoverId: 'xo1', k: 0 },
      { kind: 'extension', extensionId: 'e1', k: 2 },
    ])
  })

  it('still drops a base whose helix was deleted', () => {
    expect(resolveSelectionAnchors(selected([{ kind: 'base', key: 'gone:1:FORWARD' }],
      { currentDesign: design }))).toEqual([])
  })

  it('synthetic descriptors reach the occupancy wire format too', () => {
    const sel = anchorsToSelection(resolveSelectionAnchors(selected([
      { kind: 'base', key: '__xb__:xo1:0' }, { kind: 'base', key: '__ext_e1:2:FORWARD' },
    ], { currentDesign: design })))
    expect(sel.extra_bases).toEqual([['xo1', 0]])
    expect(sel.extensions).toEqual([['e1', 2]])
  })

  it('dedupes a base already contributed by ctrlBeadNucs', () => {
    const out = resolveSelectionAnchors(selected([{ kind: 'base', key: 'h1:12:FORWARD' }], {
      currentDesign: design,
      ctrlBeadNucs: [{ helix_id: 'h1', bp_index: 12, direction: 'FORWARD' }],
    }))
    expect(out).toHaveLength(1)
  })

  it('coexists with the other scopes', () => {
    const out = resolveSelectionAnchors(selected([
      { kind: 'overhang', id: 'o1' }, { kind: 'base', key: 'h1:5:FORWARD' },
    ], { currentDesign: design }))
    expect(out.map(anchorKey).sort()).toEqual(['base:h1:5:FORWARD', 'overhang:o1'].sort())
  })

  // The occupancy scope picker feeds the SAME descriptors through anchorsToSelection,
  // so wiring the pool once lights up both features.
  it('flows through anchorsToSelection into the occupancy `bases` wire format', () => {
    const sel = anchorsToSelection(resolveSelectionAnchors(selected(
      [{ kind: 'base', key: 'h1:12:FORWARD' }], { currentDesign: design })))
    expect(sel.bases).toEqual([['h1', 12, 'FORWARD']])
  })
})

describe('resolveSelectionAnchors', () => {
  it('pulls all anchorable canonical refs', () => {
    const out = resolveSelectionAnchors(selected([
      { kind: 'overhang', id: 'o1' }, { kind: 'overhang', id: 'o2' },
      { kind: 'domain', strandId: 's1', domainIndex: 3 }, { kind: 'cluster', id: 'c1' },
    ]))
    expect(out.map(anchorKey).sort()).toEqual(
      ['cluster:c1', 'domain:s1:3', 'overhang:o1', 'overhang:o2'].sort(),
    )
  })
  it('reads a single selected overhang / domain', () => {
    expect(resolveSelectionAnchors(selected([{ kind: 'overhang', id: 'o9' }])))
      .toEqual([{ kind: 'overhang', id: 'o9' }])
    expect(resolveSelectionAnchors(selected([{ kind: 'domain', strandId: 's5', domainIndex: 2 }])))
      .toEqual([{ kind: 'domain', strandId: 's5', domainIndex: 2 }])
  })
  it('reads whole strands (binding oligos)', () => {
    expect(resolveSelectionAnchors(selected([{ kind: 'strand', id: 's3' }, { kind: 'strand', id: 's4' }])))
      .toEqual([{ kind: 'strand', id: 's3' }, { kind: 'strand', id: 's4' }])
    expect(resolveSelectionAnchors(selected([{ kind: 'strand', id: 's8' }])))
      .toEqual([{ kind: 'strand', id: 's8' }])
  })
  it('reads an individual selected base', () => {
    expect(resolveSelectionAnchors(selected([{ kind: 'base', key: 'h1:5:forward' }],
      { currentDesign: { helices: [{ id: 'h1' }] } })))
      .toEqual([{ kind: 'base', helixId: 'h1', bp: 5, direction: 'forward' }])
  })
  it('ignores a data-less nucleotide selection and empty state', () => {
    expect(resolveSelectionAnchors({ selection: { items: [{ kind: 'base', key: 'bad' }] } })).toEqual([])
    expect(resolveSelectionAnchors(null)).toEqual([])
  })
  it('reads multi-selected clusters (not just a single selectedObject cluster)', () => {
    expect(resolveSelectionAnchors(selected([{ kind: 'cluster', id: 'c1' }, { kind: 'cluster', id: 'c2' }])))
      .toEqual([{ kind: 'cluster', id: 'c1' }, { kind: 'cluster', id: 'c2' }])
  })
  it('reads ctrl-picked end beads as individual base anchors', () => {
    expect(resolveSelectionAnchors({
      ctrlBeadNucs: [
        { helix_id: 'h1', bp_index: 5, direction: 'forward' },
        { helix_id: 'h2', bp_index: 9, direction: 'reverse' },
      ],
    })).toEqual([
      { kind: 'base', helixId: 'h1', bp: 5, direction: 'forward' },
      { kind: 'base', helixId: 'h2', bp: 9, direction: 'reverse' },
    ])
  })
  it('a ctrl-picked bead that is also the single selection dedupes to one anchor', () => {
    expect(resolveSelectionAnchors(selected([{ kind: 'base', key: 'h1:5:forward' }], {
      ctrlBeadNucs: [{ helix_id: 'h1', bp_index: 5, direction: 'forward' }],
    }))).toEqual([{ kind: 'base', helixId: 'h1', bp: 5, direction: 'forward' }])
  })
  it('combines every multi-select pool in one Add', () => {
    const out = resolveSelectionAnchors(selected([
      { kind: 'overhang', id: 'o1' }, { kind: 'cluster', id: 'c1' },
      { kind: 'strand', id: 's1' }, { kind: 'domain', strandId: 's2', domainIndex: 0 },
    ], {
      ctrlBeadNucs: [{ helix_id: 'h3', bp_index: 1, direction: 'forward' }],
    }))
    expect(out.map(anchorKey).sort()).toEqual(
      ['base:h3:1:forward', 'cluster:c1', 'domain:s2:0', 'overhang:o1', 'strand:s1'].sort(),
    )
  })
})

describe('highlightedAnchors', () => {
  const A = { kind: 'overhang', id: 'o1' }
  const B = { kind: 'strand', id: 's2' }
  const C = { kind: 'cluster', id: 'c3' }
  const all = [A, B, C]

  it('toggle on, nothing focused → every anchor is lit', () => {
    expect(highlightedAnchors(all, { glowAll: true, focusKey: null })).toEqual(all)
  })

  it('toggle off, nothing focused → none lit', () => {
    expect(highlightedAnchors(all, { glowAll: false, focusKey: null })).toEqual([])
  })

  it('a focused entry lights ONLY itself — the rest go dark', () => {
    expect(highlightedAnchors(all, { glowAll: true, focusKey: 'strand:s2' })).toEqual([B])
  })

  it('focus beats the toggle: an explicit click shows that one even with the toggle off', () => {
    expect(highlightedAnchors(all, { glowAll: false, focusKey: 'strand:s2' })).toEqual([B])
  })

  it('dropping focus hands control back to the toggle (on → all, off → none)', () => {
    expect(highlightedAnchors(all, { glowAll: true, focusKey: null })).toEqual(all)
    expect(highlightedAnchors(all, { glowAll: false, focusKey: null })).toEqual([])
  })

  it('a stale focusKey falls back to the toggle rather than going dark', () => {
    expect(highlightedAnchors(all, { glowAll: true, focusKey: 'overhang:GONE' })).toEqual(all)
    expect(highlightedAnchors(all, { glowAll: false, focusKey: 'overhang:GONE' })).toEqual([])
  })

  it('defaults to highlight-all, and tolerates an empty/missing list', () => {
    expect(highlightedAnchors(all)).toEqual(all)
    expect(highlightedAnchors([])).toEqual([])
    expect(highlightedAnchors(null)).toEqual([])
  })

  it('returns a copy — callers must not mutate the card\'s anchor array', () => {
    const out = highlightedAnchors(all, { glowAll: true })
    out.pop()
    expect(all).toHaveLength(3)
  })
})

describe('anchorSelectionState', () => {
  it('passes the store state through and attaches ctrl-picked beads', () => {
    const out = anchorSelectionState({
      state: selected([{ kind: 'strand', id: 's1' }]),
      ctrlBeadNucs: [{ helix_id: 'h1', bp_index: 2, direction: 'forward' }],
    })
    expect(out.selection.items).toEqual([{ kind: 'strand', id: 's1' }])
    expect(out.ctrlBeadNucs).toHaveLength(1)
  })

  it('needs no member-strand subtraction for a canonical cluster ref', () => {
    const out = anchorSelectionState({
      state: selected([{ kind: 'cluster', id: 'c1' }]),
      clusterMemberStrandIds: id => (id === 'c1' ? ['m1', 'm2'] : []),
    })
    expect(resolveSelectionAnchors(out).map(anchorKey)).toEqual(['cluster:c1'])
  })

  it('keeps independently multi-selected strands that are not cluster members', () => {
    const out = anchorSelectionState({
      state: selected([{ kind: 'cluster', id: 'c1' }, { kind: 'strand', id: 'loner' }]),
      clusterMemberStrandIds: () => ['m1'],
    })
    expect(resolveSelectionAnchors(out).map(anchorKey).sort()).toEqual(['cluster:c1', 'strand:loner'])
  })

  it('tolerates a missing resolver / empty state', () => {
    expect(anchorSelectionState({ state: selected([{ kind: 'cluster', id: 'c1' }]) }).selection.items)
      .toEqual([{ kind: 'cluster', id: 'c1' }])
    expect(anchorSelectionState({}).ctrlBeadNucs).toEqual([])
    expect(anchorSelectionState().ctrlBeadNucs).toEqual([])
  })
})

describe('magnitude colour grading', () => {
  const R = (hex) => (hex >> 16) & 0xff
  const G = (hex) => (hex >> 8) & 0xff
  const B = (hex) => hex & 0xff

  it('too small → blue, good → green, disrupt → red', () => {
    const small = fieldColorHex(0.1)            // ≤ LOW
    expect(B(small)).toBeGreaterThan(R(small))
    expect(B(small)).toBeGreaterThan(G(small))
    const good = fieldColorHex(EFIELD_PN_GOOD)  // green peak
    expect(G(good)).toBeGreaterThan(R(good))
    expect(G(good)).toBeGreaterThan(B(good))
    const big = fieldColorHex(EFIELD_PN_DISRUPT * 2)  // ≥ DISRUPT
    expect(R(big)).toBeGreaterThan(G(big))
    expect(R(big)).toBeGreaterThan(B(big))
  })

  it('zones partition by threshold', () => {
    expect(fieldZone(0)).toBe('low')
    expect(fieldZone(EFIELD_PN_LOW + 0.01)).toBe('good')
    expect(fieldZone((EFIELD_PN_GOOD + EFIELD_PN_DISRUPT) / 2)).toBe('strong')
    expect(fieldZone(EFIELD_PN_DISRUPT + 1)).toBe('disrupt')
  })
})

describe('field spec + ready gate', () => {
  it('normalizes dir and carries the oxDNA-unit force', () => {
    const spec = buildFieldSpec({ pN: OXDNA_FORCE_PN, dir: [0, 0, 5], anchors: [{ kind: 'overhang', id: 'o1' }] })
    expect(spec.field_pN).toBe(OXDNA_FORCE_PN)
    expect(spec.field_oxdna).toBeCloseTo(1, 9)
    expect(spec.dir).toEqual([0, 0, 1])
  })
  it('clamps negative force to 0 and dedupes anchors', () => {
    const spec = buildFieldSpec({ pN: -3, dir: [1, 0, 0], anchors: [{ kind: 'overhang', id: 'o1' }, { kind: 'overhang', id: 'o1' }] })
    expect(spec.field_pN).toBe(0)
    expect(spec.anchors).toHaveLength(1)
  })
  it('ready requires force > 0, a real direction, AND ≥1 anchor', () => {
    const base = { pN: 1, dir: [0, 1, 0], anchors: [{ kind: 'overhang', id: 'o1' }] }
    expect(fieldSpecReady(buildFieldSpec(base))).toBe(true)
    expect(fieldSpecReady(buildFieldSpec({ ...base, pN: 0 }))).toBe(false)
    expect(fieldSpecReady(buildFieldSpec({ ...base, dir: [0, 0, 0] }))).toBe(false)
    expect(fieldSpecReady(buildFieldSpec({ ...base, anchors: [] }))).toBe(false)
  })
})

describe('anchor-bond tension (the destructive axis)', () => {
  // VoltronCore: 14774 nt, 16 anchors, 2.227 pN/nt → ~2055 pN/bond → blow-up.
  const VC = { nTotal: 14774, nAnchored: 16 }

  it('amplification = n_total / n_anchored, multiplying WITH n_total (not 1/n)', () => {
    expect(anchorAmplification(14774, 16)).toBeCloseTo(923.375, 3)
    // bigger structure, same anchors → MORE tension, not less
    expect(anchorAmplification(30000, 16)).toBeGreaterThan(anchorAmplification(14774, 16))
    // more anchors → less tension
    expect(anchorAmplification(14774, 160)).toBeLessThan(anchorAmplification(14774, 16))
    expect(anchorAmplification(0, 16)).toBe(1)       // unknown size → no amplification
    expect(anchorAmplification(100, 0)).toBe(100)    // guards n_anchored≥1
  })

  it('reproduces the VoltronCore tension that blew up (~2055 pN ≫ 243)', () => {
    const T = anchorTensionPn(2.227, VC.nTotal, VC.nAnchored)
    expect(T).toBeGreaterThan(2000)
    expect(T).toBeGreaterThan(EFIELD_ANCHOR_DISRUPT_PN)
  })

  it('safe/disrupt per-nt forces invert the tension thresholds', () => {
    expect(anchorTensionPn(safePnFor(VC), VC.nTotal, VC.nAnchored)).toBeCloseTo(EFIELD_ANCHOR_SAFE_PN, 6)
    expect(anchorTensionPn(disruptPnFor(VC), VC.nTotal, VC.nAnchored)).toBeCloseTo(EFIELD_ANCHOR_DISRUPT_PN, 6)
    // VoltronCore's safe per-nt is tiny — well under the 2.227 the user picked
    expect(safePnFor(VC)).toBeLessThan(0.1)
    expect(disruptPnFor(VC)).toBeLessThan(0.3)
  })
})

describe('structure-aware zone + colour', () => {
  const VC = { nTotal: 14774, nAnchored: 16 }

  it('the 2.227 pN/nt that read green now reads disrupt on VoltronCore', () => {
    expect(fieldZone(2.227)).toBe('good')                 // old per-nt model: looked fine
    expect(fieldZoneFor(2.227, VC)).toBe('disrupt')       // tension model: will blow up
  })

  it('zone partitions on tension; tiny anchored structure tolerates more per-nt', () => {
    // small structure: safe per-nt (~8 pN) sits above the deflect floor, so a real
    // 'good' window exists; VoltronCore's safe per-nt (~0.05) is below it — no green.
    const small = { nTotal: 100, nAnchored: 16 }  // amp 6.25 → safe@8pN, disrupt@38.9pN
    expect(fieldZoneFor(0, small)).toBe('low')
    expect(fieldZoneFor(4, small)).toBe('good')                          // T=25 (<50)
    expect(fieldZoneFor((safePnFor(small) + disruptPnFor(small)) / 2, small)).toBe('strong')
    expect(fieldZoneFor(disruptPnFor(small) * 2, small)).toBe('disrupt')
    // a negligible-looking per-nt force is already strong on the big structure
    expect(fieldZoneFor(0.1, VC)).toBe('strong')                         // T≈92
    // same per-nt force is fine on a 100-nt structure, fatal on a 14k one
    expect(fieldZoneFor(1, small)).toBe('good')
    expect(fieldZoneFor(1, VC)).toBe('disrupt')
  })

  it('falls back to the per-nt heuristic when context is unknown', () => {
    expect(fieldZoneFor(2.227, null)).toBe(fieldZone(2.227))
    expect(fieldZoneFor(2.227, { nTotal: 0, nAnchored: 0 })).toBe(fieldZone(2.227))
    expect(fieldColorForHex(5, null)).toBe(fieldColorHex(5))
  })

  it('colour goes green→red as tension crosses safe→disrupt', () => {
    const RED = 0xdc3c32
    const small = { nTotal: 100, nAnchored: 16 }
    expect(fieldColorForHex(disruptPnFor(VC) * 2, VC)).toBe(RED)        // ≥ disrupt → solid red
    const good = fieldColorForHex(4, small)                            // T=25 (<50) AND f>floor → green
    expect((good >> 8) & 0xff).toBeGreaterThan(good & 0xff)            // green channel dominates blue
  })
})

describe('structure-aware drag scaling', () => {
  const VC = { nTotal: 14774, nAnchored: 16 }

  it('unknown context keeps the flat 4 nm/pN', () => {
    expect(nmPerPnFor(null)).toBe(EFIELD_NM_PER_PN)
    expect(nmPerPnFor({ nTotal: 0, nAnchored: 0 })).toBe(EFIELD_NM_PER_PN)
  })

  it('full arrow length maps to the disrupt force for this design', () => {
    const scale = nmPerPnFor(VC)
    // dragging to the disrupt per-nt saturates the arrow at MAX
    expect(arrowLenForPn(disruptPnFor(VC), scale)).toBeCloseTo(EFIELD_MAX_LEN_NM, 6)
    // and the user's old "small arrow" 2.227 pN now pins past MAX (clamped) → clearly red zone
    expect(arrowLenForPn(2.227, scale)).toBe(EFIELD_MAX_LEN_NM)
    // round-trips with the same scale
    expect(pnForArrowLen(arrowLenForPn(0.1, scale), scale)).toBeCloseTo(0.1, 6)
  })

  it('a lightly-anchored big structure compresses the usable drag range', () => {
    // more anchors → larger disrupt force → gentler (smaller) nm/pN scale
    expect(nmPerPnFor({ nTotal: 14774, nAnchored: 160 }))
      .toBeLessThan(nmPerPnFor({ nTotal: 14774, nAnchored: 16 }))
  })
})

describe('base-count drag scaling (nmPerPnForN)', () => {
  it('unknown / zero base count keeps the flat constant', () => {
    expect(nmPerPnForN(0)).toBe(EFIELD_NM_PER_PN)
    expect(nmPerPnForN(null)).toBe(EFIELD_NM_PER_PN)
    expect(nmPerPnForN(undefined)).toBe(EFIELD_NM_PER_PN)
  })

  it('equals the flat constant at the reference base count', () => {
    expect(nmPerPnForN(EFIELD_REF_NT)).toBeCloseTo(EFIELD_NM_PER_PN, 9)
  })

  it('scales nm/pN proportionally to base count (no floor)', () => {
    // 10× the bases → 10× the nm/pN → 1/10 the per-nt force for the same arrow.
    expect(nmPerPnForN(10 * EFIELD_REF_NT)).toBeCloseTo(10 * EFIELD_NM_PER_PN, 6)
    // below the reference it keeps scaling down (no floor) — small designs coarser.
    expect(nmPerPnForN(EFIELD_REF_NT / 4)).toBeCloseTo(EFIELD_NM_PER_PN / 4, 6)
  })

  it('a given arrow length gives a smaller per-nt force on a bigger design', () => {
    const small = nmPerPnForN(1000)
    const big   = nmPerPnForN(14774)        // VoltronCore
    const lenNm = 30                         // same arrow drag on both
    expect(pnForArrowLen(lenNm, big)).toBeLessThan(pnForArrowLen(lenNm, small))
    // and round-trips with its own scale
    expect(pnForArrowLen(arrowLenForPn(0.3, big), big)).toBeCloseTo(0.3, 6)
  })
})

describe('anchorsToSelection — anchor descriptors → the occupancy scope dict', () => {
  it('maps every kind the picker can emit', () => {
    // A kind with no slot would select nothing and read as an empty region, so all seven
    // the anchor picker produces must land somewhere.
    const sel = anchorsToSelection([
      { kind: 'cluster', id: 'c1' },
      { kind: 'strand', id: 's2' },
      { kind: 'overhang', id: 'o1' },
      { kind: 'domain', strandId: 's3', domainIndex: 2 },
      { kind: 'base', helixId: 'h0', bp: 5, direction: 'FORWARD' },
      { kind: 'extra_base', crossoverId: 'xo1', k: 1 },
      { kind: 'extension', extensionId: 'e1', k: 0 },
    ])
    expect(sel).toEqual({
      cluster_ids: ['c1'], helix_ids: [], strand_ids: ['s2'], overhang_ids: ['o1'],
      domains: [['s3', 2]], bases: [['h0', 5, 'FORWARD']],
      extra_bases: [['xo1', 1]], extensions: [['e1', 0]],
    })
  })

  it('a synthetic scope with no index is sent as a 1-element entry (the whole run/tail)', () => {
    const sel = anchorsToSelection([
      { kind: 'extra_base', crossoverId: 'xo1' },
      { kind: 'extension', extensionId: 'e1' },
    ])
    expect(sel.extra_bases).toEqual([['xo1']])
    expect(sel.extensions).toEqual([['e1']])
  })

  it('index 0 is not confused with "no index"', () => {
    expect(anchorsToSelection([{ kind: 'extra_base', crossoverId: 'xo1', k: 0 }]).extra_bases)
      .toEqual([['xo1', 0]])
  })

  it('returns null for nothing selected — that is how "whole structure" is expressed', () => {
    expect(anchorsToSelection([])).toBeNull()
    expect(anchorsToSelection(null)).toBeNull()
    expect(anchorsToSelection([{ id: 'x' }])).toBeNull()      // no kind → not a descriptor
  })

  it('ignores an unknown kind rather than inventing a slot for it', () => {
    const sel = anchorsToSelection([{ kind: 'cluster', id: 'c1' }, { kind: 'wat', id: 'z' }])
    expect(sel.cluster_ids).toEqual(['c1'])
    expect(Object.values(sel).flat()).toHaveLength(1)
  })
})

// ── Per-anchor atom holds ────────────────────────────────────────────────────

describe('atomNamesFromValue', () => {
  it('maps the all-heavy-atoms option to null, not to an empty list', () => {
    // [] would ask the backend to anchor NOTHING, which it rejects.
    expect(atomNamesFromValue('')).toBeNull()
    expect(atomNamesFromValue(null)).toBeNull()
    expect(atomNamesFromValue(undefined)).toBeNull()
  })

  it('splits and trims a comma-separated atom-name list', () => {
    expect(atomNamesFromValue("P,C1'")).toEqual(['P', "C1'"])
    expect(atomNamesFromValue(" P , C1' ")).toEqual(['P', "C1'"])
  })
})

describe('anchorAtoms', () => {
  it('reads our own `atoms` field', () => {
    expect(anchorAtoms({ kind: 'strand', id: 's1', atoms: ['P'] })).toEqual(['P'])
  })

  it('accepts the backend `atom_names` spelling and a camelCase caller', () => {
    expect(anchorAtoms({ atom_names: ["C1'"] })).toEqual(["C1'"])
    expect(anchorAtoms({ atomNames: ["C1'"] })).toEqual(["C1'"])
  })

  it('accepts a raw comma-separated string, like a hand-written manifest', () => {
    expect(anchorAtoms({ atoms: "P,C1'" })).toEqual(['P', "C1'"])
  })

  it('normalises an empty list to null — all heavy atoms, never "nothing"', () => {
    expect(anchorAtoms({ atoms: [] })).toBeNull()
    expect(anchorAtoms({ atoms: ['', '  '] })).toBeNull()
    expect(anchorAtoms({ atoms: null })).toBeNull()
  })

  it('is null for a descriptor that never mentions atoms, and for nothing at all', () => {
    expect(anchorAtoms({ kind: 'strand', id: 's1' })).toBeNull()
    expect(anchorAtoms(null)).toBeNull()
  })
})

describe('hasAnchorAtoms', () => {
  it('distinguishes an explicit all-heavy choice from having no opinion', () => {
    // THE sentinel. Both read as null through anchorAtoms; only presence separates them.
    expect(hasAnchorAtoms({ kind: 'strand', id: 's1', atoms: null })).toBe(true)
    expect(hasAnchorAtoms({ kind: 'strand', id: 's1' })).toBe(false)
  })

  it('counts the alias spellings as an opinion too', () => {
    expect(hasAnchorAtoms({ atom_names: null })).toBe(true)
    expect(hasAnchorAtoms({ atomNames: ['P'] })).toBe(true)
    expect(hasAnchorAtoms(null)).toBe(false)
  })
})

describe('anchorAtomsKey', () => {
  it('is order-insensitive, so P+C1′ picked either way is one choice', () => {
    expect(anchorAtomsKey({ atoms: ['P', "C1'"] })).toBe(anchorAtomsKey({ atoms: ["C1'", 'P'] }))
  })

  it('uses the empty string for all heavy atoms, matching the option value', () => {
    expect(anchorAtomsKey({ atoms: null })).toBe('')
    expect(anchorAtomsKey({})).toBe('')
  })
})

describe('withAnchorAtoms / withAllAnchorAtoms', () => {
  const LIST = [{ kind: 'strand', id: 's1' }, { kind: 'overhang', id: 'o1' }]

  it('writes only the addressed row and leaves the list untouched', () => {
    const out = withAnchorAtoms(LIST, 'overhang:o1', ['P'])
    expect(anchorAtoms(out[1])).toEqual(['P'])
    expect(hasAnchorAtoms(out[0])).toBe(false)
    expect(LIST[1].atoms).toBeUndefined()          // input not mutated
  })

  it('keeps the row addressable — the key does not change', () => {
    const out = withAnchorAtoms(LIST, 'overhang:o1', ['P'])
    expect(anchorKey(out[1])).toBe('overhang:o1')
  })

  it('records an explicit all-heavy choice as present-null, not as absent', () => {
    const out = withAnchorAtoms(LIST, 'strand:s1', null)
    expect(hasAnchorAtoms(out[0])).toBe(true)
    expect(anchorAtoms(out[0])).toBeNull()
  })

  it('drops the alias spellings so a row cannot carry two answers', () => {
    const out = withAnchorAtoms([{ kind: 'strand', id: 's1', atom_names: ['P'] }], 'strand:s1', ["C1'"])
    expect(out[0].atom_names).toBeUndefined()
    expect(anchorAtoms(out[0])).toEqual(["C1'"])
  })

  it('applies to every row at once', () => {
    const out = withAllAnchorAtoms(LIST, ["C1'"])
    expect(out.map(anchorAtomsKey)).toEqual(["C1'", "C1'"])
  })
})

describe('commonAnchorAtomsKey — the blank-when-mixed rule', () => {
  it('returns the shared key when every row agrees', () => {
    expect(commonAnchorAtomsKey(withAllAnchorAtoms(
      [{ kind: 'strand', id: 's1' }, { kind: 'strand', id: 's2' }], ['P']))).toBe('P')
  })

  it('returns null when the rows disagree — that is what blanks the select', () => {
    expect(commonAnchorAtomsKey([
      { kind: 'strand', id: 's1', atoms: ['P'] },
      { kind: 'strand', id: 's2', atoms: ["C1'"] },
    ])).toBeNull()
  })

  it('does not call a reordered set mixed', () => {
    expect(commonAnchorAtomsKey([
      { kind: 'strand', id: 's1', atoms: ['P', "C1'"] },
      { kind: 'strand', id: 's2', atoms: ["C1'", 'P'] },
    ])).toBe("C1',P")
  })

  it('treats an opinion-less row as all heavy atoms, so it agrees with an explicit null', () => {
    expect(commonAnchorAtomsKey([
      { kind: 'strand', id: 's1' },
      { kind: 'strand', id: 's2', atoms: null },
    ])).toBe('')
  })

  it('an empty card is not mixed — it is the all-heavy default', () => {
    expect(commonAnchorAtomsKey([])).toBe('')
    expect(commonAnchorAtomsKey(null)).toBe('')
  })
})

describe('atomOptionByKey', () => {
  // The four presets as they exist in index.html.
  const OPTIONS = ['', "C1'", 'P', "P,C1'"]

  it('round-trips every real option value', () => {
    const map = atomOptionByKey(OPTIONS)
    for (const v of OPTIONS) {
      expect(map.get(anchorAtomsKey({ atoms: atomNamesFromValue(v) }))).toBe(v)
    }
  })

  it('finds the P+C1′ option however the stored set is ordered', () => {
    const map = atomOptionByKey(OPTIONS)
    expect(map.get(anchorAtomsKey({ atoms: ["C1'", 'P'] }))).toBe("P,C1'")
  })

  it('has no entry for a set no option offers, so the select stays blank', () => {
    expect(atomOptionByKey(OPTIONS).get(anchorAtomsKey({ atoms: ["O3'"] }))).toBeUndefined()
  })

  it('accepts live <option> objects, not just strings', () => {
    expect(atomOptionByKey([{ value: 'P' }, { value: '' }]).get('P')).toBe('P')
  })
})

// ── Anchor labels: the compact H<n>:bp<i> vocabulary ─────────────────────────
//
// Modelled on the real 2hb_1-0xT design: helix ids are lattice tags (`h_XY_0_1`), and
// the scaffold sits on REVERSE of helix 0 but FORWARD of helix 1 — which is exactly why
// the suffix is the strand ROLE and not the direction word.

const LABEL_DESIGN = {
  helices: [{ id: 'h_XY_0_1' }, { id: 'h_XY_1_1' }],
  strands: [
    { id: 'stpl_a', strand_type: 'staple',
      domains: [{ helix_id: 'h_XY_0_1', start_bp: 7, end_bp: 13, direction: 'FORWARD' },
                { helix_id: 'h_XY_1_1', start_bp: 13, end_bp: 7, direction: 'REVERSE' }] },
    { id: 'scaf_a', strand_type: 'scaffold',
      domains: [{ helix_id: 'h_XY_1_1', start_bp: 5, end_bp: 30, direction: 'FORWARD' },
                { helix_id: 'h_XY_0_1', start_bp: 30, end_bp: 5, direction: 'REVERSE' }] },
  ],
  crossovers: [{ id: 'xo1', half_a: { helix_id: 'h_XY_0_1', index: 13, strand: 'FORWARD' } }],
  extensions: [{ id: 'e1', strand_id: 'scaf_a', end: 'three_prime' },
               { id: 'e2', strand_id: 'stpl_a', end: 'five_prime' }],
  cluster_transforms: [{ id: 'c_alpha' }, { id: 'c_beta' }],
  overhangs: [{ id: 'ov_x' }, { id: 'ov_y' }],
}

describe('makeAnchorLabeller', () => {
  const label = makeAnchorLabeller(LABEL_DESIGN)

  it('names a base by helix NUMBER and bp, never the lattice id', () => {
    expect(label({ kind: 'base', helixId: 'h_XY_0_1', bp: 7, direction: 'FORWARD' }))
      .toBe('H0:bp7 Stap')
  })

  it('labels the strand ROLE, which flips direction between helices', () => {
    // Helix 0: FORWARD is the staple. Helix 1: FORWARD is the scaffold. A direction word
    // would tell the user nothing here — this is the whole reason for the lookup.
    expect(label({ kind: 'base', helixId: 'h_XY_0_1', bp: 7, direction: 'REVERSE' }))
      .toBe('H0:bp7 Scaf')
    expect(label({ kind: 'base', helixId: 'h_XY_1_1', bp: 7, direction: 'FORWARD' }))
      .toBe('H1:bp7 Scaf')
    expect(label({ kind: 'base', helixId: 'h_XY_1_1', bp: 7, direction: 'REVERSE' }))
      .toBe('H1:bp7 Stap')
  })

  it('gives the two strands of one base pair DIFFERENT rows', () => {
    const fwd = label({ kind: 'base', helixId: 'h_XY_0_1', bp: 7, direction: 'FORWARD' })
    const rev = label({ kind: 'base', helixId: 'h_XY_0_1', bp: 7, direction: 'REVERSE' })
    expect(fwd).not.toBe(rev)
  })

  it('falls back to Fwd/Rev when no strand covers the slot, so rows still differ', () => {
    const a = label({ kind: 'base', helixId: 'h_XY_0_1', bp: 99, direction: 'FORWARD' })
    const b = label({ kind: 'base', helixId: 'h_XY_0_1', bp: 99, direction: 'REVERSE' })
    expect(a).toBe('H0:bp99 Fwd')
    expect(b).toBe('H0:bp99 Rev')
  })

  it('reads snake_case descriptors the same as the picker’s camelCase', () => {
    expect(label({ kind: 'base', helix_id: 'h_XY_1_1', bp_index: 7, direction: 'FORWARD' }))
      .toBe('H1:bp7 Scaf')
  })

  it('names a domain as its bp RANGE, low to high even when REVERSE', () => {
    // REVERSE domains store start_bp > end_bp; the label must not read backwards.
    expect(label({ kind: 'domain', strandId: 'stpl_a', domainIndex: 1 }))
      .toBe('H1:bp7-13 Stap')
    expect(label({ kind: 'domain', strandId: 'scaf_a', domainIndex: 0 }))
      .toBe('H1:bp5-30 Scaf')
  })

  it('names an extra base by the bp its crossover leaves from', () => {
    // An inserted base has no bp of its own — the host bp is where it actually sits.
    expect(label({ kind: 'extra_base', crossoverId: 'xo1', k: 1 })).toBe('H0:bp13+1')
    expect(label({ kind: 'extra_base', crossoverId: 'xo1' })).toBe('H0:bp13+*')
  })

  it('names an extension by the terminus it hangs off, per 5′/3′ end', () => {
    // 3′ tail → the LAST domain's end_bp; 5′ tail → the FIRST domain's start_bp.
    expect(label({ kind: 'extension', extensionId: 'e1', k: 2 })).toBe('H0:bp5›2')
    expect(label({ kind: 'extension', extensionId: 'e2', k: 0 })).toBe('H0:bp7›0')
    expect(label({ kind: 'extension', extensionId: 'e1' })).toBe('H0:bp5›*')
  })

  it('numbers the scopes that span many helices instead of faking a bp', () => {
    expect(label({ kind: 'strand', id: 'scaf_a' })).toBe('S1')
    expect(label({ kind: 'cluster', id: 'c_beta' })).toBe('C1')
    expect(label({ kind: 'overhang', id: 'ov_y' })).toBe('OH1')
  })

  it('prefers an explicit helix label over the index', () => {
    const l = makeAnchorLabeller({ ...LABEL_DESIGN,
      helices: [{ id: 'h_XY_0_1', label: 7 }, { id: 'h_XY_1_1' }] })
    expect(l({ kind: 'base', helixId: 'h_XY_0_1', bp: 7, direction: 'FORWARD' }))
      .toBe('H7:bp7 Stap')
  })

  it('flags a stale anchor rather than renumbering it onto a real helix', () => {
    expect(label({ kind: 'base', helixId: 'h_deleted', bp: 3, direction: 'FORWARD' }))
      .toBe('H?h_de:bp3 Fwd')
    expect(label({ kind: 'strand', id: 'gone' })).toBe('S?gone')
  })

  it('keeps every label short enough for the sidebar column', () => {
    const all = [
      { kind: 'base', helixId: 'h_XY_0_1', bp: 7, direction: 'FORWARD' },
      { kind: 'domain', strandId: 'scaf_a', domainIndex: 0 },
      { kind: 'extra_base', crossoverId: 'xo1', k: 1 },
      { kind: 'extension', extensionId: 'e1', k: 2 },
      { kind: 'strand', id: 'scaf_a' }, { kind: 'cluster', id: 'c_beta' },
    ].map(label)
    // The old format ran to ~50 chars and starved the Hold-atoms column to 6px.
    for (const t of all) expect(t.length).toBeLessThanOrEqual(14)
  })
})
