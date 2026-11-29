import { readFileSync } from 'node:fs'
import { test, expect } from '@playwright/test'

// Only the isolated launcher's disposable workspace receives app edits.
// Optional screenshot is retained as explicit development review evidence.
test('Corner Autoscaffold opens, rewinds and routes through the user menu', async ({ page }) => {
  test.setTimeout(240000)
  const square = process.env.NADOC_CORNER_ROUTING_SQUARE === '1'
  const radial = process.env.NADOC_CORNER_ROUTING_RADIAL === '1'
  const fixturePath = radial ? '../../workspace/18hb_corner_test.nadoc' : square
    ? '../../workspace/Shared Designs/Corner Studies/Square 2x8 - Corner 75deg - direction 0 - bp100.nadoc'
    : '../../workspace/Shared Designs/Corner Studies/Scaffold Routing/HC 6HB - 60deg - scaffold routed.nadoc'
  const original = readFileSync(new URL(fixturePath, import.meta.url), 'utf8')
  const fixture = JSON.parse(original)
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  await page.setViewportSize({ width: 1600, height: 1000 })
  await page.goto('/?doc=__e2e__corner-scaffold')
  await page.waitForFunction(() => !!window.__nadocTest?.store)
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__corner-scaffold')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await page.evaluate(async original => {
    const api = await import('/src/api/client.js')
    if (!await api.importDesign(original)) throw new Error('Native import failed')
  }, original)
  await page.waitForFunction(() => window.__nadocTest.store.getState().currentGeometry?.length > 2000)
  const count = () => page.evaluate(() => window.__nadocTest.store.getState().currentDesign.strands.filter(s => s.strand_type === 'scaffold' && !s.is_reference).length)
  expect(await count()).toBe(1)
  if (!radial) {
    await page.evaluate(async () => { if (!await (await import('/src/api/client.js')).seekFeatures(2)) throw new Error('Corner history seek failed') })
    expect(await count()).toBe(square ? 16 : 6)
  }
  await page.getByRole('button', { name: 'Tools', exact: true }).hover()
  await page.locator('#menu-item-tools .submenu-item').filter({ has: page.locator('#menu-routing-scaffold-ends') }).hover()
  await page.locator('#menu-routing-scaffold-ends').click()
  await expect(page.locator('#autoscaffold-modal')).toBeVisible()
  await page.locator('input[name="as-mode"][value="seamed"]').check()
  const responsePromise = page.waitForResponse(r => r.url().includes('/design/auto-scaffold-seamed') && r.request().method() === 'POST')
  const routingStarted = Date.now()
  await page.locator('#as-run').click()
  const response = await responsePromise
  const routingSeconds = (Date.now() - routingStarted) / 1000
  expect(response.status(), await response.text()).toBe(200)
  await expect.poll(count).toBe(1)
  const routed = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign)
  expect(routed.crossovers.length).toBeGreaterThanOrEqual(radial ? 34 : square ? 30 : 10)
  const paired = routed.crossovers.filter(x => routed.crossovers.some(y =>
    y.half_a.helix_id === x.half_b.helix_id && y.half_b.helix_id === x.half_a.helix_id &&
    Math.abs(y.half_a.index - x.half_a.index) === 1))
  expect(paired.length).toBeGreaterThanOrEqual(radial ? 16 : square ? 14 : 4)
  if (radial) {
    const parent = new Map(routed.helices.map(h => [h.id, h.id]))
    const root = h => parent.get(h) === h ? h : root(parent.get(h))
    for (const f of routed.forced_ligations) parent.set(root(f.five_prime_helix_id), root(f.three_prime_helix_id))
    const incident = new Map()
    for (const x of paired) for (const h of [x.half_a, x.half_b]) {
      const track = root(h.helix_id)
      incident.set(track, (incident.get(track) ?? 0) + 1)
    }
    expect(Math.max(...incident.values())).toBeLessThanOrEqual(2)
  }
  expect(routed.forced_ligations).toEqual(fixture.forced_ligations)
  await page.evaluate(async () => {
    window.__nadocTest.setRepresentation('full')
    const THREE = await import('/node_modules/three/build/three.module.js')
    const box = new THREE.Box3()
    for (const n of window.__nadocTest.store.getState().currentGeometry) box.expandByPoint(new THREE.Vector3(...n.backbone_position))
    const center = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3()).length()
    window.__nadocTest.applyCameraPoseForTest({ target: center.toArray(), position: center.clone().add(new THREE.Vector3(size*.7,size*1.4,size*.8)).toArray() })
  })
  if (!square && !radial) {
    await expect.poll(async () => page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      const id = window.__nadocTest.store.getState().currentDesign.id
      const packet = await api._request('GET', `/design/corner-status?expected_design_id=${id}`)
      window.__cornerRoutingStatus = packet.corner_background
      return packet.corner_background?.status
    }), { timeout: 120000 }).toMatch(/^(validated|issues)$/)
    const checked = await page.evaluate(() => window.__cornerRoutingStatus)
    expect(checked.detail).not.toContain('Unexpected solve')
    expect(checked.detail).not.toContain('LOOKUP_NATIVE_REQUIRED')
    console.log('Routed corner geometry:', checked)
  }
  await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
  if (process.env.NADOC_CORNER_ROUTING_CAPTURE) {
    await page.screenshot({ path: process.env.NADOC_CORNER_ROUTING_CAPTURE })
  }
  console.log('Corner menu routing:', { routingSeconds, crossovers: routed.crossovers.length, interiorPairedCrossovers: paired.length, seamHelixPairs: new Set(paired.map(x => [x.half_a.helix_id, x.half_b.helix_id].sort().join(":"))).size, scaffoldCount: await count(), cornerBridges: routed.forced_ligations.length })
  expect(errors).toEqual([])
})
