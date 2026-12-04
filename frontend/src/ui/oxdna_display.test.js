import { describe, it, expect, vi } from 'vitest'
import { toFemUpdates, viridisHex, rmsfColorMap, photoproductColorMap, framesToUpdates, initOxdnaDisplay, repKind, rmsfToVertexColors, deviationHex, deviationColorMap, strainBounds, strainColorMap, strainStats, affordableAtomFrames, prebuildMemoryPlan, atomFrameBytes,
  BROWSER_HEAP_CEILING_BYTES, SERIALS_PER_NUCLEOTIDE_EST } from './oxdna_display.js'
import { colormapHex } from './colormaps.js'

const tick = () => new Promise((r) => setTimeout(r, 0))

describe('framesToUpdates', () => {
  it('keeps mobile gold out of nucleotide updates without shifting DNA indices', () => {
    const keys = [['h0', 0, 'FORWARD'], ['__gold__', 0, 'CORE']]
    const updates = framesToUpdates(keys, [1,2,3, 1,0,0, 0,0,1, 20,30,40, 1,0,0, 0,0,1])
    expect(updates).toHaveLength(1)
    expect(updates[0].backbone_position).toEqual([1,2,3])
  })
  it('zips the shared key list with a flat frame into applyFemPositions updates', () => {
    const keys = [['h0', 0, 'FORWARD'], ['h0', 0, 'REVERSE']]
    const frame = [1, 2, 3, 1, 0, 0,  4, 5, 6, 0, 1, 0]
    expect(framesToUpdates(keys, frame)).toEqual([
      { helix_id: 'h0', bp_index: 0, direction: 'FORWARD', copy: 0, backbone_position: [1, 2, 3], nx: 1, ny: 0, nz: 0 },
      { helix_id: 'h0', bp_index: 0, direction: 'REVERSE', copy: 0, backbone_position: [4, 5, 6], nx: 0, ny: 1, nz: 0 },
    ])
  })

  it('carries a 4th key element as the loop-copy index', () => {
    const updates = framesToUpdates([['h0', 5, 'REVERSE', 2]], [7, 8, 9, 0, 1, 0])
    expect(updates[0].copy).toBe(2)
  })
  it('carries the complete simulated a1/a3 frame and reconstructs the base site', () => {
    const [u] = framesToUpdates([['h0', 0, 'FORWARD']], [
      1, 2, 3,  1, 0, 0,  0, 0, 1,
    ])
    expect({ nx: u.nx, ny: u.ny, nz: u.nz, tx: u.tx, ty: u.ty, tz: u.tz })
      .toEqual({ nx: 1, ny: 0, nz: 0, tx: 0, ty: 0, tz: 1 })
    expect(u.base_position[0]).toBeCloseTo(1 + 0.74 * 0.8518, 12)
    expect(u.base_position[1]).toBeCloseTo(2 - 0.3408 * 0.8518, 12)
    expect(u.base_position[2]).toBeCloseTo(3, 12)
    expect(u.cm_position[0]).toBeCloseTo(1 + 0.34 * 0.8518, 12)
    expect(u.cm_position[1]).toBeCloseTo(2 - 0.3408 * 0.8518, 12)
    expect(u.cm_position[2]).toBeCloseTo(3, 12)
    expect(u.exact_sites).toBe(true)
  })

  it('accepts a binary trajectory Float32Array without materialising a number[]', () => {
    const frame = new Float32Array([1, 2, 3, 0, 1, 0])
    expect(framesToUpdates([['h0', 7, 'FORWARD']], frame)).toEqual([
      { helix_id: 'h0', bp_index: 7, direction: 'FORWARD', copy: 0,
        backbone_position: [1, 2, 3], nx: 0, ny: 1, nz: 0 },
    ])
  })
  it('returns [] for bad input', () => {
    expect(framesToUpdates(null, [])).toEqual([])
    expect(framesToUpdates([], null)).toEqual([])
  })
})

describe('toFemUpdates', () => {
  it('returns [] for not-ready / empty responses', () => {
    expect(toFemUpdates(null)).toEqual([])
    expect(toFemUpdates({ ready: false, positions: [] })).toEqual([])
    expect(toFemUpdates({ ready: true })).toEqual([])
    expect(toFemUpdates({ ready: true, positions: 'nope' })).toEqual([])
  })

  it('maps the display payload to applyFemPositions update shape (a1 → nx/ny/nz)', () => {
    const resp = {
      ready: true,
      positions: [
        { helix_id: 'h0', bp_index: 3, direction: 'FORWARD',
          backbone_position: [1, 2, 3], nx: 0.1, ny: 0.2, nz: 0.3 },
      ],
    }
    expect(toFemUpdates(resp)).toEqual([
      { helix_id: 'h0', bp_index: 3, direction: 'FORWARD', copy: 0,
        backbone_position: [1, 2, 3], nx: 0.1, ny: 0.2, nz: 0.3 },
    ])
  })

  it('passes simulated CM, base site, and a3 through without reconstruction fallback', () => {
    const p = { helix_id: 'h0', bp_index: 1, direction: 'FORWARD',
      backbone_position: [1, 2, 3], cm_position: [1.1, 2.1, 3.1],
      base_position: [1.2, 2.2, 3.2], exact_sites: true,
      nx: 1, ny: 0, nz: 0, tx: 0, ty: 0, tz: 1 }
    expect(toFemUpdates({ ready: true, positions: [p] })[0]).toMatchObject({
      cm_position: p.cm_position, base_position: p.base_position,
      exact_sites: true, tx: 0, ty: 0, tz: 1,
    })
  })

  it('carries a loop-copy index through to the update (defaults 0)', () => {
    const resp = { ready: true, positions: [
      { helix_id: 'h0', bp_index: 3, direction: 'REVERSE', copy: 2,
        backbone_position: [4, 5, 6], nx: 0, ny: 1, nz: 0 },
    ] }
    expect(toFemUpdates(resp)[0].copy).toBe(2)
  })
})

describe('viridisHex', () => {
  it('clamps to the endpoints and ramps dark-purple → yellow', () => {
    expect(viridisHex(0)).toBe((68 << 16) | (1 << 8) | 84)     // 0x440154
    expect(viridisHex(1)).toBe((253 << 16) | (231 << 8) | 37)  // 0xfde725
    expect(viridisHex(-5)).toBe(viridisHex(0))                 // clamp low
    expect(viridisHex(99)).toBe(viridisHex(1))                 // clamp high
    expect(viridisHex(NaN)).toBe(viridisHex(0))               // NaN-safe
  })
  it('is monotonic-ish: midpoint differs from the endpoints', () => {
    const mid = viridisHex(0.5)
    expect(mid).not.toBe(viridisHex(0))
    expect(mid).not.toBe(viridisHex(1))
  })
})

describe('deviationHex', () => {
  it('ramps green (low deviation) → red (high), clamped + NaN-safe', () => {
    expect(deviationHex(0)).toBe((63 << 16) | (185 << 8) | 80)    // green = matches design
    expect(deviationHex(1)).toBe((248 << 16) | (81 << 8) | 73)    // red = far from design
    expect(deviationHex(-5)).toBe(deviationHex(0))                // clamp low
    expect(deviationHex(99)).toBe(deviationHex(1))                // clamp high
    expect(deviationHex(NaN)).toBe(deviationHex(0))               // NaN-safe
    expect(deviationHex(0.5)).not.toBe(deviationHex(0))           // amber midpoint distinct
  })
})

describe('deviationColorMap', () => {
  it('returns null for not-ready / empty responses', () => {
    expect(deviationColorMap(null)).toBe(null)
    expect(deviationColorMap({ ready: false, positions: [] })).toBe(null)
    expect(deviationColorMap({ ready: true, positions: [] })).toBe(null)
  })
  it('scales deviation min→max and colours the extremes green/red', () => {
    const resp = {
      ready: true, min_deviation: 0.3, max_deviation: 2.1,
      positions: [
        { helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, deviation: 0.3 },
        { helix_id: 'h0', bp_index: 1, direction: 'FORWARD', backbone_position: [1, 0, 0], nx: 1, ny: 0, nz: 0, deviation: 2.1 },
      ],
    }
    const map = deviationColorMap(resp)
    expect(map.updates).toHaveLength(2)
    expect(map.updates[0]).not.toHaveProperty('deviation')          // stripped to applyFem shape
    expect(map.colorByKey['h0:0:FORWARD']).toBe(deviationHex(0))     // best match → green
    expect(map.colorByKey['h0:1:FORWARD']).toBe(deviationHex(1))     // worst → red
    expect(map.min).toBe(0.3)
    expect(map.max).toBe(2.1)
  })
  it('handles a uniform deviation without dividing by zero', () => {
    const resp = { ready: true, min_deviation: 0.8, max_deviation: 0.8,
      positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, deviation: 0.8 }] }
    const map = deviationColorMap(resp)
    expect(map.colorByKey['h0:0:FORWARD']).toBe(deviationHex(0))
  })
})

describe('strainBounds', () => {
  it('is symmetric about 0 so a diverging ramp centres on "relaxed"', () => {
    expect(strainBounds({ display_abs_strain: 0.25, abs_max_strain: 0.25, min_strain: -0.25, max_strain: 0.1 }))
      .toEqual({ lo: -0.25, hi: 0.25 })
  })
  it('prefers the robust display bound over the max so melted-pair outliers cannot flatten the ramp', () => {
    // a few melted WC pairs at +1400% alongside a structure that lives within ±8%
    expect(strainBounds({ display_abs_strain: 0.08, abs_max_strain: 14.34, min_strain: -0.02, max_strain: 14.34 }))
      .toEqual({ lo: -0.08, hi: 0.08 })
  })
  it('falls back to abs_max, then to the larger |min|,|max|', () => {
    expect(strainBounds({ abs_max_strain: 0.4 })).toEqual({ lo: -0.4, hi: 0.4 })
    expect(strainBounds({ min_strain: -0.4, max_strain: 0.1 })).toEqual({ lo: -0.4, hi: 0.4 })
    expect(strainBounds({ min_strain: -0.05, max_strain: 0.9 })).toEqual({ lo: -0.9, hi: 0.9 })
  })
  it('skips a degenerate display bound of 0 rather than collapsing the span', () => {
    expect(strainBounds({ display_abs_strain: 0, abs_max_strain: 0.5 })).toEqual({ lo: -0.5, hi: 0.5 })
  })
  it('falls back to ±1 for an all-zero / missing payload (never a zero span)', () => {
    expect(strainBounds({ abs_max_strain: 0 })).toEqual({ lo: -1, hi: 1 })
    expect(strainBounds(null)).toEqual({ lo: -1, hi: 1 })
  })
})

describe('strainColorMap', () => {
  const _p = (bp, strain) => ({ helix_id: 'h0', bp_index: bp, direction: 'FORWARD',
    backbone_position: [bp, 0, 0], nx: 1, ny: 0, nz: 0, strain })

  it('returns null for not-ready / empty responses', () => {
    expect(strainColorMap(null)).toBe(null)
    expect(strainColorMap({ ready: false, positions: [] })).toBe(null)
    expect(strainColorMap({ ready: true, positions: [] })).toBe(null)
  })

  it('puts relaxed (0) at the ramp midpoint, with compression/tension at the ends', () => {
    const resp = { ready: true, min_strain: -0.2, max_strain: 0.2, abs_max_strain: 0.2,
      positions: [_p(0, -0.2), _p(1, 0), _p(2, 0.2)] }
    const map = strainColorMap(resp)
    expect(map.updates).toHaveLength(3)
    expect(map.updates[0]).not.toHaveProperty('strain')          // stripped to applyFem shape
    expect(map.colorByKey['h0:0:FORWARD']).toBe(colormapHex('coolwarm', 0))    // compressed → blue
    expect(map.colorByKey['h0:1:FORWARD']).toBe(colormapHex('coolwarm', 0.5))  // relaxed → white
    expect(map.colorByKey['h0:2:FORWARD']).toBe(colormapHex('coolwarm', 1))    // stretched → red
    expect(map.min).toBe(-0.2)
    expect(map.max).toBe(0.2)
  })

  it('keeps 0 at the midpoint even when the data is one-sided', () => {
    const resp = { ready: true, min_strain: 0.05, max_strain: 0.5, abs_max_strain: 0.5,
      positions: [_p(0, 0.05), _p(1, 0.5)] }
    const map = strainColorMap(resp)
    expect(map.min).toBe(-0.5)                                    // symmetric, not the data min
    expect(map.colorByKey['h0:1:FORWARD']).toBe(colormapHex('coolwarm', 1))
    expect(map.colorByKey['h0:0:FORWARD']).toBe(colormapHex('coolwarm', 0.55))
  })

  it('honours explicit bounds and an explicit colormap', () => {
    const resp = { ready: true, abs_max_strain: 0.2, positions: [_p(0, 0.1)] }
    const map = strainColorMap(resp, 0, 0.2, 'turbo')
    expect(map.colorByKey['h0:0:FORWARD']).toBe(colormapHex('turbo', 0.5))
    expect(map.min).toBe(0)
    expect(map.max).toBe(0.2)
  })

  it('keys every loop copy and aliases copy 0 to the 3-part key', () => {
    const resp = { ready: true, abs_max_strain: 0.2, positions: [
      { ..._p(3, 0.2), copy: 0 }, { ..._p(3, 0.2), copy: 1 }] }
    const map = strainColorMap(resp)
    expect(map.colorByKey['h0:3:FORWARD:0']).toBeDefined()
    expect(map.colorByKey['h0:3:FORWARD:1']).toBeDefined()
    expect(map.colorByKey['h0:3:FORWARD']).toBe(map.colorByKey['h0:3:FORWARD:0'])
  })

  it('MOVES every position even when only some are coloured', () => {
    // The `wc` map measures only paired bases; leaving the rest out of `updates` would
    // strand every ssDNA overhang / scaffold loop / tail at its DESIGN coordinates.
    const resp = { ready: true, display_abs_strain: 0.2, positions: [
      _p(0, 0.2), { ..._p(1, null), strain: null }, { ..._p(2, undefined) }] }
    const map = strainColorMap(resp)
    expect(map.updates).toHaveLength(3)                       // all three move…
    expect(map.nColored).toBe(1)                              // …only the measured one colours
    expect(map.colorByKey['h0:0:FORWARD']).toBeDefined()
    expect(map.colorByKey['h0:1:FORWARD']).toBeUndefined()
    expect(map.colorByKey['h0:2:FORWARD']).toBeUndefined()
  })

  it('dsOnly leaves designed ssDNA uncoloured but still moves it', () => {
    const resp = { ready: true, display_abs_strain: 0.2,
      dsdna: { display_abs_strain: 0.05 },
      positions: [
        { ..._p(0, 0.05), ss: false },   // duplex
        { ..._p(1, 0.2), ss: true },     // overhang / scaffold loop / tail
      ] }
    const all = strainColorMap(resp)
    expect(all.nColored).toBe(2)
    expect(all.colorByKey['h0:1:FORWARD']).toBeDefined()

    const ds = strainColorMap(resp, undefined, undefined, 'coolwarm', { dsOnly: true })
    expect(ds.updates).toHaveLength(2)                        // ssDNA still deforms
    expect(ds.nColored).toBe(1)
    expect(ds.colorByKey['h0:0:FORWARD']).toBeDefined()
    expect(ds.colorByKey['h0:1:FORWARD']).toBeUndefined()     // …but takes no colour
    // …and the scale rescales to the duplex subset, so one flailing overhang can't set it.
    expect(ds.max).toBe(0.05)
    expect(all.max).toBe(0.2)
  })

  it('strainStats reports the population that is actually coloured', () => {
    const resp = { mean_strain: 0.5, min_strain: -0.1, max_strain: 4.0,
      dsdna: { mean_strain: 0.01, min_strain: -0.03, max_strain: 0.04 } }
    expect(strainStats(resp, false)).toEqual({ mean: 0.5, dataMin: -0.1, dataMax: 4.0 })
    expect(strainStats(resp, true)).toEqual({ mean: 0.01, dataMin: -0.03, dataMax: 0.04 })
    // Quoting the overall mean while colouring only the duplex would misreport the map.
    expect(strainStats({ mean_strain: 0.5 }, true).mean).toBe(0.5)   // no block → overall
  })

  it('strainBounds prefers the dsdna stats block only when dsOnly is set', () => {
    const resp = { display_abs_strain: 0.9, dsdna: { display_abs_strain: 0.04 } }
    expect(strainBounds(resp, false)).toEqual({ lo: -0.9, hi: 0.9 })
    expect(strainBounds(resp, true)).toEqual({ lo: -0.04, hi: 0.04 })
    // No dsdna block (e.g. nothing measured in the duplex) → fall back to the overall stats.
    expect(strainBounds({ display_abs_strain: 0.9 }, true)).toEqual({ lo: -0.9, hi: 0.9 })
  })

  it('paints a uniform field mid-ramp instead of dividing by zero', () => {
    const resp = { ready: true, abs_max_strain: 0, positions: [_p(0, 0)] }
    const map = strainColorMap(resp, 0.3, 0.3)
    expect(map.colorByKey['h0:0:FORWARD']).toBe(colormapHex('coolwarm', 0.5))
  })
})

