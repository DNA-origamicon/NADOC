import { test, expect } from '@playwright/test'

// UI-only fixture: no document creation, backend mutations, or persisted files.
// The served production panel is mounted with an in-memory timeline/API spy.
for (const cursor of [-1, -2]) {
  test(`offscreen scrubber stays reachable and drags to a visible feature (cursor ${cursor})`, async ({ page }) => {
    await page.route('**/__scrub_rail_test', route => route.fulfill({
      contentType: 'text/html', body: `<div id="left-panel" style="height:300px;width:360px;overflow:auto;position:relative">
        <div class="tab-content"><h2 id="feature-log-panel-heading">Feature Log</h2>
        <span id="feature-log-panel-arrow"></span><div id="feature-log-panel-body"></div></div></div>`,
    }))
    await page.goto('/__scrub_rail_test')
    await page.evaluate(async cursor => {
      const { initFeatureLogPanel } = await import('/src/ui/feature_log_panel.js')
      const state = { currentDesign: {
        feature_log_cursor: cursor,
        feature_log: Array.from({ length: 100 }, (_, i) => ({ feature_type: 'snapshot', op_kind: 'bundle-create', label: `UI row ${i}`, params: {} })),
        loadouts: [{ id: 'main', name: 'Main' }], active_loadout_id: 'main',
        cluster_transforms: [], deformations: [], overhangs: [],
      }, currentAssembly: null, assemblyActive: false }
      window.seeks = []
      initFeatureLogPanel({ getState: () => state, subscribeSlice: () => () => {} }, {
        api: { seekFeatures: async (...args) => { window.seeks.push(args); return { design: state.currentDesign } } },
      })
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
      document.querySelector('#left-panel').scrollTop = 1000
    }, cursor)
    const thumb = page.locator('#fl-rail .feature-seek-readiness').locator('..')
    await expect.poll(async () => page.evaluate(() => {
      const thumb = document.querySelector('.feature-seek-readiness').parentElement.getBoundingClientRect()
      const panel = document.querySelector('#left-panel').getBoundingClientRect()
      const header = document.querySelector('.fl-loadout-bar').getBoundingClientRect()
      return thumb.top >= header.bottom && thumb.bottom <= panel.bottom
    })).toBe(true)
    const box = await thumb.boundingBox()
    await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2)
    expect(await page.evaluate(() => window.seeks)).toEqual([])
    const target = await page.evaluate(() => {
      const panel = document.querySelector('#left-panel').getBoundingClientRect()
      const row = [...document.querySelectorAll('#fl-list [data-fl-row]')].find(row => {
        const rect = row.getBoundingClientRect()
        return rect.top > panel.top + 120 && rect.bottom < panel.bottom - 40
      })
      const rect = row.getBoundingClientRect()
      return { y: rect.top + rect.height / 2, position: Number(row.dataset.flRow) - 1 }
    })
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    await page.mouse.down()
    await page.mouse.move(box.x + box.width / 2, target.y, { steps: 5 })
    await page.mouse.up()
    await expect.poll(() => page.evaluate(() => window.seeks.length)).toBe(1)
    expect(await page.evaluate(() => window.seeks[0][0])).toBe(target.position)
  })
}
