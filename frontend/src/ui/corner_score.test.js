// @vitest-environment jsdom
import { expect, it } from 'vitest'
import { createCornerScore } from './corner_score.js'

it('explains coverage thresholds and exposes four expandable details', () => {
  const score = createCornerScore()
  expect(score.button.textContent).toBe('Score: —')
  expect(score.button.title).toContain('Coverage is not geometry validation')
  expect(score.details.hidden).toBe(true)
  score.button.click()
  expect(score.button.getAttribute('aria-expanded')).toBe('true')
  expect(score.details.querySelectorAll('p')).toHaveLength(4)
  for (const [value, tone] of [[0, 'red'], [49, 'red'], [50, 'yellow'], [99.99, 'yellow'], [100, 'green']]) {
    score.update({ value, geometry_pending: true, geometry: 'Pending — after Apply' })
    expect(score.button.dataset.tone).toBe(tone)
    expect(score.details.querySelector('[data-score-detail=geometry] .corner-score-spinner')).not.toBeNull()
  }
  score.update({ value: 100, geometry: 'Passed' })
  expect(score.details.querySelector('.corner-score-spinner')).toBeNull()
  score.update()
  expect(score.button.dataset.tone).toBe('unknown')
  expect(score.details.textContent).not.toContain('Passed')
})
