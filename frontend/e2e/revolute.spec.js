import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { existsSync, realpathSync } from 'node:fs'
import { readFile, readdir, rm } from 'node:fs/promises'
import path from 'node:path'
import { cleanupProjectArtifacts } from './project_artifact_cleanup.js'

const name = `__e2e__Revolute-${randomUUID()}`
const root = path.resolve(import.meta.dirname, '../..')
const linked = path.join(root, '.nadoc-workspace')
const workspace = process.env.NADOC_WORKSPACE || (existsSync(linked) ? realpathSync(linked) : path.join(root, 'workspace'))
// Exact per-run ownership, including linked workspaces the legacy global
// teardown misses. Closing the page stops further autosave requests.
test.afterEach(async ({ page }) => {
  await page.close()
  const files = (await readdir(workspace)).filter(file => file.startsWith(name) && file.endsWith('.nadoc'))
  const ids = []
  for (const file of files) {
    const design = JSON.parse(await readFile(path.join(workspace, file), 'utf8'))
    if (design.metadata?.name !== name) throw new Error('Revolute test cleanup ownership mismatch')
    ids.push(design.id)
  }
  await cleanupProjectArtifacts(workspace, ids)
  for (const file of files) await rm(path.join(workspace, file))
  for (const id of ids) expect(existsSync(path.join(workspace, '.nadoc-projects', id))).toBe(false)
})

// Persistent inventory: uniquely named parts and project revisions are removed
// by afterEach even on failure. Session caching is disabled by config.
// Runner screenshots/traces are removed by the cleanup reporter. Intentional
// visual review evidence is retained only in .development-artifacts/revolute-*.png.
test('Revolute popup creates full and partial native features, retaining selection and history', async ({ page }) => {
  test.setTimeout(120_000)
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  await page.goto('/?test=1&doc=__e2e__revolute')
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.click('#menu-file-new')
  await page.fill('#new-design-name', name)
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  await expect.poll(() => page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign?.metadata?.name)).toBe(name)
  for (const [angle, cells] of [[360, [[0,0],[0,1]]], [120, [[4,0],[4,1]]]]) {
    await page.locator('.menu-item').filter({ hasText: 'Tools' }).first().hover()
    await page.click('#menu-tools-revolute')
    await expect(page.locator('#revolute-panel')).toBeVisible()
    await expect(page.locator('#revolute-apply')).toBeDisabled()
    await page.evaluate(c => window.SLICE.setSelectedCells(c), cells)
    await expect(page.locator('#revolute-count')).toContainText('2 cells')
    await page.screenshot({ path: `../.development-artifacts/revolute-section-${angle}.png` })
    await page.click('#revolute-apply')
    await expect(page.locator('#revolute-degrees')).toHaveValue('360')
    await page.fill('#revolute-radius', '12')
    await page.fill('#revolute-degrees', String(angle))
    await expect(page.locator('#revolute-apply')).toBeEnabled()
    await expect(page.locator('#revolute-status')).toContainText('Realized radius')
    await page.click('#revolute-cancel')
    await expect(page.locator('#revolute-count')).toContainText('2 cells')
    await page.click('#revolute-apply')
    await expect(page.locator('#revolute-degrees')).toHaveValue(String(angle))
    await expect(page.locator('#revolute-apply')).toBeEnabled()
    const layout = await page.locator('#revolute-panel').evaluate(panel => {
      const root = panel.closest('.tool-popup').getBoundingClientRect()
      return { fits: root.left >= 0 && root.top >= 0 && root.right <= innerWidth && root.bottom <= innerHeight,
        overflow: panel.scrollWidth > panel.clientWidth }
    })
    expect(layout).toEqual({ fits: true, overflow: false })
    await page.waitForTimeout(600)
    await page.screenshot({ path: `../.development-artifacts/revolute-preview-${angle}.png` })
    await page.click('#revolute-apply')
    await expect(page.locator('#revolute-panel')).not.toBeVisible()
  }
  const summary = () => page.evaluate(async () => {
    const { store } = await import('/src/state/store.js')
    const d = store.getState().currentDesign
    return { helices: d.helices.length, features: d.feature_log.map(e => e.op_kind) }
  })
  expect(await summary()).toEqual({ helices: 4, features: ['revolute', 'revolute'] })
  await page.evaluate(async () => { await (await import('/src/api/client.js')).undo() })
  expect((await summary()).helices).toBe(2)
  await page.evaluate(async () => { await (await import('/src/api/client.js')).redo() })
  expect((await summary()).helices).toBe(4)
  await page.screenshot({ path: '../.development-artifacts/revolute-created.png' })
  expect(errors).toEqual([])
})

