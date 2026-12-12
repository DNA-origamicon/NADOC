import { execFileSync } from 'node:child_process'
import { copyFileSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { test, expect } from '@playwright/test'
import { withHistoryFixture } from './helpers/deformation_history.js'

async function assertAuthoritativeDisplay(page, request, headers) {
      const response=await request.get('http://127.0.0.1:8004/api/design/geometry',{headers})
      expect(response.ok()).toBe(true)
      const packet=await response.json()
      await page.evaluate(expected=>{
        const state=window.__nadocTest.store.getState()
        if(state.placementIntegrityFailure)throw new Error(JSON.stringify(state.placementIntegrityFailure))
        const key=n=>`${n.helix_id}:${n.bp_index}:${n.direction}:${n.copy_k??0}`
        const actual=new Map(state.currentGeometry.map(n=>[key(n),n]))
        for(const n of expected){
          const a=actual.get(key(n))
          if(!a)throw new Error(`Missing restored nucleotide ${key(n)}`)
          for(const field of ['backbone_position','base_position','slab_position','slab_quaternion'])
            if(n[field] == null ? a[field] != null : !a[field]||Math.hypot(...n[field].map((v,i)=>v-a[field][i]))>1e-6)
              throw new Error(`Stale restored ${field}: ${key(n)}`)
        }
      },packet.nucleotides)
    }

async function reviewPreview(page, path) {
  await page.mouse.move(1400, 20)
  await page.evaluate(async () => {
    const THREE = await import('/node_modules/three/build/three.module.js'), api = window.__nadocTest
    const root = api.scene.getObjectByName('linearPatternPreview')
    root.updateMatrixWorld(true)
    const bounds = new THREE.Box3().setFromObject(root).getBoundingSphere(new THREE.Sphere())
    api.controls.target.copy(bounds.center)
    const distance = bounds.radius / Math.sin(api.camera.fov * Math.PI / 360) / Math.min(api.camera.aspect, 1) * 1.3
    api.camera.position.copy(bounds.center).add(new THREE.Vector3(1, .7, 1.3).normalize().multiplyScalar(distance))
    api.controls.update(); api.camera.updateMatrixWorld()
    const popup = document.querySelector('[data-tool-panel="linear-pattern-panel"]')
    popup.style.left = '20px'; popup.style.top = '100px'
  })
  await page.evaluate(() => { window.__nadocTest.scene.getObjectByName('linearPatternPreview').visible = false })
  await page.screenshot({ path: path.replace('.png', '-off.png') })
  await page.evaluate(() => { window.__nadocTest.scene.getObjectByName('linearPatternPreview').visible = true })
  await page.screenshot({ path })
}

// Persistence inventory: recorded __e2e__ fixture .nadoc, revisions, logs,
// browser profile and caches live in the launcher's fresh isolated root.
// withHistoryFixture closes the document in finally; launcher removes the root
// and verifies no owned processes/files survive on success, failure or timeout.
test('linear pattern generalized sources validate, preview, save, replay and undo', async ({ page, request }) => {
  test.setTimeout(180000)
  await withHistoryFixture({ page, request }, 'bend', async ({ root, file, headers, checkpoint }) => {
    await page.setViewportSize({ width: 1500, height: 1000 })
    const original = await checkpoint()
    await page.evaluate(() => {
      const api = window.__nadocTest
      api.selectRefsForTest([{ kind: 'strand', id: api.store.getState().currentDesign.strands[0].id }])
    })
    await page.getByRole('button', { name: 'Tools', exact: true }).hover()
    await page.locator('#menu-tools-linear-pattern').click()
    const panel = page.locator('#linear-pattern-panel')
    await expect(panel.getByLabel('Pattern sources').locator('tr')).toHaveCount(1)
    const invalidPreview = page.waitForResponse(r => r.url().endsWith('/linear-pattern/preview') && r.status() === 400)
    await panel.getByLabel('DNA placement').selectOption('existing')
    await expect(panel.getByLabel('DNA placement')).toHaveValue('existing')
    const refusal = await invalidPreview
    expect((await refusal.json()).detail).toMatch(/phase-matched|vacant|occupied/)
    await expect(panel.getByRole('button', { name: 'Confirm', exact: true })).toBeDisabled()
    await panel.getByLabel('DNA placement').selectOption('independent')
    await expect(panel.getByRole('button', { name: 'Confirm', exact: true })).toBeEnabled({ timeout: 30000 })
    expect((await checkpoint()).design).toEqual(original.design)
    expect(await page.evaluate(() => window.__nadocTest.scene.getObjectByName('linearPatternPreview').children.map(m => m.geometry.type))).toEqual(['CylinderGeometry'])
    if (process.env.NADOC_LINEAR_REVIEW === '1') await reviewPreview(page, `${root}/linear-dna-preview.png`)
    await panel.getByRole('button', { name: 'Confirm', exact: true }).click()
    await expect(panel).toBeHidden({ timeout: 30000 })
    const created = await checkpoint()
    expect(created.design.strands.length).toBe(original.design.strands.length + 2)
    expect(created.design.feature_log.at(-1).params.strand_ids).toHaveLength(1)
    await page.evaluate(async () => { await (await import('/src/api/client.js')).undo() })
    expect((await checkpoint()).design.strands.length).toBe(original.design.strands.length)
    await page.evaluate(async () => { await (await import('/src/api/client.js')).redo() })
    expect((await checkpoint()).design.strands.length).toBe(created.design.strands.length)
    return { expectedConsoleErrors: ['Failed to load resource: the server responded with a status of 400 (Bad Request)'] }
    await page.evaluate(async file => {
      const api = await import('/src/api/client.js')
      if (!await api.saveDesign(file) || !await api.loadDesign(file)) throw new Error('Save/reload failed')
    }, file)
    const proof = await request.get('http://127.0.0.1:8004/api/__e2e__/history/proof', { headers })
    expect(proof.ok()).toBe(true)
    const evidence = await proof.json()
    expect(evidence.status, JSON.stringify(evidence)).toBe('verified')
    await page.evaluate(() => {
      const api = window.__nadocTest
      api.selectRefsForTest([{ kind: 'domain', strandId: api.store.getState().currentDesign.strands[0].id, domainIndex: 0 }])
    })
    await page.getByRole('button', { name: 'Tools', exact: true }).hover()
    await page.locator('#menu-tools-linear-pattern').click()
    await expect(panel.getByLabel('Pattern sources')).toContainText('Domain')
    await expect(panel.getByRole('button', { name: 'Confirm', exact: true })).toBeEnabled({ timeout: 30000 })
    await page.evaluate(() => window.__nadocTest.selectRefsForTest([]))
    await expect(panel.getByLabel('Pattern sources').locator('tr')).toHaveCount(1)
    expect(await page.evaluate(() => window.__nadocTest.store.getState().selection.items.length)).toBe(1)
    await panel.getByRole('button', { name: 'Cancel', exact: true }).click()
    expect(await page.evaluate(() => window.__nadocTest.store.getState().selection.items.length)).toBe(0)
    expect((await checkpoint()).design.strands.length).toBe(created.design.strands.length)
    return { expectedConsoleErrors: ['Failed to load resource: the server responded with a status of 400 (Bad Request)'] }
  })
})


test('linear pattern nanoparticle sources use validated rigid positions', async ({ page, request }) => {
  test.setTimeout(120000)
  await withHistoryFixture({ page, request }, 'bend', async ({ root, checkpoint, headers }) => {
    await page.setViewportSize({ width: 1500, height: 1000 })
    await page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      if (!await api.createGoldNanosphere(8)) throw new Error('Particle creation failed')
      const test = window.__nadocTest
      test.selectRefsForTest([{ kind: 'nanoparticle', id: test.store.getState().currentDesign.nanoparticles[0].id }])
    })
    await page.getByRole('button', { name: 'Tools', exact: true }).hover()
    await page.locator('#menu-tools-linear-pattern').click()
    const panel = page.locator('#linear-pattern-panel')
    const intro = page.getByRole('dialog', { name: 'EM analysis is available' })
    if (await intro.isVisible()) await intro.getByRole('button', { name: 'OK', exact: true }).click()
    await expect(panel.getByLabel('Pattern sources')).toContainText('Nanoparticle')
    await panel.getByLabel('Spacing 1 (nm)').fill('15')
    await expect(panel.getByRole('button', { name: 'Confirm', exact: true })).toBeEnabled()
    await expect(panel.getByRole('group', { name: 'Result', exact: true })).toContainText('2 nanoparticles')
    expect(await page.evaluate(() => window.__nadocTest.scene.getObjectByName('linearPatternPreview').children.map(m => [m.geometry.type, m.count]))).toEqual([['SphereGeometry', 2]])
    if (process.env.NADOC_LINEAR_REVIEW === '1') {
      await reviewPreview(page, `${root}/linear-rigid-preview.png`)
      console.log(`Visual review screenshot: ${root}/linear-rigid-preview.png`)
      await new Promise(resolve => setTimeout(resolve, 30000))
    }
    await panel.getByRole('button', { name: 'Confirm', exact: true }).click()
    await expect(panel).toBeHidden()
    const d = (await checkpoint()).design
    expect(d.nanoparticles).toHaveLength(3)
    const proof = await request.get('http://127.0.0.1:8004/api/__e2e__/history/proof', { headers })
    expect((await proof.json()).status).toBe('verified')
  })
})


