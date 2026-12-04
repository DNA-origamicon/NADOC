import { expect, test } from '@playwright/test'

// No filesystem writes: author through normal UI API commands in an isolated
// document; block autosave. The test backend disables session persistence.
test('compares loadouts and history without changing the active editor branch', async ({ page }) => {
  test.setTimeout(120_000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/api/design/save-workspace', route => route.fulfill({ status: 200, json: { saved: true } }))
  await page.goto('/?doc=__e2e__multi-overlay-history')
  await expect(page.locator('#canvas')).toBeVisible()
  const baseline = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = await import('/src/state/store.js')
    await api.createBundle({ cells: [[0, 0]], lengthBp: 14, name: '__e2e__multi-overlay-history' })
    await api.createLoadout('Two helices')
    await api.addBundleSegment({ cells: [[0, 1]], lengthBp: 14 })
    document.getElementById('welcome-screen')?.classList.add('hidden')
    document.getElementById('right-tab-strip')?.classList.remove('locked-inactive')
    document.getElementById('right-panel')?.classList.remove('locked-inactive', 'hidden')
    const design = store.getState().currentDesign
    return { first: design.loadouts[0].id, active: design.active_loadout_id, design: JSON.stringify(design) }
  })
  await page.locator('.right-tab-btn[data-tab="visualization"]').click()
  await page.locator('#right-multi-overlay .mo-count-btn[data-count="2"]').click()
  const panes = page.locator('.mo-layer-row')
  await expect(panes.locator('.mv-history').first()).toBeEnabled()
  await expect(panes.locator('.mv-loadout').first()).toBeEnabled()
  await panes.locator('.mo-representation').first().selectOption('beads')
  const responsePromise = page.waitForResponse(r => r.url().endsWith('/multi-view/preview') && r.request().postDataJSON()?.loadout_id === baseline.first)
  await panes.locator('.mv-loadout').first().selectOption(baseline.first)
  const response = await responsePromise
  expect(response.ok(), await response.text()).toBe(true)
  expect((await response.json()).part.nucleotides).toHaveLength(28)
  await expect(panes.first()).toHaveAttribute('data-ready', 'true')
  await expect(panes.nth(1)).toHaveAttribute('data-ready', 'true')
  await expect(panes.locator('.mv-loadout').nth(1)).toHaveValue('')
  const meshCount = () => page.evaluate(() => {
    let count = 0
    window.__nadocTest.comparisonScenesForTest().overlays[0].renderScene?.traverse(node => {
      if (node.isMesh && (!node.isInstancedMesh || node.count > 0)) count++
    })
    return count
  })
  expect(await meshCount()).toBeGreaterThan(0)
  const toggle = page.locator('.mo-highlight-differences')
  const status = page.locator('#right-multi-overlay-body .mv-difference-status')
  await toggle.check()
  await expect(status).toContainText(/1 ↔ 2: \d+ moved, [1-9]\d* one-sided sites/, { timeout: 30_000 })
  const overlays = await page.evaluate(() => window.__nadocTest.comparisonScenesForTest().overlays.slice(0, 2).map(p => p.renderScene.getObjectByName('multi-view-differences')?.children.length))
  expect(overlays.every(n => n > 0)).toBe(true)
  // Identical state, different representations: no geometric difference.
  await panes.locator('.mv-loadout').nth(1).selectOption(baseline.first)
  await expect(status).toContainText('0 moved, 0 one-sided sites, 0 changed bonds', { timeout: 30_000 })
  const slider = page.locator('#right-multi-overlay-body .mv-difference-limit')
  await expect(slider).toBeVisible()
  await slider.fill('0.001')
  await slider.dispatchEvent('input')
  await expect(page.locator('#right-multi-overlay-body .mv-difference-spinner')).toBeHidden()
  await toggle.uncheck()
  await expect(slider).toHaveCount(0)
  await expect(status).toBeEmpty()
  await expect.poll(() => page.evaluate(() => window.__nadocTest.comparisonScenesForTest().overlays.slice(0, 2).some(p => p.renderScene?.getObjectByName('multi-view-differences')))).toBe(false)
  await panes.locator('.mv-loadout').nth(1).selectOption('')
  await panes.locator('.mv-history').first().selectOption('-2')
  await expect(panes.first()).toHaveAttribute('data-ready', 'true')
  expect(await meshCount()).toBe(0)
  await panes.locator('.mv-history').first().selectOption('0')
  await expect(panes.first()).toHaveAttribute('data-ready', 'true')
  await panes.locator('.mo-representation').first().selectOption('stick')
  await expect(panes.first()).toHaveAttribute('data-ready', 'true', { timeout: 30_000 })
  expect(await meshCount()).toBeGreaterThan(0)
  const unchanged = await page.evaluate(async () => {
    const { store } = await import('/src/state/store.js')
    return JSON.stringify(store.getState().currentDesign)
  })
  expect(unchanged).toBe(baseline.design)
  expect(errors).toEqual([])
  await page.locator('#right-multi-overlay .mo-count-btn[data-count="2"]').click()
  await expect(page.locator('.mo-layer-row')).toHaveCount(0)
  const assemblyBaseline = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = await import('/src/state/store.js')
    const part = await api._request('GET', '/design/export')
    await api.createAssembly('__e2e__multi-overlay-history')
    await api.addInstance({ source: { type: 'inline', design: part }, name: 'Arm' })
    await window.__nadocTest.enterAssemblyMode()
    const assembly = store.getState().currentAssembly
    return { instance: assembly.instances[0].id, serialized: JSON.stringify(assembly) }
  })
  await page.locator('#right-multi-overlay .mo-count-btn[data-count="2"]').click()
  await panes.locator('.mv-source').first().selectOption(assemblyBaseline.instance)
  await expect(panes.locator('.mv-loadout').first()).toBeEnabled()
  await panes.locator('.mv-loadout').first().selectOption(baseline.first)
  await expect(panes.first()).toHaveAttribute('data-ready', 'true')
  expect(await meshCount()).toBeGreaterThan(0)
  await toggle.check()
  await expect(status).toContainText(/1 ↔ 2: \d+ moved, [1-9]\d* one-sided sites/, { timeout: 30_000 })
  const currentAssembly = await page.evaluate(async () => JSON.stringify((await import('/src/state/store.js')).store.getState().currentAssembly))
  expect(currentAssembly).toBe(assemblyBaseline.serialized)
  expect(errors).toEqual([])
})
