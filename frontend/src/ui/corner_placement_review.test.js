import { afterEach, expect, it, vi } from 'vitest'

const { viewers } = vi.hoisted(() => ({ viewers: [] }))
vi.mock('./geometry_review_viewer.js', () => ({ createAttachmentReviewViewer: () => {
  const view = { controls: { addEventListener: vi.fn(), update: vi.fn() }, focusAtoms: vi.fn(),
    fit: vi.fn(), setRepresentation: vi.fn(), dispose: vi.fn(), isRendered: () => true }
  viewers.push(view); return view
} }))
vi.mock('./molecular_placement_audit.js', () => ({ auditStrandColorMap: () => new Map(),
  auditDefectRows: () => [{ text: 'Current PIERCING: exact bond and ring' }], copyAuditCameraState: vi.fn() }))
import { mountGeometryReview, cornerConstructionLabels } from './corner_placement_review.js'

afterEach(() => { document.body.replaceChildren(); viewers.length = 0 })

it('explains the isolated proposal, shows every junction and preserves focus/representation controls', () => {
  const host = document.createElement('div'); document.body.append(host)
  const metrics = { max_covalent_nm: .19, clashes: 0, piercings: 0 }
  const model = { diagnostics: { n_clashes: 0, clash_threshold_nm: .08, piercing: { n_pierced: 0 }, max_junction_covalent_nm: .19 } }
  const evidence = { label: 'Corner — 2HB', current: model, candidate: model,
    displacement: { n_displaced: 50 }, construction: ['F1: Extrude 1'], candidate_process: ['Separate candidate evaluation'],
    limitations: ['No production promotion'], junctions: [{ label: 'Helix 0:42 → helix 2:45',
      insert_bases: 3, atom_serials: [1, 2, 3], max_displacement_nm: .8, current: metrics, candidate: metrics }],
    phase_sweep: { cases: [{ candidate_invalid_atoms: 0, candidate_clashes: 0, candidate_piercings: 0,
      candidate_max_covalent_nm: .19, current_invalid_atoms: 4 }] } }
  const review = mountGeometryReview(host, evidence)
  expect(host.textContent).toContain('Candidate is isolated and not approved')
  expect(host.textContent).toContain('F1: Extrude 1')
  expect(host.textContent).toContain('Heavy-atom contacts < 0.080 nm')
  expect(host.textContent).toContain('Changed atoms — no detected defects')
  expect(host.textContent).toContain('1/1 native 2HB cases pass')
  expect(host.textContent).toContain('1 Current builds contain nonfinite atoms')
  host.querySelector('[data-ref="junctions"] button').click()
  expect(viewers[0].focusAtoms).toHaveBeenCalledWith([1, 2, 3])
  const select = host.querySelector('select'); select.value = 'full'; select.dispatchEvent(new Event('change'))
  expect(viewers[0].setRepresentation).toHaveBeenCalledWith('full')
  expect(review.isRendered()).toBe(true)
  review.dispose(); review.dispose()
  expect(host.children).toHaveLength(0)
  for (const view of viewers) expect(view.dispose).toHaveBeenCalledOnce()
})

it('explains a whole-model veto and does not imply missing phase qualification passed', () => {
  const host = document.createElement('div'); document.body.append(host)
  const model = { diagnostics: { n_clashes: 0, clash_threshold_nm: .08, piercing: { n_pierced: 0 }, max_junction_covalent_nm: .19 } }
  const review = mountGeometryReview(host, { label: 'Screened Corner', current: model, candidate: model,
    review_notice: 'Candidate fitting review.', review_detail: 'Geometric checks only.',
    displacement: { n_displaced: 0 }, construction: [], candidate_process: [], limitations: [], junctions: [],
    evaluation_events: [{ stage: 'whole-model-veto', passed: false }] })
  expect(host.querySelector('[data-ref="notice"]').textContent).toContain('retains Current placement exactly')
  expect(host.querySelector('[data-ref="detail"]').textContent).toBe('Geometric checks only.')
  expect(host.querySelector('[data-ref="phases"]').textContent).toContain('not completed')
  review.dispose()
})


it('shows native selections and parameters without exposing internal operation identifiers', () => {
  const labels = cornerConstructionLabels({ schema: 'nadoc.corner-fit-review.v1',
    construction: ['F1: Extrude 1 — raw', 'F2: Make Cluster 1 — raw', 'F3: Corner 1 — raw'],
    current_design: { helices: [{ id: 'h1', label: 7 }], feature_log: [
      { op_kind: 'bundle-create', params: { length_bp: 168, cells: [[0, 1]], lattice_type: 'HONEYCOMB', plane: 'XY', strand_filter: 'both' } },
      { feature_type: 'cluster_create', cluster_snapshot: { id: 'private-id', name: 'Corner group', helix_ids: ['h1'] } },
      { op_kind: 'corner', params: { cluster_id: 'private-id', position_bp: 73, angle_deg: 90, direction_deg: 15 } },
    ] } })
  expect(labels[0]).toContain('168 bp; cells (0, 1)')
  expect(labels[1]).toContain('helices 7')
  expect(labels[2]).toContain('90° at 73 bp, direction 15°; cluster Corner group')
  expect(labels.join('')).not.toContain('private-id')
})

it('distinguishes exact lookup misses from geometrically validated phase hits', () => {
  const host = document.createElement('div'); document.body.append(host)
  const model = { diagnostics: { n_clashes: 0, clash_threshold_nm: .08, piercing: { n_pierced: 0 }, max_junction_covalent_nm: .16 } }
  const review = mountGeometryReview(host, { label: 'Lookup', current: model, candidate: model,
    displacement: { n_displaced: 0 }, construction: [], candidate_process: [], limitations: [], junctions: [],
    lookup_phase_sweep: { cases: [{ lookup_screen: { passed: true } }, { error: 'LOOKUP_MISS', native_display_error: 'nonfinite projection' }, { lookup_screen: { passed: false } }] } })
  const text = host.querySelector('[data-ref="phases"]').textContent
  expect(text).toContain('1/3 bp phase classes matched')
  expect(text).toContain('1 were rejected as lookup misses')
  expect(text).toContain('Remaining cases: 1')
  expect(text).toContain('1 native authoring responses failed')
  expect(text).not.toContain('21 honeycomb')
  review.dispose()
})