test('Revolute routing uses separate native operations and feature rows', async ({ page }) => {
  test.setTimeout(240_000) // Includes Cancel/Proceed plus No, undo and Yes routing paths.
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?test=1&doc=__e2e__revolute-routing')
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.click('#menu-file-new')
  await page.fill('#new-design-name', name)
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  await expect.poll(() => page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign?.metadata?.name)).toBe(name)
  await page.locator('.menu-item').filter({ hasText: 'Tools' }).first().hover()
  await page.click('#menu-tools-revolute')
  await expect(page.locator('#revolute-panel')).toBeVisible()
  await page.evaluate(() => window.SLICE.setSelectedCells([[0,1],[1,1],[1,2],[1,3],[0,3],[0,2]]))
  await page.click('#revolute-apply')
  await page.fill('#revolute-radius', '1')
  await expect(page.locator('#revolute-report-content')).toContainText('revolution axis')
  await expect(page.locator('#revolute-apply')).toBeDisabled()
  await page.fill('#revolute-radius', '20')
  await expect(page.locator('#revolute-routing')).toHaveCount(0)
  await expect(page.locator('#revolute-status')).toContainText('Realized radius')
  await expect(page.locator('#revolute-apply')).toBeEnabled()
  await page.screenshot({ path: '../.development-artifacts/revolute-routing-preview.png' })
  const fits = await page.locator('#revolute-panel').evaluate(panel => {
    const r = panel.closest('.tool-popup').getBoundingClientRect()
    const button = panel.querySelector('#revolute-apply').getBoundingClientRect()
    return r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight && panel.scrollWidth <= panel.clientWidth
      && button.top >= r.top && button.bottom <= r.bottom && button.bottom <= innerHeight
  })
  expect(fits).toBe(true)
  await page.click('#revolute-apply')
  await expect(page.locator('#revolute-panel')).not.toBeVisible()
  await expect(page.getByText(/^F1: Revolute 1/).first()).toBeVisible()
  const summary = () => page.evaluate(async () => {
    const d = (await import('/src/state/store.js')).store.getState().currentDesign
    return { features: d.feature_log.map(e => e.op_kind),
      seams: d.forced_ligations.filter(s => s.is_periodic_seam).length,
      marks: d.helices.reduce((n,h) => n + h.loop_skips.length, 0) }
  })
  expect(await summary()).toEqual({ features: ['revolute'], seams: 0, marks: 0 })
  await page.locator('#menu-item-tools').hover()
  await page.locator('#menu-item-tools .submenu-item').filter({ has: page.locator('#menu-routing-scaffold-ends') }).hover()
  await page.click('#menu-routing-scaffold-ends')
  await page.click('#as-run')
  await expect(page.getByText('Revolute scaffold radius', { exact: true })).toBeVisible()
  await expect(page.getByText(/To route this scaffold properly/)).toContainText('nm. Proceed?')
  await page.screenshot({ path: '../.development-artifacts/revolute-radius-confirmation.png' })
  await page.getByRole('button', { name: 'Cancel', exact: true }).last().click()
  expect((await summary()).features).toEqual(['revolute'])
  await page.locator('#menu-item-tools').hover()
  await page.locator('#menu-item-tools .submenu-item').filter({ has: page.locator('#menu-routing-scaffold-ends') }).hover()
  await page.click('#menu-routing-scaffold-ends')
  await page.click('#as-run')
  await page.getByRole('button', { name: 'Proceed', exact: true }).click()
  await expect.poll(async () => (await summary()).features).toEqual(['revolute', 'auto-scaffold-seamed'])
  expect((await summary()).seams).toBe(0)
  expect((await summary()).marks).toBe(0)
  const openAutostaple = async () => {
    await page.locator('#menu-item-tools').hover()
    await page.locator('#menu-item-tools .submenu-item').filter({ has: page.locator('#menu-routing-full-autostaple') }).hover()
    await page.click('#menu-routing-full-autostaple')
    await page.getByRole('button', { name: 'OK', exact: true }).click()
    await expect(page.getByText('Add staples to join revolute seam?', { exact: true })).toBeVisible()
  }
  await openAutostaple()
  await page.screenshot({ path: '../.development-artifacts/revolute-seam-confirmation.png' })
  await page.getByRole('button', { name: 'No', exact: true }).click()
  await expect.poll(async () => (await summary()).features).toEqual(['revolute', 'auto-scaffold-seamed', 'full-autostaple'])
  expect((await summary()).seams).toBe(0)
  await page.evaluate(async () => (await import('/src/api/client.js')).undo())
  await openAutostaple()
  await page.getByRole('button', { name: 'Yes', exact: true }).click()
  await expect.poll(async () => (await summary()).features).toEqual(['revolute', 'auto-scaffold-seamed', 'full-autostaple', 'route-for-polymerization'])
  expect((await summary()).seams).toBe(6)
  const bridges = await page.evaluate(async () => {
    const d = (await import('/src/state/store.js')).store.getState().currentDesign
    const { selfClosingPolymerSeam } = await import('/src/scene/polymer_seams.js')
    return d.forced_ligations.filter(f => f.is_periodic_seam).map(f => ({
      visibleClosure: selfClosingPolymerSeam(d, f),
      carriers: d.strands.filter(s => !s.is_scaffold && s.notes === 'polymerization connector' &&
        s.domains.some((a, i) => {
          const b = s.domains[i + 1]
          return b && a.helix_id === f.three_prime_helix_id && a.end_bp === f.three_prime_bp && a.direction === f.three_prime_direction &&
            b.helix_id === f.five_prime_helix_id && b.start_bp === f.five_prime_bp && b.direction === f.five_prime_direction
        })).length,
    }))
  })
  expect(bridges).toEqual(Array.from({ length: 6 }, () => ({ visibleClosure: true, carriers: 1 })))

  expect((await summary()).marks).toBe(0)
  await page.evaluate(async () => (await import('/src/api/client.js')).applyAllDeformations())
  expect((await summary()).features).toEqual(['revolute', 'auto-scaffold-seamed', 'full-autostaple', 'route-for-polymerization', 'apply-loop-skips'])
  expect((await summary()).marks).toBeGreaterThan(0)
  await page.evaluate(async () => (await import('/src/api/client.js')).assignScaffoldSequence())
  await page.evaluate(async () => (await import('/src/api/client.js')).assignStapleSequences())
  await page.screenshot({ path: '../.development-artifacts/revolute-routing-created.png' })

  expect(errors).toEqual([])
})


