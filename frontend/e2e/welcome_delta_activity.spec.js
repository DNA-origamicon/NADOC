import { test, expect } from '@playwright/test'

// API-only fixtures: no parts, assemblies, jobs or session files are created.
// Isolated backend disables session persistence; reporter cleans browser artifacts.
test('welcome lists Delta activity for parts and assemblies and clears finished jobs', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const files = ['delta-part.nadoc', 'delta-assembly.nass']
  let active = files.map((path, i) => ({ job_id: `__e2e__delta${i}`, engine: i ? 'oxdna' : 'md',
    status: 'running', design_source_path: path, execution_target: 'alpine',
    cluster_name: 'delta', accelerator_name: 'NVIDIA A100', slurm_job_id: String(123 + i) }))
  await page.route('**/api/library/files', route => route.fulfill({ json: files.map(path => ({
    path, name: path, type: path.endsWith('.nass') ? 'assembly' : 'part', size_bytes: 10,
  })) }))
  await page.route('**/api/jobs/active', route => route.fulfill({ json: { jobs: active } }))
  await page.route('**/api/collaboration/peers/status', route => route.fulfill({ json: { peers: [] } }))
  await page.goto('/')
  for (const path of files) {
    const row = page.locator(`[data-library-path="${path}"]`)
    await expect(row.locator('.lib-row-location-tag')).toHaveText('Delta(NVIDIA A100)')
    await expect(row.locator('.nadoc-spinner')).toBeVisible()
    await expect(row.locator('[title*="SLURM"]')).toHaveAttribute('title', /Delta/)
  }
  active = []
  await expect(page.locator('.lib-row-location-tag')).toHaveCount(0, { timeout: 10000 })
  expect(errors).toEqual([])
})