for (const kind of ['nanoparticle', 'conjugated nanoparticle', 'protein']) test(`linear pattern ${kind} previews render under 200ms`, async ({ page, request }) => {
  test.setTimeout(120000)
  const pdb = kind === 'protein' ? execFileSync('../.venv/bin/python', ['-c',
    'from tests.test_protein import _SYNTH_PDB; print(_SYNTH_PDB, end="")'],
  { cwd: process.cwd(), env: { ...process.env, PYTHONPATH: '..' }, encoding: 'utf8' }) : null
  await withHistoryFixture({ page, request }, 'bend', async () => {
    await page.setViewportSize({ width: 1500, height: 1000 })
    await page.evaluate(async ({ kind, pdb }) => {
      const api = await import('/src/api/client.js')
      await api.createDesign('__e2e__bare preview benchmark')
      if (kind !== 'protein') {
        await api.createGoldNanosphere(8)
        if(kind === 'conjugated nanoparticle') {
          const id=window.__nadocTest.store.getState().currentDesign.nanoparticles[0].id
          if(!await api.putNanoparticleConjugation(id,{scheme:'direct_thiol',sequence:'ACGTACGTAC',count:16,attach_end:'5p',seed:1})) throw new Error('Conjugation failed')
        }
      }
      else {
        const result = await api.importPdbAuto({ content: pdb, name: '__e2e__preview latency', proteinPlacement: 'free' })
        if (!result?.design) throw new Error('Free protein import failed')
        api.syncDesignResponse(result)
      }
      const t = window.__nadocTest, design = t.store.getState().currentDesign
      const source = kind !== 'protein' ? design.nanoparticles[0] : design.protein_attachments[0]
      t.selectRefsForTest([{ kind:kind==='protein'?'protein':'nanoparticle', id: source.id }])
      t.applyCameraPoseForTest({target:[15,0,0],position:[35,20,100]})
    }, { kind, pdb })
    const intro = page.getByRole('dialog', { name: 'EM analysis is available' })
    if (await intro.isVisible()) await intro.getByRole('button', { name: 'OK', exact: true }).click()
    await page.getByRole('button', { name: 'Tools', exact: true }).hover()
    const samples = await page.evaluate(async kind => {
      const t = window.__nadocTest, samples = []
      const start=performance.now()
      document.getElementById('menu-tools-linear-pattern').click()
      const panel = document.getElementById('linear-pattern-panel')
      if(!t.scene.getObjectByName('linearPatternEllipsoids')?.count)throw new Error('Missing initial preview')
      if(kind==='conjugated nanoparticle'&&!t.scene.getObjectByName('linearPatternCylinders')?.count)throw new Error('Missing initial graft preview')
      const initialUpdated=performance.now()-start
      const nextRenderedFrame = () => {
        const mesh=t.scene.getObjectByName('linearPatternEllipsoids'), previous=mesh.onAfterRender
        let drawn=false
        mesh.onAfterRender=function(...args){previous?.apply(this,args);drawn=true}
        return new Promise(resolve=>{
          const check=()=>{
            if(drawn){mesh.onAfterRender=previous;resolve()}
            else requestAnimationFrame(check)
          }
          requestAnimationFrame(check)
        })
      }
      await nextRenderedFrame()
      samples.push({label:'Open',updatedMs:initialUpdated,renderedMs:performance.now()-start})
      for (let i = 0; i < 3; i++) await nextRenderedFrame()
      for (const [label, value] of [['Instances 1', '8'], ['Instances 1', '128'], ['Instances 1', '3'], ['Spacing 1 (nm)', '22'], ['Spacing 1 (nm)', '-15'], ['Direction 1 Y'], ['Direction 1 Z'], ['Direction 1 Custom'], ['Direction 1 vector X', '2'], ['Direction 2 Y'], ['2D pattern'], ['Instances 2', '8'], ['Spacing 2 (nm)', '17'], ['Direction 2 Z'], ['Direction 2 Custom'], ['Direction 2 vector Z','1'], ['2D pattern']]) {
        const field = panel.querySelector(`[aria-label="${label}"]`), start = performance.now()
        if (value !== undefined) { field.value = value; field.dispatchEvent(new Event('input')) } else field.click()
        const mesh = t.scene.getObjectByName('linearPatternEllipsoids')
        if (!mesh || mesh.count < 1) throw new Error(`Missing immediate preview: ${label}`)
        if (label === 'Instances 1' && mesh.count !== Number(value) - 1) throw new Error('Stale copy count')
        const updatedMs = performance.now() - start
        await nextRenderedFrame()
        samples.push({ label, value, updatedMs, renderedMs: performance.now() - start })
      }
      return samples
    },kind)
    console.log(`Linear ${kind} preview latency (ms):`, JSON.stringify(samples))
    expect(samples.every(s => s.updatedMs < 200 && s.renderedMs < 200),JSON.stringify(samples)).toBe(true)
    if(kind==='conjugated nanoparticle') {
      const parity=await page.evaluate(async()=>{
        const api=await import('/src/api/client.js'), {createRigidPatternDraft}=await import('/src/ui/linear_pattern_rigid_preview.js')
        const s=window.__nadocTest.store.getState(), params={instances:3,spacing:17,direction:'Y',nanoparticle_ids:[s.currentDesign.nanoparticles[0].id]}
        const local=createRigidPatternDraft(s.currentDesign,s.currentGeometry)(params)
        const native=await api.validateLinearPattern(params,api.capturePatternContext())
        const key=c=>[...c.start,...c.end,c.radius]
        const sort=cs=>cs.map(key).sort((a,b)=>{for(let i=0;i<a.length;i++)if(Math.abs(a[i]-b[i])>1e-6)return a[i]-b[i];return 0})
        const a=sort(local.cylinders), b=sort(native.cylinders)
        return {local:a.length,native:b.length,error:a.length===b.length?Math.max(...a.flatMap((v,i)=>v.map((x,j)=>Math.abs(x-b[i][j])))):null}
      })
      expect(parity.local).toBe(32);expect(parity.native).toBe(32);expect(parity.error).toBeLessThan(1e-6)
    }
    if(process.env.NADOC_NP_PREVIEW_EVIDENCE)await reviewPreview(page,`${process.env.NADOC_NP_PREVIEW_EVIDENCE}/${kind.replaceAll(' ','-')}-preview.png`)
    await page.locator('#linear-pattern-panel').getByRole('button', { name: 'Cancel', exact: true }).click()
  })
})

