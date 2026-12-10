// @vitest-environment jsdom
import { expect, it } from 'vitest'
import { initJobCreationProgress } from './job_creation_progress.js'

it('reports completed steps, clears busy state, and resets for a retry', () => {
  const root = document.createElement('div')
  const button = document.createElement('button')
  const progress = initJobCreationProgress({ modal: { root }, button })
  const bar = root.querySelector('progress')
  expect(bar.parentElement.hidden).toBe(true)
  progress.start()
  expect(button.getAttribute('aria-busy')).toBe('true')
  expect(bar.parentElement.hidden).toBe(false)
  expect(bar.value).toBe(0)
  progress.saving()
  expect(bar.value).toBe(50)
  expect(root.textContent).toContain('50%')
  progress.complete()
  expect(bar.value).toBe(100)
  progress.reset()
  expect(button.hasAttribute('aria-busy')).toBe(false)
  expect(button.classList.contains('job-creation-busy')).toBe(false)
  expect(bar.parentElement.hidden).toBe(true)
  progress.start()
  expect(bar.value).toBe(0)
})