describe('rmsfColorMap', () => {
  it('returns null for not-ready / empty responses', () => {
    expect(rmsfColorMap(null)).toBe(null)
    expect(rmsfColorMap({ ready: false, positions: [] })).toBe(null)
    expect(rmsfColorMap({ ready: true, positions: [] })).toBe(null)
  })
  it('scales RMSF relative to min→max and colours the extremes purple/yellow', () => {
    const resp = {
      ready: true, min_rmsf: 0.2, max_rmsf: 1.2,
      positions: [
        { helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 0.2 },
        { helix_id: 'h0', bp_index: 1, direction: 'FORWARD', backbone_position: [1, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 1.2 },
      ],
    }
    const map = rmsfColorMap(resp)
    expect(map.updates).toHaveLength(2)
    expect(map.updates[0]).not.toHaveProperty('rmsf')            // stripped to applyFem shape
    expect(map.colorByKey['h0:0:FORWARD']).toBe(viridisHex(0))   // rigid end → purple
    expect(map.colorByKey['h0:1:FORWARD']).toBe(viridisHex(1))   // flexible end → yellow
    expect(map.min).toBe(0.2)
    expect(map.max).toBe(1.2)
  })
  it('handles a uniform-RMSF design without dividing by zero', () => {
    const resp = { ready: true, min_rmsf: 0.5, max_rmsf: 0.5,
      positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 0.5 }] }
    const map = rmsfColorMap(resp)
    expect(map.colorByKey['h0:0:FORWARD']).toBe(viridisHex(0))   // span 0 → all rigid colour
  })

  it('honours explicit bounds (clamping out-of-range to the endpoints); reported min/max stay the data range', () => {
    const resp = { ready: true, min_rmsf: 0, max_rmsf: 2, positions: [
      { helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 0.5 },
      { helix_id: 'h0', bp_index: 1, direction: 'FORWARD', backbone_position: [1, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 1.5 },
    ] }
    const map = rmsfColorMap(resp, 0.5, 1.5)              // tightened window
    expect(map.colorByKey['h0:0:FORWARD']).toBe(viridisHex(0))   // 0.5 → bottom of window
    expect(map.colorByKey['h0:1:FORWARD']).toBe(viridisHex(1))   // 1.5 → top of window
    expect(map.min).toBe(0)                                       // data range, not bounds
    expect(map.max).toBe(2)
  })
  it('keeps loop-insertion copies distinct (MD flex map): same helix/bp/dir, different copy', () => {
    // A curved design's loop base + its insertion copy share (helix,bp,dir); the
    // backend now tags them with `copy` so each addresses its OWN bead/colour.
    const resp = { ready: true, min_rmsf: 0, max_rmsf: 1, positions: [
      { helix_id: 'h0', bp_index: 5, direction: 'FORWARD', copy: 0, backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 0 },
      { helix_id: 'h0', bp_index: 5, direction: 'FORWARD', copy: 1, backbone_position: [1, 1, 1], nx: 1, ny: 0, nz: 0, rmsf: 1 },
    ] }
    const map = rmsfColorMap(resp)
    expect(map.updates).toHaveLength(2)                           // neither copy dropped
    expect(map.updates[0].copy).toBe(0)
    expect(map.updates[1].copy).toBe(1)
    // 4-part keys differ so applyFemPositions routes each to its own bead...
    expect(map.colorByKey['h0:5:FORWARD:0']).toBe(viridisHex(0))
    expect(map.colorByKey['h0:5:FORWARD:1']).toBe(viridisHex(1))
    // ...and the 3-part alias is the copy-0 base (unchanged for legacy consumers).
    expect(map.colorByKey['h0:5:FORWARD']).toBe(viridisHex(0))
  })
})

describe('photoproductColorMap', () => {
  it('colors mapped thymines and defaults every other nucleotide to magma zero', () => {
    const map = photoproductColorMap({ ready: true, base_likelihoods: [
      { display_key: 'h0:4:FORWARD', relative_likelihood: 0,
        aggregate_propensity: 0 },
      { display_key: '__xb__:xo7:0', relative_likelihood: 1,
        aggregate_propensity: 0.3 },
      { display_key: null, relative_likelihood: 0.5, aggregate_propensity: 0.1 },
    ] })
    expect(map.nEligible).toBe(2)
    expect(map.nPositive).toBe(1)
    expect(map.colorByKey.get('h0:4:FORWARD')).toBe(colormapHex('magma', 0))
    expect(map.colorByKey.get('h0:4:FORWARD:0')).toBe(colormapHex('magma', 0))
    expect(map.colorByKey.get('__xb__:xo7:0')).toBe(colormapHex('magma', 1))
    expect(map.colorByKey.get('__xb__:xo7:0:0')).toBe(colormapHex('magma', 1))
    expect(map.colorByKey.get('h9:80:REVERSE')).toBe(colormapHex('magma', 0))
    expect(map.colorByKey.get('__xb__:unscored:2')).toBe(colormapHex('magma', 0))
    expect(map.colorByKey.get('__xb__:unscored:2:0')).toBe(colormapHex('magma', 0))
    expect(map.colorByKey.get('__ext_tail7:3:REVERSE:0')).toBe(colormapHex('magma', 0))
    expect(map.colorByKey.get('undefined:undefined:undefined')).toBeUndefined()
  })

  it('rejects unavailable responses but renders an all-zero map with no scored bases', () => {
    expect(photoproductColorMap({ ready: false, base_likelihoods: [] })).toBe(null)
    const unmapped = photoproductColorMap({ ready: true, base_likelihoods: [
      { display_key: null, relative_likelihood: 1 },
    ] })
    expect(unmapped.nEligible).toBe(0)
    expect(unmapped.colorByKey.get('h0:1:FORWARD')).toBe(colormapHex('magma', 0))
    const empty = photoproductColorMap({ ready: true, base_likelihoods: [] })
    expect(empty.colorByKey.get('h0:1:FORWARD:0')).toBe(colormapHex('magma', 0))
  })
})

describe('rmsfToVertexColors', () => {
  it('maps per-vertex RMSF onto the viridis ramp (3 RGB floats per vertex)', () => {
    const col = rmsfToVertexColors([0, 0.5, 1], 0, 1)
    expect(col).toBeInstanceOf(Float32Array)
    expect(col.length).toBe(9)
    // lo end = viridis[0] (#440154), hi end = viridis[4] (#fde725).
    expect(col[0]).toBeCloseTo(0x44 / 255, 5)
    expect(col[6]).toBeCloseTo(0xfd / 255, 5)
    expect(col[8]).toBeCloseTo(0x25 / 255, 5)
  })
  it('clamps out-of-range values and tolerates a zero-width scale', () => {
    const clamped = rmsfToVertexColors([-5, 5], 0, 1)            // both clamp to endpoints
    expect(clamped[0]).toBeCloseTo(0x44 / 255, 5)               // ≤lo → dark purple
    expect(clamped[3]).toBeCloseTo(0xfd / 255, 5)               // ≥hi → yellow
    const flat = rmsfToVertexColors([0.5], 1, 1)                // span 0 → t=0
    expect(flat[0]).toBeCloseTo(0x44 / 255, 5)
  })
})

