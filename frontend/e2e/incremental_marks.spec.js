import { test, expect } from '@playwright/test'
import { trackConsoleErrors } from './helpers/scene_harness.js'

test('local marks retain the other bent helix in both poses and in the renderer', async ({ page }, info) => {
  test.setTimeout(90000)
  const doc = '__e2e__incremental_marks'
  const errors = trackConsoleErrors(page)
  await page.addInitScript(() => localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave:false })))
  await page.goto('/?test=1&doc=' + doc)
  await page.waitForFunction(() => !!window.__nadocTest?.store)
  await page.locator('.menu-item').filter({ hasText:'File' }).first().hover()
  await page.click('#menu-file-new')
  await page.fill('#new-design-name', doc)
  await page.getByRole('button', { name:'Create', exact:true }).click()
  await page.waitForFunction(doc => window.__nadocTest.store.getState().currentDesign?.metadata?.name === doc, doc)
  await page.evaluate(async name => {
    const api = await import('/src/api/client.js')
    const { design } = await api.createBundle({ cells:[[0,0],[0,1]], lengthBp:42, name, ligateAdjacent:false })
    const result = await api._request('POST', '/design/deformation', {
      type:'bend', plane_a_bp:7, plane_b_bp:35, cluster_ids:[design.cluster_transforms[0].id],
      params:{ kind:'bend', curvature_deg_per_bp:.3, direction_deg:30 },
    })
    await api._syncFromDesignResponse(result)
    window.__nadocTest.applyCameraPoseForTest({ target:[1,1,7], position:[23,8,7] })
  }, doc)
  const reads = []
  page.on('request', r => { if (r.url().includes('/api/design/geometry')) reads.push(r.url()) })
  const results = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store, getDesignRenderer } = window.__nadocTest
    const [edited, fixed] = store.getState().currentDesign.helices
    const retained = () => {
      const state = store.getState()
      const onFixed = n => n.helix_id === fixed.id
      return [state.currentGeometry.find(onFixed), state.straightGeometry.find(onFixed),
        state.currentHelixAxes[fixed.id], state.straightHelixAxes[fixed.id],
        getDesignRenderer().getBackboneEntries().find(e => onFixed(e.nuc))]
    }
    const original = retained(), results = []
    for (const change of [1, -1, 0, 'undo', 'redo']) {
      if (typeof change === 'string') await api[change]()
      else await api.insertLoopSkip(edited.id, 17, change)
      const state = store.getState()
      results.push([state.currentGeometry.length, state.straightGeometry.length,
        getDesignRenderer().getBackboneEntries().length,
        retained().every((item, i) => item && item === original[i])])
    }
    return results
  })
  await page.screenshot({ path:info.outputPath('incremental-marks.png') })
  expect(results).toEqual([170,166,168,166,168].map(n => [n,n,n,true]))
  expect(reads).toEqual([])
  expect(errors).toEqual([])
})
