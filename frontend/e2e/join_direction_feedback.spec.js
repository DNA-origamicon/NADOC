import {test,expect} from '@playwright/test'

// Artifact inventory: all persisted sources are named __e2e__ and live in the
// isolated NADOC_T_JOIN_E2E_ROOT workspace. global-teardown removes parts,
// project histories and bridge credentials. The invoking validation harness
// removes the owned root (workspace/cache/screenshots) after pixel inspection,
// including failure paths. No Apply or authored Join is executed by this spec.

async function openPart(page, name) {
  await page.goto(`/?doc=${name}`)
  await page.waitForFunction(()=>Boolean(window.__nadocTest?.clusterJoin))
  await page.getByRole('button',{name:'File',exact:true}).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill(name)
  const saved=page.waitForResponse(r=>r.url().endsWith('/api/library/upload') && r.request().method()==='POST')
  await page.getByRole('button',{name:'Create',exact:true}).click()
  await (await saved).finished()
}


// The 30° honeycomb selector was specific to End to side. Retain the native
// direction-table comparisons for its saved poses without offering it in Join.
for (const shape of ['hc3', 'hex']) test('Legacy honeycomb direction checks and production roll controls · '+shape, async ({page})=>{
  await openPart(page,'__e2e__join_direction_'+shape)
  const proof = await page.evaluate(async shape=>{
    const api=await import('/src/api/client.js')
    const response=await api._request('POST','/test/join-direction/source?shape='+shape,{})
    await api._syncFromDesignResponse(response)
    await api.getDesign()
    return response.fixture_history
  },shape)
  expect(proof).toBe('verified')
  await page.getByRole('button',{name:'Tools',exact:true}).hover()
  await page.locator('#menu-tools-join').click()
  await expect(page.locator('#join-method')).toBeEnabled()
  await expect(page.locator('#join-method')).toHaveValue('phase_join')
  await expect(page.locator('#join-rotation-deg')).toHaveCount(0)
  await expect(page.locator('[data-turn]')).toHaveText(['0°','90°','180°','270°'])
  const samples = await page.evaluate(async shape=>{
    const {getClusterJoinFaces}=await import('/src/api/client.js')
    const {endSideLayout}=await import('/src/scene/end_side_layout.js')
    const {joinDirectionCompatibility}=await import('/src/scene/join_direction_compatibility.js')
    const {clusters:catalog,direction_rules:rules}=await getClusterJoinFaces()
    const cluster=name=>catalog.find(c=>c.name===name).cluster_id
    const first={cluster_id:cluster('Crossbar'),face_id:shape==='hc3'?'hc-6':'hc-1'}
    const second={cluster_id:cluster('Stem'),face_id:'end'}
    function verdict(rotation_deg,intersection_angle_deg=90,attachment_bp=110,corner_depth=2) {
      const params={rotation_deg,intersection_angle_deg,attachment_bp,corner_depth,quarter_turns:0}
      const layout=endSideLayout({catalog,first,second,params})
      return joinDirectionCompatibility(layout,rules)
    }
    if(shape==='hex') return [verdict(30,90,48,.5)]
    return [verdict(0),verdict(0,75),verdict(0,105),verdict(0,90,111),verdict(0,90,110,1.5)]
  },shape)
  for (const sample of samples) expect(sample.state).toBe(shape==='hex'?'incompatible':'compatible')
  if (shape==='hex') expect(samples[0].reason).toContain('scaffold to staple')
  await expect(page.locator('[data-join-apply]')).toBeDisabled()
  await page.locator('[data-join-cancel]').click()
})