describe('initOxdnaDisplay controller', () => {
  function makeDeps(displayResp) {
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const api = { getOxdnaDisplay: vi.fn().mockResolvedValue(displayResp) }
    return { designRenderer, api }
  }

  it('applies positions and tracks active job', async () => {
    const resp = { ready: true, stage_name: '3_equil',
      positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', copy: 0,
        backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0 }] }
    const deps = makeDeps(resp)
    const ctrl = initOxdnaDisplay(deps)

    const r = await ctrl.displayJob('job1')
    expect(r.ok).toBe(true)
    expect(r.n).toBe(1)
    expect(r.stage).toBe('3_equil')
    expect(deps.designRenderer.applyFemPositions).toHaveBeenCalledWith(resp.positions)
    expect(ctrl.isActive()).toBe(true)
    expect(ctrl.activeJobId()).toBe('job1')
  })

  it('forwards each frame to onFrame and null on stop (flexible-arc sim positions)', async () => {
    const resp = { ready: true, stage_name: 's',
      positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', copy: 0,
        backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0 }] }
    const deps = makeDeps(resp)
    const onFrame = vi.fn()
    const ctrl = initOxdnaDisplay({ ...deps, onFrame })
    await ctrl.displayJob('job1')
    expect(onFrame).toHaveBeenCalledWith(resp.positions)
    ctrl.stopAndRestore()
    expect(onFrame).toHaveBeenLastCalledWith(null)
  })

  it('routes frames to the standalone oxDNA representation and restores it on stop', async () => {
    const resp = { ready: true, stage_name: 's', positions: [{
      helix_id: 'h0', bp_index: 0, direction: 'FORWARD', copy: 0,
      backbone_position: [0, 0, 0], cm_position: [0.2, 0, 0],
      nx: 1, ny: 0, nz: 0, tx: 0, ty: 0, tz: 1,
    }] }
    const deps = makeDeps(resp)
    const applyOxdnaFrame = vi.fn(() => true)
    const ctrl = initOxdnaDisplay({ ...deps, getCurrentRepr: () => 'oxdna', applyOxdnaFrame })
    await ctrl.displayJob('job1')
    expect(applyOxdnaFrame).toHaveBeenCalledWith(expect.arrayContaining([
      expect.objectContaining({ cm_position: [0.2, 0, 0], tx: 0, ty: 0, tz: 1 }),
    ]))
    expect(deps.designRenderer.applyFemPositions).not.toHaveBeenCalled()
    ctrl.stopAndRestore()
    expect(applyOxdnaFrame).toHaveBeenLastCalledWith(null)
  })

  it.each(['oxdna', 'mrdna-coarse', 'mrdna-fine'])('reapplying %s frames never re-enables native crossover arcs', async repr => {
    const resp = { ready: true, positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD',
      backbone_position: [8, 0, 0], nx: 1, ny: 0, nz: 0 }] }
    const deps = makeDeps(resp), setDesignVisible = vi.fn()
    let currentRepr = repr
    const ctrl = initOxdnaDisplay({ ...deps, setDesignVisible, getCurrentRepr: () => currentRepr })
    await ctrl.displayJob('job')
    setDesignVisible.mockClear()
    ctrl.reapplyForRepr()
    expect(setDesignVisible).toHaveBeenCalledWith(false)
    expect(setDesignVisible).not.toHaveBeenCalledWith(true)
    // Native Full still needs its crossover lines when explicitly restored.
    currentRepr = 'full'
    ctrl.reapplyForRepr()
    expect(setDesignVisible).toHaveBeenLastCalledWith(true)
  })

  it('does not activate when there is no relaxed frame', async () => {
    const deps = makeDeps({ ready: false, positions: [] })
    const ctrl = initOxdnaDisplay(deps)
    const r = await ctrl.displayJob('job1')
    expect(r.ok).toBe(false)
    expect(ctrl.isActive()).toBe(false)
    expect(deps.designRenderer.applyFemPositions).not.toHaveBeenCalled()
  })

  it('displayLiveFrame applies a positions payload directly (live mode, no fetch)', () => {
    const deps = makeDeps({ ready: false, positions: [] })
    const ctrl = initOxdnaDisplay(deps)
    const positions = [{ helix_id: 'h0', bp_index: 2, direction: 'REVERSE', copy: 0,
      backbone_position: [4, 5, 6], nx: 0, ny: 1, nz: 0 }]
    const applied = ctrl.displayLiveFrame(positions)
    expect(applied).toBe(true)
    expect(deps.api.getOxdnaDisplay).not.toHaveBeenCalled()   // no network for a live frame
    expect(deps.designRenderer.applyFemPositions).toHaveBeenCalledWith(positions)
    expect(ctrl.isActive()).toBe(true)
    expect(ctrl.mode()).toBe('live')
    expect(ctrl.activeJobId()).toBe(null)
  })

  it('initializes live display ownership once while applying every subframe', () => {
    const deps = makeDeps({ ready: false, positions: [] })
    const ctrl = initOxdnaDisplay(deps)
    deps.designRenderer.clearScalarColors = vi.fn()
    const positions = [{ helix_id: 'h0', bp_index: 2, direction: 'REVERSE',
      backbone_position: [4, 5, 6], nx: 0, ny: 1, nz: 0 }]
    ctrl.displayLiveFrame(positions)
    ctrl.displayLiveFrame(positions)
    expect(deps.designRenderer.applyFemPositions).toHaveBeenCalledTimes(2)
    expect(deps.designRenderer.clearScalarColors).toHaveBeenCalledTimes(1)
    ctrl.stopAndRestore()
    deps.designRenderer.clearScalarColors.mockClear()
    ctrl.displayLiveFrame(positions)
    expect(deps.designRenderer.clearScalarColors).toHaveBeenCalledTimes(1)
  })

  it('displayLiveFrame ignores empty/bad payloads', () => {
    const deps = makeDeps({ ready: false, positions: [] })
    const ctrl = initOxdnaDisplay(deps)
    expect(ctrl.displayLiveFrame([])).toBe(false)
    expect(ctrl.displayLiveFrame(null)).toBe(false)
    expect(ctrl.isActive()).toBe(false)
  })

  it('stopAndRestore clears the overlay', async () => {
    const resp = { ready: true, positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD',
      backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0 }] }
    const deps = makeDeps(resp)
    const ctrl = initOxdnaDisplay(deps)
    await ctrl.displayJob('job1')
    ctrl.stopAndRestore()
    expect(deps.designRenderer.applyFemPositions).toHaveBeenLastCalledWith(null)
    expect(deps.designRenderer.clearScalarColors).toHaveBeenCalled()
    expect(ctrl.isActive()).toBe(false)
    expect(ctrl.activeJobId()).toBe(null)
  })

  it('a displayJob fetch that resolves AFTER stopAndRestore does not re-apply positions', async () => {
    // Reproduces the "toggle off but sim positions stay" desync: the live-follow
    // poll's displayJob is in flight when the user turns the display off.
    const resp = { ready: true, stage_name: 's', positions: [{ helix_id: 'h0', bp_index: 0,
      direction: 'FORWARD', backbone_position: [7, 7, 7], nx: 1, ny: 0, nz: 0 }] }
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const api = { getOxdnaDisplay: vi.fn().mockResolvedValue(resp) }
    const ctrl = initOxdnaDisplay({ designRenderer, api })
    await ctrl.displayJob('job0')       // display is on, showing job0
    expect(ctrl.isActive()).toBe(true)

    // Now a live-follow poll's displayJob is in flight when the user toggles off.
    let release
    api.getOxdnaDisplay = vi.fn().mockReturnValue(new Promise((res) => { release = () => res(resp) }))
    const p = ctrl.displayJob('job0')   // fetch in flight
    ctrl.stopAndRestore()               // user toggles off mid-flight
    release()
    const r = await p
    expect(r.ok).toBe(false)            // the late fetch bailed (superseded)
    expect(ctrl.isActive()).toBe(false)
    // applyFemPositions(null) from stopAndRestore is the LAST call — no re-apply after it.
    expect(designRenderer.applyFemPositions).toHaveBeenLastCalledWith(null)
  })

  it('switching to a job with no relaxed frame clears the previous job\'s stale overlay', async () => {
    const respA = { ready: true, stage_name: 's', positions: [{ helix_id: 'h0', bp_index: 0,
      direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0 }] }
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const api = { getOxdnaDisplay: vi.fn().mockResolvedValue(respA) }
    const ctrl = initOxdnaDisplay({ designRenderer, api })
    await ctrl.displayJob('jobA')
    expect(ctrl.activeJobId()).toBe('jobA')

    api.getOxdnaDisplay = vi.fn().mockResolvedValue({ ready: false, positions: [] })
    const r = await ctrl.displayJob('jobB')   // jobB has no frame yet
    expect(r.ok).toBe(false)
    expect(ctrl.isActive()).toBe(false)       // stale jobA overlay cleared
    expect(designRenderer.applyFemPositions).toHaveBeenLastCalledWith(null)
  })

  it('opens oxDNA with a bounded first page and fetches a distant seek on demand', async () => {
    const renderer = { applyFemPositions: vi.fn() }
    const api = {
      getOxdnaTrajectoryMeta: vi.fn().mockResolvedValue({ n_frames: 100, stages: [], markers: [] }),
      getOxdnaTrajectory: vi.fn(async (_id, opts) => ({
        ready: true, keys: [['h0', 0, 'FORWARD']], frame_start: opts.frameStart,
        frames: Array.from({ length: Math.min(99, opts.frameEnd) - opts.frameStart + 1 },
          (_, i) => new Float32Array([opts.frameStart + i, 0, 0, 1, 0, 0])),
      })),
    }
    const ctrl = initOxdnaDisplay({ designRenderer: renderer, api })
    const result = await ctrl.loadTrajectory('large-job', false, 'job', 5)
    expect(result.n_frames).toBe(100)
    expect(api.getOxdnaTrajectoryMeta).toHaveBeenCalledWith('large-job', 'job', 5, expect.any(AbortSignal))
    expect(api.getOxdnaTrajectory.mock.calls[0][1]).toMatchObject({ stride: 5 })
    expect(api.getOxdnaTrajectory.mock.calls[0][1]).toMatchObject({ frameStart: 0, frameEnd: 7 })
    await ctrl.ensureTrajectoryFrame(90)
    expect(api.getOxdnaTrajectory).toHaveBeenCalledWith('large-job', expect.objectContaining({ frameStart: 88, frameEnd: 99 }))
    expect(api.getOxdnaTrajectory.mock.calls.every(([, opts]) => opts.frameEnd - opts.frameStart < 16)).toBe(true)
    ctrl.stopAndRestore()
  })

  it('loadTrajectory caches frames and showFrame deforms to a given frame', async () => {
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const traj = {
      ready: true, n_frames: 2, n_nucleotides: 1,
      keys: [['h0', 0, 'FORWARD']],
      frames: [[1, 1, 1, 1, 0, 0], [2, 2, 2, 1, 0, 0]],
      markers: [{ frame: 1, kind: 'production' }], stages: [{ kind: 'equil' }, { kind: 'production' }],
    }
    const api = { getOxdnaTrajectory: vi.fn().mockResolvedValue(traj) }
    const ctrl = initOxdnaDisplay({ designRenderer, api })
    const r = await ctrl.loadTrajectory('jobT')
    expect(r.ok).toBe(true)
    expect(r.n_frames).toBe(2)
    expect(ctrl.mode()).toBe('trajectory')
    expect(designRenderer.applyFemPositions).toHaveBeenLastCalledWith(
      [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', copy: 0, backbone_position: [1, 1, 1], nx: 1, ny: 0, nz: 0 }])
    ctrl.showFrame(1)
    expect(designRenderer.applyFemPositions).toHaveBeenLastCalledWith(
      [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', copy: 0, backbone_position: [2, 2, 2], nx: 1, ny: 0, nz: 0 }])
  })

  it('trajectory replaces surface-strand preview before applying the first frame', async () => {
    const calls = []
    const designRenderer = {
      applyFemPositions: vi.fn(() => calls.push('positions')),
      applyScalarColors: vi.fn(), clearScalarColors: vi.fn(),
    }
    const strands = [[[10, 20, 30], [11, 20, 30]]]
    const api = {
      getOxdnaTrajectory: vi.fn().mockResolvedValue({
        ready: true, n_frames: 1, keys: [['h0', 0, 'FORWARD']],
        frames: [[1, 2, 3, 1, 0, 0]], markers: [], stages: [],
      }),
      getOxdnaDisplay: vi.fn().mockResolvedValue({ ready: true, surface_strands: strands }),
    }
    const onSurfaceStrands = vi.fn((value) => calls.push(value === strands ? 'strands' : 'wrong'))
    const ctrl = initOxdnaDisplay({ designRenderer, api, onSurfaceStrands })

    await ctrl.loadTrajectory('surface-job')

    expect(onSurfaceStrands).toHaveBeenCalledWith(strands)
    expect(calls).toEqual(['strands', 'positions'])
    ctrl.showFrame(0)
    expect(api.getOxdnaDisplay).toHaveBeenCalledTimes(1) // scrubbing never rebuilds/refetches caps
  })

  it('trajectory does not reuse a final protein pose when the frame has no protein data', async () => {
    const M = Array.from({ length: 16 }, (_, i) => i)
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const proteinRenderer = { applyOxdnaTransforms: vi.fn(), clearOxdnaTransforms: vi.fn() }
    const api = {
      getOxdnaTrajectory: vi.fn().mockResolvedValue({
        ready: true, n_frames: 1, keys: [['h0', 0, 'FORWARD']],
        frames: [[1, 2, 3, 1, 0, 0]], markers: [], stages: [],
      }),
      getOxdnaDisplay: vi.fn().mockResolvedValue({
        ready: true, proteins: [{ attachment_id: 'protein-1', transform: M }],
      }),
    }
    const ctrl = initOxdnaDisplay({ designRenderer, api, proteinRenderer })

    await ctrl.loadTrajectory('hybrid-job')

    expect(proteinRenderer.applyOxdnaTransforms).not.toHaveBeenCalledWith({ 'protein-1': M })
    expect(proteinRenderer.applyOxdnaTransforms).toHaveBeenLastCalledWith({})
    ctrl.showFrame(0)
    expect(api.getOxdnaDisplay).toHaveBeenCalledTimes(1)
  })

  it.each([false, true])('aborts an in-flight trajectory request even with preserveTrajectory=%s', async preserveTrajectory => {
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    let signal, release
    const api = { getOxdnaTrajectory: vi.fn((id, opts) => {
      signal = opts?.signal
      return new Promise(resolve => { release = () => resolve(null) })
    }) }
    const ctrl = initOxdnaDisplay({ designRenderer, api })
    const pending = ctrl.loadTrajectory('wrong-job')
    expect(signal.aborted).toBe(false)
    ctrl.cancelPendingLoad({ preserveTrajectory })
    expect(signal.aborted).toBe(true)
    release()
    await expect(pending).resolves.toMatchObject({ ok: false, reason: 'superseded' })
  })

  it('loadTrajectory reports not-ready when there are no frames', async () => {
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const api = { getOxdnaTrajectory: vi.fn().mockResolvedValue({ ready: false, reason: 'no trajectory yet' }) }
    const ctrl = initOxdnaDisplay({ designRenderer, api })
    const r = await ctrl.loadTrajectory('jobT')
    expect(r.ok).toBe(false)
    expect(ctrl.isActive()).toBe(false)
  })

  it('displayRmsf deforms to the average structure and recolours by RMSF', async () => {
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const api = { getOxdnaRmsf: vi.fn().mockResolvedValue({
      ready: true, n_frames: 12, min_rmsf: 0.1, max_rmsf: 0.9, mean_rmsf: 0.5,
      confidence: { n_frames: 12, rel_error: 0.2, preliminary: true }, production_running: true,
      positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 0.1 }],
    }) }
    const ctrl = initOxdnaDisplay({ designRenderer, api })
    const r = await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    expect(r.ok).toBe(true)
    expect(r.min).toBe(0.1)
    expect(r.max).toBe(0.9)
    expect(r.nFrames).toBe(12)                    // confidence passthrough
    expect(r.confidence.preliminary).toBe(true)
    expect(r.running).toBe(true)
    expect(designRenderer.applyFemPositions).toHaveBeenCalled()
    expect(designRenderer.applyScalarColors).toHaveBeenCalled()
    expect(ctrl.mode()).toBe('rmsf')
    // Switching to the relaxed display clears the scalar colours.
    api.getOxdnaDisplay = vi.fn().mockResolvedValue({ ready: true, stage_name: 's',
      positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0 }] })
    await ctrl.displayJob('jobF')
    expect(designRenderer.clearScalarColors).toHaveBeenCalled()
    expect(ctrl.mode()).toBe('relaxed')
  })

  it('displayRmsf keeps a hybrid protein at the job simulation pose', async () => {
    const M = Array.from({ length: 16 }, (_, i) => i + 1)
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const proteinRenderer = { applyOxdnaTransforms: vi.fn(), clearOxdnaTransforms: vi.fn() }
    const api = {
      getOxdnaRmsf: vi.fn().mockResolvedValue({
        ready: true, n_frames: 4, min_rmsf: 0.1, max_rmsf: 0.2,
        positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD',
          backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 0.1 }],
      }),
      getOxdnaDisplay: vi.fn().mockResolvedValue({
        ready: true, proteins: [{ attachment_id: 'protein-1', transform: M }],
      }),
    }
    const ctrl = initOxdnaDisplay({ designRenderer, api, proteinRenderer })

    await ctrl.displayRmsf('hybrid-job')

    expect(proteinRenderer.applyOxdnaTransforms).toHaveBeenCalledWith({ 'protein-1': M })
  })

  it('applies and restores a native-position photoproduct false-color view', () => {
    const designRenderer = {
      applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn(),
    }
    const ctrl = initOxdnaDisplay({ designRenderer, api: {} })
    const response = { ready: true, n_sampled_frames: 50, n_candidates: 3,
      base_likelihoods: [{ display_key: 'h0:4:FORWARD', relative_likelihood: 1,
        aggregate_propensity: 0.2 }] }
    const result = ctrl.displayPhotoproduct('jobP', response)
    expect(result).toMatchObject({ ok: true, n: 1, nPositive: 1, nFrames: 50 })
    expect(ctrl.mode()).toBe('photoproduct')
    expect(designRenderer.applyFemPositions).toHaveBeenCalledWith(null)
    expect(designRenderer.applyScalarColors).toHaveBeenCalled()
    const appliedColors = designRenderer.applyScalarColors.mock.calls.at(-1)[0]
    expect(appliedColors.get('h0:99:REVERSE')).toBe(colormapHex('magma', 0))
    expect(ctrl.coloringInfo()).toMatchObject({
      attribute: 'uv_geometric_opportunity', lo: 0, hi: 1,
    })
    ctrl.recolorPhotoproduct(0, .4, 'turbo')
    ctrl.reapplyForRepr()
    expect(ctrl.coloringInfo()).toMatchObject({ lo: 0, hi: .4, colormap: 'turbo' })
    expect(designRenderer.applyScalarColors.mock.calls.at(-1)[0].get('h0:4:FORWARD'))
      .toBe(colormapHex('turbo', 1))
    ctrl.stopAndRestore()
    expect(designRenderer.clearScalarColors).toHaveBeenCalled()
    expect(ctrl.isActive()).toBe(false)
  })

  it('still displays an all-zero photoproduct view when no base has a score', () => {
    const designRenderer = {
      applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn(),
    }
    const ctrl = initOxdnaDisplay({ designRenderer, api: {} })
    const result = ctrl.displayPhotoproduct('jobP', {
      ready: true, n_sampled_frames: 10, n_candidates: 0, base_likelihoods: [],
    })
    expect(result).toMatchObject({ ok: true, n: 0, nPositive: 0 })
    const appliedColors = designRenderer.applyScalarColors.mock.calls.at(-1)[0]
    expect(appliedColors.get('h0:4:FORWARD:0')).toBe(colormapHex('magma', 0))
  })

  it('flexibility map replaces surface-strand preview before applying mean positions', async () => {
    const calls = []
    const designRenderer = {
      applyFemPositions: vi.fn(() => calls.push('positions')),
      applyScalarColors: vi.fn(), clearScalarColors: vi.fn(),
    }
    const strands = [[[4, 5, 6], [5, 5, 6]]]
    const api = {
      getOxdnaRmsf: vi.fn().mockResolvedValue({
        ready: true, min_rmsf: 0, max_rmsf: 1,
        positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD',
          backbone_position: [1, 2, 3], nx: 1, ny: 0, nz: 0, rmsf: 0.2 }],
      }),
      getOxdnaDisplay: vi.fn().mockResolvedValue({ ready: true, surface_strands: strands }),
    }
    const onSurfaceStrands = vi.fn((value) => calls.push(value === strands ? 'strands' : 'wrong'))
    const ctrl = initOxdnaDisplay({ designRenderer, api, onSurfaceStrands })

    await ctrl.displayRmsf('surface-job')

    expect(onSurfaceStrands).toHaveBeenCalledWith(strands)
    expect(calls).toEqual(['strands', 'positions'])
    await ctrl.displayRmsf('surface-job')
    expect(api.getOxdnaDisplay).toHaveBeenCalledTimes(1) // cached with the RMSF payload
  })

  it('recolorRmsf re-applies colours from the cached payload with custom bounds, without moving positions', async () => {
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const api = { getOxdnaRmsf: vi.fn().mockResolvedValue({ ready: true, n_frames: 5, min_rmsf: 0.1, max_rmsf: 0.9, mean_rmsf: 0.5,
      positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 0.5 }] }) }
    const ctrl = initOxdnaDisplay({ designRenderer, api })
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    expect(designRenderer.applyFemPositions).toHaveBeenCalledTimes(1)
    designRenderer.applyScalarColors.mockClear()

    const ok = ctrl.recolorRmsf(0.1, 0.5)
    expect(ok).toBe(true)
    expect(designRenderer.applyScalarColors).toHaveBeenCalledTimes(1)
    expect(designRenderer.applyFemPositions).toHaveBeenCalledTimes(1)   // positions untouched
  })

  it('recolorRmsf is a no-op when the flexibility map is not the active overlay', () => {
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const ctrl = initOxdnaDisplay({ designRenderer, api: {} })
    expect(ctrl.recolorRmsf(0, 1)).toBe(false)
    expect(designRenderer.applyScalarColors).not.toHaveBeenCalled()
  })

  it('displayRmsf reports not-ready reason without touching the renderer', async () => {
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const api = { getOxdnaRmsf: vi.fn().mockResolvedValue({ ready: false, reason: 'waiting for production' }) }
    const ctrl = initOxdnaDisplay({ designRenderer, api })
    const r = await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    expect(r.ok).toBe(false)
    expect(r.reason).toBe('waiting for production')
    expect(designRenderer.applyScalarColors).not.toHaveBeenCalled()
  })
})

describe('repKind', () => {
  it('maps scene representations to the renderer that drives them', () => {
    expect(repKind('vdw')).toBe('atomistic')
    expect(repKind('ballstick')).toBe('atomistic')
    expect(repKind('surface')).toBe('surface')
    expect(repKind('full')).toBe('cg')
    expect(repKind('beads')).toBe('cg')
    expect(repKind('cylinders')).toBe('cg')
    expect(repKind(undefined)).toBe('cg')
  })
})

