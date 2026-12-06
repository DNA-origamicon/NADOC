/** Sidebar stacks reparent the initialized panel into a scrolling column. */
export function featureLogScrollContainer(element, fallback) {
  return element.closest?.('.sidebar-column-body') ?? fallback
}

/** Keep the scrub handle reachable without changing its logical history position. */
export function createFeatureScrubRail({ thumb, rail, scrollContainer, header }) {
  let targetY = 0

  let observedColumn = null
  function refresh() {
    const viewportElement = featureLogScrollContainer(rail, scrollContainer)
    if (observedColumn !== viewportElement) {
      if (observedColumn && observedColumn !== scrollContainer) observer.unobserve(observedColumn)
      observedColumn = viewportElement
      observer.observe(viewportElement)
    }
    const railRect = rail.getBoundingClientRect()
    const viewport = viewportElement.getBoundingClientRect()
    if (!railRect.height || !viewportElement.clientHeight) return
    // Include the border and focus-like shadow in the visible handle bounds.
    const radius = thumb.getBoundingClientRect().height / 2 + 2
    const top = viewport.top + viewportElement.clientTop
    const headerRect = header.getBoundingClientRect()
    const visibleTop = Math.max(top, headerRect.height ? headerRect.bottom : top, railRect.top)
    const visibleBottom = Math.min(top + viewportElement.clientHeight, railRect.bottom)
    if (visibleBottom - visibleTop < radius * 2) return
    const y = Math.max(visibleTop + radius, Math.min(visibleBottom - radius, railRect.top + targetY))
    thumb.style.top = `${y - railRect.top}px`
  }

  // Scroll does not bubble. Capture descendant-column scrolls after reparenting.
  scrollContainer.addEventListener('scroll', refresh, { passive: true, capture: true })
  const observer = new ResizeObserver(refresh)
  observer.observe(scrollContainer)
  observer.observe(header)
  return {
    setPosition(y) {
      targetY = y
      thumb.style.top = `${y}px`
      refresh()
    },
  }
}
