import { test, expect } from '@playwright/test'

// All documents are authored through recorded public commands. The isolated
// launcher owns workspace/session files, caches, verification jobs and browser
// output under its temporary root, removing them in finally even on failure.
// No downloads or writes to existing user documents.
test('assembly EM stays visible and solves twenty repeated AuNPs after replay and reopen', async ({page, request}) => {
  test.setTimeout(180000)
  const doc='__e2e__em-assembly', errors=[]
  page.on('pageerror', error=>errors.push(error.message))
  await page.setViewportSize({width:1600,height:1000})
  await page.goto(`/?doc=${doc}`)
  await page.waitForFunction(()=>!!window.__nadocTest)
  await page.evaluate(async name=>{
    const api=await import('/src/api/client.js')
    const {store}=await import('/src/state/store.js')
    const check=value=>{if(!value)throw new Error(JSON.stringify(store.getState().lastError));return value}
    check(await api.createDesign(name))
    check(await api.createGoldNanosphere(5))
    const design=store.getState().currentDesign
    check(await api.createAssembly(name))
    await window.__nadocTest.enterAssemblyMode()
    check(await api.addInstance({name:'AuNP unit',source:{type:'inline',design}}))
    check(await api.createAssemblyPattern('linear-pattern',{
      instance_ids:[store.getState().currentAssembly.instances[0].id],
      expected_assembly_id:store.getState().currentAssembly.id,
      expected_revision:api.assemblyPatternRevision(),
      expected_feature_ids:store.getState().currentAssembly.feature_log.map(e=>e.id),
      parameters:{instances:5,spacing:15,direction:'X',two_dimensional:true,instances2:4,spacing2:15,direction2:'Y'},
    }))
    const saved=await api.getAssemblyContent()
    check(await api.importAssembly(saved))
  },doc)
  // Independent replay qualifies the saved/reopened process, not just row count.
  const headers={'X-NADOC-Doc':doc}, base='http://127.0.0.1:8004/api/assembly/features/verification/jobs'
  const started=await request.post(base,{headers})
  expect(started.status()).toBe(202)
  const job=(await started.json()).job_id
  await expect.poll(async()=>(await(await request.get(`${base}/${job}`,{headers})).json()).status,{timeout:30000}).toBe('complete')
  const proof=await(await request.get(`${base}/${job}`,{headers})).json()
  expect(proof.result.status).toBe('verified')
  await request.delete(`${base}/${job}`,{headers})
  await page.waitForFunction(()=>window.__nadocTest.store.getState().currentAssembly.instances.length===20)
  // Leave room for the EM column on the desktop.
  for(const side of ['left','right']) {
    const close=page.locator(`#${side}-panel .sidebar-close:visible`)
    while(await close.count())await close.first().click()
  }
  const rail=page.locator('#right-tab-strip [data-tab="em"]')
  await expect(rail).toBeVisible()
  await rail.click()
  const panel=page.locator('#em-analysis-panel')
  await panel.locator('[data-shell]').selectOption('none')
  await panel.locator('[data-sampling]').selectOption('uniform')
  await panel.locator('[data-resolution]').selectOption('25')
  const response=page.waitForResponse(r=>r.url().endsWith('/em-analysis/solve'))
  await panel.locator('[data-run]').click()
  const solved=await response
  expect(solved.ok()).toBe(true)
  expect(solved.request().postDataJSON().particles).toHaveLength(20)
  await expect(panel.locator('[data-status]')).toContainText('20 sphere(s)',{timeout:30000})
  await expect(panel.locator('[data-download]')).toBeEnabled()
  await page.waitForFunction(()=>window.__nadocTest.scene.getObjectByName('experimental-em-field')?.children.length>0)
  await page.locator('.sidebar-column[data-panel-type="em"] .sidebar-close').click()
  await expect(rail).toBeVisible()
  await rail.click()
  // Moving a complete instance invalidates its old field.
  await page.evaluate(async()=>{
    const api=await import('/src/api/client.js')
    const instance=window.__nadocTest.store.getState().currentAssembly.instances[0]
    const values=[...instance.transform.values];values[11]+=3
    await api.patchInstance(instance.id,{transform:{values}})
  })
  await expect(panel.locator('[data-download]')).toBeDisabled()
  await expect(panel.locator('[data-status]')).toContainText('configuration changed')
  expect(errors).toEqual([])
})
