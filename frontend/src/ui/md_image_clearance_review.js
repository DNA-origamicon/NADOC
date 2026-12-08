/** Independent of the production wizard's rotational-diffusion override. */
export function mountImageClearanceReview(container, report, submitButton) {
  const data = report || {
    status: 'unknown', requires_override: false,
    detail: 'Periodic-image clearance was not provided. Simulation can still be submitted.',
  }
  // Unknown/malformed results must not look like a successful measurement.
  const pending = data.status === 'verify_on_resume' && data.requires_override === false
  const needsReview = (!pending && !['pass', 'not_applicable'].includes(data.status)) || !!data.requires_override
  const heading = document.createElement('strong')
  heading.textContent = 'Periodic-image clearance'
  container.appendChild(heading)
  container.style.cssText = `border:1px solid ${needsReview ? '#d29922' : '#30363d'};border-radius:4px;padding:8px;margin-bottom:10px;line-height:1.5`
  const detail = document.createElement('div')
  const gaps = data.axis_gaps_nm
  if (Array.isArray(gaps) && gaps.length === 3 && gaps.every(Number.isFinite)) {
    const measurements = document.createElement('div')
    measurements.textContent = `Envelope gaps X / Y / Z: ${gaps.map(v => v.toFixed(2)).join(' / ')} nm. Recommended minimum: ${Number(data.recommended_gap_nm).toFixed(2)} nm.`
    container.appendChild(measurements)
  }
  detail.textContent = data.detail || 'Clearance could not be verified.'
  container.appendChild(detail)
  if (data.coordinate_source) {
    const source = document.createElement('div')
    source.textContent = `Starting coordinates: ${data.coordinate_source}; cell: ${data.cell_source}.`
    source.style.color = '#8b949e'
    container.appendChild(source)
  }
  if (needsReview) {
    const note = document.createElement('div')
    note.textContent = 'Advisory: geometry review does not prevent simulation submission.'
    container.appendChild(note)
  }
  submitButton.disabled = false
  return { canSubmit: () => true, overridden: () => false }
}
