import { afterEach, expect, it, vi } from 'vitest'
import { chooseOrigamiImportOptions, importReconstructionMessage, importRelaxationMessage,
  showRelaxation, showReconstruction } from './import_origami_options.js'
afterEach(() => document.body.replaceChildren())
const check = (modal, name) => { modal.querySelector(`[name="${name}"]`).checked = true }
it('defaults to ordinary import and allows opting in to relaxation and reconstruction', async () => {
  let result = chooseOrigamiImportOptions()
  let modal = document.querySelector('.origami-import-options')
  expect([...modal.querySelectorAll('input')].map(input => input.checked)).toEqual([false, false])
  expect(modal.textContent).toContain('Reconstruct features for NADOC?')
  modal.querySelector('.modal__body button').click()
  expect(await result).toEqual({ relaxOrigami: false, reconstruct: false })
  result = chooseOrigamiImportOptions()
  modal = document.querySelector('.origami-import-options')
  check(modal, 'relax-origami')
  modal.querySelector('.modal__body button').click()
  expect(await result).toEqual({ relaxOrigami: true, reconstruct: false })
  result = chooseOrigamiImportOptions()
  modal = document.querySelector('.origami-import-options')
  check(modal, 'reconstruct-features')
  modal.querySelector('.modal__body button').click()
  expect(await result).toEqual({ relaxOrigami: false, reconstruct: true })
})
it('cancels without choosing import options', async () => {
  const result = chooseOrigamiImportOptions()
  document.querySelector('.origami-import-options .modal__close').click()
  expect(await result).toBeNull()
})
it('reports partial fits accurately', () => {
  expect(importRelaxationMessage({ status: 'skipped', message: 'Requires a planar layout.' }))
    .toBe('Imported without relaxation. Requires a planar layout.')
  expect(importRelaxationMessage({ status: 'applied', rigid_bundle_sizes: [22, 22, 22, 22],
    before: { max_excess_nm: 10 }, after: { max_excess_nm: 12 }, optimizer_converged: false }))
    .toContain('10.00 → 12.00 nm. Partial fit')
})
it('reports reconstruction receipts and refusals', () => {
  expect(importReconstructionMessage(undefined)).toBeNull()
  expect(importReconstructionMessage({ status: 'reconstructed', operations: 80,
    notes: ['59 helix tracks span the full source array'] }))
    .toBe('Reconstructed from 80 native editing steps; history verified by independent replay. Note: 59 helix tracks span the full source array.')
  const refused = { status: 'refused', code: 'reconstruction_unsupported',
    detail: 'This import has features without a native editor operation yet', items: ['3 off-lattice helices'] }
  expect(importReconstructionMessage(refused))
    .toBe('Imported without reconstruction: This import has features without a native editor operation yet (3 off-lattice helices).')
  const toast = vi.fn()
  showReconstruction(refused, toast)
  expect(toast.mock.calls[0][1]).toEqual({ severity: 'warning', duration: 12000 })
  showReconstruction(null, toast)
  expect(toast).toHaveBeenCalledOnce()
})

it('requires acknowledgement for skipped and incomplete relaxation only', () => {
  const toast = vi.fn()
  const report = { status: 'applied', before: { max_excess_nm: 2 }, after: { max_excess_nm: 1 }, rigid_bundle_sizes: [1] }
  showRelaxation({ status: 'skipped' }, toast)
  showRelaxation({ ...report, optimizer_converged: false }, toast)
  showRelaxation({ ...report, optimizer_converged: true }, toast)
  expect(toast.mock.calls.map(call => call[1])).toEqual([{ severity: 'warning' }, { severity: 'warning' }, 8000])
})