test('Revolute history edits replay routing and sequencing', async ({ page }) => {
  test.setTimeout(180_000)
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  await page.goto('/?test=1&doc=__e2e__revolute-edit')
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.click('#menu-file-new')
  await page.fill('#new-design-name', name)
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  await expect.poll(() => page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign?.metadata?.name)).toBe(name)

  await page.evaluate(async name => {
    const api = await import('/src/api/client.js')
    if (!await api.createRevolute({ cells: [[0,1],[1,1],[1,2],[1,3],[0,3],[0,2]], radius_nm: 20 })) throw new Error('Revolute failed')
    for (const method of ['autoScaffoldSeamed', 'addFullAutostaple', 'routeForPolymerization', 'applyAllDeformations', 'assignScaffoldSequence', 'assignStapleSequences']) {
      if (!await api[method]()) throw new Error(method + ' failed')
    }
  }, name)
  const summary = () => page.evaluate(async () => {
    const d = (await import('/src/state/store.js')).store.getState().currentDesign
    return { features: d.feature_log.map(e => e.op_kind), seams: d.forced_ligations.filter(f => f.is_periodic_seam).length }
  })
  const readRadius = () => page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign.feature_log[0].params.radius_nm)
  const edit = page.locator('[data-fl-row="1"]').getByRole('button', { name: '✎', exact: true })
  await expect(edit).toBeEnabled()
  await edit.click()
  const editor = page.locator('#revolute-panel')
  await expect(editor).toBeVisible()
  await expect(editor.locator('#revolute-step')).toContainText('Step 2/2')
  await expect(editor.locator('#revolute-radius')).toHaveValue('20')
  await expect(editor.locator('#revolute-status')).toContainText('Realized radius')
  await expect(editor.locator('table')).toHaveCount(0)
  await editor.locator('#revolute-radius').fill('19')
  await expect(editor.locator('#revolute-apply')).toBeEnabled()
  await page.screenshot({ path: '../.development-artifacts/revolute-history-edit.png' })
  await page.getByRole('button', { name: 'Close Revolute', exact: true }).click()
  expect(await readRadius()).toBe(20)
  await edit.click()
  await expect(editor.locator('#revolute-radius')).toHaveValue('20')
  await editor.getByRole('button', { name: 'Previous', exact: true }).click()
  await expect(editor.locator('#revolute-step')).toContainText('Step 1/2')
  await expect(editor.locator('#revolute-count')).toContainText('6 cells selected')
  await page.evaluate(() => window.SLICE.setSelectedCells([[2,1],[3,1],[3,2],[3,3],[2,3],[2,2]]))
  await page.screenshot({ path: '../.development-artifacts/revolute-history-section.png' })
  await editor.getByRole('button', { name: 'Next', exact: true }).click()
  await editor.locator('#revolute-radius').fill('19')
  await expect(editor.locator('#revolute-apply')).toBeEnabled()
  await editor.getByRole('button', { name: 'Save', exact: true }).click()
  await expect(editor).not.toBeVisible({ timeout: 20000 }).catch(async error => {
    const details = await page.evaluate(async () => ({
      status: document.getElementById('revolute-status')?.textContent,
      error: (await import('/src/state/store.js')).store.getState().lastError,
    }))
    throw new Error(error.message + '\n' + JSON.stringify(details))
  })
  expect(await page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign.feature_log[0].params.cells))
    .toEqual([[2,1],[3,1],[3,2],[3,3],[2,3],[2,2]])
  expect(await readRadius()).toBe(19)
  expect((await summary()).features).toEqual(['revolute', 'auto-scaffold-seamed', 'full-autostaple', 'route-for-polymerization', 'apply-loop-skips', 'assign-scaffold-sequence', 'assign-staple-sequences'])
  expect((await summary()).seams).toBe(6)
  await page.evaluate(async () => (await import('/src/api/client.js')).undo())
  expect(await readRadius()).toBe(20)
  await page.evaluate(async () => (await import('/src/api/client.js')).redo())
  expect(await readRadius()).toBe(19)

  expect(errors).toEqual([])
})


