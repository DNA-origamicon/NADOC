import { test, expect } from '@playwright/test'
import { trackConsoleErrors } from './helpers/scene_harness.js'

// An empty editor host is created through File > New; its __e2e__ file and
// project history, plus __e2e__sidebar-reopen.nadoc, are removed by global teardown, along with Vite credentials.
// Browser preferences die with the isolated context; session cache is disabled.
test('sidebar reuse, part defaults, and visualization controls persist correctly', async ({ page }) => {
  test.setTimeout(120000)
  page.setDefaultTimeout(15000)
  const errors = trackConsoleErrors(page)
  await page.setViewportSize({ width: 1800, height: 1100 })
  await page.goto('/?debug=1&doc=__e2e__visualization-cards')
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__visualization-cards')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.locator('#welcome-screen')).toBeHidden()
  await expect(page.locator('#left-panel > .sidebar-column')).toHaveCount(1)
  await expect(page.locator('#left-panel > .sidebar-column')).toHaveAttribute('data-panel-type', 'feature-log')
  await expect(page.locator('#right-panel > .sidebar-column')).toHaveCount(1)
  await expect(page.locator('#right-panel > .sidebar-column')).toHaveAttribute('data-panel-type', 'visualization')
  await page.locator('#left-tab-strip [data-tab="dynamics"]').click()
  await page.locator('#left-tab-strip [data-tab="feature-log"]').click()
  await expect(page.locator('#left-panel > .sidebar-column').last()).toHaveAttribute('data-panel-type', 'feature-log')
  await page.locator('#right-tab-strip [data-tab="properties"]').click()
  const rightColumnX = type => page.locator(`#right-panel > .sidebar-column[data-panel-type="${type}"]`).evaluate(el => el.getBoundingClientRect().x)
  expect(await rightColumnX('properties')).toBeLessThan(await rightColumnX('visualization'))
  await page.locator('#right-tab-strip [data-tab="visualization"]').click()
  await expect(page.locator('#right-panel > .sidebar-column').first()).toHaveAttribute('data-panel-type', 'visualization')
  expect(await rightColumnX('visualization')).toBeLessThan(await rightColumnX('properties'))
  await expect(page.locator('#right-panel > .sidebar-column[data-panel-type="visualization"]')).toHaveCount(1)
  const leftColumnX = type => page.locator(`#left-panel > .sidebar-column[data-panel-type="${type}"]`).evaluate(el => el.getBoundingClientRect().x)
  expect(await leftColumnX('feature-log')).toBeGreaterThan(await leftColumnX('dynamics'))
  await page.waitForFunction(() => window.__nadocTest?.store.getState().currentDesign?.metadata?.name === '__e2e__visualization-cards')
  expect(await page.evaluate(async () => (await import('/src/api/client.js')).saveDesignAs('__e2e__sidebar-reopen.nadoc', false))).toBeTruthy()
  const rail = page.locator('#right-tab-strip [data-tab="visualization"]')
  await rail.click()
  const titles = await page.locator('#representation-modes-section > h2, #coloring-options-section > h2, #repr-options-section > h2, #right-view-actions > h2, #simulate-jobs-toggle').evaluateAll(nodes => nodes.map(node => {
    const s = getComputedStyle(node)
    return { size: s.fontSize, weight: s.fontWeight, color: s.color, background: s.backgroundColor, tracking: s.letterSpacing, casing: s.textTransform }
  }))
  expect(titles).toHaveLength(5)
  for (const title of titles) expect(title).toEqual({ size: '13px', weight: '700', color: 'rgb(255, 255, 255)', background: 'rgba(177, 186, 196, 0.05)', tracking: 'normal', casing: 'none' })
  for (const name of ['Representations', 'Coloring', 'View Actions']) {
    const toggle = page.getByRole('button', { name, exact: true })
    await expect(toggle).toHaveAttribute('aria-expanded', 'true')
    await toggle.focus(); await page.keyboard.press('Enter')
    await expect(toggle).toHaveAttribute('aria-expanded', 'false')
    const bodyId = await toggle.getAttribute('aria-controls')
    await expect(page.locator(`#${bodyId}`)).toBeHidden()
  }
  const actions = page.locator('.view-actions-card')
  await expect(actions.locator('.visualization-card-toggle > svg')).toBeAttached()
  await actions.getByRole('button', { name: 'View Actions', exact: true }).press('Space')
  await expect(actions.locator('.ox-card__body')).toBeVisible()
  await actions.getByRole('button', { name: 'Section view', exact: true }).click()
  await expect(actions.locator('#section-view-controls')).toBeVisible()
  const metrics = await actions.locator('.ox-card__body button:visible').evaluateAll(buttons => buttons.map(b => {
    const r = b.getBoundingClientRect(), s = getComputedStyle(b)
    return { id: b.id, x: r.x, y: r.y, width: r.width, height: r.height, font: s.fontSize,
      border: s.borderWidth, radius: s.borderRadius, background: s.backgroundColor, whiteSpace: s.whiteSpace, overflows: b.scrollWidth > b.clientWidth }
  }))
  expect(new Set(metrics.map(m => m.height)).size).toBe(1)
  expect(new Set(metrics.map(m => m.font)).size).toBe(1)
  expect(new Set(metrics.map(m => m.border)).size).toBe(1)
  expect(new Set(metrics.map(m => m.radius)).size).toBe(1)
  const reset = metrics.find(m => m.id === 'reset-btn'), unhide = metrics.find(m => m.id === 'unhide-all-btn')
  expect(metrics.every(m => m.whiteSpace === 'nowrap' && !m.overflows)).toBe(true)
  expect(reset.y).toBe(unhide.y); expect(reset.width).toBe(unhide.width)
  expect(reset.background).toBe(unhide.background)
  expect(metrics.find(m => m.id === 'section-view-btn').x).toBe(reset.x)
  if (process.env.NADOC_CARDS_SCREENSHOT) await actions.screenshot({ path: process.env.NADOC_CARDS_SCREENSHOT })
  await rail.click()
  const copies = page.locator('.sidebar-column[data-panel-type="visualization"]')
  await expect(copies).toHaveCount(1)
  await copies.nth(0).getByRole('button', { name: 'View Actions', exact: true }).click()
  for (const column of await copies.all()) {
    await expect(column.getByRole('button', { name: 'View Actions', exact: true })).toHaveAttribute('aria-expanded', 'false')
    await expect(column.locator('.view-actions-card .ox-card__body')).toBeHidden()
  }
  await page.reload()
  await expect(page.locator('#left-panel > .sidebar-column')).toHaveCount(1)
  await expect(page.locator('#left-panel > .sidebar-column')).toHaveAttribute('data-panel-type', 'feature-log')
  await expect(page.locator('#right-panel > .sidebar-column')).toHaveCount(1)
  await expect(page.locator('#right-panel > .sidebar-column')).toHaveAttribute('data-panel-type', 'visualization')
  for (const name of ['Representations', 'Coloring', 'View Actions']) {
    await expect(page.getByRole('button', { name, exact: true })).toHaveCount(1)
    for (const toggle of await page.getByRole('button', { name, exact: true }).all())
      await expect(toggle).toHaveAttribute('aria-expanded', 'false')
  }
  // Session caching is disabled in this isolated backend; reload returns to
  // welcome. Seed a legacy layout before opening the saved part explicitly.
  await page.evaluate(() => {
    localStorage.setItem('nadoc.leftSidebar.v3', JSON.stringify({ activeTab: 'dynamics', collapsed: true, instances: [{ type: 'dynamics', width: 280 }, { type: 'dynamics', width: 280 }] }))
    localStorage.setItem('nadoc.rightSidebar.v2', JSON.stringify({ activeTab: 'properties', collapsed: true, instances: [{ type: 'properties', width: 280 }, { type: 'overhangs', width: 280 }] }))
  })
  await page.goto('/?debug=1&doc=__e2e__sidebar-reopened&open=__e2e__sidebar-reopen.nadoc')
  await page.waitForFunction(() => !!window.__nadocTest?.store.getState().currentDesign?.id)
  await expect(page.locator('#left-panel > .sidebar-column')).toHaveCount(1)
  await expect(page.locator('#left-panel > .sidebar-column')).toHaveAttribute('data-panel-type', 'feature-log')
  await expect(page.locator('#right-panel > .sidebar-column')).toHaveCount(1)
  await expect(page.locator('#right-panel > .sidebar-column')).toHaveAttribute('data-panel-type', 'visualization')
  expect(errors).toEqual([])
})
