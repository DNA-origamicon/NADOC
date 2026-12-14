/** Persistent verdict; it must remain visible when the longer solve ends or fails. */
export function updateJoinCompatibility(panel, {method, faceStage, compatibility, helixLabel = id=>id}) {
  let box = panel.querySelector('[data-join-compatibility]')
  if (!box) {
    box = document.createElement('div')
    box.dataset.joinCompatibility = ''
    box.setAttribute('role','status'); box.setAttribute('aria-live','polite')
    box.innerHTML = '<strong></strong><span></span>'
    const body = panel.querySelector('.join-panel-body')
    if (body) body.prepend(box)
    else panel.querySelector('[data-join-status]').before(box)
  }
  box.hidden = method !== 'end_to_side' || faceStage !== 'review' || !compatibility
  const state = compatibility?.state ?? 'checking'
  box.dataset.state = state
  const labels = {compatible:'Direction compatible', incompatible:compatibility?.kind==='alignment' ? 'Attachment alignment incompatible' : 'Direction incompatible', unavailable:'Direction unavailable', checking:'Checking attachment directions…'}
  box.querySelector('strong').textContent = labels[state] ?? labels.checking
  const pairs = compatibility?.pairs ?? []
  const names = pairs.slice(0,3).map(p=>`${helixLabel(p.host)} ↔ ${helixLabel(p.stem)}`)
  if (pairs.length>3) names.push(`and ${pairs.length-3} more pairs`)
  box.querySelector('span').textContent = [compatibility?.reason, names.length ? `Helices ${names.join(', ')}.` : ''].filter(Boolean).join(' ')
}