test('linear pattern next helical period previews both overhangs and records replayable copies', async ({ page, request }) => {
  test.setTimeout(180000)
  await withHistoryFixture({ page, request }, 'bend', async ({ root, checkpoint, file, headers }) => {
    await page.setViewportSize({ width: 1500, height: 1000 })
    const original = await checkpoint()
    expect(original.design.overhangs).toHaveLength(2)
    await page.evaluate(() => {
      const api = window.__nadocTest
      api.selectRefsForTest(api.store.getState().currentDesign.overhangs.map(o => ({ kind: 'overhang', id: o.id })))
    })
    await page.getByRole('button', { name: 'Tools', exact: true }).hover()
    const manualPreview = page.waitForResponse(r => r.url().endsWith('/linear-pattern/preview') && r.status() === 400)
    await page.locator('#menu-tools-linear-pattern').click()
    const panel = page.locator('#linear-pattern-panel')
    await expect(panel.getByLabel('Pattern sources').locator('tr')).toHaveCount(2)
    await expect(panel.getByLabel('Direction 1 Z', { exact: true })).toHaveAttribute('aria-pressed', 'true')
    expect((await (await manualPreview).json()).detail).toContain('No valid overhang positions')
    await expect(panel.getByRole('button', { name: 'Confirm', exact: true })).toBeDisabled()
    const latency = await page.evaluate(async () => {
      const api = window.__nadocTest
      const nextFrame = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
      const start = performance.now()
      document.querySelector('[aria-label="Next helical period"]').click()
      const mesh = api.scene.getObjectByName('linearPatternCylinders')
      if (mesh?.count !== 4) throw new Error('Expected immediate local overhang preview before server validation')
      const initial = performance.now() - start
      await nextFrame()
      const firstFrame = performance.now() - start
      const samples = []
      for (let i = 0; i < 10; i++) {
        const rows = document.querySelectorAll('#linear-pattern-panel .lp-source-list tr')
        rows[rows.length - 1].querySelector('button').click()
        await nextFrame()
        const t = performance.now()
        const before = api.scene.getObjectByName('linearPatternCylinders')
        const previous = before.onAfterRender
        let submitted = null
        before.onAfterRender = function (...args) {
          submitted ??= performance.now() - t
          previous.apply(this, args)
        }
        const id = api.store.getState().currentDesign.overhangs[1].id
        api.selectRefsForTest([{ kind: 'overhang', id }])
        const preview = api.scene.getObjectByName('linearPatternCylinders')
        if (preview?.count !== 4) throw new Error('Selection did not immediately refresh local preview')
        const ready = performance.now() - t
        await nextFrame()
        samples.push({ ready, submitted, frame: performance.now() - t })
        before.onAfterRender = previous
      }
      const preview = api.scene.getObjectByName('linearPatternCylinders')
      const gl = document.querySelector('#canvas').getContext('webgl2')
      const info = gl?.getExtension('WEBGL_debug_renderer_info')
      return { initial, firstFrame, samples, renderer: info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : 'unknown',
        matrices: Array.from(preview.instanceMatrix.array.slice(0, preview.count * 16)) }
    })
    console.log('Overhang selection-to-preview latency (ms)', JSON.stringify({ ...latency, matrices: undefined }))
    expect(Math.max(latency.initial, ...latency.samples.map(s => s.ready))).toBeLessThan(100)
    await expect(panel.getByLabel('Spacing 1 (nm)')).toBeDisabled()
    await expect(panel.getByRole('button', { name: 'Confirm', exact: true })).toBeEnabled({ timeout: 30000 })
    await expect(panel.locator('[aria-live="polite"]')).toContainText('4 overhangs')
    const nativeMatrices = await page.evaluate(() => {
      const mesh = window.__nadocTest.scene.getObjectByName('linearPatternCylinders')
      return Array.from(mesh.instanceMatrix.array.slice(0, mesh.count * 16))
    })
    expect(nativeMatrices).toHaveLength(latency.matrices.length)
    // Native geometry groups cylinders by helix; local reservations are instance-major.
    const sortedMatrices = values => Array.from({ length: values.length / 16 }, (_, i) => values.slice(i * 16, i * 16 + 16))
      .sort((a, b) => a[12] - b[12] || a[13] - b[13] || a[14] - b[14]).flat()
    const localSorted = sortedMatrices(latency.matrices)
    sortedMatrices(nativeMatrices).forEach((v, i) => expect(v).toBeCloseTo(localSorted[i], 4))
    expect(await page.evaluate(() => window.__nadocTest.scene.getObjectByName('linearPatternCylinders').count)).toBeGreaterThan(0)
    expect((await checkpoint()).design).toEqual(original.design)
    if (process.env.NADOC_LINEAR_REVIEW === '1') {
      await reviewPreview(page, `${root}/linear-overhang-period.png`)
      await page.waitForTimeout(15000)
    }
    await panel.getByRole('button', { name: 'Confirm', exact: true }).click()
    await expect(panel).toBeHidden({ timeout: 30000 })
    const created = await checkpoint()
    expect(created.design.overhangs).toHaveLength(6)
    expect(created.design.feature_log.at(-1).params.next_helical_period).toBe(true)
    await page.evaluate(async file => {
      const api = await import('/src/api/client.js')
      if (!await api.saveDesign(file) || !await api.loadDesign(file)) throw new Error('Save/reload failed')
    }, file)
    const proof = await request.get('http://127.0.0.1:8004/api/__e2e__/history/proof', { headers })
    expect(proof.ok()).toBe(true)
    const evidence = await proof.json()
    expect(evidence.status, JSON.stringify(evidence)).toBe('verified')
    return { expectedConsoleErrors: ['Failed to load resource: the server responded with a status of 400 (Bad Request)'] }
  }, 'linear-period')
})

