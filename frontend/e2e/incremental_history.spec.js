/** Native, isolated authoring; no saved part. The launcher owns workspace,
 * browser profiles, caches and screenshots and removes its root in finally.
 * Autosave is disabled before boot; save requests are refused and reported.
 */
import { test, expect } from '@playwright/test'
import { trackConsoleErrors } from './helpers/scene_harness.js'

test('sequence deletion preserves geometry and leaves the viewport usable while pending', async ({ page, request }, info) => {
  test.setTimeout(90000)
  await page.setViewportSize({width:1600,height:1000})
  const api = process.env.NADOC_E2E_API_BASE
  const doc = '__e2e__incremental_history', headers = { 'X-NADOC-Doc': doc }
  const post = async (path, data) => {
    const response = await request.post(`${api}/api${path}`, { headers, data })
    expect(response.ok(), await response.text()).toBe(true)
    return response.json()
  }
  await post('/design', { name: doc, lattice_type: 'HONEYCOMB' })
  const built = await post('/design/bundle', { cells: [[0,0],[0,1]], length_bp:42, name:doc, ligate_adjacent:false })
  const scaffold = built.design.strands.find(s => s.strand_type === 'scaffold')
  await post('/design/assign-scaffold-sequence', { strand_id: scaffold.id, custom_sequence:'A'.repeat(42) })
  const color = await request.patch(`${api}/api/design/strands/colors`, { headers,
    data:{ strand_ids:[scaffold.id], color:'#76B900' } })
  expect(color.ok()).toBe(true)
  const source = (await color.json()).design
  const index = source.feature_log.findIndex(row => row.op_kind === 'assign-scaffold-sequence')
  expect(index).toBe(source.feature_log.length - 2)
  const errors = trackConsoleErrors(page), writes = [], geometryRequests = []
  await page.addInitScript(() => localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave:false })))
  await page.route('**/api/**', route => {
    if (/\/design\/save|\/library\/(?:save|upload)/.test(new URL(route.request().url()).pathname)) {
      writes.push(route.request().url()); return route.abort()
    }
    return route.continue()
  })
  let release
  const held = new Promise(resolve => { release = resolve })
  let deletionResponse
  try {
    await page.goto(`/?doc=${doc}&readiness=simulation`)
    await page.waitForFunction(() => window.__nadocTest?.getDesignRenderer()?.getBackboneEntries()?.length > 0)
    if (!await page.locator('#feature-log-panel-body').isVisible())
      await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
    await page.evaluate(async () => {
      const {store} = await import('/src/state/store.js')
      window.__historyGeometry = store.getState().currentGeometry
      window.__historyAxes = store.getState().currentHelixAxes
    })
    await page.screenshot({path:info.outputPath('history-before.png')})
    page.on('request', req => { if (/\/api\/design\/geometry(?:\?|$)/.test(req.url())) geometryRequests.push(req.url()) })
    // Deliberately hold the real server response past the old busy-popup delay.
    // This checks interaction under latency, not server execution performance.
    await page.route(`**/api/design/features/${index}`, async route => {
      const response = await route.fetch()
      deletionResponse = await response.json()
      await held
      await route.fulfill({response})
    })
    await page.locator(`#feature-log-panel-body [data-fl-row="${index+1}"]`).getByTitle('Delete this feature', {exact:true}).click()
    await expect.poll(() => deletionResponse?.geometry_unchanged).toBe(true)
    await page.waitForTimeout(5500)
    await expect(page.locator('#op-progress')).toBeHidden()
    const beforeCamera = await page.evaluate(() => window.__nadocTest.camera.position.toArray())
    const bounds = await page.locator('#canvas').boundingBox()
    await page.mouse.move(bounds.x+bounds.width*.65, bounds.y+bounds.height*.5)
    await page.mouse.wheel(0, 200)
    await expect.poll(async () => JSON.stringify(await page.evaluate(() => window.__nadocTest.camera.position.toArray())))
      .not.toBe(JSON.stringify(beforeCamera))
    await page.screenshot({path:info.outputPath('history-pending.png')})
    release()
    await page.waitForFunction(length => window.__nadocTest && document.querySelectorAll('#feature-log-panel-body [data-fl-row]').length > 0
      && import('/src/state/store.js').then(({store}) => store.getState().currentDesign?.feature_log?.length === length), source.feature_log.length-1)
    const result = await page.evaluate(async () => {
      const {store} = await import('/src/state/store.js'), state=store.getState()
      return { geometrySame:state.currentGeometry===window.__historyGeometry, axesSame:state.currentHelixAxes===window.__historyAxes,
        sequence:state.currentDesign.strands.find(s=>s.strand_type==='scaffold').sequence,
        beads:window.__nadocTest.getDesignRenderer().getBackboneEntries().length,
        color:state.currentDesign.strands.find(s=>s.strand_type==='scaffold').color }
    })
    expect(result).toMatchObject({geometrySame:true,axesSame:true,sequence:null,color:'#76B900'})
    expect(result.beads).toBeGreaterThan(0)
    expect(geometryRequests).toEqual([])
    expect(writes).toEqual([])
    expect(errors, errors.join('\n')).toEqual([])
    await page.screenshot({path:info.outputPath('history-after.png')})
    console.log('INCREMENTAL_HISTORY_UI', JSON.stringify(result))
  } finally {
    release()
    await page.unrouteAll({behavior:'wait'})
    await request.delete(`${api}/api/documents/${doc}`)
    const list = await (await request.get(`${api}/api/documents`)).json()
    expect(list.documents.some(d=>d.doc_id===doc)).toBe(false)
  }
})
