import { test, expect } from '@playwright/test'

// All documents are authored through recorded public commands. The isolated
// launcher owns workspace/session files, caches, verification jobs and browser
// output under its temporary root, removing them in finally even on failure.
// No downloads or writes to existing user documents.
for (const sampling of ['uniform', 'field_adaptive']) test(`assembly EM ${sampling} solves twenty repeated AuNPs after replay and reopen`, async ({page, request}) => {
  // Fine adaptive smooth volume exercises >1 million samples under software GL.
  test.setTimeout(sampling==='field_adaptive'?600000:300000)
  const timingStarted=Date.now()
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
  await panel.locator('[data-sampling]').selectOption(sampling)
  await panel.locator('[data-resolution]').selectOption(sampling==='field_adaptive'?'49':'25')
  if(sampling==='field_adaptive')await panel.locator('[data-mode]').selectOption('smooth')
  const response=page.waitForResponse(r=>r.url().endsWith('/em-analysis/maps'))
  await expect(panel.locator('[data-details]')).not.toHaveAttribute('open','')
  await panel.locator('[data-run]').click()
  await expect(panel.locator('[data-progress]')).toBeVisible()
  await expect(panel.locator('[data-progress-label]')).not.toHaveText('Ready to calculate.')
  const solved=await response
  expect(solved.ok()).toBe(true)
  expect(solved.request().postDataJSON().particles).toHaveLength(20)
  await expect(panel.locator('[data-status]')).toContainText('20 sphere(s)',{timeout:150000})
  await expect(panel.locator('[data-download]')).toBeEnabled()
  if(sampling==='field_adaptive')console.info('Fine solve ready (s):',(Date.now()-timingStarted)/1000)
  await expect(panel.locator('[data-status]')).toContainText(`Density floor: ≤${sampling==='field_adaptive'?1:4} nm base spacing across 20 particle(s).`)
  await page.waitForFunction(smooth=>{let found=false;window.__nadocTest.scene.traverse(o=>{if(smooth?o.userData.emVolume:o.userData.sampleCount>0)found=true});return found},sampling==='field_adaptive',{timeout:180000})
  await expect(panel.locator('[data-progress-label]')).toContainText('Map ready',{timeout:180000})
  if(sampling==='field_adaptive')console.info('Fine smooth display ready (s):',(Date.now()-timingStarted)/1000)
  if(sampling==='uniform'){
    await panel.locator('[data-mode]').selectOption('smooth')
    await page.waitForFunction(()=>{let found=false;window.__nadocTest.scene.traverse(o=>{if(o.userData.emVolume)found=true});return found})
  }
  if(sampling==='uniform'){
    // Real pointer drag must not rebuild the smooth field until release.
    await expect(page.locator('#em-scale')).toBeVisible()
    await page.evaluate(()=>{
      window.__emColorCommits=[]
      window.__emOriginalVolumes=[]
      window.__nadocTest.scene.traverse(o=>{if(o.userData.emVolume)window.__emOriginalVolumes.push(o)})
      window.addEventListener('nadoc:em-colors',e=>window.__emColorCommits.push(e.detail))
    })
    for(const bound of ['hi','lo']){
      const handle=await page.locator(`#em-scale-handle-${bound}`).boundingBox()
      const track=await page.locator('#em-scale-track').boundingBox()
      const before=await page.evaluate(()=>window.__emColorCommits.length)
      await page.mouse.move(handle.x+handle.width/2,handle.y+handle.height/2)
      await page.mouse.down()
      await page.mouse.move(track.x+track.width/2,track.y+track.height*(bound==='hi'?.35:.8),{steps:8})
      expect(await page.evaluate(()=>window.__emColorCommits.length)).toBe(before)
      await page.mouse.up()
      await expect.poll(()=>page.evaluate(()=>window.__emColorCommits.length)).toBe(before+1)
      await expect(panel.locator('[data-progress-label]')).toContainText('Map ready')
    }
    const integrations=await page.evaluate(()=>window.__emOriginalVolumes.map(o=>o.userData.emVolumeIntegrations??0))
    const tileRequests=[]
    const captureTile=request=>{if(request.url().includes('/tiles/'))tileRequests.push(request.url())}
    page.on('request',captureTile)
    await page.locator('#em-scale-cmap').click()
    await page.locator('#em-scale-cmap-popup [data-cmap="magma"]').click()
    await expect.poll(()=>page.evaluate(()=>window.__emColorCommits.at(-1)?.colormap)).toBe('magma')
    await expect.poll(()=>page.evaluate(()=>window.__emOriginalVolumes.every(o=>o.parent&&JSON.parse(o.userData.emVolumeColors).colormap==='magma'))).toBe(true)
    await expect.poll(()=>page.evaluate(before=>window.__emOriginalVolumes.every((o,i)=>o.userData.emVolumeIntegrations>before[i]),integrations)).toBe(true)
    expect(tileRequests).toHaveLength(0)
    page.off('request',captureTile)
  }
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
  if(sampling==='field_adaptive')console.info('Fine invalidation complete (s):',(Date.now()-timingStarted)/1000)
  if(sampling==='uniform'){
    // A quick Cancel → Calculate must wait for the retired worker's lock.
    await panel.locator('[data-mode]').selectOption('volume')
    await panel.locator('[data-run]').click()
    await panel.locator('[data-cancel]').click()
    await expect(panel.locator('[data-progress-label]')).toHaveText('Cancelled.')
    await panel.locator('[data-run]').click()
    await expect(panel.locator('[data-progress-label]')).toContainText('Map ready',{timeout:30000})
    await panel.locator('[data-clear]').click()
    await expect(panel.locator('[data-download]')).toBeDisabled()
  }
  expect(errors).toEqual([])
})
