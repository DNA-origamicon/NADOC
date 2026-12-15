import { previewLegacyJoin, applyLegacyJoin } from './helpers/legacy_join.js'
import { test, expect } from '@playwright/test'
const benchmarkDepth = Number(process.env.NADOC_T_JOIN_DEPTH || 1)
const layoutOnly = process.env.NADOC_T_JOIN_LAYOUT_ONLY === '1'
const beamAngle = Number(process.env.NADOC_T_JOIN_ANGLE || 90)
const attachmentBp = Number(process.env.NADOC_T_JOIN_BP || 48)

test('Phase-Aware hull picks and legacy End to side command replay', async ({ page }, testInfo) => {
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
  await expect(panel.locator('#join-method')).toHaveValue('phase_join')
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
  await panel.locator('#join-attachment-bp').fill(String(attachmentBp))
  await clickFace('Stem','end')
  await expect.poll(() => page.evaluate(() => window.__nadocTest.clusterJoin.getState().faceStage)).toBe('review')
  await expect(panel.locator('#join-intersection-angle')).toHaveAttribute('step','any')
  const start = Date.now()
  const {preview,request}=await previewLegacyJoin(page,{method:'end_to_side',algorithm_version:5,
    side_face:'row-',end_face:'end',quarter_turns:0,attachment_bp:attachmentBp,
    corner_depth:layoutOnly?benchmarkDepth:1,intersection_angle_deg:beamAngle})
  const solutionMs = Date.now()-start
  expect(preview.corner_depth).toBe(layoutOnly ? benchmarkDepth : 1)
  expect(preview.intersection_angle_deg).toBe(beamAngle)
  expect(preview.cuts.length).toBe(8*(layoutOnly ? benchmarkDepth : 1))
  expect(preview.geometry.join_clashes).toBe(0)
  expect(preview.cuts.every(cut => cut.canonical_offsets?.template && cut.canonical_offsets?.table_sha256)).toBe(true)
  expect(preview.geometry.ring_piercings).toBe(0)
  expect(preview.native_preview.component_kind).toBe('corner-preview-dna')
  expect(preview.native_preview.nucleotides.length).toBeGreaterThan(1000)
  expect(preview.prepared_geometry).toBe(true)
  const appliedResponse = page.waitForResponse(r => r.url().endsWith('/api/design/cluster-join/apply'))
  const profileSession = process.env.NADOC_T_JOIN_PROFILE === '1' ? await page.context().newCDPSession(page) : null
  await profileSession?.send('Performance.enable')
  await profileSession?.send('Profiler.enable')
  await profileSession?.send('Profiler.start')
  const traceEvents = []
  if (profileSession) {
    profileSession.on('Tracing.dataCollected', event => traceEvents.push(...event.value))
    await profileSession.send('Tracing.start', { categories: 'devtools.timeline,v8,gpu', transferMode: 'ReportEvents' })
  }
  const metricsBefore = profileSession ? (await profileSession.send('Performance.getMetrics')).metrics : []
  const applyStart = Date.now()
  const publishing = applyLegacyJoin(page,request)
  const received = await appliedResponse
  const headersMs = Date.now()-applyStart
  const applied = await received.json()
  const decodedMs = Date.now()-applyStart
  await publishing
  const applyResponseMs = Date.now()-applyStart
  if (profileSession) {
    const tracingDone = new Promise(resolve => profileSession.once('Tracing.tracingComplete', resolve))
    await profileSession.send('Tracing.end')
    await tracingDone
    console.log('JOIN_APPLY_TRACE', JSON.stringify(traceEvents.filter(e => e.ph === 'X' && e.dur > 10000).sort((a,b)=>b.dur-a.dur).slice(0,30).map(e=>({name:e.name,category:e.cat,ms:e.dur/1000,thread:e.tid,args:e.args}))))
    const { profile } = await profileSession.send('Profiler.stop')
    const nodes = new Map(profile.nodes.map(node => [node.id, node.callFrame]))
    const costs = new Map()
    for (const [index, id] of (profile.samples || []).entries()) {
      const frame = nodes.get(id)
      const key = `${frame.functionName || '(anonymous)'} ${frame.url}:${frame.lineNumber + 1}`
      costs.set(key, (costs.get(key) || 0) + (profile.timeDeltas?.[index] || 0))
    }
    console.log('JOIN_APPLY_CPU', JSON.stringify([...costs].sort((a,b)=>b[1]-a[1]).slice(0,20).map(([frame,micros])=>({frame,seconds:micros/1e6}))))
    const metricsAfter = (await profileSession.send('Performance.getMetrics')).metrics
    const delta = name => (metricsAfter.find(m=>m.name===name)?.value??0)-(metricsBefore.find(m=>m.name===name)?.value??0)
    console.log('JOIN_APPLY_PROFILE',JSON.stringify({depth:benchmarkDepth,headersMs,decodedMs,visibleMs:applyResponseMs,network:received.request().timing(),rendererTaskSeconds:delta('TaskDuration'),rendererScriptSeconds:delta('ScriptDuration'),layoutSeconds:delta('LayoutDuration')}))
    await profileSession.detach()
  }
  console.log('JOIN_BENCHMARK', JSON.stringify({angle:beamAngle,depth:benchmarkDepth,solutionMs,applyVisibleMs:applyResponseMs,totalActiveMs:solutionMs+applyResponseMs}))
  expect(applied.join.reused_preview_geometry).toBe(true)
  expect(applied.nucleotides).toEqual(preview.native_preview.nucleotides)
  console.log('Apply returned checked preview geometry in',applyResponseMs,'ms (before coordinate comparison)')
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
  if (process.env.NADOC_T_JOIN_AUTOSCAFFOLD === '1') {
    await page.keyboard.press('1')
    await expect(page.locator('#autoscaffold-modal')).toBeVisible()
    await page.locator('input[name="as-mode"][value="seamed"]').check()
    await page.locator('#as-run').click()
    await expect.poll(() => page.evaluate(async () =>
      (await import('/src/state/store.js')).store.getState().currentDesign.feature_log.at(-1)?.op_kind
    )).toBe('auto-scaffold-seamed')
    const routed = await page.evaluate(async () => {
      const d = (await import('/src/state/store.js')).store.getState().currentDesign
      const scaffolds = d.strands.filter(s => s.strand_type === 'scaffold' && !s.is_reference)
      return {count:scaffolds.length, helices:new Set(scaffolds.flatMap(s=>s.domains.map(dm=>dm.helix_id))).size,
        version:d.feature_log.at(-1).params.corner_routing}
    })
    expect(routed).toEqual({count:1,helices:32,version:7})
    const replay = await page.evaluate(async () => (await import('/src/api/client.js'))._request('GET', '/test/corner-t/audit'))
    expect(replay.status).toBe('verified')
    await page.screenshot({path:testInfo.outputPath('join-after-autoscaffold.png')})
    console.log('Native Autoscaffold',routed)
  }
  expect(errors).toEqual([])
})
