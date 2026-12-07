import { writeFile, readFile, readdir, rm } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import { execFile } from 'node:child_process'
import { promisify } from 'node:util'
import { cleanupProjectArtifacts } from './project_artifact_cleanup.js'
import { test, expect } from '@playwright/test'
import { inspectViewport } from './helpers/viewport_validation.js'

test.use({ viewport: { width: 1800, height: 1000 } })

// Inventory: __e2e__ parts/revision stores (afterAll + global teardown); optional
// review PNG/JSON under the caller's temporary directory (launcher finally removes).
test('real Extrude/Move clash with empty, offscreen and visible viewport controls', async ({ page }) => {
  test.setTimeout(120000)
  if(!process.env.NADOC_WORKSPACE) throw new Error('Run this test with an isolated NADOC_WORKSPACE')
  const errors=[]
  page.on('pageerror', e=>errors.push(e.message))
  await page.goto('/?doc=__e2e__atomistic-clash')
  await page.locator('.menu-item').filter({hasText:'File'}).first().hover()
  await page.click('#menu-file-new')
  await page.fill('#new-design-name','__e2e__atomistic-clash')
  await page.getByRole('button',{name:'Create',exact:true}).click()
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  await page.waitForFunction(()=>window.__nadocTest?.store.getState().currentDesign?.metadata?.name==='__e2e__atomistic-clash')
  const records={}
  async function check(label, expected) {
    const result=await inspectViewport(page)
    const {screenshot,...data}=result
    records[label]=data
    if(process.env.NADOC_CLASH_REVIEW_PREFIX) {
      await writeFile(`${process.env.NADOC_CLASH_REVIEW_PREFIX}-${label}.png`,await page.screenshot())
      await writeFile(`${process.env.NADOC_CLASH_REVIEW_PREFIX}.json`,JSON.stringify(records,null,2))
    }
    expect(data.status,JSON.stringify(data)).toBe(expected)
    return data
  }
  await check('empty','empty-model')
  await page.evaluate(async()=>{
    const api=await import('/src/api/client.js')
    await api.addBundleSegment({cells:[[0,0]],lengthBp:42,strandFilter:'both'})
    await api.getGeometry()
  })
  await page.waitForFunction(()=>window.__nadocTest.store.getState().currentGeometry?.length>60)
  const pose=await page.evaluate(()=>{
    const t=window.__nadocTest, g=t.store.getState().currentGeometry
    const target=[0,1,2].map(i=>g.reduce((v,n)=>v+n.backbone_position[i],0)/g.length)
    const pose={target,position:target.map((v,i)=>v+[18,14,5][i]),up:[0,0,1]}
    t.applyCameraPoseForTest(pose)
    return pose
  })
  await expect(page.locator('#feature-log-panel')).toContainText('Extrude')
  await page.waitForTimeout(400)
  await check('extruded','visible')
  // A populated, in-frame scene with a blank composited canvas must fail,
  // even though a forced renderer readback could still contain the molecule.
  await page.locator('#canvas').evaluate(c=>{c.style.opacity='0'})
  try { await check('in-frame-blank','not-visibly-rendered') }
  finally { await page.locator('#canvas').evaluate(c=>{c.style.opacity=''}) }

  await page.evaluate(p=>window.__nadocTest.applyCameraPoseForTest({...p,target:p.target.map((v,i)=>v+(i===0?1000:0)),position:p.position.map((v,i)=>v+(i===0?1000:0))}),pose)
  await page.waitForTimeout(300)
  await check('offscreen','out-of-view')
  await page.evaluate(p=>window.__nadocTest.applyCameraPoseForTest(p),pose)
  await page.waitForTimeout(300)
  await check('restored','visible')
  const button=page.locator('[data-vt="clashes"]')
  async function toggleReport() {
    const pending=page.waitForResponse(r=>r.url().includes('/design/clashes?'))
    await button.click()
    const response=await pending
    expect(response.ok()).toBe(true)
    return response.json()
  }
  const clean=await toggleReport()
  expect(clean.method).toBe('atomistic-proximity-v1')
  expect(clean.count).toBe(0)
  await button.click()
  // Native explicit Move places O5' of bp 21 at O5' of bp 0. No mocked report,
  // no coordinate mutation or imported fixture: both operations are replayable.
  await page.evaluate(async()=>{
    const t=window.__nadocTest, g=t.store.getState().currentGeometry
    const a=g.find(n=>n.bp_index===0&&n.direction==='FORWARD')
    const b=g.find(n=>n.bp_index===21&&n.direction==='FORWARD')
    const api=await import('/src/api/client.js')
    await api.putNucleotideTransform({kind:'base',helix_id:b.helix_id,bp_index:b.bp_index,
      direction:b.direction,copy_k:0,pivot:[0,0,0],rotation:[0,0,0,1],
      translation:a.backbone_position.map((v,i)=>v-b.backbone_position[i])})
    await api.getGeometry()
  })
  await page.waitForTimeout(500)
  const off=await check('clash-off','visible')
  const report=await toggleReport()
  expect(report.count).toBeGreaterThan(0)
  expect(report.clashes.some(c=>c.distance_nm<1e-6)).toBe(true)
  await expect(page.locator('#clash-legend-text')).toContainText('clash')
  await page.waitForTimeout(400)
  const on=await check('clash-on','visible')
  expect(on.redPixels).toBeGreaterThan(off.redPixels+5)
  records.report=report
  await button.click()
  await page.waitForTimeout(300)
  const cleared=await check('clash-cleared','visible')
  expect(cleared.redPixels).toBeLessThan(on.redPixels)
  expect(errors).toEqual([])
  const workspace=process.env.NADOC_WORKSPACE
  if(!workspace) throw new Error('Run this test with an isolated NADOC_WORKSPACE')
  let saved
  await expect.poll(async()=>{
    const names=await readdir(workspace)
    for(const name of names.filter(n=>/^__e2e__atomistic-clash.*\.nadoc$/.test(n))) {
      const d=JSON.parse(await readFile(path.join(workspace,name),'utf8'))
      if(d.feature_log?.some(f=>f.op_kind==='nucleotide-transform')) { saved=path.join(workspace,name);return true }
    }
    return false
  }).toBe(true)
  const repo=fileURLToPath(new URL('../../',import.meta.url))
  const {stdout}=await promisify(execFile)(path.join(repo,'.venv/bin/python'),
    ['-m','scripts.agent_structure_guard',saved],{cwd:repo,timeout:60000,maxBuffer:2**20})
  records.savedReplayAudit=JSON.parse(stdout)
  if(process.env.NADOC_CLASH_REVIEW_PREFIX) await writeFile(`${process.env.NADOC_CLASH_REVIEW_PREFIX}.json`,JSON.stringify(records,null,2))

})

// The application can resolve the welcome library to .nadoc-workspace while
// the generic teardown targets workspace. Clean this fixture in either root.
test.afterAll(async () => {
  const roots = [fileURLToPath(new URL('../../workspace/', import.meta.url)),
    fileURLToPath(new URL('../../.nadoc-workspace/', import.meta.url)), process.env.NADOC_WORKSPACE].filter(Boolean)
  for (const root of new Set(roots)) {
    for (const name of await readdir(root).catch(() => [])) {
      if (!/^__e2e__atomistic-clash(?:_\d+)?\.nadoc$/.test(name)) continue
      const file = path.join(root, name)
      const doc = JSON.parse(await readFile(file, 'utf8'))
      if (doc.metadata?.name !== '__e2e__atomistic-clash') continue
      await cleanupProjectArtifacts(root, [doc.id])
      await rm(file)
    }
  }
})
