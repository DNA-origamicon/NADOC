import { el } from './primitives/dom.js'
import './corner_score.css'

/** Coverage is advice, never a molecular validation certificate. */
export function createCornerScore() {
  const explanation = 'Exact lookup coverage: green 100%, yellow 50–99%, red below 50%. Coverage is not geometry validation. Click for details.'
  const button = el('button', { className: 'corner-score', attrs: {
    type: 'button', title: explanation, 'aria-expanded': 'false', 'aria-controls': 'corner-score-details',
  } })
  const details = el('div', { id: 'corner-score-details', className: 'corner-score-details' })
  details.hidden = true
  button.addEventListener('click', () => {
    details.hidden = !details.hidden
    button.setAttribute('aria-expanded', String(!details.hidden))
  })
  function update(score = {}) {
    const value = Number.isFinite(score.value) ? Math.max(0, Math.min(100, score.value)) : null
    const tone = value === null ? 'unknown' : value === 100 ? 'green' : value >= 50 ? 'yellow' : 'red'
    button.dataset.tone = tone
    button.textContent = `Score: ${value === null ? '—' : `${Math.floor(value)}%`}`
    button.title = `${explanation}\n${score.coverage || 'Select a cluster to assess lookup coverage.'}`
    details.replaceChildren()
    for (const [label, key, fallback] of [
      ['Coverage', 'coverage', 'Not assessed.'],
      ['Routing constraints', 'routing', 'Not assessed.'],
      ['Motif consistency', 'motif', 'Not assessed.'],
      ['Geometry validation', 'geometry', 'Not assessed.'],
    ]) {
      const line = el('p', { attrs: { 'data-score-detail': key }, children: [el('strong', { text: `${label}: ` })] })
      if ((key === 'geometry' && score.geometry_pending) || (key === 'coverage' && score.pending)) {
        line.append(el('span', { className: 'corner-score-spinner', attrs: { 'aria-hidden': 'true' } }))
      }
      line.append(document.createTextNode(score[key] || fallback))
      details.append(line)
    }
  }
  update()
  return { button, details, update }
}
