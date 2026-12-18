import { createModal } from './primitives/modal.js'
import { showToast } from './toast.js'

/**
 * caDNAno / scadnano import options. Resolves `{ relaxOrigami, reconstruct }`, or null when cancelled.
 * `reconstruct` asks the server to rebuild the import from ordinary NADOC features
 * (see backend/api/import_reconstruction_recording.py); on refusal the ordinary import is kept.
 */
export function chooseOrigamiImportOptions() {
  return new Promise(resolve => {
    const body = document.createElement('div')
    body.innerHTML = `<label><input type="checkbox" name="reconstruct-features"> Reconstruct features for NADOC?</label>
      <p>Rebuild the design from ordinary NADOC editing steps (helices, strands, crossovers, loops/skips, sequences) instead of one captured import step, so its history can be edited, split and replayed. The rebuild is accepted only if it reproduces the imported design exactly; otherwise the ordinary import is kept and the reason is shown. Large designs can take a few minutes.</p>
      <label><input type="checkbox" name="relax-origami"> Relax after import (experimental)</label>
      <p>Move detected rigid bodies to reduce stretched bonds while preventing clashes between their helix envelopes. Currently supports planar layouts. Clearance may increase bond stretch.</p>
      <p>If relaxation is unavailable, the design is imported with an explanation.</p>
      <button type="button">Import design</button>`
    const modal = createModal({ title: 'Origami import options', body,
      className: 'origami-import-options', onClose: () => resolve(null) })
    body.querySelector('button').addEventListener('click', () => {
      resolve({ relaxOrigami: body.querySelector('[name="relax-origami"]').checked,
        reconstruct: body.querySelector('[name="reconstruct-features"]').checked })
      modal.close()
    })
    modal.open()
  })
}

export function importRelaxationMessage(report) {
  if (report?.status === 'skipped') return `Imported without relaxation. ${report.message || 'Relaxation is unavailable for this design.'}`
  if (!report || report.status !== 'applied') return null
  return `Relaxation applied to ${report.rigid_bundle_sizes.length} rigid bodies. Maximum bond excess: ${report.before.max_excess_nm.toFixed(2)} → ${report.after.max_excess_nm.toFixed(2)} nm. ${report.optimizer_converged ? 'Local fit converged.' : 'Partial fit; optimizer did not converge.'}`
}

/** Toast text for the reconstruction receipt or refusal; null when reconstruction was not requested. */
export function importReconstructionMessage(report) {
  if (!report) return null
  if (report.status === 'reconstructed') {
    const notes = (report.notes ?? []).map(note => ` Note: ${note}.`).join('')
    return `Reconstructed from ${report.operations} native editing steps; history verified by independent replay.${notes}`
  }
  const items = (report.items ?? []).slice(0, 6).join('; ')
  return `Imported without reconstruction: ${report.detail ?? report.code}${items ? ` (${items}${(report.items?.length ?? 0) > 6 ? '; …' : ''})` : ''}.`
}

/** Toast the reconstruction receipt (info) or refusal (warning); nothing when not requested. */
export function showReconstruction(report, toast = showToast) {
  const message = importReconstructionMessage(report)
  if (message) toast(message, report.status === 'reconstructed' ? 10000 : { severity: 'warning', duration: 12000 })
}

export function showRelaxation(report, toast = showToast) {
  const message = importRelaxationMessage(report)
  if (message) toast(message, report.status === 'skipped' || !report.optimizer_converged
    ? { severity: 'warning' } : 8000)
}