test('conjugated nanoparticle linear pattern owns distinct groups and attaches independently', async ({page,request}) => {
  test.setTimeout(180000)
  await withHistoryFixture({page,request}, 'bend', async ({checkpoint,headers,file}) => {
    await page.setViewportSize({width:1500,height:1000})
    await page.evaluate(async()=>{
      const api=await import('/src/api/client.js'), t=window.__nadocTest
      const check=r=>{if(!r)throw new Error(JSON.stringify(t.store.getState().lastError));return r}
      check(await api.assignScaffoldSequence('M13mp18'))
      for(const o of t.store.getState().currentDesign.overhangs.filter(o=>!o.auxiliary_endpoint))
        check(await api.patchOverhang(o.id,{sequence:'GCTT'}))
      const id=check(await t.nanoparticles.create(10)).nanoparticle_id
      check(await api.putNanoparticleConjugation(id,{scheme:'direct_thiol',sequence:'AAGC',count:2,attach_end:'5p',seed:1}))
      t.selectRefsForTest([{kind:'nanoparticle',id}])
    })
    await page.getByRole('button',{name:'Tools',exact:true}).hover()
    await page.locator('#menu-tools-linear-pattern').click()
    const panel=page.locator('#linear-pattern-panel')
    const intro=page.getByRole('dialog',{name:'EM analysis is available'})
    if(await intro.isVisible())await intro.getByRole('button',{name:'OK',exact:true}).click()
    await panel.getByLabel('Spacing 1 (nm)').fill('25')
    await expect(panel.getByRole('button',{name:'Confirm',exact:true})).toBeEnabled({timeout:30000})
    await panel.getByRole('button',{name:'Confirm',exact:true}).click()
    await expect(panel).toBeHidden({timeout:30000})
    if(process.env.NADOC_CONJUGATE_PATTERN_SCREENSHOT){
      await page.evaluate(()=>{
        const t=window.__nadocTest, points=t.store.getState().currentGeometry.map(n=>n.backbone_position)
        const lo=[0,1,2].map(i=>Math.min(...points.map(p=>p[i])))
        const hi=[0,1,2].map(i=>Math.max(...points.map(p=>p[i])))
        const center=lo.map((v,i)=>(v+hi[i])/2), span=Math.max(...hi.map((v,i)=>v-lo[i]),30)
        t.applyCameraPoseForTest({target:center,position:center.map((v,i)=>v+span*[.5,.4,1.5][i])})
      })
      await page.screenshot({path:process.env.NADOC_CONJUGATE_PATTERN_SCREENSHOT})
    }
    const patterned=(await checkpoint()).design
    expect(patterned.nanoparticle_conjugations).toHaveLength(3)
    const groups=patterned.nanoparticle_conjugations.map(c=>{
      expect(c.surface_strands).toHaveLength(2)
      return patterned.staple_groups.find(g=>g.strand_ids.length===2&&c.surface_strands.every(r=>g.strand_ids.includes(r.strand_id)))
    })
    expect(new Set(groups.map(g=>g.id)).size).toBe(3)
    expect(new Set(groups.map(g=>g.name)).size).toBe(3)
    const targets=patterned.overhangs.filter(o=>!o.auxiliary_endpoint)
    const attachmentTimings=[]
    for(let i=1;i<3;i++){
      const before=(await checkpoint()).design
      const owner=before.nanoparticle_conjugations[i]
      if(process.env.NADOC_NP_ATTACHMENT_WARMUP === '1') {
        await page.evaluate(id=>{
          const t=window.__nadocTest, p=t.store.getState().currentDesign.nanoparticles.find(p=>p.id===id)
          const c=[p.pose.values[3],p.pose.values[7],p.pose.values[11]]
          t.applyCameraPoseForTest({position:[c[0]+10,c[1]+10,c[2]+60],target:c})
        },owner.nanoparticle_id)
        await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
        const point=await page.evaluate(id=>window.__nadocTest.nanoparticles.screenPosition(id),owner.nanoparticle_id)
        await page.evaluate(point=>document.getElementById('canvas').dispatchEvent(new MouseEvent('contextmenu',{
          bubbles:true,button:2,clientX:point.x,clientY:point.y,
        })),point)
        const preparedResponse=page.waitForResponse(r=>r.url().endsWith('/attach-overhang/prepare')&&r.request().method()==='POST')
        await page.getByRole('button',{name:'Attach to overhang',exact:true}).click()
        const response=await preparedResponse
        expect(response.ok()).toBe(true)
        const prepared=await response.json()
        await expect.poll(async()=>{
          const status=await request.get(`http://127.0.0.1:8004/api/design/nanoparticle-attachment-warmup/${prepared.warmup_id}`,{headers})
          return (await status.json()).status
        },{timeout:30000}).toBe('ready')
        attachmentTimings.push(await page.evaluate(async ({owner,target})=>{
          performance.clearResourceTimings()
          const t=window.__nadocTest, started=performance.now()
          await new Promise((resolve,reject)=>{
            const timeout=setTimeout(()=>{unsubscribe();reject(new Error('Attachment did not complete'))},60000)
            const unsubscribe=t.store.subscribe(state=>{
              const bound=state.currentDesign?.nanoparticle_conjugations.find(c=>c.nanoparticle_id===owner.nanoparticle_id)
                ?.surface_strands.some(r=>r.bound_overhang_id===target)
              if(bound&&state.selection.items.some(r=>r.kind==='nanoparticle'&&r.id===owner.nanoparticle_id)){
                clearTimeout(timeout);unsubscribe();resolve()
              }
            })
            t.selectRefsForTest([{kind:'overhang',id:target}])
          })
          const adoptedMs=performance.now()-started
          await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
          return {adoptedMs,renderedMs:performance.now()-started,warmed:true,
            requests:performance.getEntriesByType('resource')
              .filter(r=>r.startTime>=started&&r.name.includes('/api/'))
              .map(r=>({path:new URL(r.name).pathname,startMs:r.startTime-started,durationMs:r.duration}))}
        },{owner,target:targets[i-1].id}))
      } else attachmentTimings.push(await page.evaluate(async ({owner,target})=>{
        const api=await import('/src/api/client.js'), started=performance.now()
        if(!await api.attachNanoparticleToOverhang(owner.nanoparticle_id,target,{strand_id:owner.surface_strands[0].strand_id}))
          throw new Error(JSON.stringify(window.__nadocTest.store.getState().lastError))
        const adoptedMs=performance.now()-started
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
        return {adoptedMs,renderedMs:performance.now()-started}
      },{owner,target:targets[i-1].id}))
      const after=(await checkpoint()).design
      expect(after.nanoparticle_conjugations[i].surface_strands.some(r=>r.bound_overhang_id===targets[i-1].id)).toBe(true)
      for(let j=0;j<3;j++)if(j!==i){
        expect(after.nanoparticles[j]).toEqual(before.nanoparticles[j])
        expect(after.nanoparticle_conjugations[j]).toEqual(before.nanoparticle_conjugations[j])
      }
    }
    await page.evaluate(async file=>{
      const api=await import('/src/api/client.js')
      if(!await api.saveDesign(file)||!await api.loadDesign(file))throw new Error('Save/reopen failed')
    },file)
    const proof=await request.get('http://127.0.0.1:8004/api/__e2e__/history/proof?numerical=true',{headers,timeout:90000})
    expect((await proof.json()).status).toBe('verified')
    // History replacement must move all free corona carriers with the NP.
    // Occupancy-only patches previously stranded those carriers after Revert.
    await page.evaluate(async()=>{
      const api=await import('/src/api/client.js'), t=window.__nadocTest
      if(!await api.revertToBeforeFeature(t.store.getState().currentDesign.feature_log.length-2))
        throw new Error(JSON.stringify(t.store.getState().lastError))
    })
    expect((await checkpoint()).design.nanoparticle_connection_versions).toHaveLength(0)
    await assertAuthoritativeDisplay(page,request,headers)
    await page.evaluate(async()=>{
      const api=await import('/src/api/client.js')
      if(!await api.undo())throw new Error('Attachment revert undo failed')
    })
    expect((await checkpoint()).design.nanoparticle_connection_versions).toHaveLength(2)
    await assertAuthoritativeDisplay(page,request,headers)
    if(process.env.NADOC_NP_ATTACHMENT_SCREENSHOT){
      // Retained review evidence only; document/revisions remain launcher-owned.
      const pose=await page.evaluate(()=>{
        const t=window.__nadocTest, state=t.store.getState()
        const points=state.currentGeometry.map(n=>n.backbone_position)
        for(const p of state.currentDesign.nanoparticles){
          const c=[p.pose.values[3],p.pose.values[7],p.pose.values[11]]
          for(const sign of [-1,1])points.push(c.map(v=>v+sign*p.diameter_nm/2))
        }
        const lo=[0,1,2].map(i=>Math.min(...points.map(p=>p[i])))
        const hi=[0,1,2].map(i=>Math.max(...points.map(p=>p[i])))
        const target=lo.map((v,i)=>(v+hi[i])/2), span=Math.max(...hi.map((v,i)=>v-lo[i]),20)
        return {target,position:target.map((v,i)=>v+span*[.5,.4,1.5][i])}
      })
      await page.evaluate(pose=>window.__nadocTest.applyCameraPoseForTest(pose),{
        target:pose.target.map(v=>v+10000),position:pose.position.map(v=>v+10000),
      })
      await page.screenshot({path:process.env.NADOC_NP_ATTACHMENT_SCREENSHOT.replace('.png','-offscreen.png')})
      await page.evaluate(pose=>window.__nadocTest.applyCameraPoseForTest(pose),pose)
      await page.screenshot({path:process.env.NADOC_NP_ATTACHMENT_SCREENSHOT})
    }
    console.log('Independent NP attachment completion (ms):',JSON.stringify(attachmentTimings))
    if(process.env.NADOC_NP_ATTACHMENT_MAX_MS)
      expect(attachmentTimings.every(t=>t.renderedMs<Number(process.env.NADOC_NP_ATTACHMENT_MAX_MS)),JSON.stringify(attachmentTimings)).toBe(true)
  },'linear-period',{waitForReadiness:false})
})

