// Persistence: guarded native authoring creates only __e2e__delta_oxdna fixtures.
// Global teardown removes files and project revisions after failure too. Job POST is intercepted; no native jobs.
import { expect, test } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import path from 'node:path'

test('Delta oxDNA assembly submission preserves the selected GPU and cluster', async ({ page }) => {
  test.setTimeout(120_000)
  page.setDefaultTimeout(15_000)
  const created = []
  await page.route('**/api/delta/status', route => route.fulfill({ json: { state: 'connected', who: 'test@delta' } }))
  await page.route('**/api/delta/availability**', route => route.fulfill({ json: { accounts: ['test-delta-gpu'], partitions: [{ partition: 'gpuA100x4', gpu_model: 'A100', gpus_free: 2, gpus_total: 4, cuda: true, selectable: true, state: 'UP', max_time: '2-00:00:00', wait_min: 12 }] } }))
  await page.route('**/api/simulate/recommendation**', route => route.fulfill({
    json: { gpu: { busy: false }, recommendation: { engine: 'oxdna', backend: 'CUDA' }, free_cores: 4 },
  }))
  await page.route('**/api/oxdna/jobs/estimate-disk', route => route.fulfill({ json: {
    warn: false, free_bytes: 100 * 1024 ** 3, predicted_bytes: 1024,
    free_after_bytes: 100 * 1024 ** 3,
  } }))
  await page.route(/\/api\/oxdna\/jobs$/, async route => {
    if (route.request().method() !== 'POST') return route.continue()
    const body = route.request().postDataJSON()
    created.push(body)
    await route.fulfill({ status: 201, json: {
      job_id: '__e2e__assembly-prepared', status: 'queued', backend: body.backend,
      device: body.device, design_name: '__e2e__delta_oxdna_assembly', stages: [], run_config: body,
    } })
  })

  const partPath = path.resolve('../workspace/__e2e__delta_oxdna_part.nadoc')
  execFileSync('.venv/bin/python', ['-c', `
import sys
from uuid import uuid4
from experiments.recorded_review_process import Process
from scripts.agent_structure_guard import publish
p = Process('__e2e__delta_oxdna')
p.append('bundle-create', {'_proof_version': 1, 'history_seed': str(uuid4()),
    'cells': [[0, 0]], 'length_bp': 32, 'name': '__e2e__delta_oxdna',
    'lattice_type': 'HONEYCOMB', 'ligate_adjacent': False}, 'Create helix')
publish(p.design, sys.argv[1])
`, partPath], { cwd: '..', env: { ...process.env, PYTHONPATH: '.' } })
  await page.goto(`/?doc=__e2e__delta_oxdna&open=${encodeURIComponent(partPath)}`)
  await page.waitForFunction(() => !!window.__nadocTest)
  await page.evaluate(async partPath => {
    const api = await import('/src/api/client.js')
    await api.createAssembly('__e2e__delta_oxdna_assembly')
    for (let i = 0; i < 2; i++) {
      if (!await api.addInstance({ source: { type: 'file', path: partPath }, name: `Part ${i + 1}`,
        transform: { values: [1, 0, 0, 25 * i, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] } })) throw new Error(api.lastErrorMessage())
    }
    window.__nadocTest.enterAssemblyMode()
  }, partPath)
  while (await page.locator('.sidebar-close:visible').count()) await page.locator('.sidebar-close:visible').first().click()
  await page.locator('.left-tab-btn[data-tab="dynamics"]').click()
  await page.locator('.engine-selector-btn[data-engine="oxdna"]').click()
  await expect(page.locator('#oxdna-jobs-new-btn')).toBeEnabled({ timeout: 15_000 })
  await page.locator('#oxdna-jobs-new-btn').click()
  const wizard = page.locator('.modal--oxdna-wizard')
  await expect(wizard).toBeVisible()
  const delta = wizard.locator('#wiz-delta-setup')
  await delta.locator('summary').click()
  await delta.getByRole('button', { name: /gpuA100x4/ }).click()
  await expect(page.locator('#oxdna-run-target-delta')).toBeChecked()
  await expect(page.locator('#oxdna-jobs-delta-pane')).toContainText('gpuA100x4')
  await wizard.locator('.wizard-tab', { hasText: 'Full configuration' }).click()
  await wizard.getByRole('button', { name: 'Create job' }).click()

  await expect.poll(() => created.length).toBe(1)
  await expect(wizard).toBeHidden()
  expect(created[0]).toMatchObject({ autostart: true, execution_target: 'alpine', cluster_name: 'delta', partition: 'gpuA100x4', slurm_resources: { account: 'test-delta-gpu' } })
})
