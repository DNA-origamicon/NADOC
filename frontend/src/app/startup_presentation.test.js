// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { prepareWelcomePresentation, finishWelcomePresentation, initRightSidebarTabs } from './startup_presentation.js'
import { initRightSidebarTabs as createSidebar } from '../ui/right_sidebar_tabs.js'

vi.mock('../ui/right_sidebar_tabs.js', () => ({ initRightSidebarTabs: vi.fn(() => ({ open: vi.fn() })) }))
afterEach(() => { finishWelcomePresentation(); localStorage.clear(); document.body.replaceChildren() })

it('applies saved appearance before the list and reuses its sidebar in the editor', () => {
  localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ textScale: 1.25, theme: 'light' }))
  document.body.innerHTML = '<div id="left-panel"></div><div id="right-panel"></div><span style="font-size:12px">Label</span>'
  prepareWelcomePresentation()
  expect(document.documentElement.dataset.nadocTheme).toBe('light')
  expect(document.documentElement.style.getPropertyValue('--text-base')).toBe('18.75px')
  expect(document.querySelector('span').style.fontSize).toContain('--nadoc-text-scale')
  expect(document.getElementById('left-panel').classList.contains('hidden')).toBe(true)
  expect(initRightSidebarTabs({ document })).toBe(createSidebar.mock.results[0].value)
  expect(createSidebar).toHaveBeenCalledOnce()
})
