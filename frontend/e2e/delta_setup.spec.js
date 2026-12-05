import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'

// Reads an existing example into an ephemeral document. No design edits, saves,
// jobs, screenshots or external connections. Session cache is disabled by config;
// bridge credentials / playback scratch are removed by the standard teardown.
const DOC = '__e2e__delta-setup'
const API = `${process.env.NADOC_E2E_API_BASE || 'http://127.0.0.1:8002'}/api`

test('Delta checklist opens in the real wizard without selecting a job target', async ({ page, request }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const response = await request.post(`${API}/design/load`, {
    data: { path: path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../Examples/2hb_xover_val.nadoc') },
    headers: { 'X-NADOC-Doc': DOC },
  })
  expect(response.ok()).toBeTruthy()
  await page.goto(`/?doc=${DOC}`)
  await page.waitForSelector('#canvas')
  await page.evaluate(() => {
    for (const id of ['splash-screen', 'welcome-screen']) {
      document.getElementById(id)?.style.setProperty('display', 'none')
    }
    document.querySelectorAll('.left-tab-btn').forEach(button => { button.disabled = false })
    document.getElementById('left-panel')?.classList.remove('hidden', 'locked-hidden')
    document.querySelectorAll('.tab-content').forEach(element => {
      element.hidden = element.id !== 'tab-content-dynamics'
    })
    document.getElementById('simulate-body')?.style.setProperty('display', 'block')
  })
  await page.click('.engine-selector-btn[data-engine="namd"]')
  await page.locator('#md-jobs-new-btn').click()
  const wizard = page.locator('.modal--wizard')
  const panel = wizard.locator('#wiz-delta-setup')
  await panel.locator('summary').click()
  await expect(panel).toHaveAttribute('open', '')
  await expect(panel).toContainText('login.delta.ncsa.illinois.edu')
  await expect(panel).toContainText('gpuA100x4')
  await expect(panel.locator('a')).toHaveCount(3)
  await expect(wizard.locator('.wiz-target-card')).toHaveCount(3)
  await expect(wizard.locator('.wiz-target-card[data-target="local"] > div').nth(1)).toBeVisible()
  await panel.locator('summary').click()
  await expect(panel).not.toHaveAttribute('open', '')
  expect(errors).toEqual([])
})