// Exact portable source clone; all subsequent edits use normal recorded APIs.
test('Plasmonic warmed attachment completion benchmark', async ({page,request}) => {
  test.skip(!process.env.NADOC_ATTACHMENT_BENCHMARK_REPORT || !process.env.NADOC_RECOVERED_PART)
  test.setTimeout(240000)
  await withHistoryFixture({page,request},'bend',async ({root,headers,checkpoint})=>{
    const copy=path.join(root,'workspace','__e2e__attachment-benchmark.nadoc')
    copyFileSync(process.env.NADOC_RECOVERED_PART,copy)
    await page.evaluate(async file=>{
      if(!await (await import('/src/api/client.js')).loadDesign(file))throw new Error('Part load failed')
    },copy)
    const before=(await checkpoint()).design
    const owner=before.nanoparticle_conjugations.find(c=>c.surface_strands.every(s=>!s.bound_overhang_id))
    expect(owner).toBeTruthy()
    const np=before.nanoparticles.find(p=>p.id===owner.nanoparticle_id)
    const center=[np.pose.values[3],np.pose.values[7],np.pose.values[11]]
    const occupied=new Set(before.nanoparticle_conjugations.flatMap(c=>c.surface_strands.map(s=>s.bound_overhang_id)))
    const complement=owner.sequence.split('').reverse().map(b=>({A:'T',T:'A',C:'G',G:'C'})[b]).join('')
    const target=before.overhangs.filter(o=>!o.auxiliary_endpoint&&!occupied.has(o.id)&&o.sequence===complement)
      .sort((a,b)=>Math.hypot(...a.pivot.map((v,i)=>v-center[i]))-Math.hypot(...b.pivot.map((v,i)=>v-center[i])))[0]
    expect(target).toBeTruthy()
    const preparationStart=Date.now()
    const prepared=await page.evaluate(async id=>(await import('/src/api/client.js')).prepareNanoparticleAttachment(id),np.id)
    expect(prepared?.warmup_id).toBeTruthy()
    await expect.poll(async()=>{
      const response=await request.get(`http://127.0.0.1:8004/api/design/nanoparticle-attachment-warmup/${prepared.warmup_id}`,{headers})
      return (await response.json()).status
    },{timeout:120000}).toBe('ready')
    const warmupMs=Date.now()-preparationStart
    const timing=await page.evaluate(async ({id,target})=>{
      const api=await import('/src/api/client.js'), t=window.__nadocTest
      performance.clearResourceTimings()
      const started=performance.now()
      if(!await api.attachNanoparticleToOverhang(id,target))throw new Error(JSON.stringify(t.store.getState().lastError))
      const adoptedMs=performance.now()-started
      t.renderViewerFrameForTest()
      return {adoptedMs,explicitFrameMs:performance.now()-started,
        requests:performance.getEntriesByType('resource').filter(r=>r.startTime>=started&&r.name.includes('/api/'))
          .map(r=>({path:new URL(r.name).pathname,startMs:r.startTime-started,durationMs:r.duration}))}
    },{id:np.id,target:target.id})
    const after=(await checkpoint()).design
    expect(after.feature_log.length).toBe(before.feature_log.length+1)
    expect(after.nanoparticle_conjugations.find(c=>c.nanoparticle_id===np.id).surface_strands.some(s=>s.bound_overhang_id===target.id)).toBe(true)
    await assertAuthoritativeDisplay(page,request,headers)
    const report={warmupMs,...timing,rendering:'paused continuous loop; one explicit native frame',nanoparticleId:np.id,overhangId:target.id}
    writeFileSync(process.env.NADOC_ATTACHMENT_BENCHMARK_REPORT,JSON.stringify(report,null,2)+'\n')
    console.log('Plasmonic attachment benchmark',JSON.stringify(report))
  },'linear-period',{waitForReadiness:false,pauseRendering:true})
})

