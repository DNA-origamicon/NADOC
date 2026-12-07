import { test, expect } from '@playwright/test'
import { writeFile } from 'node:fs/promises'
import path from 'node:path'

// Exact source copies, per-doc caches, credentials and captures belong to the
// runner's scratch. Global teardown and the runner's finally cover failures too.
for (const [index, name] of ['HC1', 'HC2'].entries()) {
  const expected = (process.env.NADOC_CORNER_STATUS_EXPECTED || 'complete,complete').split(',')[index]
  test(`${name}: expected ${expected} status is visible correctly`, async ({ page }, info) => {
    const errors = [], observations = []
    page.on('pageerror', e => errors.push(e.message))
    let release
    const gate = new Promise(resolve => { release = resolve })
    await page.route('**/api/design/corner-status?*', async route => { await gate; await route.continue() })
    try {
      const doc = `__e2e__corner_status_${name}`
      await page.goto(`/?doc=${doc}`)
      await page.evaluate(async name => {
        const api = await import('/src/api/client.js')
        if (!await api.openLibraryPart(`__e2e__corner_status_${name}.nadoc`, `T-shape_${name}`)) throw new Error('Native part open failed')
      }, name)
      // Native GET-only handoff reveals the actual viewer and restores this doc.
      await page.goto(`/?doc=${doc}&readiness=simulation`)
      await expect(page.locator('#welcome-screen')).toBeHidden()
      await page.evaluate(async () => { await (await import('/src/main.js')).editorReady })
      const status = page.getByTestId('corner-background-status')
      await expect(status).toHaveText('Calculating corners')
      await expect(status.locator('.nadoc-spinner')).toBeVisible()
      async function checkBounds(condition) {
        const boxes = await page.evaluate(() => {
          const rect = selector => {
            const n = document.querySelector(selector), r = n?.getBoundingClientRect()
            return n && getComputedStyle(n).display !== 'none' && r.width && r.height ? r.toJSON() : null
          }
          return { status: rect('[data-testid="corner-background-status"]'), canvas: rect('#canvas-area'),
            excluded: ['#menu-bar', '#filter-view-strip', '#right-panel', '#right-tab-strip', '#left-panel', '#left-tab-strip'].map(rect).filter(Boolean) }
        })
        expect(boxes.status.top).toBeGreaterThanOrEqual(boxes.canvas.top)
        expect(boxes.status.left).toBeGreaterThanOrEqual(boxes.canvas.left)
        expect(boxes.status.right).toBeLessThanOrEqual(boxes.canvas.right)
        expect(boxes.status.bottom).toBeLessThanOrEqual(boxes.canvas.bottom)
        expect(boxes.status.top - boxes.canvas.top).toBeLessThanOrEqual(16)
        expect(boxes.canvas.right - boxes.status.right).toBeLessThanOrEqual(16)
        for (const r of boxes.excluded) {
          const x = Math.min(r.right, boxes.status.right)-Math.max(r.left, boxes.status.left)
          const y = Math.min(r.bottom, boxes.status.bottom)-Math.max(r.top, boxes.status.top)
          expect(x > 0 && y > 0, `${condition}: status overlaps a sidebar/menu`).toBe(false)
        }
        observations.push({ condition, boxes })
      }
      await checkBounds('sidebars open')
      await page.locator('#right-tab-toggle').click()
      await expect(page.locator('#right-panel')).toBeHidden()
      await checkBounds('right sidebar collapsed')
      await page.locator('#right-tab-toggle').click()
      await expect(page.locator('#right-panel')).toBeVisible()
      await page.setViewportSize({ width: 1280, height: 900 })
      await checkBounds('1280px viewport')
      await page.setViewportSize({ width: 1600, height: 1100 })
      await page.evaluate(async () => {
        const { store } = await import('/src/state/store.js')
        const points = store.getState().currentGeometry.map(n => n.backbone_position).filter(Boolean)
        const low = [0, 1, 2].map(i => Math.min(...points.map(p => p[i])))
        const high = [0, 1, 2].map(i => Math.max(...points.map(p => p[i])))
        const target = low.map((v, i) => (v+high[i])/2)
        const distance = Math.hypot(...high.map((v, i) => v-low[i]))*1.8
        window.__nadocTest.applyCameraPoseForTest({ target, position: target.map((v, i) => v+[.7,.45,.7][i]*distance), up: [0,1,0], fov: 40 })
      })
      await page.screenshot({ path: info.outputPath(`corner-status-${name}-pending.png`) })
      release()
      if (expected === 'complete') {
        await expect(status).toHaveCount(0, { timeout: 120000 })
      } else {
        await expect(status.locator('summary')).toHaveText('Geometry review required', { timeout: 120000 })
        await expect(status.locator('.nadoc-spinner')).toHaveCount(0)
        await expect(status.locator('button')).toHaveCount(0)
        await status.locator('summary').click()
        await expect(status.locator('p')).toContainText('atom clashes')
        await expect(status.locator('p')).toContainText('ring piercings')
        await checkBounds('actual geometry failure')
      }
      await page.screenshot({ path: info.outputPath(`corner-status-${name}-${expected}.png`) })
      const result = await page.evaluate(async () => {
        const api = await import('/src/api/client.js')
        const { store } = await import('/src/state/store.js')
        return (await api._request('GET', `/design/corner-status?expected_design_id=${store.getState().currentDesign.id}`)).corner_background
      })
      expect(result.status).toBe(expected)
      expect(result.retryable).toBe(false)
      if (expected === 'complete') {
        expect(result.screen.severe_contact_found).toBe(false)
        expect(result.screen.ring_piercing_found).toBe(false)
        expect(result.screen.backbone_bonds_pass).toBe(true)
        expect(result.validation_scope).toBe('native-structural-v1')
        expect(result.screen.passed).toBe(false) // The stricter library screen stays intact.
        expect(result.diagnostics.bridge_angles.by_connection).toEqual({ lattice_crossover: 20 })
      }
      expect(errors).toEqual([])
      await writeFile(path.join(process.env.NADOC_T_JOIN_E2E_ROOT, `corner-status-${name}.json`), JSON.stringify({ result, observations, errors }, null, 2))
    } finally {
      release()
    }
  })
}