test('Expanded View expands Revolute radially and restores native positions', async ({ page }) => {
  test.setTimeout(180_000)
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  await page.goto('/?test=1&doc=__e2e__revolute-expanded')
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.click('#menu-file-new')
  await page.fill('#new-design-name', name)
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  await expect.poll(() => page.evaluate(() => window.__nadocTest.store.getState().currentDesign?.metadata?.name)).toBe(name)
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    if (!await api.createRevolute({ cells: [[0,1],[1,1],[1,2],[1,3],[0,3],[0,2]], radius_nm: 20, degrees: 360 })) throw new Error('Revolute failed')
    await api.autoScaffoldSeamed()
    await api.addFullAutostaple()
    await api.routeForPolymerization({ revolute_only: true })
  })
  await page.evaluate(() => window.__nadocTest.setRepresentation('full'))
  await expect.poll(() => page.evaluate(() => window.__nadocTest.getDesignRenderer().getBackboneEntries().length)).toBeGreaterThan(0)
  await page.evaluate(() => { window.__expandedBaseline = structuredClone(window.__nadocTest.store.getState().currentDesign) })
  await page.mouse.move(600, 350)
  await page.locator('[data-vt="expanded"]').click()
  await page.waitForTimeout(700)
  const audit = await page.evaluate(async () => {
    const t = window.__nadocTest, state = t.store.getState()
    const { addRevoluteExpansion } = await import('/src/scene/revolute_expansion.js')
    const offsets = addRevoluteExpansion(new Map(), state.currentDesign, state.currentGeometry, state.currentHelixAxes, 5)
    const entries = t.getDesignRenderer().getBackboneEntries()
    let maxError = 0, moved = 0
    for (const e of entries) {
      const delta = offsets.at(e.nuc.helix_id, e.nuc.backbone_position, e.nuc.bp_index)
      if (!delta) continue
      const expected = e.nuc.backbone_position.map((v, i) => v + delta.getComponent(i))
      maxError = Math.max(maxError, e.pos.distanceTo({ x: expected[0], y: expected[1], z: expected[2] }))
      moved = Math.max(moved, delta.length())
    }
    return { radialHelices: offsets.radial?.size, maxError, moved }
  })
  expect(audit.radialHelices).toBe(6)
  expect(audit.moved).toBeGreaterThan(10)
  expect(audit.maxError).toBeLessThan(1e-5)
  while (await page.locator('.sidebar-close:visible').count()) await page.locator('.sidebar-close:visible').first().click()
  await page.evaluate(async () => {
    const t = window.__nadocTest, state = t.store.getState()
    const { addRevoluteExpansion } = await import('/src/scene/revolute_expansion.js')
    const offsets = addRevoluteExpansion(new Map(), state.currentDesign, state.currentGeometry, state.currentHelixAxes, 5)
    const frame = offsets.radial.values().next().value
    t.scene.updateMatrixWorld(true)
    const entries = t.getDesignRenderer().getBackboneEntries()
    const lo = frame.center.clone().setScalar(Infinity), hi = lo.clone().setScalar(-Infinity)
    for (const e of entries) {
      const p = e.pos.clone().applyMatrix4(e.instMesh.matrixWorld)
      lo.min(p); hi.max(p)
    }
    const center = lo.add(hi).multiplyScalar(.5)
    const normal = frame.normal.clone().transformDirection(entries[0].instMesh.matrixWorld)
    const position = center.clone().addScaledVector(normal, frame.radius * 8).addScalar(frame.radius)
    t.applyCameraPoseForTest({ target: center.toArray(), position: position.toArray(), up: [0,0,1], fov: 45 })
    t.renderViewerFrameForTest()
  })
  await page.screenshot({ path: '../.development-artifacts/revolute-expanded.png' })
  await page.locator('[data-vt="expanded"]').click()
  await page.waitForTimeout(700)
  const restored = await page.evaluate(() => {
    const t = window.__nadocTest
    const before = window.__expandedBaseline, after = structuredClone(t.store.getState().currentDesign)
    // Camera/representation loadouts and save identity are persisted separately
    // from molecular construction. Compare all other fields, including feature_log.
    for (const key of ['metadata', 'document_history', 'loadouts', 'active_loadout_id']) {
      delete before[key]; delete after[key]
    }
    return { changedFields: Object.keys(after).filter(k => JSON.stringify(before[k]) !== JSON.stringify(after[k])), error: Math.max(...t.getDesignRenderer().getBackboneEntries().map(e =>
      Math.hypot(...e.nuc.backbone_position.map((v, i) => e.pos.getComponent(i) - v)))) }
  })
  expect(restored.changedFields).toEqual([])
  expect(restored.error).toBeLessThan(1e-8)
  expect(errors).toEqual([])
})
