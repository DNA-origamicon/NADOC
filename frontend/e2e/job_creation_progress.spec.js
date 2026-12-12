import { test, expect } from '@playwright/test'

// Exercise the real wizard DOM/CSS with deferred saves; never create simulation jobs.
test.beforeEach(async ({ page }) => {
  // Isolate the wizard from app startup: no document/session, structure, or job
  // can be persisted. The page still loads the production styles and modules.
  await page.route('**/*', route => route.request().resourceType() === 'document'
    ? route.fulfill({ contentType: 'text/html', body: `<!doctype html><html><head>
      <link rel="stylesheet" href="/src/styles/tokens.css">
      <link rel="stylesheet" href="/src/styles/reset.css">
      <link rel="stylesheet" href="/src/styles/base.css">
      <link rel="stylesheet" href="/src/styles/components.css">
      </head><body></body></html>` })
    : route.continue())
})

for (const engine of ['namd', 'oxdna']) {
  test(`${engine} creation shows bottom progress and an animated button through retry`, async ({ page }) => {
    await page.goto('/')
    await page.evaluate(async engine => {
      const save = () => new Promise((resolve, reject) => {
        window.finishWizardSave = resolve
        window.failWizardSave = () => reject(new Error('Test save failed'))
      })
      if (engine === 'oxdna') {
        const { initOxdnaJobWizard } = await import('/src/ui/oxdna_job_wizard.js')
        window.progressWizard = initOxdnaJobWizard({
          getJobs: () => [{ job_id: 'parent', status: 'completed' }],
          spawnProduction: save,
        })
        window.progressWizard.open('production')
      } else {
        const { initJobWizard } = await import('/src/ui/md_job_wizard.js')
        window.progressWizard = initJobWizard({
          api: {
            fetchProtocolPlan: async () => ({ stages: [], request: {}, totals: {},
              box_preview: { calculated_nm: [10, 10, 10] } }),
            getRelaxPresets: async () => ({ presets: [] }),
            fetchHardware: async () => ({}),
          },
          launch: save,
        })
        await window.progressWizard.open('relaxation')
      }
    }, engine)
    const wizard = page.locator('.modal--wizard').last()
    await wizard.locator('.wizard-tab').last().click()
    const create = wizard.getByRole('button', { name: 'Create job', exact: true })
    const progress = wizard.locator('.job-creation-progress')
    await expect(progress).toBeHidden()
    await create.click()
    await expect(progress).toBeVisible()
    await expect(progress).toContainText('50%')
    const busy = wizard.locator('.job-creation-busy')
    await expect(busy).toBeDisabled()
    expect(await busy.evaluate(node => getComputedStyle(node, '::after').animationName)).toBe('job-creation-spin')
    const barBox = await progress.boundingBox()
    const buttonBox = await busy.boundingBox()
    expect(barBox.y).toBeGreaterThanOrEqual(buttonBox.y + buttonBox.height)
    if (engine === 'oxdna') {
      await page.evaluate(() => window.finishWizardSave({ job_id: 'failed', status: 'failed', error: 'Preparation failed: test input' }))
      await expect(wizard.locator('.oxdna-wizard-submit-error')).toContainText('Preparation failed: test input')
    } else await page.evaluate(() => window.failWizardSave())
    await expect(progress).toBeHidden()
    await expect(create).toBeEnabled()
    await create.click()
    await expect(progress).toBeVisible()
    await page.evaluate(() => window.finishWizardSave({ job_id: 'test-saved' }))
    await expect(wizard).toBeHidden()
  })
}
