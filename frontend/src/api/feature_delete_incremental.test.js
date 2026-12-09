import { beforeEach, expect, it, vi } from 'vitest'
import { _syncFromDesignResponse, resetRevisionWatermark } from './client.js'
import { store } from '../state/store.js'

const design = color => ({ id: 'incremental-delete', helices: [], strands: [{ id: 's', color, domains: [] }],
  crossovers: [], forced_ligations: [], feature_log: [] })
beforeEach(() => {
  resetRevisionWatermark()
  global.fetch = vi.fn(() => { throw new Error('Incremental response must not fetch geometry') })
})

it('recolors without discarding geometry or axes', async () => {
  const geometry = [{ helix_id: 'h' }], axes = { h: {} }
  store.setState({ currentDesign: design('#00ff00'), currentGeometry: geometry, currentHelixAxes: axes,
    strandColors: { s: 0x00ff00 } })
  await _syncFromDesignResponse({ design: design('#ff0000'), revision: 10,
    geometry_unchanged: true, appearance_changed: true }, { persistAfterPaint: true })
  expect(store.getState().currentGeometry).toBe(geometry)
  expect(store.getState().currentHelixAxes).toBe(axes)
  expect(store.getState().strandColors.s).toBe(0xff0000)
  expect(fetch).not.toHaveBeenCalled()
})

it('merges both posed and straight patches without dropping unaffected helices', async () => {
  const retained = { helix_id: 'other', bp_index: 0, direction: 'FORWARD', backbone_position: [1, 2, 3] }
  const axes = { other: { start: [0, 0, 0], end: [0, 0, 2] } }
  store.setState({ currentDesign: design(null), currentGeometry: [retained], currentHelixAxes: axes,
    straightGeometry: [retained], straightHelixAxes: axes })
  await _syncFromDesignResponse({ design: design(null), revision: 11, nucleotides: [],
    partial_geometry: true, changed_helix_ids: ['deleted'],
    straight_geometry_partial: true, straight_positions_by_helix: {} }, { persistAfterPaint: true })
  expect(store.getState().currentGeometry).toContain(retained)
  expect(store.getState().straightGeometry).toContain(retained)
  expect(store.getState().straightHelixAxes).toBe(axes)
  expect(fetch).not.toHaveBeenCalled()
})

it('does not mistake a straight patch for a complete missing straight scene', async () => {
  store.setState({ currentDesign: design(null), currentGeometry: [{ helix_id: 'other' }], straightGeometry: null })
  await _syncFromDesignResponse({ design: design(null), revision: 12, nucleotides: [],
    partial_geometry: true, changed_helix_ids: ['deleted'],
    straight_geometry_partial: true, straight_positions_by_helix: {} }, { persistAfterPaint: true })
  expect(store.getState().straightGeometry).toBeNull()
})
