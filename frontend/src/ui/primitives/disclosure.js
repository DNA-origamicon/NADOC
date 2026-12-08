import { icon } from './icon.js'

/** Option A disclosure: one leading 16px registry chevron, right when closed. */
export function setDisclosureIcon(element, open) {
  if (!element) return
  element.classList.add('disclosure-icon')
  element.classList.remove('icon--rotates', 'is-collapsed')
  // This element now owns a rendered SVG; a later icon-inflation pass must not
  // restore its old static data-icon (which may describe the opposite state).
  element.removeAttribute('data-icon')
  element.removeAttribute('data-icon-inflated')
  element.style.transform = ''
  element.dataset.disclosureOpen = String(!!open)
  element.replaceChildren(icon(open ? 'chevron-down' : 'chevron-right'))
}

/** Markup for renderers which replace an entire row on every state change. */
export function disclosureMarkup(open) {
  return icon(open ? 'chevron-down' : 'chevron-right', { className: 'disclosure-icon' }).outerHTML
}

/** Stable text label with an independently rendered disclosure icon. */
export function setDisclosureLabel(element, open, label) {
  if (!element) return
  element.replaceChildren(icon(open ? 'chevron-down' : 'chevron-right', { className: 'disclosure-icon' }), ` ${label}`)
  element.classList.add('disclosure-toggle')
  element.setAttribute('aria-expanded', String(!!open))
}
