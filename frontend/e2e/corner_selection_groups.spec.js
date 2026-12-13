import { test, expect } from '@playwright/test'
import { readFile, readdir, realpath, rm } from 'node:fs/promises'
import path from 'node:path'
import { cleanupProjectArtifacts } from './project_artifact_cleanup.js'
import { loadScaffoldedPart, trackConsoleErrors } from './helpers/scene_harness.js'

// Own exact prefix cleanup also follows the backend's configured workspace link.
// Do not sweep unrelated historical test files from the shared runtime workspace.
test.afterEach(async ({ page }) => {
  if (!page.isClosed()) {
    await page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      await api.holdFeatureEditSaves().ready
    }).catch(() => {})
    await page.close()
  }
  const workspace = process.env.NADOC_WORKSPACE || await realpath(path.resolve('..', '.nadoc-workspace'))
    .catch(error => { if (error.code !== 'ENOENT') throw error; return path.resolve('..', 'workspace') })
  const files = (await readdir(workspace)).filter(name => /^__e2e__corner-layer(?:_\d+)?\.nadoc$/.test(name))
  const ids = []
  for (const file of files) ids.push(JSON.parse(await readFile(path.join(workspace, file), 'utf8')).id)
  await cleanupProjectArtifacts(workspace, ids)
  for (const file of files) await rm(path.join(workspace, file))
})
// Browser reports/screenshots: configured artifact-cleanup reporter.
test('Corner bends a complete exact-base layer and retains its encompassing cluster', async ({ page }, testInfo) => {
  test.setTimeout(120000)
  const errors = trackConsoleErrors(page)
  await loadScaffoldedPart(page, { doc: '__e2e__corner-layer', name: 'corner-layer' })
  const initial = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = await import('/src/state/store.js')
    const { clusterSelectionInput } = await import('/src/ui/cluster_base_selection.js')
    await api.createBundle({ cells: [[0,0],[0,1],[0,2],[1,0],[1,1],[1,2]],
      lengthBp: 96, latticeType: 'SQUARE', name: '__e2e__corner-layer' })
    for (let row = 0; row < 2; row++) {
      const state = store.getState(), design = state.currentDesign
      const ids = new Set(design.helices.filter(h => h.grid_pos[0] === row).map(h => h.id))
      const refs = design.strands.filter(s => s.domains.every(d => ids.has(d.helix_id))).map(s => ({ kind: 'strand', id: s.id }))
      await api.createCluster({ name: `Layer ${row + 1}`, ...clusterSelectionInput(refs, design, state.currentGeometry) })
    }
    const design = store.getState().currentDesign
    return { groups: design.cluster_transforms, geometry: store.getState().currentGeometry }
  })
  const target = initial.groups.find(c => c.name === 'Layer 1')
  const sibling = initial.groups.find(c => c.name === 'Layer 2')
  const parent = initial.groups.find(c => c.is_default)
  await page.getByRole('button', { name: 'Tools', exact: true }).hover()
  await page.locator('#menu-tools-corner').click()
  await page.locator('#corner-method').selectOption('standard')
  await page.waitForFunction(() => window.__nadocTest.store.getState().selection.level === 'cluster')
  await page.evaluate(id => {
    window.__nadocTest.store.setState({ activeClusterId: id,
      selection: { context: 'design', level: 'cluster', items: [{ kind: 'cluster', id }], primary: { kind: 'cluster', id } } })
  }, target.id)
  const popup = page.locator('.tool-popup[data-tool-panel="corner-panel"]')
  await expect(popup.locator('#corner-positionBp')).toBeEnabled()
  const apply = popup.getByRole('button', { name: 'Apply', exact: true })
  await expect(apply).toBeEnabled({ timeout: 60000 })
  await apply.click()
  await expect.poll(() => page.evaluate(() => window.__nadocTest.store.getState().currentDesign.feature_log.at(-1).op_kind), { timeout: 60000 }).toBe('corner')
  const result = await page.evaluate(() => ({ design: window.__nadocTest.store.getState().currentDesign,
    geometry: window.__nadocTest.store.getState().currentGeometry }))
  expect(result.design.cluster_transforms.find(c => c.id === parent.id).helix_ids).toHaveLength(9)
  expect(result.design.cluster_transforms.find(c => c.id === target.id).helix_ids).toHaveLength(6)
  expect(result.design.cluster_transforms.find(c => c.id === sibling.id)).toEqual(sibling)
  const untouched = geometry => Object.fromEntries(geometry.filter(n => sibling.helix_ids.includes(n.helix_id))
    .map(n => [[n.helix_id, n.bp_index, n.direction, n.copy_k ?? 0].join(':'),
      [n.backbone_position, n.base_position, n.base_normal, n.axis_tangent, n.slab_position, n.slab_quaternion]]))
  const before = untouched(initial.geometry), after = untouched(result.geometry)
  expect(Object.keys(after).sort()).toEqual(Object.keys(before).sort())
  for (const key of Object.keys(before)) expect(after[key], key).toEqual(before[key])
  expect(result.design.feature_log.at(-1).params._proof_version).toBe(4)
  expect(errors).toEqual([])
  await page.evaluate(() => {
    const t = window.__nadocTest
    const points = t.store.getState().currentGeometry.map(n => n.backbone_position).filter(Boolean)
    const lo = [0,1,2].map(i => Math.min(...points.map(p => p[i])))
    const hi = [0,1,2].map(i => Math.max(...points.map(p => p[i])))
    const target = lo.map((v, i) => (v + hi[i]) / 2), span = Math.max(...hi.map((v, i) => v - lo[i]))
    t.applyCameraPoseForTest({ target, position: target.map((v, i) => v + span * [1, .8, 1.1][i]), fov: 45 })
  })
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  if (process.env.NADOC_INSPECT_CORNER_LAYER === '1') {
    await page.screenshot({ path: testInfo.outputPath('corner-layer.png') })
    console.log('CORNER_LAYER_IMAGE', testInfo.outputPath('corner-layer.png'))
    await page.waitForTimeout(20000)
  }
})
