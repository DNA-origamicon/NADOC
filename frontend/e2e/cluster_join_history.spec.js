import { test, expect } from '@playwright/test'

test.use({ deviceScaleFactor: 0.65, viewport: { width: 1560, height: 1040 }, trace: 'off',
  launchOptions: { args: ['--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] } })

async function source(page) {
  await page.goto('/?doc=e2e-join-history')
  await page.waitForFunction(() => !!window.__nadocTest?.clusterJoin)
  await page.getByRole('button', { name: 'File', exact: true }).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__Join history '+test.info().testId.slice(-8))
  const saved = page.waitForResponse(r => r.url().endsWith('/api/library/upload') && r.request().method()==='POST')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await (await saved).finished()
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  return page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = await import('/src/state/store.js')
    const design = () => store.getState().currentDesign
    const cells = Array.from({ length:16 }, (_,i) => [Math.floor(i/4),i%4])
    if (!await api.createBundle({ cells, lengthBp:129, name:'__e2e__crossbar', latticeType:'SQUARE', ligateAdjacent:false })) throw Error('Create failed')
    const fixed = new Set(design().helices.map(h=>h.id))
    if (!await api.addBundleSegment({ cells:cells.map(([r,c])=>[r+10,c]), lengthBp:81, ligateAdjacent:false })) throw Error('Extrude failed')
    if (design().cluster_transforms.length < 2) {
      const helix_ids = design().helices.map(h=>h.id).filter(id=>!fixed.has(id))
      if (!await api.createCluster({name:'Stem',helix_ids})) throw Error('Make cluster failed')
    }
    window.__nadocTest.applyCameraPoseForTest({ position:[70,52,72],target:[4,6,18],up:[0,0,1] })
    return { ids:design().cluster_transforms.map(c=>c.id), count:design().feature_log.length }
  })
}

const history = page => page.evaluate(async () => {
  const d = (await import('/src/state/store.js')).store.getState().currentDesign
  return d.feature_log.map(({ id,label,params:p }) => ({id,label,depth:p?.corner_depth,gap:p?.gap_nm,azimuth:p?.azimuth_deg}))
})

for (const phase of [true, false]) test('Join history ' + (phase ? 'phase-aware' : 'attachment sites'), async ({page}, info) => {
  test.setTimeout(120000)
  page.setDefaultTimeout(12000)
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('response', r => { if (r.status()>=400 && r.url().includes('/design/')) console.log(r.status(), r.url()) })
  const { ids, count } = await source(page)
  expect(ids).toHaveLength(2)
  await page.getByRole('button',{name:'Tools',exact:true}).hover()
  await page.locator('#menu-tools-join').click()
  const method = page.locator('#join-method')
  const apply = page.locator('[data-join-apply]')
  const field = page.locator(phase ? '#join-corner-depth' : '#cluster-join-gap')
  await expect(method).toBeEnabled()
  await expect(method).toHaveValue('phase_join')
  await page.waitForFunction(() => {
    const s = window.__nadocTest.clusterJoin.getState()
    return s.active && !s.opening && !s.loading && s.faceCatalog.length === 2
  })
  await expect(method.locator('option')).toHaveText(['Phase-Aware Join','Attachment-Site Join'])
  if (!phase) {
    await method.selectOption('standard')
    await page.locator('#join-bridge-method').selectOption('flexible')
    await field.fill('2')
  }
  expect(await page.evaluate(({phase,ids:[a,b]})=>{
    const t = window.__nadocTest.clusterJoin
    if (phase) return t.pickFace(a) && t.pickFace(a,'row+') && t.pickFace(b) && t.pickFace(b,'start')
    const port = (cluster,kind) => t.getState().sites.find(s=>s.cluster_id===cluster && s.kind===kind)
    return t.pickSite(port(a,'side')) && t.pickSite(port(b,'end'))
  },{phase,ids})).toBe(true)
  const ready = async () => {
    await expect.poll(() => page.evaluate(() => {
      const s=window.__nadocTest.clusterJoin.getState()
      return s.preview?.valid ? 'ready' : s.status
    }),{timeout:20000}).toBe('ready')
    await expect(apply).toBeEnabled()
  }
  await ready()
  if (phase) {
    await page.screenshot({path:info.outputPath('face.png')})
    await page.locator('#join-azimuth').fill('15.25')
    await ready()
    await page.screenshot({path:info.outputPath('azimuth.png')})
  }
  await apply.click()
  await expect.poll(async ()=>(await history(page)).length).toBe(count+1)
  const row=(await history(page)).at(-1)
  await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
  await page.getByTitle('Edit '+row.label+' parameters',{exact:true}).click()
  await expect(page.getByRole('button',{name:'Update join',exact:true})).toBeVisible()
  await expect(method).toBeDisabled()
  await expect(method).toHaveValue(phase?'phase_join':'standard')
  await expect(field).toHaveValue('2')
  if (phase) {
    expect(row.azimuth).toBe(15.25)
    await expect(page.locator('#join-azimuth')).toHaveValue('15.25')
    await page.locator('#join-azimuth').fill('0')
  }
  await ready()
  await field.fill(phase?'1':'2.1')
  await ready()
  await page.screenshot({path:info.outputPath('edit.png')})
  await apply.click()
  await expect(method).not.toBeVisible()
  await expect.poll(async ()=>(await history(page)).at(-1)[phase?'depth':'gap']).toBe(phase?1:2.1)
  const edited=await history(page)
  expect(edited).toHaveLength(count+1)
  expect(edited.at(-1).id).toBe(row.id)
  if (phase) expect(edited.at(-1).azimuth).toBeUndefined()
  await page.getByTitle('Revert to before '+edited.at(-1).label,{exact:true}).click()
  await page.getByRole('button',{name:'Revert',exact:true}).click()
  await expect.poll(async ()=>(await history(page)).length).toBe(count)
  await page.evaluate(async () => (await import('/src/api/client.js')).undo())
  await expect.poll(()=>history(page)).toEqual(edited)
  await page.getByTitle('Delete this feature',{exact:true}).last().click()
  await expect.poll(async ()=>(await history(page)).length).toBe(count)
  expect(errors).toEqual([])
})
