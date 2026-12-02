import { afterEach, expect, it, vi } from 'vitest'

const { viewers } = vi.hoisted(() => ({ viewers: [] }))
vi.mock('./geometry_review_viewer.js', () => ({ createAttachmentReviewViewer: vi.fn(() => {
  const viewer = { controls: { addEventListener: vi.fn(), update: vi.fn() },
    fit: vi.fn(), focusAttachments: vi.fn(), setRepresentation: vi.fn(), dispose: vi.fn(), isRendered: () => true }
  viewers.push(viewer)
  return viewer
}) }))
vi.mock('./molecular_placement_audit.js', () => ({
  auditStrandColorMap: () => new Map(), auditDefectRows: () => [], copyAuditCameraState: vi.fn(),
}))
import { mountGeometryReview } from './nanoparticle_distal_review.js'

afterEach(() => { document.body.replaceChildren(); viewers.length = 0 })

it('shows every attachment closure, clearance and both root bonds and releases all views', () => {
  const host = document.createElement('div'); document.body.append(host)
  const anchor = { distance_nm: 16, closure_nm: .001, duplex_clearance_nm: .2, roots_nm: { viewer: .17, export: .2 } }
  const measurements = { nearest_anchor_nm: 16, core_clearance_nm: .5, anchors: Array.from({length:4},()=>({...anchor})) }
  const model = { nucleotides: [], diagnostics: { n_clashes: 0, piercing: { n_pierced: 0 } } }
  const review = mountGeometryReview(host, { multi_anchor:true, label:'Four-anchor review',notice:'All links are constrained',
    current:model,candidate:model,measurements:{current:measurements,candidate:measurements},
    construction:['F1: Add Helix 1'],limitations:['Isolated proposal'],displacement:{n_displaced:10,max_nm:2} })
  expect(host.querySelector('h2').textContent).toBe('Four-anchor review')
  expect(host.querySelector('.gr-notice').textContent).toBe('All links are constrained')
  expect(host.querySelectorAll('[data-ref="metrics"] tr')).toHaveLength(23)
  for (let i=1; i<=4; i++) {
    expect(host.textContent).toContain(`Attachment ${i}: closure error`)
    expect(host.textContent).toContain(`Attachment ${i}: duplex clearance`)
    expect(host.textContent).toContain(`Attachment ${i}: viewer root bond`)
    expect(host.textContent).toContain(`Attachment ${i}: export root bond`)
  }
  expect(review.isRendered()).toBe(true)
  host.querySelector('[data-ref="focus"]').click()
  expect(viewers[0].focusAttachments).toHaveBeenCalledOnce()
  host.querySelector('[data-ref="fit"]').click()
  expect(viewers[0].fit).toHaveBeenCalledOnce()
  const select = host.querySelector('select')
  select.value = 'ballstick'; select.dispatchEvent(new Event('change'))
  expect(viewers[0].setRepresentation).toHaveBeenCalledWith('ballstick')
  review.dispose()
  expect(host.children).toHaveLength(0)
  expect(review.isRendered()).toBe(false)
  review.dispose()
  for (const viewer of viewers) expect(viewer.dispose).toHaveBeenCalledOnce()
})