describe('initOxdnaDisplay heavy reps (atomistic / surface)', () => {
  function makeHeavyDeps(repr = 'ballstick') {
    const state = { repr }
    const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const atom = { getMode: () => (state.repr === 'vdw' ? 'vdw' : 'ballstick'), applyPositionLerp: vi.fn(), update: vi.fn(),
                   applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
    const surf = { getMode: () => (state.repr === 'surface' ? 'on' : 'off'), applyPositionLerp: vi.fn(),
                   applyScalarVertexColors: vi.fn(), applyDeformedFrame: vi.fn() }
    const onHeavyApplied = vi.fn(), setDesignVisible = vi.fn()
    const onRestoreDesignHeavy = vi.fn()
    const onHeavyStatus = vi.fn()
    const onRmsfProgress = vi.fn()
    const api = {
      getOxdnaDisplay: vi.fn().mockResolvedValue({ ready: true, stage_name: 's',
        positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0 }] }),
      getOxdnaDisplayAtomistic: vi.fn().mockResolvedValue({ ready: true, atomistic: [1, 2, 3, 4, 5, 6], topology_hash: 'jobtopo', n_atoms: 2 }),
      getOxdnaAtomisticModel: vi.fn().mockResolvedValue({ topology_hash: 'jobtopo',
        atoms: [{ serial: 0, element: 'C', strand_id: 's', residue: 'DT' }, { serial: 1, element: 'O', strand_id: 's', residue: 'DT' }], bonds: [[0, 1]] }),
      getOxdnaDisplaySurface:   vi.fn().mockResolvedValue({ ready: true, surface: { vertices: [0, 0, 0, 1, 1, 1], faces: [0, 1, 2] } }),
      getOxdnaRmsf: vi.fn().mockResolvedValue({ ready: true, n_frames: 5, min_rmsf: 0.1, max_rmsf: 0.9, mean_rmsf: 0.5,
        positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0, rmsf: 0.5 }] }),
      getOxdnaRmsfAtomistic: vi.fn().mockResolvedValue({ ready: true, atomistic: [7, 8, 9] }),
      getOxdnaRmsfSurface: vi.fn().mockResolvedValue({ ready: true, surface: { vertices: [0, 0, 0, 1, 1, 1, 2, 2, 2], faces: [0, 1, 2], vertex_rmsf: [0.1, 0.5, 0.9] } }),
      getOxdnaTrajectory: vi.fn().mockResolvedValue({ ready: true, n_frames: 5, keys: [['h0', 0, 'FORWARD']],
        frames: [[0, 0, 0, 1, 0, 0], [1, 0, 0, 1, 0, 0], [2, 0, 0, 1, 0, 0], [3, 0, 0, 1, 0, 0], [4, 0, 0, 1, 0, 0]] }),
      getOxdnaFramesAtomistic: vi.fn().mockImplementation((id, idxs) =>
        Promise.resolve(Object.fromEntries(idxs.map((i) => [String(i), [i, i, i]])))),
      getOxdnaFramesSurface: vi.fn().mockImplementation((id, idxs) =>
        Promise.resolve(Object.fromEntries(idxs.map((i) => [String(i), { vertices: [i, i, i], faces: [0, 1, 2] }])))),
    }
    const ctrl = initOxdnaDisplay({
      designRenderer, api, atom, surf, onHeavyApplied, setDesignVisible, onRestoreDesignHeavy, onHeavyStatus, onRmsfProgress,
      getAtomisticRenderer: () => atom, getSurfaceRenderer: () => surf,
      getCurrentRepr: () => state.repr,
      getSurfaceParams: () => state.surface ?? {},
    })
    return { ctrl, api, atom, surf, designRenderer, onHeavyApplied, setDesignVisible, onRestoreDesignHeavy, onHeavyStatus, onRmsfProgress, state }
  }

  it('replaces the skinned mesh with a fresh NAMD surface for each exported subframe', async () => {
    const {ctrl,api,surf} = makeHeavyDeps('surface')
    api.exactSurfaceSamples = true
    await ctrl.loadTrajectory('job', true, 'lineage', 100)
    const mesh = {vertices:[9,8,7,6,5,4],faces:[0,1,0]}
    api.getOxdnaFramesSurface.mockResolvedValue({'1':mesh})
    surf.applyPositionLerp.mockClear()
    await ctrl.showInterpolatedSurfaceForExport(1,2,.25,{before:0,after:3})
    expect(api.getOxdnaFramesSurface).toHaveBeenLastCalledWith('job',[1],{
      stride:100,sample:{to:2,t:.25,before:0,after:3}},true,'lineage')
    expect(surf.applyPositionLerp).toHaveBeenLastCalledWith(mesh,mesh,0)
    let complete
    api.getOxdnaFramesSurface.mockImplementationOnce(()=>new Promise(resolve=>{complete=resolve}))
    const obsolete = ctrl.showInterpolatedSurfaceForExport(1,2,.5,{before:0,after:3})
    await ctrl.showInterpolatedSurfaceForExport(1,2,.75,{before:0,after:3})
    surf.applyPositionLerp.mockClear()
    complete({'1':mesh})
    expect(await obsolete).toBe(false)
    expect(surf.applyPositionLerp).not.toHaveBeenCalled()
  })

  it('prepares only one surface for smooth playback instead of the entire mesh trajectory', async () => {
    const {ctrl,api} = makeHeavyDeps('surface')
    await ctrl.loadTrajectory('job')
    await ctrl.reapplyForRepr({exact:true})
    api.getOxdnaFramesSurface.mockClear()
    const prepared=await ctrl.prebuildHeavy(null,{smoothSurface:true})
    expect(prepared).toEqual({ok:true,n:1})
    expect(api.getOxdnaFramesSurface).not.toHaveBeenCalled()
    await ctrl.prebuildHeavy(null,{smoothSurface:false})
    ctrl.setPlaying(true)
    ctrl.showFrame(2)
    await ctrl.reapplyForRepr()
    ctrl.setPlaying(false)
    expect(api.getOxdnaFramesSurface).toHaveBeenCalled()
  })

  it('animates only the selected surface, retains its topology, and restores exact paused frames', async () => {
    const {ctrl,surf,api,onHeavyApplied,setDesignVisible,state} = makeHeavyDeps('surface')
    await ctrl.loadTrajectory('job')
    await ctrl.reapplyForRepr({exact:true})
    expect(await ctrl.ensureInterpolationFrames(0,1)).toBe(true)
    ctrl.setPlaying(true)
    const requests = api.getOxdnaFramesSurface.mock.calls.length
    ctrl.showInterpolatedFrame(0,1,.5)
    expect(ctrl.emTrajectory().transition).toMatchObject({from:0,to:1,t:.5})
    expect(ctrl.emTrajectory().transition.frame[0]).toBeCloseTo(.5)
    expect(surf.applyDeformedFrame).toHaveBeenCalled()
    expect(surf.applyDeformedFrame.mock.lastCall[1][0]).toBeCloseTo(.5)
    expect(onHeavyApplied.mock.invocationCallOrder.at(-1)).toBeGreaterThan(setDesignVisible.mock.invocationCallOrder.at(-1))
    ctrl.showFrame(1)
    expect(ctrl.emTrajectory().transition).toBeNull()
    await ctrl.ensureInterpolationFrames(1,2)
    ctrl.showInterpolatedFrame(1,2,.5)
    expect(surf.applyDeformedFrame.mock.lastCall[1][0]).toBeCloseTo(1.5)
    expect(api.getOxdnaFramesSurface.mock.calls.length).toBe(requests)
    ctrl.setPlaying(false)
    await ctrl.reapplyForRepr({exact:true})
    expect(surf.applyPositionLerp.mock.lastCall[0].vertices).toEqual([1,1,1])
    state.surface = {detail:'chimerax'}
    await ctrl.reapplyForRepr({exact:true})
    expect(await ctrl.ensureInterpolationFrames(1,2)).toBe(true)
    expect(api.getOxdnaFramesSurface.mock.lastCall[2].detail).toBe('chimerax')
  })

  it('uses the averaged atom model without a second topology request and finishes after drawing', async () => {
    const { ctrl, api, atom, onRmsfProgress } = makeHeavyDeps('vdw')
    const model = await api.getOxdnaAtomisticModel()
    api.getOxdnaAtomisticModel.mockClear()
    api.getOxdnaRmsfAtomistic.mockResolvedValue({ ready: true, atomistic: [7, 8, 9], model })
    onRmsfProgress.mockImplementation(state => {
      if (state.complete) expect(atom.applyPositionLerp).toHaveBeenCalled()
    })
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    expect(api.getOxdnaAtomisticModel).not.toHaveBeenCalled()
    expect(onRmsfProgress).toHaveBeenLastCalledWith(expect.objectContaining({ complete: true, jobId: 'jobF' }))
  })

  it('reports representation-switch progress and ignores completion after flex is switched off', async () => {
    const { ctrl, api, atom, state, onRmsfProgress } = makeHeavyDeps('full')
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    let finish
    let options
    api.getOxdnaRmsfAtomistic.mockImplementation((_id, opts) => {
      options = opts
      return new Promise(resolve => { finish = resolve })
    })
    state.repr = 'vdw'
    const pending = ctrl.reapplyForRepr()
    await Promise.resolve()
    options.onProgress({ phase: 'atomistic_average', done: 30, total: 150 })
    expect(onRmsfProgress).toHaveBeenLastCalledWith(expect.objectContaining({ done: 30, total: 150 }))
    ctrl.stopAndRestore()
    expect(options.signal.aborted).toBe(true)
    onRmsfProgress.mockClear()
    finish({ ready: true, atomistic: [7, 8, 9] })
    await pending
    expect(onRmsfProgress).not.toHaveBeenCalled()
    expect(atom.applyPositionLerp).not.toHaveBeenCalled()
  })

  it('relaxed display REBUILDS the renderer from the job topology, then overlays atoms', async () => {
    const { ctrl, api, atom } = makeHeavyDeps('ballstick')
    await ctrl.displayJob('job1')
    await tick()
    expect(api.getOxdnaDisplayAtomistic).toHaveBeenCalledWith('job1', true)
    // The renderer is rebuilt from the JOB's own atoms/bonds (not the loaded design),
    // so the serial-indexed relaxed positions land on the right atoms (no scramble).
    expect(api.getOxdnaAtomisticModel).toHaveBeenCalledWith('job1')
    expect(atom.update).toHaveBeenCalledWith({
      atoms: [{ serial: 0, element: 'C', strand_id: 's', residue: 'DT' }, { serial: 1, element: 'O', strand_id: 's', residue: 'DT' }],
      bonds: [[0, 1]],
    })
    expect(atom.applyPositionLerp).toHaveBeenCalledWith([1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6], 0, null, [], null)
  })

  it('passes compact recorded frames directly to capable renderers and keeps the expansion fallback', async () => {
    for (const direct of [true, false]) {
      const { ctrl, api, atom } = makeHeavyDeps('ballstick')
      const frame = { dense: new Float64Array([1, 2, 3, 4, 5, 6]),
        serialMap: new Uint32Array([0, 1]), length: 6, byteLength: 48 }
      api.getOxdnaDisplayAtomistic.mockResolvedValue({ ready: true, atomistic: frame })
      atom.applyCompactFrame = vi.fn(() => direct)
      await ctrl.displayJob('compact-job')
      await tick()
      expect(atom.applyCompactFrame).toHaveBeenCalledWith(frame)
      expect(atom.update.mock.invocationCallOrder[0]).toBeLessThan(atom.applyCompactFrame.mock.invocationCallOrder[0])
      if (direct) expect(atom.applyPositionLerp).not.toHaveBeenCalled()
      else expect(atom.applyPositionLerp).toHaveBeenCalledWith(frame.dense, frame.dense, 0, null, [], null)
      ctrl.stopAndRestore()
    }
  })

  it('opts NAMD trajectory topology into compact spheres without changing the cached model', async () => {
    const { ctrl, api, atom } = makeHeavyDeps('vdw')
    api.trajectoryImpostors = true
    await ctrl.loadTrajectory('jobT')
    await tick()
    expect(atom.update.mock.calls.at(-1)[0].sphereImpostors).toBe(true)
    ctrl.stopAndRestore()
    await ctrl.displayJob('jobT')
    await tick()
    expect(atom.update.mock.calls.at(-1)[0].sphereImpostors).toBeUndefined()
  })

  it('relaxed display uses the FAST stamp path when the bundle endpoint exists', async () => {
    const { ctrl, api, atom } = makeHeavyDeps('ballstick')
    // Combined bundle: renderer topology (atoms+bonds) + stamp descriptor in one fetch.
    // 2 rigid atoms under one identity-framed nucleotide.
    api.getOxdnaAtomisticDisplayBundle = vi.fn().mockResolvedValue({
      topology_hash: 'jobtopo', n_nuc: 1, n_atoms: 2,
      atoms: [{ serial: 0, element: 'C', strand_id: 's', residue: 'DT' }, { serial: 1, element: 'O', strand_id: 's', residue: 'DT' }],
      bonds: [[0, 1]],
      atom_nuc: [0, 0], atom_local: [1, 0, 0, 0, 1, 0], nonrigid_serials: [],
    })
    api.getOxdnaDisplayAtomisticFrames = vi.fn().mockResolvedValue({
      ready: true, topology_hash: 'jobtopo', n_nuc: 1,
      frames: [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1], nonrigid_xyz: [],
    })
    await ctrl.displayJob('job1')
    await tick()
    // Fast path: bundle + frames fetched; the SLOW full-flat + separate model NOT called.
    expect(api.getOxdnaAtomisticDisplayBundle).toHaveBeenCalledWith('job1', { bonds: true })
    expect(api.getOxdnaDisplayAtomisticFrames).toHaveBeenCalledWith('job1', true)
    expect(api.getOxdnaDisplayAtomistic).not.toHaveBeenCalled()
    expect(api.getOxdnaAtomisticModel).not.toHaveBeenCalled()
    // Expanded client-side: atom0 = origin+R·(1,0,0)=(1,0,0), atom1 = (0,1,0).
    const arg = atom.applyPositionLerp.mock.calls.at(-1)[0]
    expect(Array.from(arg)).toEqual([1, 0, 0, 0, 1, 0])
  })

  // VDW draws spheres only — the ~370k-pair bond list is pure wire + JSON.parse cost there.
  function _bundleStub() {
    return vi.fn().mockImplementation((id, { bonds = true } = {}) => Promise.resolve({
      topology_hash: 'jobtopo', n_nuc: 1, n_atoms: 2,
      atoms: [{ serial: 0, element: 'C', strand_id: 's', residue: 'DT' }, { serial: 1, element: 'O', strand_id: 's', residue: 'DT' }],
      ...(bonds ? { bonds: [[0, 1]] } : {}),
      atom_nuc: [0, 0], atom_local: [1, 0, 0, 0, 1, 0], nonrigid_serials: [],
    }))
  }
  function _framesStub() {
    return vi.fn().mockResolvedValue({ ready: true, topology_hash: 'jobtopo', n_nuc: 1,
      frames: [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1], nonrigid_xyz: [] })
  }

  it('VDW fetches the bundle WITHOUT bonds (and paints bond-less topology)', async () => {
    const { ctrl, api, atom } = makeHeavyDeps('vdw')
    api.getOxdnaAtomisticDisplayBundle = _bundleStub()
    api.getOxdnaDisplayAtomisticFrames = _framesStub()
    await ctrl.displayJob('job1')
    await tick()
    // The blocking fetch on the critical path asks for no bonds.
    expect(api.getOxdnaAtomisticDisplayBundle).toHaveBeenCalledWith('job1', { bonds: false })
    expect(atom.update).toHaveBeenCalledWith(expect.objectContaining({ bonds: [] }))
    expect(Array.from(atom.applyPositionLerp.mock.calls.at(-1)[0])).toEqual([1, 0, 0, 0, 1, 0])
  })

  it('VDW warms the bonds in the background so a later ball-and-stick flip repaints them', async () => {
    const { ctrl, api, atom, state } = makeHeavyDeps('vdw')
    api.getOxdnaAtomisticDisplayBundle = _bundleStub()
    api.getOxdnaDisplayAtomisticFrames = _framesStub()
    await ctrl.displayJob('job1')
    await tick(); await tick()
    // Background upgrade fetched the bonds without touching the (VDW) renderer.
    expect(api.getOxdnaAtomisticDisplayBundle).toHaveBeenCalledWith('job1', { bonds: true })
    expect(atom.update).toHaveBeenCalledTimes(1)
    expect(atom.update.mock.calls[0][0].bonds).toEqual([])

    // Flip to ball-and-stick: repaints from the warmed model — no second bundle fetch.
    api.getOxdnaAtomisticDisplayBundle.mockClear()
    state.repr = 'ballstick'
    await ctrl.reapplyForRepr()
    await tick()
    expect(api.getOxdnaAtomisticDisplayBundle).not.toHaveBeenCalled()
    expect(atom.update).toHaveBeenCalledTimes(2)
    expect(atom.update.mock.calls[1][0].bonds).toEqual([[0, 1]])
  })

  it('does NOT paint the renderer at native positions before the relaxed frame arrives (no flash)', async () => {
    const { ctrl, api, atom } = makeHeavyDeps('ballstick')
    // Fast bundle path, but hold the relaxed FRAMES pending so we can observe the window
    // that used to show native atoms (ar.update ran, then this fetch was awaited).
    let resolveFrames
    const framesP = new Promise((res) => { resolveFrames = res })
    api.getOxdnaAtomisticDisplayBundle = vi.fn().mockResolvedValue({
      topology_hash: 'jobtopo', n_nuc: 1, n_atoms: 2,
      atoms: [{ serial: 0, element: 'C', strand_id: 's', residue: 'DT' }, { serial: 1, element: 'O', strand_id: 's', residue: 'DT' }],
      bonds: [[0, 1]],
      atom_nuc: [0, 0], atom_local: [1, 0, 0, 0, 1, 0], nonrigid_serials: [],
    })
    api.getOxdnaDisplayAtomisticFrames = vi.fn().mockReturnValue(framesP)

    const p = ctrl.displayJob('job1')
    await tick(); await tick()   // bundle resolves; frames still pending
    // The renderer must NOT have been rebuilt (painted at native) while frames are pending.
    expect(atom.update).not.toHaveBeenCalled()
    expect(atom.applyPositionLerp).not.toHaveBeenCalled()

    resolveFrames({ ready: true, topology_hash: 'jobtopo', n_nuc: 1,
      frames: [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1], nonrigid_xyz: [] })
    await p; await tick()
    // Painted AND relaxed together: update once, immediately followed by the position apply.
    expect(atom.update).toHaveBeenCalledTimes(1)
    expect(atom.applyPositionLerp).toHaveBeenCalledTimes(1)
  })

  it('re-applies the relaxed CG overlay when a CG rep is restored (re-pins __xb__/__ext_)', async () => {
    const { ctrl, designRenderer } = makeHeavyDeps('full')   // CG target rep
    await ctrl.displayJob('job1'); await tick()
    const updates = designRenderer.applyFemPositions.mock.calls.at(-1)[0]
    expect(updates?.length).toBeTruthy()
    designRenderer.applyFemPositions.mockClear()
    // Switching back to a CG rep fires reapplyForRepr — it must re-apply the last relaxed
    // overlay so extra-base / extension beads aren't left stranded at native by the
    // arc-layout pass that runs on setCGVisible.
    ctrl.reapplyForRepr()
    expect(designRenderer.applyFemPositions).toHaveBeenCalledWith(updates)
  })

  it('rebuilds the job topology only ONCE per job (cached across frames)', async () => {
    const { ctrl, api } = makeHeavyDeps('ballstick')
    await ctrl.displayJob('job1'); await tick()
    await ctrl.displayJob('job1'); await tick()      // same job again
    expect(api.getOxdnaAtomisticModel).toHaveBeenCalledTimes(1)
  })

  it('relaxed display in surface rep pushes a reconstructed mesh', async () => {
    const { ctrl, api, surf } = makeHeavyDeps('surface')
    await ctrl.displayJob('job1')
    await tick()
    expect(api.getOxdnaDisplaySurface).toHaveBeenCalledWith('job1', true, expect.anything())
    const data = { vertices: [0, 0, 0, 1, 1, 1], faces: [0, 1, 2] }
    expect(surf.applyPositionLerp).toHaveBeenCalledWith(data, data, 0)
  })

  it('flexibility map drives the atomistic rep AND recolours atoms by RMSF', async () => {
    const { ctrl, api, atom } = makeHeavyDeps('vdw')
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    await tick()
    expect(api.getOxdnaRmsfAtomistic).toHaveBeenCalledWith('jobF', expect.objectContaining({ align: true, onProgress: expect.any(Function), signal: expect.any(AbortSignal) }))
    expect(atom.applyPositionLerp).toHaveBeenCalledWith([7, 8, 9], [7, 8, 9], 0, null, [], null)
    // Atoms get the SAME viridis ramp as the beads: a colorByKey keyed by helix:bp:dir.
    expect(atom.applyScalarColors).toHaveBeenCalled()
    const cmap = atom.applyScalarColors.mock.calls.at(-1)[0]
    expect(cmap).toHaveProperty('h0:0:FORWARD')
  })

  it('reuses prepared nanopore averages and topology across every representation without fetching', async () => {
    const { ctrl, api, atom, surf, state, designRenderer } = makeHeavyDeps('full')
    const response = await api.getOxdnaRmsf('jobF')
    const representations = {
      atomistic_model: await api.getOxdnaAtomisticModel('jobF'),
      atomistic_average: await api.getOxdnaRmsfAtomistic('jobF'),
      surface_average: await api.getOxdnaRmsfSurface('jobF'),
    }
    for (const fn of Object.values(api)) fn.mockClear?.()
    await ctrl.displayRmsf('jobF', { response, representations, awaitHeavy: true })
    for (const repr of ['vdw', 'surface', 'ballstick', 'full', 'surface']) {
      state.repr = repr
      await ctrl.reapplyForRepr({ strict: true })
    }
    expect(api.getOxdnaRmsf).not.toHaveBeenCalled()
    expect(api.getOxdnaAtomisticModel).not.toHaveBeenCalled()
    expect(api.getOxdnaRmsfAtomistic).not.toHaveBeenCalled()
    expect(api.getOxdnaRmsfSurface).not.toHaveBeenCalled()
    expect(atom.applyPositionLerp).toHaveBeenCalledTimes(2)
    expect(surf.applyPositionLerp).toHaveBeenCalledTimes(2)
    expect(designRenderer.applyFemPositions).toHaveBeenCalled()
    ctrl.stopAndRestore()
    expect(ctrl.isActive()).toBe(false)
  })

  it('primes dormant atoms with the mean before the first nanopore representation switch', async () => {
    const { ctrl, api, atom, state, onRestoreDesignHeavy } = makeHeavyDeps('full')
    atom.getMode = () => state.repr === 'full' ? 'off' : 'vdw'
    const response = await api.getOxdnaRmsf('jobF')
    const representations = { atomistic_model: await api.getOxdnaAtomisticModel('jobF'),
      atomistic_average: await api.getOxdnaRmsfAtomistic('jobF') }
    await ctrl.displayRmsf('jobF', { response, representations, awaitHeavy: true })
    expect(atom.update).toHaveBeenCalledOnce()
    expect(atom.applyPositionLerp).not.toHaveBeenCalled()
    state.repr = 'vdw'
    await ctrl.reapplyForRepr({ strict: true })
    expect(atom.update).toHaveBeenCalledOnce()
    expect(atom.applyPositionLerp).toHaveBeenCalledOnce()
    ctrl.stopAndRestore()
    expect(onRestoreDesignHeavy).toHaveBeenCalledOnce()
  })

  it('flexibility map colours the surface mesh by per-vertex RMSF (scalar, not strand)', async () => {
    const { ctrl, api, surf } = makeHeavyDeps('surface')
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    await tick()
    expect(api.getOxdnaRmsfSurface).toHaveBeenCalledWith('jobF', {}, expect.objectContaining({ align: true, onProgress: expect.any(Function), signal: expect.any(AbortSignal) }))
    const pushed = surf.applyPositionLerp.mock.calls.at(-1)[0]
    expect(pushed.scalar).toBe(true)                          // forces viridis through any colour mode
    expect(pushed.vertex_colors).toBeInstanceOf(Float32Array)
    expect(pushed.vertex_colors.length).toBe(3 * 3)           // 3 verts × RGB
  })

  it('stopAndRestore clears active/mode BEFORE restoring the design heavy rep (so the restore does not re-defer → rep persists, no revert to CG)', async () => {
    const seen = {}
    const surf = { getMode: () => 'on', applyPositionLerp: vi.fn() }
    const atom = { getMode: () => 'off', clearScalarColors: vi.fn() }
    const designRenderer = { applyFemPositions: vi.fn(), clearScalarColors: vi.fn() }
    const api = {
      getOxdnaDisplay: vi.fn().mockResolvedValue({ ready: true, stage_name: 's',
        positions: [{ helix_id: 'h0', bp_index: 0, direction: 'FORWARD', backbone_position: [0, 0, 0], nx: 1, ny: 0, nz: 0 }] }),
      getOxdnaDisplaySurface: vi.fn().mockResolvedValue(
        { ready: true, surface: { vertices: [0, 0, 0, 1, 1, 1], faces: [0, 1, 2] } }),
    }
    // The restore callback captures the controller's active/mode state at restore time —
    // drivesHeavy() (which decides whether applySurfaceMode DEFERS) reads exactly these.
    const ctrl = initOxdnaDisplay({
      designRenderer, api,
      getAtomisticRenderer: () => atom, getSurfaceRenderer: () => surf,
      getCurrentRepr: () => 'surface',
      onRestoreDesignHeavy: () => { seen.active = ctrl.isActive(); seen.mode = ctrl.mode() },
    })
    await ctrl.displayJob('job1'); await tick()
    ctrl.stopAndRestore()
    expect(seen.active).toBe(false)   // overlay already inactive → drivesHeavy() false → no defer
    expect(seen.mode).toBe(null)
  })

  it('document reset releases trajectory state without rebuilding the outgoing model', async () => {
    const { ctrl, designRenderer, onRestoreDesignHeavy } = makeHeavyDeps('full')
    await ctrl.loadTrajectory('job1')
    designRenderer.applyFemPositions.mockClear()
    onRestoreDesignHeavy.mockClear()
    ctrl.discardForDocumentReset()
    expect(ctrl.isActive()).toBe(false)
    expect(ctrl.mode()).toBe(null)
    expect(ctrl.trajectoryPreparationState().atom).toBe(null)
    expect(ctrl.trajectoryPreparationState().surface).toBe(null)
    expect(designRenderer.applyFemPositions).not.toHaveBeenCalled()
    expect(onRestoreDesignHeavy).not.toHaveBeenCalled()
    ctrl.showFrame(0)
    expect(designRenderer.applyFemPositions).not.toHaveBeenCalled()
  })

  it('document reset rejects a late reconstruction without restoring the old model', async () => {
    const { ctrl, api, atom, onRestoreDesignHeavy } = makeHeavyDeps('ballstick')
    await ctrl.displayJob('job1')
    await tick()
    let release
    api.getOxdnaDisplayAtomistic = vi.fn().mockReturnValue(new Promise(resolve => {
      release = () => resolve({ ready: true, atomistic: [9, 9, 9] })
    }))
    ctrl.reapplyForRepr()
    atom.applyPositionLerp.mockClear()
    onRestoreDesignHeavy.mockClear()
    ctrl.discardForDocumentReset()
    release()
    await tick()
    expect(atom.applyPositionLerp).not.toHaveBeenCalled()
    expect(onRestoreDesignHeavy).not.toHaveBeenCalled()
    expect(ctrl.isActive()).toBe(false)
  })

  it('flex map is cached across toggle-off → re-toggle is instant (no re-fetch)', async () => {
    const { ctrl, api } = makeHeavyDeps('full')   // CG so no heavy rebuild noise
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    await tick()
    expect(api.getOxdnaRmsf).toHaveBeenCalledTimes(1)
    ctrl.stopAndRestore()                          // user toggles the flex map OFF
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })                 // …then ON again
    await tick()
    expect(api.getOxdnaRmsf).toHaveBeenCalledTimes(1)   // served from cache — NOT recomputed
    // refresh() forces a re-fetch (production may have advanced).
    await ctrl.refresh()
    expect(api.getOxdnaRmsf).toHaveBeenCalledTimes(2)
  })

  it('recolorRmsf re-applies the new scale to the active atomistic overlay (no re-fetch)', async () => {
    const { ctrl, api, atom } = makeHeavyDeps('vdw')
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    await tick()
    api.getOxdnaRmsfAtomistic.mockClear()
    atom.applyScalarColors.mockClear()
    expect(ctrl.recolorRmsf(0.2, 0.6)).toBe(true)
    expect(atom.applyScalarColors).toHaveBeenCalled()        // recoloured in place…
    expect(api.getOxdnaRmsfAtomistic).not.toHaveBeenCalled() // …without re-fetching positions
  })

  it('recolorRmsf recolours the active surface overlay from cached per-vertex RMSF', async () => {
    const { ctrl, surf } = makeHeavyDeps('surface')
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    await tick()
    expect(ctrl.recolorRmsf(0.2, 0.6)).toBe(true)
    expect(surf.applyScalarVertexColors).toHaveBeenCalled()
    expect(surf.applyScalarVertexColors.mock.calls.at(-1)[0]).toBeInstanceOf(Float32Array)
  })

  it('leaving the flex map clears the atomistic scalar overlay (no stale RMSF on the design)', async () => {
    const { ctrl, atom } = makeHeavyDeps('vdw')
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    await tick()
    ctrl.stopAndRestore()
    expect(atom.clearScalarColors).toHaveBeenCalled()
  })

  it('flexibility-map heavy reconstruction reports build status (true→false), so the panel can show a spinner', async () => {
    const { ctrl, onHeavyStatus } = makeHeavyDeps('vdw')
    await ctrl.displayRmsf('jobF', { awaitHeavy: true })
    await tick()
    const flags = onHeavyStatus.mock.calls.map((c) => c[0].building)
    expect(flags).toContain(true)                        // announced while rebuilding the avg structure
    expect(flags[flags.length - 1]).toBe(false)          // cleared when done (no frozen panel)
    expect(onHeavyStatus.mock.calls.some((c) => c[0].mode === 'rmsf')).toBe(true)
  })

  it('keys trajectory meshes and preparation by surface quality, including exact seeks', async () => {
    const { ctrl, api, surf, state } = makeHeavyDeps('surface')
    state.surface = { detail: 'coarse', probe_radius: .06 }
    await ctrl.loadTrajectory('jobT'); await tick()
    expect(api.getOxdnaFramesSurface.mock.calls.at(-1)[2]).toMatchObject(state.surface)
    const quickKey = ctrl.trajectoryPreparationKey()
    api.getOxdnaFramesSurface.mockClear()
    state.surface = { detail: 'chimerax', probe_radius: .12 }
    await ctrl.reapplyForRepr()
    expect(ctrl.trajectoryPreparationKey()).not.toBe(quickKey)
    expect(api.getOxdnaFramesSurface).toHaveBeenCalledTimes(1)
    expect(api.getOxdnaFramesSurface.mock.calls[0][2]).toMatchObject(state.surface)
    api.getOxdnaFramesSurface.mockClear()
    await ctrl.reapplyForRepr()
    expect(api.getOxdnaFramesSurface).not.toHaveBeenCalled()
    state.surface = { detail: 'coarse', probe_radius: .06 }
    await ctrl.reapplyForRepr({ exact: true })
    expect(api.getOxdnaFramesSurface.mock.calls[0][2]).toMatchObject(state.surface)
    expect(surf.applyPositionLerp).toHaveBeenCalled()
  })

  it('coarse trajectory fetches grid cells LAZILY (one frame per visit), never a big upfront batch, and caches revisits', async () => {
    const { ctrl, api, atom } = makeHeavyDeps('ballstick')
    await ctrl.loadTrajectory('jobT')           // showFrame(0) → fetch ONLY the nearest grid cell
    await tick()
    expect(api.getOxdnaFramesAtomistic).toHaveBeenCalledTimes(1)
    expect(api.getOxdnaFramesAtomistic.mock.calls[0][1]).toEqual([0])   // one frame — NOT a 40-frame bake
    api.getOxdnaFramesAtomistic.mockClear()
    ctrl.showFrame(3)                            // a new grid cell → one more single-frame fetch
    await tick()
    expect(api.getOxdnaFramesAtomistic).toHaveBeenCalledTimes(1)
    expect(api.getOxdnaFramesAtomistic.mock.calls[0][1]).toEqual([3])
    api.getOxdnaFramesAtomistic.mockClear()
    ctrl.showFrame(0)                            // revisit a cached cell → NO refetch
    await tick()
    expect(api.getOxdnaFramesAtomistic).not.toHaveBeenCalled()
    expect(atom.applyPositionLerp).toHaveBeenCalled()
  })

  it('reports heavy-status (building true→false) around an uncached coarse rebuild, and false on stop', async () => {
    const { ctrl, onHeavyStatus } = makeHeavyDeps('ballstick')
    await ctrl.loadTrajectory('jobT')           // showFrame(0) → uncached cell → building true then false
    await tick()
    const flags = onHeavyStatus.mock.calls.map((c) => c[0].building)
    expect(flags).toContain(true)
    expect(flags[flags.length - 1]).toBe(false)   // cleared when the rebuild finished
    onHeavyStatus.mockClear()
    ctrl.stopAndRestore()                        // toggle-off mid-anything always clears the spinner
    expect(onHeavyStatus).toHaveBeenCalledWith({ building: false, kind: null, mode: expect.anything() })
  })

  it('fine granularity reconstructs the EXACT scrubbed frame on demand', async () => {
    const { ctrl, api } = makeHeavyDeps('ballstick')
    ctrl.setGranularity('fine')
    await ctrl.loadTrajectory('jobT')
    await tick()
    api.getOxdnaFramesAtomistic.mockClear()
    ctrl.showFrame(2)
    await tick()
    // Args 4 and 5 are the loaded trajectory's composite scope and frame interval — a
    // heavy per-frame fetch MUST repeat both, or the index addresses a frame from a
    // different downsample. oxDNA has no interval (that control is MD's), so it stays
    // undefined here and the oxDNA client ignores it.
    expect(api.getOxdnaFramesAtomistic).toHaveBeenCalledWith('jobT', [2], true, 'lineage', undefined)
  })

  it.each(['ballstick', 'surface'])('fine %s scrubbing reuses prepared exact frames across granularity switches', async (repr) => {
    const { ctrl, api, atom, surf, onHeavyStatus } = makeHeavyDeps(repr)
    await ctrl.loadTrajectory('jobT')
    await tick()
    await ctrl.prebuildHeavy()
    api.getOxdnaFramesAtomistic.mockClear()
    api.getOxdnaFramesSurface.mockClear()
    onHeavyStatus.mockClear()
    ctrl.setGranularity('fine')
    for (const i of [2, 4, 2]) { ctrl.showFrame(i); await tick() }
    expect(api.getOxdnaFramesAtomistic).not.toHaveBeenCalled()
    expect(api.getOxdnaFramesSurface).not.toHaveBeenCalled()
    expect(onHeavyStatus.mock.calls.some(([s]) => s.building)).toBe(false)
    const frame = (repr === 'surface' ? surf : atom).applyPositionLerp.mock.calls.at(-1)[0]
    expect(Array.from(frame.vertices ?? frame)).toEqual([2, 2, 2])
    ctrl.setGranularity('coarse')
    await tick()
    expect(api.getOxdnaFramesAtomistic).not.toHaveBeenCalled()
    expect(api.getOxdnaFramesSurface).not.toHaveBeenCalled()
  })

  it('stopAndRestore rebuilds the design heavy reps; a late reconstruction does not re-apply', async () => {
    const { ctrl, api, atom, onRestoreDesignHeavy } = makeHeavyDeps('ballstick')
    await ctrl.displayJob('job1')       // heavy overlay applied
    await tick()
    expect(atom.applyPositionLerp).toHaveBeenCalledTimes(1)
    // A re-apply (e.g. rep change) is now in flight when the user toggles off.
    let release
    api.getOxdnaDisplayAtomistic = vi.fn().mockReturnValue(
      new Promise((res) => { release = () => res({ ready: true, atomistic: [9, 9, 9] }) }))
    ctrl.reapplyForRepr()               // pending reconstruction
    atom.applyPositionLerp.mockClear()
    ctrl.stopAndRestore()               // toggle off mid-reconstruction
    expect(onRestoreDesignHeavy).toHaveBeenCalledTimes(1)   // overlay → design rebuilt
    expect(ctrl.isActive()).toBe(false)
    release()                           // late reconstruction resolves…
    await tick()
    expect(atom.applyPositionLerp).not.toHaveBeenCalled()   // …but is discarded (superseded)
  })

  it('prebuildHeavy builds every coarse grid cell once (for smooth playback), reporting progress', async () => {
    const { ctrl, api } = makeHeavyDeps('ballstick')
    await ctrl.loadTrajectory('jobT')           // showFrame(0) caches grid cell 0
    await tick()
    api.getOxdnaFramesAtomistic.mockClear()
    const progress = []
    const r = await ctrl.prebuildHeavy((done, total) => progress.push([done, total]))
    expect(r.ok).toBe(true)
    // n_frames=5 → grid is [0..4]; cell 0 already cached → 4 more single-frame builds.
    expect(api.getOxdnaFramesAtomistic).toHaveBeenCalledTimes(4)
    expect(api.getOxdnaFramesAtomistic.mock.calls.every((c) => c[1].length === 1)).toBe(true)
    expect(progress[progress.length - 1]).toEqual([5, 5])   // all cells built
    // A second prebuild is a no-op (everything cached).
    api.getOxdnaFramesAtomistic.mockClear()
    await ctrl.prebuildHeavy(() => {})
    expect(api.getOxdnaFramesAtomistic).not.toHaveBeenCalled()
  })

  /**
   * The surface grid used to be a FIXED 8 cells regardless of memory, while the
   * atomistic one had been budget-sized for ages. Symptom, reported from a real export:
   * "regardless of how many frames in a trajectory I only saw 8 frames through a whole
   * gif" — the CG beads moved every frame and the surface snapped to the nearest of 8.
   */
  describe('surface bake sizing', () => {
    /** A heavy-deps set with `nFrames` trajectory frames and a `verts`-vertex mesh. */
    function makeSurfDeps(nFrames, verts) {
      const d = makeHeavyDeps('surface')
      const frames = Array.from({ length: nFrames }, (_, i) => [i, 0, 0, 1, 0, 0])
      d.api.getOxdnaTrajectory = vi.fn().mockResolvedValue(
        { ready: true, n_frames: nFrames, keys: [['h0', 0, 'FORWARD']], frames })
      const mesh = { vertices: new Array(verts * 3).fill(0), faces: [0, 1, 2] }
      d.api.getOxdnaFramesSurface = vi.fn().mockImplementation((id, idxs) =>
        Promise.resolve(Object.fromEntries(idxs.map((i) => [String(i), mesh]))))
      return d
    }

    it('bakes far more than 8 cells when the meshes are small enough to afford it', async () => {
      const { ctrl, api } = makeSurfDeps(100, 2_000)     // 24 KB/frame — all 100 fit
      await ctrl.loadTrajectory('jobT'); await tick()
      await ctrl.prebuildHeavy(() => {})
      const built = new Set(api.getOxdnaFramesSurface.mock.calls.flatMap(c => c[1]))
      expect(built.size).toBeGreaterThan(8)
      expect(built.size).toBe(100)                        // every frame
    })

    it('reports the grid as capped, and stays within budget, when meshes are large', async () => {
      // Plain JS vertices cost 96 MB/frame; the shared 512 MiB ceiling fits only a short window.
      const { ctrl } = makeSurfDeps(500, 4_000_000)
      await ctrl.loadTrajectory('jobT'); await tick()
      const r = await ctrl.prebuildHeavy(() => {})
      expect(r.capped).toBe(true)
      expect(r.frames).toBeGreaterThan(0)                 // still better than the old fixed cap
      expect(r.frames).toBeLessThan(500)
    })

    it('finishes the current surface grid when later meshes grow and evict old cells', async () => {
      const { ctrl, api } = makeSurfDeps(20, 1)
      api.getOxdnaFramesSurface.mockImplementation(async (id, idxs) => Object.fromEntries(
        idxs.map(i => [String(i), { vertices: new Float32Array((i === 0 ? 16 : 24) * 1024 * 1024 / 4) }]),
      ))
      try {
        await ctrl.loadTrajectory('jobT'); await tick()
        const result = await ctrl.prebuildHeavy(null, { budgetBytes: 128 * 1024 * 1024 })
        const bake = ctrl.trajectoryPreparationState().surface
        expect(result.ok).toBe(true)
        expect(result.frames).toBe(bake.grid.length)
        expect(bake.grid.every(i => bake.byIdx.has(i))).toBe(true)
        expect(bake.grid[0]).toBe(0)
        expect(bake.grid.at(-1)).toBe(19)
        api.getOxdnaFramesSurface.mockClear()
        expect((await ctrl.prebuildHeavy()).ok).toBe(true)
        expect(api.getOxdnaFramesSurface).not.toHaveBeenCalled()
      } finally { ctrl.discardForDocumentReset() }
    })

    it('reduces the preview grid when its retained allowance evicts earlier frames', async () => {
      const { ctrl, api } = makeSurfDeps(20, 1)
      api.getOxdnaFramesSurface.mockImplementation(async (id, idxs) => Object.fromEntries(
        idxs.map(i => [String(i), { vertices: new Float32Array(48) }]),
      ))
      try {
        await ctrl.loadTrajectory('jobT'); await tick()
        ctrl.trajectoryPreparationState().surface.byIdx.maxBytes = 600
        const result = await ctrl.prebuildHeavy()
        const bake = ctrl.trajectoryPreparationState().surface
        expect(result.ok).toBe(true)
        expect(result.capped).toBe(true)
        expect(result.frames).toBe(3)
        expect(bake.grid).toEqual([0, 10, 19])
        expect(bake.grid.every(i => bake.byIdx.has(i))).toBe(true)
      } finally { ctrl.discardForDocumentReset() }
    })

    it('reports a missing surface response instead of silently dropping that frame', async () => {
      const { ctrl, api } = makeSurfDeps(20, 1)
      try {
        await ctrl.loadTrajectory('jobT'); await tick()
        api.getOxdnaFramesSurface.mockResolvedValue({})
        await expect(ctrl.prebuildHeavy()).rejects.toThrow('Missing trajectory frame')
      } finally { ctrl.discardForDocumentReset() }
    })

    it('every baked cell is distinct and spans the whole trajectory', async () => {
      const { ctrl, api } = makeSurfDeps(60, 2_000)
      await ctrl.loadTrajectory('jobT'); await tick()
      await ctrl.prebuildHeavy(() => {})
      const built = [...new Set(api.getOxdnaFramesSurface.mock.calls.flatMap(c => c[1]))]
      expect(Math.min(...built)).toBe(0)
      expect(Math.max(...built)).toBe(59)
    })
  })

  it('prebuildHeavy is a no-op for the CG rep (frames are instant — nothing to bake)', async () => {
    const { ctrl, api, state } = makeHeavyDeps('ballstick')
    await ctrl.loadTrajectory('jobT'); await tick()
    state.repr = 'full'                          // CG
    api.getOxdnaFramesAtomistic.mockClear()
    const r = await ctrl.prebuildHeavy(() => {})
    expect(r).toEqual({ ok: true, n: 0 })
    expect(api.getOxdnaFramesAtomistic).not.toHaveBeenCalled()
  })

  it('setPlaying(true) forces COARSE even when granularity is fine (no per-tick fine rebuild stalls the loop)', async () => {
    const { ctrl, api } = makeHeavyDeps('ballstick')
    ctrl.setGranularity('fine')
    await ctrl.loadTrajectory('jobT'); await tick()
    ctrl.setPlaying(true)
    api.getOxdnaFramesAtomistic.mockClear()
    ctrl.showFrame(2)                            // would be a fine [2] fetch when paused…
    await tick()
    // …but while playing it snaps to the coarse grid cell instead (cell 2 here).
    expect(api.getOxdnaFramesAtomistic.mock.calls.every((c) => c[1].length === 1)).toBe(true)
    ctrl.setPlaying(false)
  })

  it('reapplyForRepr re-overlays the current frame onto a freshly-built rep', async () => {
    const { ctrl, api, surf, state } = makeHeavyDeps('ballstick')
    await ctrl.loadTrajectory('jobT')
    await tick()
    // User switches the scene to surface — the new mesh needs the oxDNA overlay.
    state.repr = 'surface'
    ctrl.reapplyForRepr()
    await tick()
    expect(api.getOxdnaFramesSurface).toHaveBeenCalled()
    expect(surf.applyPositionLerp).toHaveBeenCalled()
  })

  // Trajectory frames are grid-cached; relaxed + RMSF were not, so every rep change
  // re-downloaded a multi-megabyte all-atom payload — including vdw <-> ballstick, which
  // changes the renderer's GEOMETRY and not one coordinate.
  describe('relaxed / RMSF payload memo', () => {
    it('vdw → ballstick does not re-fetch the relaxed atomistic frame', async () => {
      const { ctrl, api, atom, state } = makeHeavyDeps('vdw')
      await ctrl.displayJob('job1'); await tick()
      expect(api.getOxdnaDisplayAtomistic).toHaveBeenCalledTimes(1)

      state.repr = 'ballstick'
      await ctrl.reapplyForRepr(); await tick()
      expect(api.getOxdnaDisplayAtomistic).toHaveBeenCalledTimes(1)   // memo hit
      // …and the atoms were still re-applied to the rebuilt ball-and-stick geometry.
      expect(atom.applyPositionLerp.mock.calls.length).toBeGreaterThan(1)
    })

    it('vdw → ballstick does not re-fetch the RMSF atomistic payload', async () => {
      const { ctrl, api, state } = makeHeavyDeps('vdw')
      await ctrl.displayRmsf('job1'); await tick()
      expect(api.getOxdnaRmsfAtomistic).toHaveBeenCalledTimes(1)
      state.repr = 'ballstick'
      await ctrl.reapplyForRepr(); await tick()
      expect(api.getOxdnaRmsfAtomistic).toHaveBeenCalledTimes(1)
    })

    it('a different job re-fetches (the memo is not keyed to the renderer)', async () => {
      const { ctrl, api } = makeHeavyDeps('vdw')
      await ctrl.displayJob('job1'); await tick()
      await ctrl.displayJob('job2'); await tick()
      expect(api.getOxdnaDisplayAtomistic).toHaveBeenCalledTimes(2)
    })

    // A running job accumulates production frames — refresh() is the "get me the newer
    // data" button, so it must not be answered from the memo.
    it('refresh() re-fetches', async () => {
      const { ctrl, api } = makeHeavyDeps('vdw')
      await ctrl.displayJob('job1'); await tick()
      await ctrl.refresh(); await tick()
      expect(api.getOxdnaDisplayAtomistic).toHaveBeenCalledTimes(2)
    })
  })

  // The MD backend treats (job_id, kind) as a single-slot resource: run_analysis KILLS any
  // in-flight analysis for the same key before starting, so a second overlapping request
  // does not queue — it murders the first, which returns 500 "analysis worker died without
  // a result". Two of this controller's own callers want frames at the same moment
  // (prebuildHeavy's chunk loop and _applyHeavy's single frame), so it must not race
  // itself. Reproduced against the real backend before the fix: two overlapping POSTs to
  // /md/jobs/{id}/frames-atomistic → the earlier one 500s in 0.25 s, while either alone
  // succeeds in ~2.3 s.
  describe('heavy frame fetches are serialised', () => {
    /** Wrap the frame fetchers so the test can see overlap, and control completion. */
    function instrument(api) {
      // NOTE: this replaces the vi.fn, so `.mock.calls` is gone — record here instead.
      const state = { inFlight: 0, maxInFlight: 0, calls: 0, release: [], idxs: [] }
      const gate = () => new Promise(r => state.release.push(r))
      const wrap = (orig) => async (...args) => {
        state.calls++
        state.idxs.push([...(args[1] || [])])
        state.inFlight++
        state.maxInFlight = Math.max(state.maxInFlight, state.inFlight)
        await gate()
        try { return await orig(...args) } finally { state.inFlight-- }
      }
      api.getOxdnaFramesAtomistic = wrap(api.getOxdnaFramesAtomistic)
      return state
    }
    const drain = async (state) => {
      for (let i = 0; i < 40; i++) {
        while (state.release.length) state.release.shift()()
        await tick()
      }
    }

    it('never has two frame requests in flight at once', async () => {
      const { ctrl, api } = makeHeavyDeps('ballstick')
      await ctrl.loadTrajectory('jobT'); await tick()
      const state = instrument(api)

      // Exactly the collision the 500 came from: a prebuild sweep and a scrub-driven
      // single-frame fetch issued in the same tick.
      const p = Promise.all([ctrl.prebuildHeavy(() => {}), (ctrl.showFrame(3), Promise.resolve())])
      await drain(state)
      await p

      expect(state.calls, 'the fetcher must actually have run').toBeGreaterThan(0)
      expect(state.maxInFlight, 'overlapping frame requests kill each other server-side').toBe(1)
    })

    it('does not re-request cells another caller fetched while it waited', async () => {
      const { ctrl, api } = makeHeavyDeps('ballstick')
      await ctrl.loadTrajectory('jobT'); await tick()
      const state = instrument(api)
      const p = Promise.all([
        ctrl.prebuildHeavy(() => {}),
        ctrl.prebuildHeavy(() => {}),
      ])
      await drain(state)
      await p
      // Second sweep finds everything cached; the queue re-filters on entry rather than
      // re-asking for cells that landed while it was waiting its turn.
      const idxs = state.idxs.flat()
      expect(new Set(idxs).size, `a cell was fetched twice: ${JSON.stringify(state.idxs)}`)
        .toBe(idxs.length)
    })
  })

  // The caller skips the DESIGN heavy build ("native flash") only when an overlay will
  // rebuild it from the job. Answering that without the kind is how a NAMD flexibility
  // map — which can deliver NEITHER kind — ended up deferring to nothing.
  describe('drivesHeavy(kind) capability', () => {
    // md_viz_adapter maps the trajectory heavy routes but deliberately not the
    // flexibility-map ones; the controller reads that off the injected api.
    function makeAdapterLike(repr) {
      const made = makeHeavyDeps(repr)
      delete made.api.getOxdnaRmsfAtomistic
      delete made.api.getOxdnaRmsfSurface
      return made
    }

    it('false when nothing is displayed', () => {
      const { ctrl } = makeHeavyDeps('ballstick')
      expect(ctrl.drivesHeavy('atomistic')).toBe(false)
      expect(ctrl.drivesHeavy()).toBe(false)
    })

    it('a full oxDNA api drives both kinds in every heavy mode', async () => {
      const { ctrl } = makeHeavyDeps('ballstick')
      await ctrl.displayJob('job1'); await tick()
      expect(ctrl.drivesHeavy('atomistic')).toBe(true)
      expect(ctrl.drivesHeavy('surface')).toBe(true)
      await ctrl.displayRmsf('job1'); await tick()
      expect(ctrl.drivesHeavy('atomistic')).toBe(true)
      expect(ctrl.drivesHeavy('surface')).toBe(true)
    })

    it('an adapter with no RMSF heavy routes drives NEITHER kind in rmsf mode', async () => {
      const { ctrl } = makeAdapterLike('full')
      await ctrl.displayRmsf('job1'); await tick()
      expect(ctrl.drivesHeavy('atomistic')).toBe(false)
      expect(ctrl.drivesHeavy('surface')).toBe(false)
      // The kind-less form still reports "a heavy mode is active" — that is what the
      // old single-boolean caller saw, and why it deferred to an overlay with no route.
      expect(ctrl.drivesHeavy()).toBe(true)
    })

    it('…but still drives both kinds in trajectory mode', async () => {
      const { ctrl } = makeAdapterLike('full')
      await ctrl.loadTrajectory('jobT'); await tick()
      expect(ctrl.drivesHeavy('atomistic')).toBe(true)
      expect(ctrl.drivesHeavy('surface')).toBe(true)
    })

    // Silent failure was the bug: the missing route threw into a blanket catch and the
    // user was left looking at the design's equilibrium structure with no RMSF colouring.
    it('reports unsupported instead of throwing into the catch', async () => {
      const { ctrl, api, atom, onHeavyStatus, state } = makeAdapterLike('full')
      await ctrl.displayRmsf('job1'); await tick()
      onHeavyStatus.mockClear()
      atom.applyPositionLerp.mockClear()

      state.repr = 'ballstick'
      await ctrl.reapplyForRepr(); await tick()

      expect(onHeavyStatus).toHaveBeenCalledWith(
        expect.objectContaining({ kind: 'atomistic', unsupported: true, building: false }))
      // No spinner left up, and nothing painted from a half-built fetch.
      expect(onHeavyStatus).not.toHaveBeenCalledWith(expect.objectContaining({ building: true }))
      expect(atom.applyPositionLerp).not.toHaveBeenCalled()
      expect(api.getOxdnaRmsf).toHaveBeenCalledTimes(1)   // CG payload only, not re-fetched
    })
  })
})

