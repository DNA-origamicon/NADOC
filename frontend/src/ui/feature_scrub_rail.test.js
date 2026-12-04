import { afterEach, expect, it, vi } from 'vitest'
import { createFeatureScrubRail } from './feature_scrub_rail.js'

afterEach(() => vi.unstubAllGlobals())

it('rails offscreen positions below the sticky header or above the bottom, and restores them on scroll', () => {
  let resize
  vi.stubGlobal('ResizeObserver', class {
    constructor(callback) { resize = callback }
    observe() {}
  })
  const scrollContainer = document.createElement('div')
  Object.defineProperties(scrollContainer, {
    clientHeight: { value: 300 }, clientTop: { value: 1 },
  })
  scrollContainer.getBoundingClientRect = () => ({ top: 100 })
  let railTop = -400
  const rail = { getBoundingClientRect: () => ({ top: railTop, bottom: railTop + 2000, height: 2000 }) }
  const header = { getBoundingClientRect: () => ({ bottom: 140, height: 39 }) }
  const thumb = document.createElement('div')
  thumb.getBoundingClientRect = () => ({ height: 16 })
  const scrubber = createFeatureScrubRail({ thumb, rail, scrollContainer, header })
  const screenY = () => railTop + parseFloat(thumb.style.top)

  scrubber.setPosition(50)
  expect(screenY()).toBe(150)
  scrubber.setPosition(1800)
  expect(screenY()).toBe(391)
  scrubber.setPosition(650)
  expect(screenY()).toBe(250)
  railTop = -800
  scrollContainer.dispatchEvent(new Event('scroll'))
  expect(screenY()).toBe(150)
  railTop = -400
  scrollContainer.dispatchEvent(new Event('scroll'))
  expect(screenY()).toBe(250)
  railTop = -100
  resize()
  expect(screenY()).toBe(391)
})

it('tracks the scrolling column when the sidebar moves the panel after initialization', () => {
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} })
  const outer = document.createElement('div')
  const rail = document.createElement('div')
  const thumb = document.createElement('div')
  const header = document.createElement('div')
  outer.append(rail, header)
  rail.append(thumb)
  let scrollTop = 0
  rail.getBoundingClientRect = () => ({ top: 180 - scrollTop, bottom: 2180 - scrollTop, height: 2000 })
  thumb.getBoundingClientRect = () => ({ height: 16 })
  header.getBoundingClientRect = () => ({ bottom: 180, height: 30 })
  const scrubber = createFeatureScrubRail({ thumb, rail, scrollContainer: outer, header })
  scrubber.setPosition(1800)
  // initSidebarStack wraps the already-initialized controls in a new scroll owner.
  const column = document.createElement('div')
  column.className = 'sidebar-column-body'
  outer.append(column)
  column.append(rail, header)
  Object.defineProperties(column, { clientHeight: { value: 300 }, clientTop: { value: 0 } })
  column.getBoundingClientRect = () => ({ top: 140 })
  for (scrollTop of [0, 200, 600, 1000, 1400, 1600, 1700]) {
    column.dispatchEvent(new Event('scroll')) // scroll does not bubble
    const actual = rail.getBoundingClientRect().top + parseFloat(thumb.style.top)
    expect(actual).toBe(Math.min(1980 - scrollTop, 430))
  }
})
