// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { initOxdnaJobWizard } from './oxdna_job_wizard.js'

afterEach(() => document.body.replaceChildren())

it('keeps a failed preparation open with its error and permits a successful retry', async () => {
  const save = vi.fn()
    .mockResolvedValueOnce({ job_id: 'failed', status: 'failed', error: 'Preparation failed: missing input' })
    .mockResolvedValueOnce({ job_id: 'ready', status: 'queued' })
  const wizard = initOxdnaJobWizard({
    getJobs: () => [{ job_id: 'parent', status: 'completed' }], spawnProduction: save,
  })
  wizard.open('production')
  const modal = document.querySelector('.modal--oxdna-wizard')
  const tabs = modal.querySelectorAll('.wizard-tab')
  tabs[tabs.length - 1].click()
  const create = [...modal.querySelectorAll('button')].find(b => b.textContent === 'Create job')
  create.click()
  await vi.waitFor(() => expect(modal.querySelector('.oxdna-wizard-submit-error').textContent).toContain('Preparation failed: missing input'))
  expect(modal.isConnected).toBe(true)
  expect(create.disabled).toBe(false)
  expect(create.hasAttribute('aria-busy')).toBe(false)
  create.click()
  await vi.waitFor(() => expect(modal.isConnected).toBe(false))
  expect(save).toHaveBeenCalledTimes(2)
})