describe('proteinTransformMap', () => {
  it('extracts {attachmentId: 16-float} from a /display proteins list', async () => {
    const { proteinTransformMap } = await import('./oxdna_display.js')
    const M = Array.from({ length: 16 }, (_, i) => i)
    const resp = { proteins: [{ attachment_id: 'a1', transform: M }] }
    expect(proteinTransformMap(resp)).toEqual({ a1: M })
  })
  it('skips malformed / missing entries and tolerates no proteins', async () => {
    const { proteinTransformMap } = await import('./oxdna_display.js')
    expect(proteinTransformMap({})).toEqual({})
    expect(proteinTransformMap({ proteins: [{ attachment_id: 'a', transform: [1, 2, 3] }] })).toEqual({})
    expect(proteinTransformMap({ proteins: [{ transform: Array(16).fill(0) }] })).toEqual({})
  })
})


// ── Prebuild memory budget ────────────────────────────────────────────────────
// Holding a whole all-atom trajectory is only possible because a frame is coordinates
// only. It is still bounded: this is the arithmetic the panel reports "memory limit"
// from, so it has to be honest about a large origami rather than optimistic.
describe('affordableAtomFrames', () => {
  const MB = 1024 * 1024

  it('lets a small structure hold every frame', () => {
    // 20k serials -> 0.23 MB/frame; 500 frames is nothing.
    expect(affordableAtomFrames(20_000, 500, 600 * MB)).toBe(500)
  })

  it('caps a large origami below its frame count', () => {
    // Real numbers: VoltronCore's heavy atoms span ~469k serials = 5.4 MB/frame.
    const n = affordableAtomFrames(469_350, 991, 600 * MB)
    expect(n).toBeGreaterThan(50)
    expect(n).toBeLessThan(991)                 // 991 frames would be ~5.3 GB
    expect(n * 469_350 * 12).toBeLessThanOrEqual(600 * MB)
  })

  it('never returns zero for a structure that has frames', () => {
    // One frame is the minimum "show me this frame" needs; refusing to draw anything
    // would be worse than exceeding the budget by a single frame.
    expect(affordableAtomFrames(50_000_000, 10, 1 * MB)).toBe(1)
  })

  it('is zero only when there are no frames', () => {
    expect(affordableAtomFrames(1000, 0)).toBe(0)
  })

  it('tolerates an unknown serial span rather than dividing by zero', () => {
    expect(affordableAtomFrames(0, 10, 600 * MB)).toBe(10)
    expect(Number.isFinite(affordableAtomFrames(NaN, 10, 600 * MB))).toBe(true)
  })
})


