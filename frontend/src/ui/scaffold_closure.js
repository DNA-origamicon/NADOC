// The server owns closure. Adjacent free ends can be an intentional nick.
export function closureWarning(count) {
  if (!count) return null
  const badge = document.createElement('span')
  badge.className = 'scaffold-closure-warning'
  badge.style.cssText = 'color:var(--color-warning);font-size:var(--text-xs);white-space:nowrap'
  const label = count + ' closed scaffold' + (count === 1 ? '' : 's')
  badge.textContent = '⚠ ' + label
  badge.title = 'Closed scaffolds have no free ends. AutoScaffold can merge them where legal crossovers exist. AutoStaple can route with closed scaffolds. Use Nick to open a circle.'
  badge.setAttribute('aria-label', label + '. ' + badge.title)
  badge.setAttribute('role', 'img')
  badge.tabIndex = 0
  return badge
}
