import { writeFile } from 'node:fs/promises'
import { test, expect } from '@playwright/test'
import { inspectViewport } from './helpers/viewport_validation.js'

// The isolated backend disables session recovery. Any autosaves and their
// revision stores use the __e2e__ prefix and global-teardown. No exports.
test.describe.configure({ mode: 'serial' })
let page, ids
const errors = []
const view = (x) => page.evaluate(x => window.__nadocTest.applyCameraPoseForTest({
  position: [x,140,20], target:[x,1,0], up:[0,0,1]
}),x)
test.afterAll(async () => { await page?.close() })

test.beforeAll(async ({ browser }) => {
  test.setTimeout(120000)
  const name = '__e2e__brace_ring'
  page = await browser.newPage({ deviceScaleFactor: 0.5 })
  page.on('pageerror', e => errors.push(e.message))
  await page.goto('/?doc=' + name)
  await page.waitForFunction(() => Boolean(window.__nadocTest?.clusterJoin))
  await page.getByRole('button', {name:'File',exact:true}).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill(name)
  const saved = page.waitForResponse(r => r.url().endsWith('/api/library/upload') && r.request().method()==='POST')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await (await saved).finished()
  expect((await inspectViewport(page)).status).toBe('empty-model')
  ids = await page.evaluate(async (name) => {
    const api = await import('/src/api/client.js')
    const cells = [[0,0],[0,1],[1,0],[1,1]]
    const radius = 640 * 0.334 / (2*Math.PI)
    await api.createDesign(name, 'SQUARE')
    await api._request('POST','/design/revolute',{cells, radius_nm: radius})
    await api._request('POST','/design/bundle-segment',{
      cells: cells.map(([r,c])=>[r+11,c]), length_bp:161, ligate_adjacent:false,
      separate_fresh_extrusions:false,
    })
    const ids = (await api.getClusterJoinFaces()).clusters.map(c=>c.cluster_id)
    await api._request('PATCH','/design/cluster/'+ids[1], {pivot:[1.125,25.875,26.72],translation:[radius,-24.75,-26.72],
      rotation:[-Math.SQRT1_2,0,0,Math.SQRT1_2],commit:true,log:true})
    await api.getDesign()
    return ids
  },name)
  await view(1000)
  expect((await inspectViewport(page)).status).toBe('out-of-view')
  await view(35)
})

test('Revolute and perpendicular beam are visible after restoring the camera', async ({}, info) => {
  test.setTimeout(120000)
  const before = await inspectViewport(page)
  expect(before.status).toBe('visible')
  await writeFile(info.outputPath('before.png'),before.screenshot)
})

async function selectRim() {
  await page.evaluate(() => document.querySelector('#menu-tools-brace').click())
  const q=page.locator('#brace-choice')
  await expect(q).toBeVisible({timeout:20000})
  await q.evaluate((select,ids) => {
    for (const value of [ids[0], 'column+', ids[1], 'column+']) {
      select.value = value
      select.dispatchEvent(new Event('change', {bubbles:true}))
    }
  },ids)
  await expect(page.locator('#brace-bp-0')).toHaveValue('320')
  const apply=page.locator('#brace-next')
  await expect(apply).toBeEnabled({timeout:20000}).catch(async e=>{
    throw Error((await page.locator('#brace-status').innerText())+e.message)
  })
  await expect(page.locator('#brace-status')).toContainText('Fixed hosts')
  await expect(page.locator('#brace-status')).toContainText('O3′–P')
}

test('Brace previews both junctions and reports curved distances', async () => {
  test.setTimeout(120000)
  await selectRim()
  expect(errors).toEqual([])
})

test('Apply adds a visible brace without moving either host', async ({}, info) => {
  test.setTimeout(120000)
  const apply = page.locator('#brace-next')
  if (!await apply.isVisible()) await selectRim()
  const poses = () => page.evaluate(() =>
    window.__nadocTest.store.getState().currentDesign.cluster_transforms.slice(0,2)
      .map(({pivot,rotation,translation})=>[pivot,rotation,translation]))
  const original = await poses()
  await apply.evaluate(button=>button.click())
  await expect(apply).not.toBeVisible({timeout:30000})
  await view(35)
  const result=await inspectViewport(page)
  expect(result.status).toBe('visible')
  expect(result.features.at(-1)).toBe('cluster-join')
  expect(await poses()).toEqual(original)
  await writeFile(info.outputPath('after.png'),result.screenshot)
  expect(errors).toEqual([])
})
