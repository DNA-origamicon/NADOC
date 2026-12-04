import { themeLegacyStyle } from './legacy_theme.js'

const activeObservers = new WeakMap()

/** Scale legacy pixel-sized text alongside token-based text, without scaling canvases. */
export function scaledFontSize(value) {
  return /^\d+(?:\.\d+)?px$/.test(value.trim()) ? `calc(${value.trim()} * var(--nadoc-text-scale, 1))` : value
}
export function initTextScaling(doc = document) {
  // Welcome hands over to runtime; never observe the same DOM twice.
  activeObservers.get(doc)?.disconnect()
  const scaleStyle = (style, theme = true) => {
    if (theme) themeLegacyStyle(style)
    const current = style?.getPropertyValue('font-size')
    if (!current) return
    const scaled = scaledFontSize(current)
    if (scaled !== current) style.setProperty('font-size', scaled, style.getPropertyPriority('font-size'))
  }
  const rules = list => {
    for (const rule of list || []) {
      scaleStyle(rule.style)
      if (rule.cssRules) rules(rule.cssRules)
    }
  }
  for (const sheet of doc.styleSheets) { try { rules(sheet.cssRules) } catch { /* Cross-origin styles are owned by their provider. */ } }
  const scan = root => {
    if (root.nodeType !== 1) return
    scaleStyle(root.style, !['viewport-container', 'canvas'].includes(root.id))
    for (const el of root.querySelectorAll('[style]')) scaleStyle(el.style, !['viewport-container', 'canvas'].includes(el.id))
  }
  scan(doc.body)
  const observer = new MutationObserver(records => {
    const added = new Set(), styled = new Set()
    for (const record of records) {
      if (record.type === 'attributes') styled.add(record.target)
      else for (const node of record.addedNodes) if (node.nodeType === 1) added.add(node)
    }
    const hasAddedAncestor = node => {
      for (let parent = node.parentElement; parent; parent = parent.parentElement) if (added.has(parent)) return true
      return false
    }
    // Panel construction can add a parent and many children in one batch. Scan
    // each subtree once, and coalesce repeated style writes to the same element.
    for (const node of added) if (node.isConnected && !hasAddedAncestor(node)) scan(node)
    for (const node of styled) if (node.isConnected && !added.has(node) && !hasAddedAncestor(node)) {
      scaleStyle(node.style, !['viewport-container', 'canvas'].includes(node.id))
    }
  })
  observer.observe(doc.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['style'] })
  activeObservers.set(doc, observer)
  return () => {
    observer.disconnect()
    if (activeObservers.get(doc) === observer) activeObservers.delete(doc)
  }
}