// ── Does an all-atom prebuild fit THIS machine? ───────────────────────────────
// Free RAM is necessary but not sufficient: a browser tab has its own heap ceiling and
// hitting it kills the tab outright. These pin which limit binds, because the panel
// names it to the user ("free RAM" vs "browser memory limit").
describe('prebuildMemoryPlan', () => {
  const MB = 1024 * 1024
  const GB = 1024 * MB
  const VOLTRON = { nSerials: 469_350, nFrames: 991 }     // measured: 5.4 MB/frame

  it('prices a frame from the exact serial span when known', () => {
    expect(atomFrameBytes({ nSerials: 469_350 })).toBe(469_350 * 12)
  })

  it('falls back to a per-nucleotide estimate before the topology is fetched', () => {
    // The estimate has to be usable on the FIRST load, when only the trajectory payload
    // (which carries n_nucleotides) is in hand. Measured span was 31.8 serials/nt.
    const est = atomFrameBytes({ nNucleotides: 14_774 })
    const real = atomFrameBytes({ nSerials: 469_350 })
    expect(est / real).toBeGreaterThan(0.9)
    expect(est / real).toBeLessThan(1.15)
    expect(SERIALS_PER_NUCLEOTIDE_EST).toBe(32)
  })

  it('prefers the exact span over the estimate when both are given', () => {
    const p = prebuildMemoryPlan({ ...VOLTRON, nNucleotides: 999_999 })
    expect(p.frameBytes).toBe(469_350 * 12)
  })

  it('names FREE RAM as the limit on a machine that is short of it', () => {
    // 0.5 GiB free -> only 256 MiB may be taken -> below the cache ceiling.
    const p = prebuildMemoryPlan({ ...VOLTRON, availableBytes: 0.5 * GB })
    expect(p.limitedBy).toBe('ram')
    expect(p.capped).toBe(true)
    expect(p.frames * p.frameBytes).toBeLessThanOrEqual(0.5 * GB)
  })

  it('names the BROWSER heap when RAM is plentiful — free RAM alone is not permission', () => {
    // 64 GB free would "allow" 5.3 GB of frames; the tab would die first.
    const p = prebuildMemoryPlan({ ...VOLTRON, availableBytes: 64 * GB })
    expect(p.limitedBy).toBe('heap')
    expect(p.budgetBytes).toBe(BROWSER_HEAP_CEILING_BYTES)
  })

  it('does not assume a big machine when free RAM is unknown', () => {
    // Reading unavailable -> null. The heap ceiling still binds; nothing is waved
    // through on the basis of "probably fine".
    const p = prebuildMemoryPlan({ ...VOLTRON, availableBytes: null })
    expect(p.capped).toBe(true)
    expect(p.limitedBy).toBe('heap')
    expect(p.budgetBytes).toBe(BROWSER_HEAP_CEILING_BYTES)
  })

  it('takes the LOWER of free RAM and the heap ceiling, never the higher', () => {
    // The two limits are independent: a huge machine is still bounded by the tab, and a
    // small one by its RAM. Picking either alone would be wrong half the time.
    const tight = prebuildMemoryPlan({ ...VOLTRON, availableBytes: 0.5 * GB })
    const roomy = prebuildMemoryPlan({ ...VOLTRON, availableBytes: 64 * GB })
    expect(tight.budgetBytes).toBeLessThan(roomy.budgetBytes)
    expect(roomy.budgetBytes).toBe(BROWSER_HEAP_CEILING_BYTES)
  })

  it('reports no cap, and no limiting reason, when everything fits', () => {
    const p = prebuildMemoryPlan({ nSerials: 20_000, nFrames: 50, availableBytes: 32 * GB })
    expect(p.capped).toBe(false)
    expect(p.limitedBy).toBeNull()
    expect(p.frames).toBe(50)
  })

  it('reports the true total cost even when it cannot be afforded', () => {
    // wantBytes is what the panel quotes in the warning — it must be the REAL figure,
    // not the affordable one, or the warning understates the problem it is warning about.
    const p = prebuildMemoryPlan({ ...VOLTRON, availableBytes: 0.5 * GB })
    expect(p.wantBytes).toBe(991 * 469_350 * 12)
    expect(p.wantBytes).toBeGreaterThan(p.budgetBytes)
  })

  it('survives a trajectory with no frames', () => {
    expect(prebuildMemoryPlan({ nFrames: 0, nSerials: 100 }).frames).toBe(0)
  })
})

