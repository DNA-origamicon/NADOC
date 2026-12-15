import { expect, test } from '@playwright/test'

import { inspectViewport } from './helpers/viewport_validation.js'

// Global teardown removes __e2e__ parts and revisions. The cleanup reporter
// removes the screenshots in the runner output directory, including failures.
for (const [kind, lattice] of [['bend', 'SQUARE'], ['twist', 'HONEYCOMB'], ['routed', 'SQUARE']]) {
  const routed = kind === 'routed'
  const title = routed ? 'Routed Corner' : lattice + ' Phase-Aware Miter after ' + kind
  test(title + ' blocks the corner and allows a separated cluster', async ({ page }, info) => {
    test.setTimeout(120000)
    page.setDefaultTimeout(12000)
    page.on('response', async response => {
      if (!response.ok() && response.url().includes('/deformation-preview/')) {
        console.warn(response.status(), response.url(), (await response.text().catch(() => '')).slice(0, 400))
      }
    })
    const name = '__e2e__corner_order_' + kind
    await page.setViewportSize({ width: 1800, height: 1000 })
    await page.goto('/?doc=' + name)
    await page.waitForFunction(() => !!window.__nadocTest?.store)
    await page.getByRole('button', { name: 'File', exact: true }).hover()
    await page.locator('#menu-file-new').click()
    await page.locator('#new-design-name').fill(name)
    const uploaded = page.waitForResponse(r => r.url().endsWith('/api/library/upload'))
    await page.getByRole('button', { name: 'Create', exact: true }).click()
    await (await uploaded).finished()
    const saved = page.waitForResponse(r => r.url().endsWith('/design/save-workspace'))
    await page.waitForFunction(name => window.__nadocTest.store.getState().currentDesign?.metadata?.name === name, name)
    expect((await inspectViewport(page)).status).toBe('empty-model')
    await page.evaluate(async ({ name, lattice }) => {
      const api = await import('/src/api/client.js')
      await api.createBundle({ name, cells: [[0, 0], [0, 1], [1, 0], [1, 1]], lengthBp: 161,
        latticeType: lattice, ligateAdjacent: false })
      await api.getDesign()
    }, { name, lattice })
    // Wait for the new file to claim its workspace path before selecting F1.
    // After Make Cluster below, launch immediately with autosave still enabled.
    expect((await saved).ok()).toBe(true)
    await expect(page.locator('#sync-status-text')).toHaveText(/^saved\b/)
    const select = index => page.evaluate(async index => {
      const { store } = await import('/src/state/store.js')
      const { createSelectionController } = await import('/src/scene/selection_controller.js')
      const cluster = store.getState().currentDesign.cluster_transforms[index]
      createSelectionController({ store }).replace(index == null ? [] : [{ kind: 'cluster', id: cluster.id }])
    }, index)
    const launch = async tool => {
      await page.getByRole('button', { name: 'Tools', exact: true }).hover()
      await page.locator('#menu-tools-' + tool).click()
    }
    const apply = page.locator('#def-apply-btn')
    await select(0)
    await launch(routed ? 'twist' : kind)
    const angle = page.locator(kind === 'bend' ? '#def-bend-angle' : '#def-twist-value')
    await expect(angle).toBeVisible()
    await expect(apply).toBeEnabled({ timeout: 20000 })
    const [ready] = await Promise.all([
      page.waitForResponse(r => r.url().endsWith('deformation-preview/evaluate')),
      angle.fill('20').then(() => angle.press('Tab')),
    ])
    expect(ready.ok()).toBe(true)
    await apply.click()
    await expect(apply).toBeHidden()
    const pose = y => page.evaluate(y => window.__nadocTest.applyCameraPoseForTest({
      target: [3, y, 22], position: [92, y + 16, 32], up: [0, 0, 1],
    }), y)
    await page.mouse.move(1000, 700)
    await pose(1000)
    expect((await inspectViewport(page)).status).toBe('out-of-view')
    await pose(12)
    expect((await inspectViewport(page)).status).toBe('visible')
    await page.screenshot({ path: info.outputPath(kind + '-before.png') })
    if (routed) {
      await page.evaluate(async () => {
        const { captureCornerSource, applyCorner } = await import('/src/api/corner.js')
        const d = window.__nadocTest.store.getState().currentDesign
        await applyCorner(captureCornerSource(d), { cluster_id: d.cluster_transforms[0].id,
          position_bp: 80, angle_deg: 90, direction_deg: 0 })
      })
    } else {
      await launch('corner')
      await page.waitForFunction(() => window.__nadocTest.store.getState().selection.level === 'cluster')
      await select(0)
      const panel = page.locator('#corner-panel')
      await expect(panel.locator('[role=status]')).toContainText('Full preview ·', { timeout: 25000 })
      const anchor = page.locator('.corner-anchor .nadoc-anno')
      await expect(anchor).toBeVisible()
      const bounds = await panel.boundingBox()
      await expect.poll(async () => (await anchor.boundingBox())?.x).toBeGreaterThan(bounds.x + bounds.width)
      await page.mouse.move(1000, 700)
      await page.screenshot({ path: info.outputPath(kind + '-preview.png') })
      await panel.getByRole('button', { name: 'Apply' }).click()
      await expect(panel).toBeHidden()
    }
    const history = () => page.evaluate(() => window.__nadocTest.store.getState().currentDesign.feature_log.map(f => f.op_kind ?? f.feature_type))
    const before = await history()
    expect(before.slice(-2)).toEqual(['deformation', routed ? 'corner' : 'phase-miter'])
    if (routed || kind === 'bend') {
      await select(routed ? 0 : 1)
      await launch(routed ? 'bend' : 'twist')
    } else {
      await select(null)
      await launch('bend')
      await page.waitForFunction(() => window.__nadocTest.store.getState().selection.level === 'cluster')
      await select(0)
    }
    await expect(page.getByText(/Separate the cluster or apply Bend or Twist before/)).toBeVisible()
    await page.screenshot({ path: info.outputPath(kind + '-notice.png') })
    await page.getByRole('button', { name: 'OK', exact: true }).click()
    await expect(apply).toBeHidden()
    expect(await history()).toEqual(before)

    // Make Cluster from an exact subset on the same helices as the moving arm.
    const next = kind === 'bend' ? 'twist' : 'bend'
    await page.evaluate(async routed => {
      const api = await import('/src/api/client.js')
      const { assignClusterSelection } = await import('/src/ui/cluster_base_selection.js')
      const { clusterBaseKey } = await import('/src/scene/cluster_base_members.js')
      const { store } = window.__nadocTest
      const { currentDesign, currentGeometry } = store.getState()
      const ids = new Set(routed
        ? currentDesign.helices.filter(h => h.lattice_frame_id.includes(':outgoing-frame:')).map(h => h.id)
        : currentDesign.cluster_transforms[1].helix_ids)
      const refs = currentGeometry.filter(n => ids.has(n.helix_id) && n.bp_index >= 105)
        .map(n => ({ kind: 'base', key: clusterBaseKey(n) }))
      await assignClusterSelection({ store, api, refs })
    }, routed)
    await select(routed ? 1 : 2)
    await launch(next)
    await expect(page.locator('#def-plane-a-bp')).toHaveValue('105')
    await expect(page.locator('#def-plane-b-bp')).toHaveValue('160')
    const parameter = page.locator(next === 'bend' ? '#def-bend-angle' : '#def-twist-value')
    await expect(apply).toBeEnabled({ timeout: 20000 })
    const evaluated = page.waitForResponse(r => r.url().endsWith('deformation-preview/evaluate'))
    await parameter.fill('15')
    await parameter.press('Tab')
    expect((await evaluated).ok()).toBe(true)
    await expect(apply).toBeEnabled({ timeout: 20000 })
    await page.mouse.move(1000, 700)
    await page.screenshot({ path: info.outputPath(kind + '-local.png') })
    await apply.click()
    await expect(apply).toBeHidden()
    const finished = [...before, 'cluster_create', 'deformation']
    expect(await history()).toEqual(finished)
    await page.evaluate(async name => {
      const api = await import('/src/api/client.js')
      const path = name + '.nadoc'
      if (!await api.saveDesignToWorkspace(path) || !await api.openLibraryPart(path, name))
        throw Error('Could not reopen the corner')
    }, name)
    expect(await history()).toEqual(finished)
    await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
    await pose(12)
    const restored = await inspectViewport(page)
    expect(restored.status).toBe('visible')
    expect(restored.features.at(-3)).toBe(routed ? 'corner' : 'phase-miter')
    await page.screenshot({ path: info.outputPath(kind + '-reopened.png') })
  })
}
