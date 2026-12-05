import { test, expect } from '@playwright/test'
const layoutOnly = process.env.NADOC_T_JOIN_LAYOUT_ONLY === '1'

test('End to side hull picks, pose controls, native preview, Apply and replay', async ({ page }, testInfo) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?doc=__e2e__corner_t')
  await page.waitForFunction(() => Boolean(window.__nadocTest?.clusterJoin))
  await page.getByRole('button', { name: 'File', exact: true }).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__corner_t')
  const savedNewPart = page.waitForResponse(response => response.url().endsWith('/api/library/upload') && response.request().method() === 'POST')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await (await savedNewPart).finished()
  console.log('New part saved')
  await expect(page.locator('#welcome-screen')).not.toBeVisible()
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    await api._syncFromDesignResponse(await api._request('POST', '/test/corner-t/source', {}))
    await api.getDesign()
    window.__nadocTest.applyCameraPoseForTest({ position: [65, -55, 65], target: [3, -4, 16], up: [0, 1, 0] })
  })
  console.log('Native fixture loaded')
  await page.waitForFunction(async () => { const {store} = await import('/src/state/store.js'); const s = store.getState(); return s.currentDesign?.helices?.length === 32 && Object.keys(s.currentHelixAxes ?? {}).length >= 32 && s.currentGeometry?.length > 0 })
  await page.getByRole('button', { name: 'Tools', exact: true }).hover()
  await page.locator('#menu-tools-join').click()
  const panel = page.locator('#cluster-join-panel')
  await expect(panel).toBeVisible()
  await expect(panel.locator('#join-method')).toBeEnabled()
  console.log('Join panel layout',await panel.evaluate(panel=>[panel,panel.parentElement,panel.querySelector('.join-panel-body'),panel.querySelector('#join-method')].map(n=>({name:n.className||n.id,rect:n.getBoundingClientRect().toJSON(),display:getComputedStyle(n).display}))))
  await page.screenshot({path:testInfo.outputPath('join-picking.png')})
  await panel.locator('#join-method').selectOption('end_to_side',{timeout:15000})
  await page.waitForFunction(() => window.__nadocTest.scene.getObjectByName('join-face-selector')?.children.length === 2)
  expect(await page.evaluate(async () => (await import('/src/state/store.js')).store.getState().selection.level)).toBe('cluster')
  await expect(panel.locator('#join-corner-outward')).not.toBeVisible()
  await expect(panel.locator('#join-corner-caps')).not.toBeVisible()
  await expect(panel.locator('#join-min-bridge')).not.toBeVisible()
  // Real canvas clicks: select cluster, lateral hull, next cluster, end cap.
  async function clickFace(name, faceId) {
    const point = await page.evaluate(async ({name, faceId}) => {
      const tool = window.__nadocTest.clusterJoin
      const entry = tool.getState().faceCatalog.find(c => c.name === name)
      const face = entry.faces.find(f => f.id === faceId)
      const axis = entry.faces.find(f => f.id === 'end').normal
      const point = face.center.map((v,i) => v + (face.kind === 'side' ? axis[i]*10 : 0))
      const normal = face.normal
      window.__nadocTest.applyCameraPoseForTest({ position: point.map((v,i) => v+normal[i]*70), target:point,
        up: Math.abs(normal[1]) > .9 ? [0,0,1] : [0,1,0] })
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
      return tool.projectWorld(point)
    }, {name,faceId})
    console.log('hull click', name, faceId, point, await page.evaluate(point => ({tag:document.elementFromPoint(point.x,point.y)?.tagName,id:document.elementFromPoint(point.x,point.y)?.id}),point))
    const stage = await page.evaluate(() => window.__nadocTest.clusterJoin.getState().faceStage)
    if (stage.endsWith('cluster')) {
      // Aim beside the projected face center: use ordinary selection magnet/glow,
      // not the invisible hull proxy as the cluster-picking mechanism.
      point.x += 12
      await page.mouse.move(point.x,point.y)
      await expect.poll(()=>page.evaluate(()=>window.__nadocTest.scene.getObjectByName('previewGlow')?.count ?? 0)).toBeGreaterThan(100)
    }
    if (stage === 'side-cluster' || stage === 'side-face') await page.screenshot({path:testInfo.outputPath(`join-${stage}.png`)})
    await page.screenshot({path:testInfo.outputPath('join-picking.png')})
    await page.mouse.click(point.x, point.y)
    if (stage.endsWith('cluster')) expect(await page.evaluate(()=>window.__nadocTest.scene.getObjectByName('previewGlow')?.count ?? 0)).toBe(0)
  }
  const originalAppearance = await page.evaluate(async () => {
    const {store} = await import('/src/state/store.js')
    return JSON.stringify(store.getState().currentDesign.representation_overrides ?? [])
  })
  await clickFace('Crossbar','row-')
  await expect.poll(() => page.evaluate(() => window.__nadocTest.clusterJoin.getState().faceStage)).toBe('side-face')
  expect(await page.evaluate(() => {const s = window.__nadocTest.clusterJoin.getState(); return s.faceCatalog.find(c => c.cluster_id === s.first.cluster_id).name})).toBe('Crossbar')
  const cylinderColors = await page.evaluate(async () => {
    const colors = new Set()
    window.__nadocTest.scene.traverse(mesh => {
      if (mesh.name !== 'helixCylinders' || !mesh.instanceColor) return
      const c = mesh.material.color.clone()
      for (let i = 0; i < mesh.count; i++) {
        mesh.getColorAt(i, c)
        if ([0x29b6f6, 0xef5350].includes(c.getHex())) colors.add(c.getHex())
      }
    })
    return {colors:[...colors], arrows:!!window.__nadocTest.scene.getObjectByName('scaffold-polarity-arrows')}
  })
  expect(cylinderColors.colors).toEqual([])
  expect(cylinderColors.arrows).toBe(false)
  expect(await page.evaluate(async () => JSON.stringify((await import('/src/state/store.js')).store.getState().currentDesign.representation_overrides ?? []))).toBe(originalAppearance)

  await clickFace('Crossbar','row-')
  await expect.poll(() => page.evaluate(() => window.__nadocTest.clusterJoin.getState().faceStage)).toBe('end-cluster')
  expect(await page.evaluate(() => window.__nadocTest.clusterJoin.getState().first.face_id)).toBe('row-')
  expect(await page.evaluate(async () => (await import('/src/state/store.js')).store.getState().selection.level)).toBe('cluster')
  await clickFace('Stem','end')
  await expect.poll(() => page.evaluate(() => window.__nadocTest.clusterJoin.getState().faceStage)).toBe('end-face')
  if (!layoutOnly) await panel.locator('#join-corner-depth').fill('2')
  let releaseCheckedPreview
  const checkedGate = new Promise(resolve => { releaseCheckedPreview = resolve })
  const holdChecked = async route => { await checkedGate; await route.continue() }
  await page.route('**/api/design/cluster-join/preview', holdChecked)
  await page.evaluate(() => { window.__joinOriginalRoot = window.__nadocTest.scene.getObjectByName('helixCylinders').parent })
  await clickFace('Stem','end')
  await expect.poll(() => page.evaluate(() => !!window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview'))).toBe(true)
  expect(await page.evaluate(() => { for(let node=window.__joinOriginalRoot;node;node=node.parent) if(!node.visible) return false; return true })).toBe(false)
  const immediate = await page.evaluate(() => {
    const tool=window.__nadocTest.clusterJoin, scene=window.__nadocTest.scene
    const original=tool.getState().params
    const start=performance.now()
    tool.updateParameters({corner_depth:2,attachment_bp:48,quarter_turns:2})
    const root=scene.getObjectByName('end-side-cylinder-preview')
    const paths=root.children.filter(m=>m.name==='join-miter-path')
    const result={ms:performance.now()-start, count:paths.length, points:paths.map(m=>m.userData.path.length)}
    tool.updateParameters({corner_depth:original.corner_depth,attachment_bp:original.attachment_bp,quarter_turns:original.quarter_turns})
    return result
  })
  expect(immediate.ms).toBeLessThan(100)
  expect(immediate.count).toBe(16)
  expect(immediate.points.every(n=>n===3)).toBe(true)
  console.log('Immediate miter update',immediate.ms,'ms')
  await page.evaluate(() => window.__nadocTest.applyCameraPoseForTest({ position: [54,-55,76], target:[-8,-4,27], up:[0,1,0] }))
  await page.screenshot({path:testInfo.outputPath('join-placement-default.png')})
  await expect.poll(()=>page.evaluate(()=>window.__nadocTest.clusterJoin.getState().arrangements.length)).toBe(1)
  const preserved=await page.evaluate(()=>{
    const root=window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview')
    const points=root.children.filter(m=>m.userData.path).flatMap(m=>[m.userData.path[0],m.userData.path.at(-1)])
    const sections=root.userData.outerSections
    return {arrows:root.children.filter(m=>m.name==='join-scaffold-end-arrow').length,
      retained:[...sections.host.flatMap(h=>[h.start,h.end]),...sections.stem.map(h=>h.point)].filter(p=>points.some(q=>q.every((x,i)=>Math.abs(x-p[i])<1e-6))).length}
  })
  expect(preserved).toEqual({arrows:48,retained:48})
  await page.screenshot({path:testInfo.outputPath('join-arrangements.png')})
  releaseCheckedPreview()
  await expect.poll(() => page.evaluate(() => window.__nadocTest.clusterJoin.getState().faceStage)).toBe('review')
  await page.evaluate(() => window.__nadocTest.applyCameraPoseForTest({ position: [54,-55,76], target:[-8,-4,27], up:[0,1,0] }))
  await expect(panel.locator('[data-join-apply]')).toBeEnabled()
  await expect(panel.locator('#join-arrangement option:checked')).toContainText('fully checked')
  if (!layoutOnly) {
  expect(await page.evaluate(() => window.__nadocTest.clusterJoin.getState().preview.cuts.length)).toBe(16)
  await panel.locator('#join-corner-depth').fill('1')
  await expect(panel.locator('[data-join-apply]')).toBeDisabled()
  await expect(panel.locator('[data-join-apply]')).toBeEnabled()
  }
  const preview = await page.evaluate(() => window.__nadocTest.clusterJoin.getState().preview)
  expect(preview.corner_depth).toBe(1)
  expect(preview.cuts.length).toBe(8)
  expect(preview.geometry.join_clashes).toBe(0)
  expect(preview.geometry.ring_piercings).toBe(0)
  expect(preview.native_preview.component_kind).toBe('corner-preview-dna')
  if (!layoutOnly) {
  await panel.locator('[data-turn="2"]').click()
  await expect(panel.locator('[data-join-apply]')).toBeDisabled()
  await expect.poll(() => page.evaluate(() => window.__nadocTest.clusterJoin.getState().previewLoading)).toBe(false)
  expect(await page.evaluate(() => window.__nadocTest.clusterJoin.getState().params.quarter_turns)).toBe(2)
  await panel.locator('[data-turn="0"]').click()
  await panel.locator('#join-attachment-bp').fill('48')
  await expect(panel.locator('[data-join-apply]')).toBeEnabled()
  expect(await page.evaluate(() => window.__nadocTest.clusterJoin.getState().preview.attachment_bp)).toBe(48)
  await panel.locator('[data-center]').click()
  await expect(panel.locator('[data-join-apply]')).toBeEnabled()
  }
  const applyBounds = await panel.locator('[data-join-apply]').boundingBox()
  expect(applyBounds.y + applyBounds.height).toBeLessThanOrEqual(1100)
  const elbows = await page.evaluate(() => window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview').children.filter(m=>m.name==='join-miter-path').length)
  expect(elbows).toBe(preview.cuts.length)
  expect(await page.evaluate(()=>window.__nadocTest.scene.getObjectByName('end-side-cylinder-preview').children.filter(m=>m.name==='join-scaffold-end-arrow').length)).toBe(48)
  await page.screenshot({ path: testInfo.outputPath('corner-t-preview.png') })
  await panel.locator('[data-join-apply]').click()
  await expect.poll(() => page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign.feature_log.at(-1)?.params?.method)).toBe('end_to_side')
  const audit = await page.evaluate(async () => (await import('/src/api/client.js'))._request('GET', '/test/corner-t/audit'))
  expect(audit.status).toBe('verified')
  await page.screenshot({ path: testInfo.outputPath('corner-t-applied.png') })
  // Temporary Join display must clear; the persistent visualization choice is separate.
  expect(await page.evaluate(() => !!window.__nadocTest.scene.getObjectByName('join-scaffold-end-arrow'))).toBe(false)
  await page.locator('[data-tab="visualization"]').click()
  await page.locator('#representation-modes-section').getByRole('button', {name:'Cylinders',exact:true}).click()
  await expect(page.locator('#repr-color-polarity')).toHaveCount(0)
  await expect(page.locator('#repr-color-strand')).toHaveClass(/active/)
  await expect.poll(() => page.evaluate(() => {
    let count=0
    window.__nadocTest.scene.traverse(mesh=>{if(mesh.name==='cornerCylinder'){mesh.onBeforeRender();if(mesh.material.opacity>0)count++}})
    return count
  })).toBe(preview.cuts.length)
  await page.screenshot({path:testInfo.outputPath('join-default-coloring.png')})
  await expect(page.locator('#polarity-legend')).toHaveCount(0)
  expect(errors).toEqual([])
})
