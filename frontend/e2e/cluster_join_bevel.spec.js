import { test, expect } from '@playwright/test'

test.use({ viewport: { width: 1600, height: 1000 }, trace: 'off' })

for (const method of ['flexible', 'end_to_end', 'corner']) test(`beveled Join ${method} commits replayable topology`, async ({ page }, testInfo) => {
  test.setTimeout(120_000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?doc=__e2e__join-bevel')
  await page.waitForFunction(() => !!window.__nadocTest?.clusterJoin)
  await page.getByRole('button', { name: 'File', exact: true }).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__join-bevel')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = await import('/src/state/store.js')
    const cells = [0, 10].flatMap(offset => [0, 1].flatMap(row => [0, 1].map(col => [row, col + offset])))
    await api._syncFromDesignResponse(await api._request('POST', '/design/bundle', {
      cells, length_bp: 96, lattice_type: 'SQUARE', name: '__e2e__join-bevel', separate_fresh_extrusions: false,
    }))
    const clusters = store.getState().currentDesign.cluster_transforms.filter(c => c.helix_ids.length)
    if (clusters.length !== 2) throw new Error('Expected two native bundle clusters')
    for (const cluster of clusters) {
      const data = store.getState().currentDesign
      const candidates = await api._request('GET', '/design/cluster-join/candidates')
      const result = await api._request('POST', '/design/bevel', {
        cluster_id: cluster.id, position_bp: 48, angle_deg: 25, direction_deg: 0, trim_end: 'end',
        expected_design_id: data.id, expected_revision: candidates.revision,
      })
      await api._syncFromDesignResponse(result)
    }
    window.__nadocTest.applyCameraPoseForTest({ position: [65, 80, 70], target: [12, 1, 15], up: [0, 0, 1] })
  })
  await page.getByRole('button', { name: 'Tools', exact: true }).hover()
  await page.locator('#menu-tools-join').click()
  const panel = page.locator('#cluster-join-panel')
  await expect(panel).toBeVisible()
  await expect.poll(() => page.evaluate(() => window.__nadocTest.clusterJoin.getState().loading)).toBe(false)
  const joiningMethod = panel.getByRole('group', { name: 'Joining method', exact: true }).getByLabel('Method', { exact: true })
  if (method === 'corner') await expect(joiningMethod).toHaveValue('corner')
  await joiningMethod.selectOption(method)
  if (method !== 'flexible') {
    await panel.getByLabel('Maximum trim', { exact: true }).fill('4')
    await panel.getByLabel('Maximum extension', { exact: true }).fill('4')
  }
  await panel.getByLabel('Join gap (nm)').fill(method === 'corner' ? '1.5' : '5')
  await panel.getByLabel('Minimum length', { exact: true }).fill(method === 'corner' ? '0' : '8')
  await panel.getByLabel('Maximum length', { exact: true }).fill(method === 'corner' ? '8' : '32')
  await page.evaluate(() => {
    const tool = window.__nadocTest.clusterJoin, state = tool.getState()
    const clusters = state.clusters.filter(c => c.eligible)
    for (const cluster of clusters) {
      const site = state.sites.find(p => p.cluster_id === cluster.cluster_id && p.kind === 'end' && p.from.bp_index > 35 && p.from.bp_index < 60)
      if (!site) throw new Error('No cut-face attachment')
      tool.pickSite(site)
    }
  })
  await expect(panel.getByRole('button', { name: 'Apply join', exact: true })).toBeEnabled()
  const preview = await page.evaluate(() => window.__nadocTest.clusterJoin.getState().preview)
  expect(preview.bridges.every(b => b.extra_bases >= (method === 'corner' ? 0 : 8) && b.extra_bases <= (method === 'corner' ? 8 : 32))).toBe(true)
  if (method !== 'flexible') {
    expect(preview.staple_bridge_count).toBe(method === 'corner' ? 4 : 2)
    await expect(panel.locator('[data-join-adjustments]')).toBeVisible()
    expect(preview.terminal_adjustments.some(a => a.delta_bp)).toBe(true)
  }
  const ghostLengths = await page.evaluate(() => window.__nadocTest.scene.getObjectByName('cluster-join-ghost').children.map(mesh => mesh.geometry.parameters.path.getLength()))
  expect(Math.max(...ghostLengths)).toBeLessThan(20)
  if (method !== 'flexible') await panel.locator('[data-join-adjustments]').scrollIntoViewIfNeeded()
  await page.screenshot({ path: testInfo.outputPath('bevel-join-preview.png') })
  if (process.env.NADOC_JOIN_REVIEW_HOLD) await page.waitForTimeout(20000)
  await panel.getByRole('button', { name: 'Apply join', exact: true }).click()
  await expect.poll(() => page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign.feature_log.at(-1).op_kind)).toBe('cluster-join')
  const params = await page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign.feature_log.at(-1).params)
  expect(params).toMatchObject({ min_bridge_nt: method === 'corner' ? 0 : 8, max_bridge_nt: method === 'corner' ? 8 : 32, method })
  expect(params.bevel_faces).toHaveLength(2)
  if (method === 'corner') {
    await page.evaluate(bridges => {
      const points = bridges.flatMap(b => b.points)
      const target = [0, 1, 2].map(i => points.reduce((sum, p) => sum + p[i], 0) / points.length)
      window.__nadocTest.applyCameraPoseForTest({ position: target.map((v, i) => v + [15, 22, 12][i]), target, up: [0, 0, 1] })
    }, preview.bridges)
    await page.screenshot({ path: testInfo.outputPath('joined-seam.png') })
  }
  expect(errors).toEqual([])
})
