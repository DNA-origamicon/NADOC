// @vitest-environment jsdom
import { describe, it, expect } from 'vitest'
import { setDisclosureIcon, setDisclosureLabel, disclosureMarkup } from './disclosure.js'

describe('Option A disclosures', () => {
  it('replaces legacy rotation without accumulating icons and preserves the trigger', () => {
    const arrow = document.createElement('span')
    arrow.className = 'icon--rotates is-collapsed'
    arrow.style.transform = 'rotate(90deg)'
    arrow.dataset.icon = 'chevron-down'
    setDisclosureIcon(arrow, true)
    const openPath = arrow.querySelector('path').getAttribute('d')
    setDisclosureIcon(arrow, false)
    expect(arrow.querySelectorAll('svg')).toHaveLength(1)
    expect(arrow.querySelector('path').getAttribute('d')).not.toBe(openPath)
    expect(arrow.style.transform).toBe('')
    expect(arrow.classList.contains('icon--rotates')).toBe(false)
    expect(arrow.dataset.disclosureOpen).toBe('false')
    expect(arrow.hasAttribute('data-icon')).toBe(false)
  })
  it('keeps labels stable and exposes expanded state', () => {
    const button = document.createElement('button')
    for (const open of [true, false]) {
      setDisclosureLabel(button, open, 'Details')
      expect(button.textContent.trim()).toBe('Details')
      expect(button.getAttribute('aria-expanded')).toBe(String(open))
      expect(button.firstElementChild.getAttribute('aria-hidden')).toBe('true')
    }
  })
  it('renders the same registry geometry in string templates', () => {
    const node = document.createElement('div')
    node.innerHTML = disclosureMarkup(false)
    expect(node.querySelector('svg').getAttribute('width')).toBe('16')
    expect(node.querySelector('path').getAttribute('d')).toBe('m9 18 6-6-6-6')
  })
})