describe('displayOccupancy', () => {
  function occResp(clusters, extra = {}) {
    return {
      ready: true, verdict: 'switching', k: clusters.length,
      keys: [['h0', 0, 'FORWARD'], ['h0', 1, 'FORWARD']],
      clusters: clusters.map((population, rank) => ({
        rank, population,
        frame: [rank, 0, 0, 0, 0, 1, rank, 0, 1, 0, 0, 1],
      })),
      ...extra,
    }
  }

  function deps() {
    return {
      designRenderer: {
        applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn(),
      },
      api: {},
    }
  }

  it('moves the model to the MOST POPULATED configuration, not the mean', async () => {
    const d = deps()
    const ctrl = initOxdnaDisplay(d)
    const r = await ctrl.displayOccupancy('job1', occResp([0.62, 0.28, 0.10]))

    expect(r.ok).toBe(true)
    expect(r.verdict).toBe('switching')
    expect(ctrl.mode()).toBe('occupancy')
    expect(ctrl.activeJobId()).toBe('job1')

    // rank 0's frame starts with x=0; had it taken rank 1 the first x would be 1
    const applied = d.designRenderer.applyFemPositions.mock.calls.at(-1)[0]
    expect(applied[0].backbone_position[0]).toBe(0)
    expect(applied).toHaveLength(2)
  })

  it('carries the base normal through to the renderer', async () => {
    const d = deps()
    const ctrl = initOxdnaDisplay(d)
    await ctrl.displayOccupancy('job1', occResp([1.0]))
    const applied = d.designRenderer.applyFemPositions.mock.calls.at(-1)[0]
    expect(applied[0]).toMatchObject({ nx: 0, ny: 0, nz: 1 })
  })

  it('paints no scalar map — occupancy is a shape view, not a heat map', async () => {
    const d = deps()
    const ctrl = initOxdnaDisplay(d)
    await ctrl.displayOccupancy('job1', occResp([0.6, 0.4]))
    expect(d.designRenderer.applyScalarColors).not.toHaveBeenCalled()
  })

  it('refuses a not-ready response and stays inactive', async () => {
    const ctrl = initOxdnaDisplay(deps())
    const r = await ctrl.displayOccupancy('job1', { ready: false, reason: 'no production or field run yet' })
    expect(r.ok).toBe(false)
    expect(r.reason).toMatch(/no production/)
    expect(ctrl.isActive()).toBe(false)
  })

  it('refuses a ready response that carries no configurations', async () => {
    const ctrl = initOxdnaDisplay(deps())
    const r = await ctrl.displayOccupancy('job1', { ready: true, clusters: [], keys: [] })
    expect(r.ok).toBe(false)
    expect(ctrl.mode()).not.toBe('occupancy')
  })

  it('stopAndRestore reverts the model AND clears the ghosts', async () => {
    // If the ghosts outlived the model revert they would float around a design that no
    // longer matches them.
    const d = deps()
    const onOccupancyClear = vi.fn()
    const ctrl = initOxdnaDisplay({ ...d, onOccupancyClear })

    await ctrl.displayOccupancy('job1', occResp([0.6, 0.4]))
    ctrl.stopAndRestore()

    expect(onOccupancyClear).toHaveBeenCalled()
    expect(d.designRenderer.applyFemPositions).toHaveBeenLastCalledWith(null)
    expect(ctrl.mode()).toBeNull()
    expect(ctrl.isActive()).toBe(false)
  })

  it('does not drive the heavy representation — ghosts are coarse-grained only', async () => {
    const ctrl = initOxdnaDisplay(deps())
    await ctrl.displayOccupancy('job1', occResp([0.6, 0.4]))
    expect(ctrl.drivesHeavy?.()).toBeFalsy()
  })
})

describe('animation background loading', () => {
  it('downloads without moving the scene, then Play activates those exact frames', async () => {
    const designRenderer = { applyFemPositions: vi.fn(), clearScalarColors: vi.fn() }
    const api = { getOxdnaTrajectory: vi.fn(async () => ({
      ready: true, n_frames: 2, keys: [['h0', 0, 'FORWARD']],
      frames: [[1, 2, 3, 1, 0, 0], [7, 8, 9, 1, 0, 0]],
    })) }
    const ctrl = initOxdnaDisplay({ designRenderer, api })
    await ctrl.prefetchTrajectory('A', { scope: 'job', stride: 1 })
    expect(ctrl.isActive()).toBe(false)
    expect(designRenderer.applyFemPositions).not.toHaveBeenCalled()
    await ctrl.loadTrajectory('A', true, 'job', 1)
    ctrl.showFrame(1)
    expect(api.getOxdnaTrajectory).toHaveBeenCalledTimes(1)
    expect(designRenderer.applyFemPositions.mock.lastCall[0][0].backbone_position).toEqual([7, 8, 9])
  })
})

it('prepares atomistic trajectory frames off-screen and adopts them on Play without rebuilding', async () => {
  const ar = { getMode: () => 'ballstick', update: vi.fn(), applyPositionLerp: vi.fn() }
  const renderer = { applyFemPositions: vi.fn(), clearScalarColors: vi.fn() }
  const api = {
    getOxdnaTrajectory: vi.fn(async () => ({ ready: true, n_frames: 3,
      keys: [['h', 0, 'F']], frames: [0, 1, 2].map(x => [x, 0, 0, 1, 0, 0]) })),
    getOxdnaAtomisticModel: vi.fn(async () => ({ n_serials: 1,
      atoms: [{ serial: 0, element: 'P', strand_id: 's', x: 0, y: 0, z: 0 }], bonds: [] })),
    getOxdnaFramesAtomistic: vi.fn(async (_job, frames) => Object.fromEntries(frames.map(i => [String(i), [i, 0, 0]]))),
  }
  const ctrl = initOxdnaDisplay({ designRenderer: renderer, api,
    getCurrentRepr: () => 'ballstick', getAtomisticRenderer: () => ar })
  const progress = vi.fn()
  const result = await ctrl.prepareTrajectory('J', { scope: 'job' }, { onProgress: progress })
  expect(result.ok).toBe(true)
  expect(renderer.applyFemPositions).not.toHaveBeenCalled()
  expect(ar.update).not.toHaveBeenCalled()
  expect(ctrl.isActive()).toBe(false)
  const fetched = api.getOxdnaFramesAtomistic.mock.calls.length
  expect(fetched).toBeGreaterThan(0)
  expect(progress.mock.lastCall[0].phase).toBe('ready')
  await ctrl.loadTrajectory('J', true, 'job')
  await ctrl.prebuildHeavy()
  await tick()
  expect(api.getOxdnaFramesAtomistic).toHaveBeenCalledTimes(fetched)
  expect(ar.update).toHaveBeenCalled()
})

it('applies NAMD measured ring centers and planes without oxDNA offsets', () => {
  const updates = framesToUpdates([['h', 7, 'REVERSE', 1]],
    new Float32Array([1, 2, 3, 1, 0, 0, 0, 1, 0, 4, 5, 6]))
  expect(updates).toEqual([{
    helix_id: 'h', bp_index: 7, direction: 'REVERSE', copy: 1,
    backbone_position: [1, 2, 3], nx: 1, ny: 0, nz: 0,
    tx: 0, ty: 1, tz: 0, base_position: [4, 5, 6], measured_base: true,
  }])
  expect(framesToUpdates([['h', 7, 'REVERSE']],
    [1,2,3,1,0,0,NaN,NaN,NaN,null,null,null])[0].base_position).toBeUndefined()
})

it('awaits exact atomic export frames even in coarse playback mode and rejects missing coordinates', async () => {
  const atom = { getMode: () => 'vdw', update: vi.fn(), applyPositionLerp: vi.fn() }
  let repr = 'full'
  const api = {
    getOxdnaTrajectory: vi.fn(async () => ({ ready: true, n_frames: 4,
      keys: [['h', 0, 'FORWARD']], frames: [0, 1, 2, 3].map(x => [x, 0, 0, 1, 0, 0]) })),
    getOxdnaAtomisticModel: vi.fn(async () => ({ n_serials: 1, atoms: [{ serial: 0, element: 'P', strand_id: 's', x: 0, y: 0, z: 0 }], bonds: [] })),
    getOxdnaFramesAtomistic: vi.fn(),
  }
  const ctrl = initOxdnaDisplay({ designRenderer: { applyFemPositions: vi.fn(), clearScalarColors: vi.fn() }, api,
    getCurrentRepr: () => repr, getAtomisticRenderer: () => atom })
  await ctrl.loadTrajectory('job', true, 'job'); repr = 'vdw'; ctrl.setPlaying(true)
  let resolveFrame
  api.getOxdnaFramesAtomistic.mockImplementationOnce(() => new Promise(resolve => { resolveFrame = resolve }))
  const pending = ctrl.showFrameForExport(2)
  await vi.waitFor(() => expect(resolveFrame).toBeTypeOf('function'))
  expect(atom.applyPositionLerp).not.toHaveBeenCalled()
  expect(api.getOxdnaFramesAtomistic.mock.calls.at(-1)[1]).toEqual([2])
  resolveFrame({ '2': [20, 30, 40] }); await pending
  expect(atom.applyPositionLerp).toHaveBeenLastCalledWith([20, 30, 40], [20, 30, 40], 0, null, [], null)
  api.getOxdnaFramesAtomistic.mockResolvedValueOnce({})
  await expect(ctrl.showFrameForExport(3)).rejects.toThrow('exact atomic trajectory frame')
  ctrl.stopAndRestore()
})