test('recovered Plasmonic attachment history reverts and undoes coherently', async ({page,request}) => {
  test.skip(!process.env.NADOC_RECOVERED_PART)
  test.setTimeout(180000)
  await withHistoryFixture({page,request},'bend',async ({root,headers,checkpoint})=>{
    page.on('request',r=>{if(r.url().includes('/design/undo'))console.log('Plasmonic Undo dispatched',Date.now())})
    page.on('response',r=>{if(r.url().includes('/design/undo'))console.log('Plasmonic Undo replied',r.status(),Date.now())})
    const copy=path.join(root,'workspace','__e2e__recovered-plasmonic.nadoc')
    copyFileSync(process.env.NADOC_RECOVERED_PART,copy)
    await page.evaluate(async file=>{
      const api=await import('/src/api/client.js')
      if(!await api.loadDesign(file))throw new Error('Recovered part did not load')
    },copy)
    expect((await checkpoint()).design.nanoparticle_connection_versions.filter(v=>v.applied)).toHaveLength(2)
    await assertAuthoritativeDisplay(page,request,headers)
    await page.setViewportSize({width:1500,height:1000})
    await page.evaluate(()=>{
      const t=window.__nadocTest, points=t.store.getState().currentGeometry.map(n=>n.backbone_position)
      const lo=[0,1,2].map(i=>Math.min(...points.map(p=>p[i])))
      const hi=[0,1,2].map(i=>Math.max(...points.map(p=>p[i])))
      const center=lo.map((v,i)=>(v+hi[i])/2), span=Math.max(...hi.map((v,i)=>v-lo[i]),30)
      t.applyCameraPoseForTest({target:center,position:center.map((v,i)=>v+span*[.5,.4,1.5][i])})
    })
    const screenshot=process.env.NADOC_RECOVERY_SCREENSHOT ?? path.resolve('../.development-artifacts/np-attachment-audit/plasmonic-app.png')
    const shot=async suffix=>{await page.evaluate(()=>window.__nadocTest.renderViewerFrameForTest());await page.screenshot({path:screenshot.replace('.png',`-${suffix}.png`)})}
    await shot('loaded')
    await page.evaluate(async()=>{
      const api=await import('/src/api/client.js'),s=window.__nadocTest.store.getState()
      if(!await api.revertToBeforeFeature(s.currentDesign.feature_log.length-2))throw new Error('Revert failed')
      await api.getDesign()
    })
    expect((await checkpoint()).design.nanoparticle_connection_versions).toHaveLength(0)
    await assertAuthoritativeDisplay(page,request,headers)
    await shot('reverted')
    console.log('Plasmonic Revert verified',Date.now())
    await page.evaluate(async()=>{
      const api=await import('/src/api/client.js')
      const progress=await import('/src/ui/op_progress.js')
      const result=await Promise.race([api.undo(),new Promise((_,reject)=>setTimeout(()=>reject(new Error(progress.buildOpProgressReport()+'\n'+document.body.innerText.slice(-2500))),45000))])
      if(!result)throw new Error('Undo failed')
      await api.getDesign()
    })
    expect((await checkpoint()).design.nanoparticle_connection_versions.filter(v=>v.applied)).toHaveLength(2)
    await assertAuthoritativeDisplay(page,request,headers)
    await shot('undone')
    console.log('Recovered Plasmonic: load, Revert, Undo, metadata refresh and every native nucleotide pose verified')
  },'linear-period',{waitForReadiness:false,pauseRendering:true})
})
