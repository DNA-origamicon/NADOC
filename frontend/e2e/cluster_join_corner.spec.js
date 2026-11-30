import { test, expect } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { rm } from 'node:fs/promises'
import { trackConsoleErrors } from './helpers/scene_harness.js'

const root = path.resolve(import.meta.dirname, '../..')
const fixture = JSON.parse(execFileSync(path.join(root, '.venv/bin/python'), ['-c',
  'from tests.test_cluster_join_corner import source; print(source().model_dump_json())'],
{ cwd: root, maxBuffer: 24 * 1024 * 1024 }).toString())
const state = page => page.evaluate(() => window.__nadocTest.clusterJoin.getState())
const design = page => page.evaluate(() => window.__nadocTest.store.getState().currentDesign)

// Persisted inventory: __e2e__corner_join_socket*.nadoc and its project history;
// global-teardown removes both, including failure paths. Session cache is disabled
// by the isolated server config. Optional review screenshot is developer evidence.
test.afterEach(async ({}, info) => {
  if (info.status !== info.expectedStatus && process.env.NADOC_CORNER_REVIEW_IMAGE) await rm(process.env.NADOC_CORNER_REVIEW_IMAGE, { force: true })
})
test.use({ deviceScaleFactor: 0.5, trace: 'off', viewport: { width: 1600, height: 1000 } })
test('Corner method dropdown previews, applies, undoes, redoes and reloads routed seams', async ({ page }) => {
  test.setTimeout(240000)
  const errors = trackConsoleErrors(page)
  await page.goto('/?doc=e2e-corner-join')
  await page.waitForFunction(() => !!window.__nadocTest?.clusterJoin)
  await page.getByRole('button', { name: 'File', exact: true }).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__corner_join_socket')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  await page.evaluate(async content => {
    await (await import('/src/api/client.js')).importDesign(JSON.stringify(content))
    window.__nadocTest.applyCameraPoseForTest({ position: [55, 35, 70], target: [-4, 2, 16], up: [0, 0, 1] })
  }, fixture)
  const before = await design(page)
  await page.getByRole('button', { name: 'Tools', exact: true }).hover()
  await page.locator('#menu-tools-join').click()
  await expect.poll(async () => (await state(page)).loading).toBe(false)
  await page.locator('#join-method').selectOption('corner')
  await page.locator('#join-corner-fixed').selectOption({ label: 'T crossbar' })
  await page.locator('#join-corner-moving').selectOption({ label: 'T stem' })
  await expect.poll(async () => (await state(page)).preview?.valid, { timeout: 90000 }).toBe(true)
  const preview = (await state(page)).preview
  expect(preview.added_connector_nt).toBe(38)
  expect(preview.geometry.join_clashes).toBe(0)
  expect(preview.geometry.ring_piercings).toBe(0)
  await expect(page.locator('[data-join-report]')).toContainText('0 ring piercings')
  if (process.env.NADOC_CORNER_REVIEW_IMAGE) await page.screenshot({ path: process.env.NADOC_CORNER_REVIEW_IMAGE })
  await page.locator('[data-join-apply]').click()
  await expect.poll(async () => (await state(page)).active, { timeout: 60000 }).toBe(false)
  const after = await design(page)
  expect(after.feature_log.at(-1).params.method).toBe('corner')
  expect(after.forced_ligations).toHaveLength(12)
  await page.evaluate(async () => (await import('/src/api/client.js')).undo())
  expect((await design(page)).strands).toEqual(before.strands)
  await page.evaluate(async () => (await import('/src/api/client.js')).redo())
  expect((await design(page)).strands).toEqual(after.strands)
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    if (!await api.saveDesignToWorkspace('__e2e__corner_join_socket_reload.nadoc')) throw new Error('Save failed')
    if (!await api.openLibraryPart('__e2e__corner_join_socket_reload.nadoc', '__e2e__corner_join_socket')) throw new Error('Reload failed: ' + JSON.stringify(window.__nadocTest.store.getState().lastError))
  })
  expect((await design(page)).forced_ligations).toEqual(after.forced_ligations)
  expect((await design(page)).feature_log.at(-1).params.method).toBe('corner')
  expect(errors).toEqual([])
})
