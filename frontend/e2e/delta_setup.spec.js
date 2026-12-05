import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

// Reads an existing example into an ephemeral document. No design edits, saves,
// jobs, screenshots or external connections. Session cache is disabled by config;
// bridge credentials / playback scratch are removed by the standard teardown.
const DOC = '__e2e__delta-setup'
const API = `${process.env.NADOC_E2E_API_BASE || 'http://127.0.0.1:8002'}/api`

test('all engine cluster cards gate Delta login by radio and share the wizard session', async ({ page, request }) => {
  test.setTimeout(60000)
  let connected = false
  await page.route('**/api/delta/**', async route => {
    const action = new URL(route.request().url()).pathname.split('/').pop()
    if (action === 'connect') connected = true
    if (action === 'disconnect') connected = false
    if (action === 'availability') {
      await route.fulfill({ json: { checked_at: '2026-12-04T22:00:00Z', partitions: [
        { partition: 'gpuA100x4', gpu_model: 'a100', gpus_free: 2, gpus_total: 4, selectable: true, cuda: true, state: 'UP', max_time: '2-00:00:00', wait_min: 10, wait_basis: 'Median of your recent job starts' },
        { partition: 'gpuMI100x8', gpu_model: 'mi100', gpus_free: 8, gpus_total: 8, selectable: false, cuda: false, state: 'UP' },
      ] } })
      return
    }
    await route.fulfill({ json: action === 'profiles'
      ? { profiles: [{ name: 'delta', host: 'login.delta.ncsa.illinois.edu' }] }
      : { state: connected ? 'connected' : 'disconnected', who: connected ? 'test@delta' : null } })
  })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const response = await request.post(`${API}/design/load`, {
    data: { path: path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../Examples/2hb_xover_val.nadoc') },
    headers: { 'X-NADOC-Doc': DOC },
  })
  expect(response.ok()).toBeTruthy()
  await page.goto(`/?doc=${DOC}`)
  await page.waitForSelector('#canvas')
  await page.waitForFunction(() => !!window.__leftSidebar && !!window.__nadocTest)
  await page.evaluate(() => {
    for (const id of ['splash-screen', 'welcome-screen']) {
      document.getElementById(id)?.style.setProperty('display', 'none')
    }
    document.querySelectorAll('.left-tab-btn').forEach(button => { button.disabled = false })
    document.getElementById('left-panel')?.classList.remove('hidden', 'locked-hidden')
    window.__leftSidebar.selectTab('dynamics')
    document.getElementById('simulate-body')?.style.setProperty('display', 'block')
  })
  for (const engine of ['oxdna', 'mrdna', 'snupi']) {
    await page.click(`.engine-selector-btn[data-engine="${engine}"]`)
    const radio = page.locator(`#${engine}-run-target-delta`)
    if (!(await radio.isVisible())) await page.locator(`#${engine}-jobs-cluster-toggle`).click()
    const deltaPane = page.locator(`#${engine}-jobs-delta-pane`)
    await expect(deltaPane).toBeHidden()
    await radio.check()
    await expect(deltaPane).toBeVisible()
    await expect(deltaPane.getByRole('button', { name: 'Delta: Disconnected' })).toBeVisible()
    await page.locator(`#${engine}-run-target-alpine`).check()
    await expect(deltaPane).toBeHidden()
    await expect(page.locator(`#${engine}-jobs-alpine-pane`)).toBeVisible()
    await page.locator(`#${engine}-run-target-local`).check()
    await expect(deltaPane).toBeHidden()
  }
  await page.click('.engine-selector-btn[data-engine="namd"]')
  const card = page.locator('#md-jobs-cluster-card')
  if (!(await card.locator('#md-run-target-delta').isVisible())) {
    await page.locator('#md-jobs-cluster-toggle').click()
  }
  await expect(card.locator('#md-delta-connection-mount')).toBeHidden()
  await card.locator('#md-run-target-delta').check()
  await expect(card.locator('#md-delta-connection-mount')).toBeVisible()
  await card.locator('#md-run-target-alpine').check()
  await expect(card.locator('#md-delta-connection-mount')).toBeHidden()
  await expect(card.locator('#md-jobs-alpine-pane')).toBeVisible()
  await card.locator('#md-run-target-local').check()
  await expect(card.locator('#md-delta-connection-mount')).toBeHidden()
  await card.locator('#md-run-target-delta').check()
  await card.getByRole('button', { name: 'Delta: Disconnected' }).click()
  await expect(page.getByText('Connect to Delta (NCSA / ACCESS)', { exact: true })).toBeVisible()
  await page.locator('#cl-user').fill('test')
  await page.locator('#cl-pass').fill('mock-password')
  await page.locator('#cl-go').click()
  await expect(card.getByRole('button', { name: 'Delta: test@delta' })).toBeVisible()
  await expect(page.locator('#md-run-target-delta')).toBeChecked()
  await page.locator('#md-jobs-new-btn').click()
  const wizard = page.locator('.modal--wizard')
  const panel = wizard.locator('#wiz-delta-setup')
  await panel.locator('summary').click()
  await expect(panel).toHaveAttribute('open', '')
  await expect(panel).toContainText('Est. wait')
  await expect(panel).toContainText('10 min')
  await expect(panel).toContainText('gpuA100x4')
  await expect(panel.locator('a, li')).toHaveCount(0)
  await expect(wizard.locator('.wiz-target-card')).toHaveCount(3)
  await expect(wizard.locator('.wiz-target-card[data-target="local"] > div').nth(1)).toBeVisible()
  await expect(panel.getByRole('button', { name: 'Delta: test@delta' })).toBeVisible()
  const gpu = panel.getByRole('button', { name: /gpuA100x4/ })
  await expect(gpu).toBeVisible()
  await gpu.click()
  await expect(gpu).toHaveAttribute('aria-pressed', 'true')
  await expect(gpu).toContainText('2-00:00:00')
  await expect(page.locator('#md-run-target-delta')).toBeChecked()
  await expect(card.locator('[data-wizard-gpu-selection=delta]')).toContainText('gpuA100x4 · a100 · Time limit: 2-00:00:00')
  await panel.getByRole('textbox', { name: 'Delta Slurm account' }).fill('test-delta-gpu')
  await expect(wizard.getByRole('button', { name: /Next/ })).toBeEnabled()
  await expect(panel.getByRole('button', { name: /gpuMI100x8/ })).toBeDisabled()
  await panel.getByRole('textbox', { name: 'Delta Slurm account' }).fill('test-project-gpu')

  await panel.getByRole('button', { name: 'Delta: test@delta' }).click()
  await expect(panel.getByRole('button', { name: 'Delta: Disconnected' })).toBeVisible()
  await expect(card.locator('#md-delta-connection-mount button')).toHaveText('Delta: Disconnected')
  await expect(page.locator('#md-run-target-delta')).toBeChecked()
  await panel.locator('summary').click()
  await expect(panel).not.toHaveAttribute('open', '')
  await wizard.getByRole('button', { name: 'Cancel', exact: true }).click()
  const saved = { engine: 'namd', job_id: '__e2e__saved_delta', status: 'queued', execution_target: 'alpine',
    cluster_name: 'delta', partition: 'gpuA100x4', slurm_job_id: '123456', slurm_state: 'PENDING',
    created_at: 1, queued_at: 1, segments: [], resources: { partition: 'gpuA100x4', walltime: '00:10:00', gpu_profile_label: 'A100' } }
  await page.route('**/api/md/jobs', route => route.fulfill({ json: [saved] }))
  await page.route('**/api/md/jobs/__e2e__saved_delta**', route => {
    const action = new URL(route.request().url()).pathname.split('/').pop()
    return route.fulfill({ json: action === saved.job_id ? saved : ['health', 'metrics'].includes(action) ? [] : { ready: false } })
  })
  await page.evaluate(async saved => {
    const all = document.getElementById('md-jobs-show-all')
    all.checked = true; all.dispatchEvent(new Event('change'))
    await window.__nadocMdPanel.selectJob(saved.job_id, { explicit: true, snapshotJobs: [saved] })
  }, saved)
  await expect(page.locator('#md-run-target-delta')).toBeChecked()
  await expect(card.locator('#md-jobs-delta-pane [data-wizard-gpu-selection]')).toContainText('gpuA100x4 · A100 · Wall time: 00:10:00 · Slurm 123456')
  await expect(card.locator('#md-jobs-delta-pane #md-jobs-cluster-status')).toBeVisible()
  await expect(card).not.toContainText('job execution pending')
  expect(errors).toEqual([])
})