it('keeps VR paged trajectory source indices exact across styles and page boundaries', async () => {
  let repr = 'full'
  const atom = { getMode: () => repr, update: vi.fn(), applyPositionLerp: vi.fn() }
  const api = {
    getOxdnaAtomisticModel: vi.fn(async () => ({ n_serials: 1, atoms: [{ serial: 0, element: 'P', strand_id: 's', x: 0, y: 0, z: 0 }], bonds: [] })),
    getOxdnaFramesAtomistic: vi.fn(async (_, frames) => Object.fromEntries(frames.map(i => [i, [i, 2, 3]]))),
  }
  const ctrl = initOxdnaDisplay({ designRenderer: { applyFemPositions: vi.fn(), clearScalarColors: vi.fn() }, api,
    getCurrentRepr: () => repr, getAtomisticRenderer: () => atom })
  const page = { keys: [['h',0,'FORWARD']], frame_start: 500, frame_step: 10, scope: 'lineage',
    frames: [[0,0,0,1,0,0],[1,0,0,1,0,0]] }
  expect((await ctrl.loadFullTrajectoryPage('job',page)).ok).toBe(true)
  for (repr of ['vdw','ballstick','stick']) {
    expect(await ctrl.showFullTrajectoryFrame(page,1)).toBe(true)
    expect(api.getOxdnaFramesAtomistic).toHaveBeenLastCalledWith('job',[510],true,'lineage',1)
    expect(atom.applyPositionLerp).toHaveBeenLastCalledWith([510,2,3],[510,2,3],0,null,[],null)
  }
  await ctrl.showFullTrajectoryFrame({...page, frame_start:580},0)
  expect(api.getOxdnaFramesAtomistic.mock.lastCall[1]).toEqual([580])
  for (repr of ['oxdna','mrdna-coarse','mrdna-fine','full']) expect(await ctrl.showFullTrajectoryFrame(page,1)).toBe(true)
  ctrl.stopAndRestore()
})

it('plays prepared VR atoms without per-frame loading notifications',async()=>{
 const status=vi.fn(),atom={getMode:()=> 'ballstick',update:vi.fn(),applyPositionLerp:vi.fn()}
 const api={getOxdnaAtomisticModel:async()=>({n_serials:1,atoms:[{serial:0,element:'P',strand_id:'s',x:0,y:0,z:0}],bonds:[]}),
  getOxdnaFramesAtomistic:vi.fn(async(_,ids)=>Object.fromEntries(ids.map(i=>[i,[i,2,3]])))}
 const ctrl=initOxdnaDisplay({designRenderer:{applyFemPositions:vi.fn(),clearScalarColors:vi.fn()},api,getCurrentRepr:()=> 'ballstick',getAtomisticRenderer:()=>atom,onHeavyStatus:status})
 const page={keys:[['h',0,'FORWARD']],frame_start:10,frame_step:5,scope:'job',frames:[[0,0,0,1,0,0],[1,0,0,1,0,0]]}
 await ctrl.loadFullTrajectoryPage('job',page);await ctrl.prepareFullTrajectoryFrames(page)
 status.mockClear();const calls=api.getOxdnaFramesAtomistic.mock.calls.length
 for(const i of [0,1,0,1])await ctrl.showFullTrajectoryFrame(page,i)
 expect(status).not.toHaveBeenCalled();expect(api.getOxdnaFramesAtomistic).toHaveBeenCalledTimes(calls)
 ctrl.stopAndRestore()
})


it('updates protein poses with each trajectory frame and interpolates rotation without scaling', async () => {
  const { trajectoryProteinTransforms, interpolateProteinTransforms } = await import('./oxdna_display.js')
  const keys = [['h0', 0, 'FORWARD'], ...[0,1,2].map(row => ['__protein_transform__', 'protein1', row])]
  const first = [0,0,0,1,0,0, 1,0,0,0,0,0, 0,1,0,0,0,0, 0,0,1,0,0,0]
  // 90-degree Z rotation, translation (10, 0, 0).
  const last = [1,0,0,1,0,0, 0,-1,0,10,0,0, 1,0,0,0,0,0, 0,0,1,0,0,0]
  const proteinRenderer = { applyOxdnaTransforms: vi.fn(), clearOxdnaTransforms: vi.fn() }
  const designRenderer = { applyFemPositions: vi.fn(), clearScalarColors: vi.fn() }
  const api = {
    getOxdnaTrajectory: vi.fn(async () => ({ ready:true, n_frames:2, keys, frames:[first,last], stages:[], markers:[] })),
    getOxdnaDisplay: vi.fn(async () => ({ proteins:[{ attachment_id:'protein1', transform:trajectoryProteinTransforms(keys,last).protein1 }] })),
  }
  const display = initOxdnaDisplay({designRenderer, proteinRenderer, api})
  await display.loadTrajectory('job')
  expect(proteinRenderer.applyOxdnaTransforms).toHaveBeenLastCalledWith(trajectoryProteinTransforms(keys,first))
  display.showFrame(1)
  expect(proteinRenderer.applyOxdnaTransforms).toHaveBeenLastCalledWith(trajectoryProteinTransforms(keys,last))
  expect(designRenderer.applyFemPositions.mock.calls.at(-1)[0]).toHaveLength(1)
  const middle = interpolateProteinTransforms(keys,first,last,0.5).protein1
  expect(middle[3]).toBe(5)
  expect(middle[0]).toBeCloseTo(Math.SQRT1_2)
  expect(middle[1]).toBeCloseTo(-Math.SQRT1_2)
  display.showFrame(0)
  expect(proteinRenderer.applyOxdnaTransforms).toHaveBeenLastCalledWith(trajectoryProteinTransforms(keys,first))
  display.stopAndRestore()
  expect(proteinRenderer.clearOxdnaTransforms).toHaveBeenCalled()
})

it.each(['full', 'vdw'])('keeps a finite %s preview grid interactive without fetching and replaces it with the exact settled frame', async repr => {
  const keys = [['h', 0, 'FORWARD']]
  function bin(i, end, step = 1) {
    const count = (end - i) / step + 1
    const header = new TextEncoder().encode(JSON.stringify({ keys, frame_start: i, frame_step: step }))
    const offset = (20 + header.length + 3) & ~3, buf = new ArrayBuffer(offset + 24 * count), dv = new DataView(buf)
    ;[0x4e54524a, 1, count, 1, header.length].forEach((n, j) => dv.setUint32(j * 4, n, true))
    new Uint8Array(buf, 20, header.length).set(header)
    for (let j = 0; j < count; j++) new Float32Array(buf, offset + j * 24, 6).set([i + j * step,0,0,1,0,0])
    return buf
  }
  const renderer = { applyFemPositions: vi.fn() }
  const api = {
    getOxdnaTrajectoryMeta: async () => ({ n_frames: 1000, markers: [{ frame: 500 }] }),
    getOxdnaTrajectory: vi.fn(async (_, opts) => ({ ready: true, keys,
      frames: Array.from({ length: opts.frameEnd - opts.frameStart + 1 }, (_, j) =>
        new Float32Array([opts.frameStart + j, 0, 0, 1, 0, 0])) })),
    getOxdnaTrajectoryBin: vi.fn(async (_, opts) => bin(opts.frameStart, opts.frameEnd, opts.frameStep)),
  }
  const atom = { getMode: () => repr, update: vi.fn(), applyPositionLerp: vi.fn() }
  api.getOxdnaAtomisticModel = async () => ({ n_serials: 1, atoms: [{ serial: 0, element: 'P', x: 0, y: 0, z: 0 }], bonds: [] })
  api.getOxdnaFramesAtomistic = vi.fn(async (_, ids) => Object.fromEntries(ids.map(i => [i, [i, 0, 0]])))
  const d = initOxdnaDisplay({ designRenderer: renderer, api, getCurrentRepr: () => repr, getAtomisticRenderer: () => atom })
  await d.loadTrajectory('job', false, 'job')
  expect((await d.prepareInteractivePreview()).ok).toBe(true)
  expect(api.getOxdnaTrajectoryBin.mock.calls.length).toBeLessThan(16)
  const binCalls = api.getOxdnaTrajectoryBin.mock.calls.length
  const calls = api.getOxdnaTrajectory.mock.calls.length
  for (const i of [400.5, 700.5, 200.5, 499.5]) {
    expect(d.showTrajectoryPreview(i)).toBe(true)
    expect(renderer.applyFemPositions.mock.lastCall[0][0].backbone_position[0]).toBeCloseTo(i === 499.5 ? 499 : i)
  }
  expect(api.getOxdnaTrajectory).toHaveBeenCalledTimes(calls)
  expect(api.getOxdnaTrajectoryBin).toHaveBeenCalledTimes(binCalls)
  expect(await d.showExactTrajectoryFrame(799)).toBe(true)
  expect(renderer.applyFemPositions.mock.lastCall[0][0].backbone_position[0]).toBe(799)
  if (repr === 'vdw') expect(Array.from(atom.applyPositionLerp.mock.lastCall[0])).toEqual([799, 0, 0])
  d.stopAndRestore()
  expect(d.hasInteractivePreview()).toBe(false)
})

it('prepares a bounded saved-frame playback window across the loop boundary', async () => {
  const keys = [['h', 0, 'FORWARD']], requested = []
  const api = {
    getOxdnaTrajectoryMeta: async () => ({ n_frames: 100, markers: [] }),
    getOxdnaTrajectory: async (_, opts) => ({ ready: true, keys,
      frames: Array.from({ length: Math.min(99, opts.frameEnd) - opts.frameStart + 1 },
        (_, j) => new Float32Array([opts.frameStart + j,0,0,1,0,0])) }),
    getOxdnaAtomisticModel: async () => ({ n_serials: 1, atoms: [{serial:0,element:'P',x:0,y:0,z:0}], bonds:[] }),
    getOxdnaFramesAtomistic: async (_, ids) => { requested.push(...ids); return Object.fromEntries(ids.map(i => [i, [i,0,0]])) },
  }
  const d = initOxdnaDisplay({ api, designRenderer: {applyFemPositions:vi.fn()}, getCurrentRepr: () => 'vdw',
    getAtomisticRenderer: () => ({ getMode: () => 'vdw', update: vi.fn(), applyPositionLerp: vi.fn() }) })
  await d.loadTrajectory('job', false, 'job')
  expect(requested).toEqual([0]) // load builds the first exact frame once
  requested.length = 0
  const em = d.emTrajectory()
  expect(em.frames.length).toBe(100)
  expect(em.frames[50]).toBeUndefined()
  expect((await em.readFrame(50))[0]).toBe(50)
  expect(requested).toEqual([]) // EM extraction does not reconstruct molecular meshes
  expect(d.emTrajectory().currentIndex).toBe(0)
  expect(await d.preparePlaybackFrames(98)).toBe(true)
  expect(requested).toEqual([98,99,1]) // frame zero survives the loop boundary
  d.stopAndRestore()
})

it('renders preliminary flex responses without caching them and rejects late partials after stop', async () => {
  let partial, finish
  const response = { ready: true, min_rmsf: 0, max_rmsf: 1, mean_rmsf: .5, n_frames: 32,
    preliminary: true, positions: [{ helix_id: 'h', bp_index: 1, direction: 'FORWARD',
      backbone_position: [1, 2, 3], nx: 1, ny: 0, nz: 0, rmsf: .5 }] }
  const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
  const api = { getOxdnaRmsf: vi.fn((_job, options) => {
    partial = options.onPartial
    return new Promise(resolve => { finish = resolve })
  }) }
  const ctrl = initOxdnaDisplay({ api, designRenderer })
  const pending = ctrl.displayRmsf('J')
  await partial(response)
  expect(ctrl.mode()).toBe('rmsf')
  expect(designRenderer.applyFemPositions).toHaveBeenCalled()
  ctrl.stopAndRestore()
  designRenderer.applyFemPositions.mockClear()
  await partial(response)
  expect(designRenderer.applyFemPositions).not.toHaveBeenCalled()
  finish({ ...response, preliminary: false })
  expect(await pending).toMatchObject({ ok: false, reason: 'superseded' })
  const second = ctrl.displayRmsf('J')
  expect(api.getOxdnaRmsf).toHaveBeenCalledTimes(2)
  finish({ ...response, preliminary: false })
  expect(await second).toMatchObject({ ok: true })
})

it('reports a mapped preliminary response and retains edited scale bounds through completion', async () => {
  let partial, finish
  const response = { ready: true, min_rmsf: 0, max_rmsf: 1, mean_rmsf: .5, n_frames: 32,
    preliminary: true, positions: [{ helix_id: 'h', bp_index: 1, direction: 'FORWARD',
      backbone_position: [1, 2, 3], nx: 1, ny: 0, nz: 0, rmsf: .5 }] }
  const progress = vi.fn()
  const designRenderer = { applyFemPositions: vi.fn(), applyScalarColors: vi.fn(), clearScalarColors: vi.fn() }
  const api = { getOxdnaRmsf: vi.fn((_job, options) => {
    partial = options.onPartial
    return new Promise(resolve => { finish = resolve })
  }) }
  const ctrl = initOxdnaDisplay({ api, designRenderer, onRmsfProgress: progress })
  const pending = ctrl.displayRmsf('J', { frameRange: { start: 1, end: 200, interval: 1 } })
  await partial(response)
  expect(progress).toHaveBeenCalledWith(expect.objectContaining({ mapped: true, preliminary: true, min: 0, max: 1 }))
  ctrl.recolorRmsf(.2, .8, 'turbo')
  await partial({ ...response, max_rmsf: 2 })
  expect(ctrl.coloringInfo()).toMatchObject({ lo: .2, hi: .8 })
  finish({ ...response, preliminary: false, max_rmsf: 2 })
  await pending
  expect(ctrl.coloringInfo()).toMatchObject({ lo: .2, hi: .8 })
})

for (const method of ['stopAndRestore','suspendToDesign']) {
  for (const representation of ['full','vdw','ballstick','stick','surface']) {
    it(`${method} restores only the selected ${representation} representation`, async () => {
      let cgVisible=false, heavyVisible=representation!=='full'
      const display=initOxdnaDisplay({
        designRenderer:{applyFemPositions:vi.fn(),clearScalarColors:vi.fn()},
        api:{getOxdnaDisplay:async()=>({ready:true,positions:[{helix_id:'h',bp_index:0,direction:'FORWARD',backbone_position:[0,0,0]}]})},
        // The app's native-ownership callback re-enables the native design root.
        restoreDesignVisible:()=>{cgVisible=true},
        // Restoring the selected native representation owns its CG visibility.
        onRestoreDesignHeavy:()=>{heavyVisible=representation!=='full';cgVisible=!heavyVisible},
      })
      await display.displayJob('job')
      display[method]()
      expect(display.isActive()).toBe(false)
      expect({cgVisible,heavyVisible}).toEqual({cgVisible:representation==='full',heavyVisible:representation!=='full'})
    })
  }
}

it.each([6,9])('reuses loaded %i-value coordinates when preparing an interactive preview', async(stride)=>{
 const keys=[['h',0,'FORWARD']], frames=[0,1,2].map(i=>new Float32Array([i,0,0,1,0,0,...(stride===9 ? [0,0,1] : [])]))
 const api={getOxdnaTrajectoryMeta:async()=>({n_frames:3,markers:[]}),
   getOxdnaTrajectory:vi.fn(async()=>({ready:true,keys,frames})),
   getOxdnaTrajectoryBin:vi.fn()}
 const display=initOxdnaDisplay({api,designRenderer:{applyFemPositions:vi.fn()},getCurrentRepr:()=> 'full'})
 await display.loadTrajectory('job')
 expect((await display.prepareInteractivePreview()).ok).toBe(true)
 expect(api.getOxdnaTrajectoryBin).not.toHaveBeenCalled()
 expect(api.getOxdnaTrajectory).toHaveBeenCalledTimes(1)
 expect(display.showTrajectoryPreview(1)).toBe(true)
 display.stopAndRestore()
})

it('joins EM endpoint readiness to interpolation and restores the original clock on detach',async()=>{
 const renderer={applyFemPositions:vi.fn()}
 const api={getOxdnaTrajectory:async()=>({ready:true,keys:[['h',0,'FORWARD']],frames:[[0,0,0,1,0,0],[1,0,0,1,0,0]]})}
 const d=initOxdnaDisplay({api,designRenderer:renderer})
 await d.loadTrajectory('job')
 const key=d.trajectoryPreparationKey();let release
 d.setEMPlaybackPreparation(()=>new Promise(r=>{release=r}))
 expect(d.smoothFrameDuration()).toBe(500)
 expect(d.trajectoryPreparationKey()).not.toBe(key)
 let done=false;const pending=d.ensureInterpolationFrames(0,1).then(ok=>{done=true;return ok})
 await Promise.resolve();expect(done).toBe(false)
 release(true);expect(await pending).toBe(true)
 d.setEMPlaybackPreparation(null);expect(d.smoothFrameDuration()).toBeUndefined()
 d.stopAndRestore()
})
