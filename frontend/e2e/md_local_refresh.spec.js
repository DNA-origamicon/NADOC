import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { test, expect } from '@playwright/test'

// Read an existing fixture into an ephemeral document; mock job reads only.
// No prepare/start/save or simulation outputs. Standard teardown removes bridge
// credentials, playback scratch and reporter artifacts; session cache is disabled.
test('local Display MD exposes Refresh and explains that no simulation frame exists yet', async ({ page, request }) => {
  test.setTimeout(60000)
  const job = { job_id: '__e2e__refresh', status: 'running', execution_target: 'local',
    design_name: '2hb_xover_val', design_source_path: path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../Examples/2hb_xover_val.nadoc'), segments: [], created_at: 1 }
  await page.route('**/api/md/jobs', route => route.fulfill({ json: [job] }))
  let displayReads = 0, remoteFetches = 0
  await page.route('**/api/md/jobs/__e2e__refresh**', async route => {
    const action = new URL(route.request().url()).pathname.split('/').pop()
    if (action === 'display') {
      displayReads++
      return route.fulfill({ json: { ready: false, not_ready_reason: 'Running — no frames written yet.' } })
    }
    if (action === 'fetch-live-frame') remoteFetches++
    return route.fulfill({ json: ['health', 'metrics'].includes(action) ? [] : action === job.job_id ? job : { ready: false } })
  })
  const api = process.env.NADOC_E2E_API_BASE || 'http://127.0.0.1:8002'
  const response = await request.post(`${api}/api/design/load`, {
    data: { path: path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../Examples/2hb_xover_val.nadoc') },
    headers: { 'X-NADOC-Doc': '__e2e__md-local-refresh' },
  })
  expect(response.ok()).toBeTruthy()
  const errors = []; page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?doc=__e2e__md-local-refresh')
  await page.waitForFunction(() => !!window.__nadocMdPanel && !!window.__leftSidebar)
  await page.evaluate(async job => {
    for (const id of ['splash-screen', 'welcome-screen']) document.getElementById(id)?.style.setProperty('display', 'none')
    document.querySelectorAll('.left-tab-btn').forEach(button => { button.disabled = false })
    document.getElementById('left-panel')?.classList.remove('hidden', 'locked-hidden')
    window.__leftSidebar.selectTab('dynamics')
    document.getElementById('simulate-body')?.style.setProperty('display', 'block')
    document.querySelector('.engine-selector-btn[data-engine=namd]')?.click()
    const all = document.getElementById('md-jobs-show-all')
    all.checked = true; all.dispatchEvent(new Event('change'))
    await window.__nadocMdPanel.selectJob(job.job_id, { explicit: true, snapshotJobs: [job] })
  }, job)
  // Open the visualization card without changing any model or job data.
  await page.locator('#md-jobs-viz-body').evaluate(node => { node.style.display = 'block'; node.hidden = false })
  await page.locator('#md-jobs-display-toggle').check()
  const refresh = page.locator('#md-jobs-live-frame-refresh')
  await expect(refresh).toBeVisible(); await expect(refresh).toBeEnabled()
  const readsBefore = displayReads
  await refresh.click()
  await expect.poll(() => displayReads).toBeGreaterThan(readsBefore)
  await expect(page.locator('#md-jobs-display-status')).toContainText('no frames written yet')
  expect(remoteFetches).toBe(0)
  expect(errors).toEqual([])
})
