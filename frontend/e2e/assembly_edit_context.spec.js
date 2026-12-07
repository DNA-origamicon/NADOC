import { enterAssemblyContext } from './helpers/assembly_context.js'
import { test, expect } from '@playwright/test'

// Isolated launcher owns all persistence: workspace, revision stores, profiles,
// caches and output. Its finally removes the root even on failure. No downloads,
// screenshots, traces or video. All authored names use the __e2e__ prefix.
test.skip(!process.env.NADOC_HISTORY_E2E_ROOT, 'Requires isolated history launcher')

test('edit a rotated source in context, resize, share cadnano, save and discard', async ({ page }) => {
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', message => { if (message.type() === 'error') console.log(message.text()) })
  await page.goto('/?doc=__e2e__context-assembly', { waitUntil: 'domcontentloaded' })
  await page.waitForFunction(() => !!window.__nadocTest)
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const part = await api.createBundle({ cells: [[0,0]], lengthBp: 21, name: '__e2e__context-part' })
    if (!part) throw new Error('part creation failed')
    const { store } = await import('/src/state/store.js')
    const design = store.getState().currentDesign
    await api.createAssembly('__e2e__context-assembly')
    await api.addInstance({ name: 'Primary', source: { type: 'inline', design },
      transform: { values: [0,-1,0,10, 1,0,0,20, 0,0,1,0, 0,0,0,1] } })
    await api.addInstance({ name: 'Neighbor', source: { type: 'inline', design },
      transform: { values: [1,0,0,20, 0,1,0,20, 0,0,1,0, 0,0,0,1] } })
    await window.__nadocTest.enterAssemblyMode()
  })
  await expect(page.locator('[title="Edit in separate tab"]:visible').first()).toBeVisible({ timeout: 5000 })
  await page.waitForFunction(() => window.__NADOC_DBG__.assemblyRenderer.getInstanceBackboneEntries(window.__NADOC_DBG__.store.getState().currentAssembly.instances[0].id).nucleotides?.length > 0)
  await page.evaluate(() => {
    const { scene, camera, THREE, store } = window.__NADOC_DBG__
    const instance = store.getState().currentAssembly.instances[0]
    const frame = new THREE.Matrix4().fromArray(instance.transform.values).transpose()
    window.__contextProjected = new THREE.Vector3().applyMatrix4(frame).project(camera).toArray()
    window.__contextBeforeCamera = { position: camera.position.toArray(), up: camera.up.toArray(), aspect: camera.aspect, target: window.__NADOC_DBG__.controls.target.toArray(), projected: window.__contextProjected }
    window.__contextMeshes = []
    scene.getObjectByName('assembly-resident-scene').traverse(o => { if (o.isMesh) window.__contextMeshes.push(o.uuid) })
    window.__contextReset = false
    window.addEventListener('nadoc:document-reset', () => { window.__contextReset = true })
  })
  await page.evaluate(() => { window.__contextStart = performance.now(); window.__contextPage = 'resident'; window.__contextWelcome = false; window.__contextWatch = setInterval(() => { if (document.getElementById('welcome-screen')?.offsetParent) window.__contextWelcome = true }, 10) })
  await enterAssemblyContext(page)
  const banner = page.locator('#assembly-edit-context-banner')
  await expect(banner).toBeVisible({ timeout: 30000 }).catch(async error => { throw new Error(`${error.message}\nErrors: ${errors}\n${(await page.locator('body').innerText()).slice(-5000)}`) })
  const elapsed = await page.evaluate(() => performance.now() - window.__contextStart)
  console.log(`Context entry: ${elapsed.toFixed(1)} ms`)
  expect(elapsed).toBeLessThan(2000)
  expect(await page.evaluate(() => window.__contextPage)).toBe('resident')
  expect(await page.evaluate(() => window.__contextWelcome)).toBe(false)
  await page.evaluate(() => clearInterval(window.__contextWatch))
  const continuity = await page.evaluate(() => {
    const { scene, camera, THREE } = window.__NADOC_DBG__
    const meshes = []; scene.getObjectByName('assembly-resident-scene').traverse(o => { if (o.isMesh) meshes.push(o.uuid) })
    return { before: window.__contextBeforeCamera, after: { position: camera.position.toArray(), up: camera.up.toArray(), aspect: camera.aspect, target: window.__NADOC_DBG__.controls.target.toArray(), projected: new THREE.Vector3().project(camera).toArray() }, reset: window.__contextReset, sameMeshes: window.__contextMeshes.every(id => meshes.includes(id)),
      error: new THREE.Vector2(...new THREE.Vector3().project(camera).toArray()).distanceTo(new THREE.Vector2(...window.__contextProjected)) }
  })
  console.log(JSON.stringify(continuity))
  expect(continuity.reset).toBe(false)
  expect(continuity.sameMeshes).toBe(true)
  expect(continuity.error).toBeLessThan(.0001)
  if (process.env.NADOC_CONTEXT_REVIEW_IMAGE) await page.screenshot({ path: process.env.NADOC_CONTEXT_REVIEW_IMAGE })

  await expect(banner.getByText('Editing part:', { exact: false })).toBeVisible()
  const partDoc = new URL(page.url()).searchParams.get('doc')
  expect(partDoc).not.toBe('__e2e__context-assembly')
  expect(await page.evaluate(async () => (await import('/src/state/store.js')).store.getState().assemblyActive)).toBe(false)
  await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
  for (const select of await page.getByTitle('Select assembly or part feature log').all()) await expect(select).not.toBeVisible()
  await expect(banner.locator('[data-status]')).not.toHaveText('Loading assembly context…')
  // Exercise the real feature editor, retaining the source's existing feature identity.
  await page.getByTitle(/Edit .* parameters/).first().click()
  const panel = page.locator('#extrude-panel')
  await expect(panel).toBeVisible()
  await panel.getByRole('button', { name: 'Next', exact: true }).click()
  await panel.getByLabel('Extrusion length', { exact: true }).fill('42')
  await panel.getByRole('button', { name: 'Apply', exact: true }).click()
  await expect(panel).not.toBeVisible({ timeout: 30000 })
  await expect.poll(() => page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign.helices[0].length_bp)).toBe(42)
  const popupPromise = page.waitForEvent('popup')
  await page.locator('#btn-open-editor').click()
  const cadnano = await popupPromise
  await cadnano.waitForLoadState('domcontentloaded')
  expect(new URL(cadnano.url()).searchParams.get('doc')).toBe(partDoc)
  await cadnano.evaluate(async () => {
    const api = await import('/src/cadnano-editor/api.js')
    const response = await api.fetchDesign()
    await api.patchStrand(response.design.strands[0].id, { name: '__e2e__cadnano-context-edit' })
  })
  await expect.poll(() => page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign.strands[0].name)).toBe('__e2e__cadnano-context-edit')
  await cadnano.close()
  let releaseListing
  const listingHeld = new Promise(resolve => { releaseListing = resolve })
  await page.route('**/api/library/files', async route => { await listingHeld; await route.fulfill({ json: [] }) })
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    window.__heldLibrary = api.listLibraryFiles()
  })
  // Beyond the five-second global progress threshold, while the scan stays held.
  await page.waitForTimeout(5500)
  await expect(page.locator('#op-progress')).not.toBeVisible()
  await page.evaluate(() => { window.__returnStart = performance.now() })
  await banner.getByRole('button', { name: 'Save & return' }).click()
  await page.waitForURL(url => url.searchParams.get('doc') === '__e2e__context-assembly' && !url.searchParams.has('context-return'))
  await page.waitForFunction(async () => (await import('/src/state/store.js')).store.getState().assemblyActive)
  expect(await page.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentAssembly.instances.map(i => i.source.design.helices[0].length_bp))).toEqual([42,42])
  await page.waitForFunction(() => {
    const { assemblyRenderer, store } = window.__NADOC_DBG__
    return store.getState().currentAssembly.instances.every(i => assemblyRenderer.getInstanceBackboneEntries(i.id).nucleotides?.length === 84)
  })
  const returnMs = await page.evaluate(() => performance.now() - window.__returnStart)
  console.log(`Edited source Save & return with held Library scan: ${returnMs.toFixed(1)} ms`)
  expect(returnMs).toBeLessThan(2000)
  await expect(page.locator('#op-progress')).not.toBeVisible()
  releaseListing()
  await page.evaluate(() => window.__heldLibrary)
  await page.unroute('**/api/library/files')
  await expect(page.locator('[title="Edit in separate tab"]:visible').first()).toBeVisible({ timeout: 5000 })
  await enterAssemblyContext(page)
  await expect(banner).toBeVisible({ timeout: 30000 })
  await banner.getByRole('button', { name: 'Discard' }).click()
  await page.waitForURL(url => url.searchParams.get('doc') === '__e2e__context-assembly' && !url.searchParams.has('context-return'))
  await page.waitForFunction(async () => (await import('/src/state/store.js')).store.getState().assemblyActive)
  expect(errors).toEqual([])
})

test('context entry remains below two seconds for a 20-helix part in four shared instances', async ({ page }) => {
  test.setTimeout(120000)
  page.on('console', message => { if (message.type() === 'error') console.log(message.text()) })
  await page.goto('/?doc=__e2e__context-scale', { waitUntil: 'domcontentloaded' })
  await page.waitForFunction(() => !!window.__nadocTest)
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = await import('/src/state/store.js')
    const cells = Array.from({ length: 20 }, (_, i) => [Math.floor(i / 5), i % 5])
    const { docHeaders } = await import('/src/shared/doc_id.js')
    const source = await fetch('/api/design/bundle', { method: 'POST', headers: { ...docHeaders(), 'Content-Type': 'application/json' }, body: JSON.stringify({ cells, length_bp: 210, name: '__e2e__context-scale-part' }) })
    const { design } = await source.json()
    if (!design) throw new Error('Native source construction failed')
    const call = async (path, method, body) => {
      const response = await fetch(`/api${path}`, { method, headers: { ...docHeaders(), 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      if (!response.ok) throw new Error(await response.text())
      return response.json()
    }
    await call('/assembly', 'POST', { name: '__e2e__context-scale' })
    for (let i = 0; i < 4; i++) {
      const result = await call('/assembly/instances', 'POST', { name: `Part ${i + 1}`, source: { type: 'inline', design }, transform: { values: [1,0,0,i * 30, 0,1,0,0, 0,0,1,0, 0,0,0,1] } })
      const instance = api._expandV2Assembly(result.assembly).instances.at(-1)
      await call(`/assembly/instances/${instance.id}`, 'PATCH', { representation: 'cylinders' })
    }
    await api.getAssembly()
    await window.__nadocTest.enterAssemblyMode()
  })
  await page.waitForFunction(() => {
    const { assemblyRenderer, store } = window.__NADOC_DBG__
    return store.getState().currentAssembly.instances.every(i => assemblyRenderer.getInstanceBackboneEntries(i.id).nucleotides?.length > 0)
  })
  await page.bringToFront()
  const timings = []
  for (let i = 0; i < 3; i++) {
    await page.evaluate(() => { window.__contextStart = performance.now() })
    await enterAssemblyContext(page, { measure: true })
    await expect(page.locator('#assembly-edit-context-banner')).toBeVisible({ timeout: 30000 })
    const elapsed = await page.evaluate(() => performance.now() - window.__contextStart)
    console.log(`Scale entry ${i + 1}: ${elapsed.toFixed(1)} ms`)
    timings.push(elapsed)
    expect(elapsed).toBeLessThan(2000)
    if (i === 0) await page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      const { store } = await import('/src/state/store.js')
      await api.patchStrand(store.getState().currentDesign.strands[0].id, { name: '__e2e__saved-scale-edit' })
    })
    const returnMs = await page.getByRole('button', { name: 'Save & return', exact: true }).evaluate(async button => {
      const started = performance.now()
      button.click()
      // Timestamp readiness in the browser, without Playwright's assertion
      // polling intervals being charged to the application's latency.
      await new Promise((resolve, reject) => {
        const check = () => {
          const { assemblyRenderer, store } = window.__NADOC_DBG__
          const state = store.getState()
          const ready = state.assemblyActive && !document.getElementById('assembly-edit-context-banner') &&
            state.currentAssembly.instances.every(i => assemblyRenderer.getInstanceDesign(i.id)?.strands[0].name === '__e2e__saved-scale-edit')
          if (ready) requestAnimationFrame(() => requestAnimationFrame(resolve))
          else if (performance.now() - started > 10000) reject(new Error('Assembly return did not finish'))
          else requestAnimationFrame(check)
        }
        requestAnimationFrame(check)
      })
      return performance.now() - started
    })
    console.log(`Scale Save & return ${i + 1}: ${returnMs.toFixed(1)} ms`)
    expect(returnMs).toBeLessThan(2000)
  }
  console.log(`20-helix / four-instance entries: ${timings.map(ms => ms.toFixed(1)).join(', ')} ms`)
})

test('expired context URL returns to normal startup and cleans restart flags', async ({ page }) => {
  await page.goto('/?doc=__e2e__expired-draft&edit-context=1&assembly-doc=__e2e__expired-parent', { waitUntil: 'domcontentloaded' })
  await expect(page).toHaveURL(/\?doc=__e2e__expired-parent$/, { timeout: 30000 })
  await expect(page.locator('#welcome-screen')).toBeVisible()
  await expect(page.locator('#assembly-context-recovery')).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Open draft', exact: true })).toBeVisible()
  await page.reload({ waitUntil: 'domcontentloaded' })
  await expect(page.locator('#welcome-screen')).toBeVisible()
  await expect(page).toHaveURL(/\?doc=__e2e__expired-parent$/)
  await expect(page.locator('#assembly-context-recovery')).toHaveCount(0)
})

test('pencil and context menu retain drafts, update all parts, and apply autosave on close', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?doc=__e2e__separate-parent')
  await page.waitForFunction(() => !!window.__nadocTest)
  const original = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = window.__NADOC_DBG__
    await api.createBundle({ cells: [[0, 0]], lengthBp: 21, name: '__e2e__separate-part' })
    const design = store.getState().currentDesign
    await api.createAssembly('__e2e__separate-assembly')
    for (const name of ['Primary', 'Neighbor']) await api.addInstance({ name, source: { type: 'inline', design } })
    await window.__nadocTest.enterAssemblyMode()
    return { id: design.id, features: design.feature_log.map(f => f.id) }
  })
  await expect(page.locator('#assembly-update-all-parts')).toBeHidden()
  const pencil = page.getByTitle('Edit in separate tab', { exact: true }).first()
  await expect(pencil).toBeVisible()
  for (const viaMenu of [false, true]) {
    if (viaMenu) {
      await page.locator('[data-instance-id]:visible').first().click({ button: 'right' })
      const context = page.getByText('Edit in assembly context…', { exact: true })
      await expect(context).toBeVisible()
      expect(await context.evaluate(el => el.nextElementSibling.textContent)).toBe('Edit in separate tab')
    }
    const popup = page.waitForEvent('popup')
    if (viaMenu) await page.getByText('Edit in separate tab', { exact: true }).click()
    else await pencil.click()
    const part = await popup
    part.on('pageerror', error => errors.push(error.message))
    await part.waitForFunction(() => document.getElementById('mode-indicator')?.textContent.startsWith('PART EDIT —'))
    await part.waitForFunction(() => window.__NADOC_DBG__?.store.getState().currentGeometry?.length === 42)
    expect(new URL(part.url()).searchParams.get('doc')).not.toBe('__e2e__separate-parent')
    await expect(part.locator('#assembly-edit-context-banner')).toHaveCount(0)
    await expect(part.locator('#assembly-update-all-parts')).toBeHidden()
    const loaded = await part.evaluate(async () => {
      const api = await import('/src/api/client.js')
      const full = await api._request('GET', '/design/feature-log/full')
      const state = window.__NADOC_DBG__.store.getState()
      return { id: state.currentDesign.id, features: full.design?.feature_log?.map(f => f.id) ?? full.feature_log.map(f => f.id), assemblyActive: state.assemblyActive }
    })
    expect(loaded.id).toBe(original.id)
    expect(loaded.features.slice(0, original.features.length)).toEqual(original.features)
    expect(loaded.assemblyActive).toBe(false)
    if (!viaMenu) {
      await part.evaluate(async () => {
        const api = await import('/src/api/client.js')
        await api.patchStrand(window.__NADOC_DBG__.store.getState().currentDesign.strands[0].id, { name: '__e2e__separate-edited' })
      })
      await part.keyboard.press('Control+s')
      await expect.poll(() => part.evaluate(async () => {
        const { partDraftStorage } = await import('/src/ui/assembly_part_drafts.js')
        return (await partDraftStorage.list()).some(d => JSON.parse(d.content).strands[0].name === '__e2e__separate-edited')
      })).toBe(true)
      expect(await page.evaluate(() => window.__NADOC_DBG__.store.getState().currentAssembly.instances[0].source.design.strands[0].name)).not.toBe('__e2e__separate-edited')
      await expect(page.locator('#assembly-update-all-parts')).toBeVisible()
      await page.getByRole('button', { name: 'Update all parts', exact: true }).click()
      await expect.poll(() => page.evaluate(() => window.__NADOC_DBG__.store.getState().currentAssembly.instances[0].source.design.strands[0].name)).toBe('__e2e__separate-edited')
      await expect(page.locator('#assembly-update-all-parts')).toBeHidden()
      expect(await page.evaluate(() => window.__NADOC_DBG__.store.getState().currentAssembly.instances[1].source.design.strands[0].name)).not.toBe('__e2e__separate-edited')
    }
    if (viaMenu) {
      await part.evaluate(async () => {
        const api = await import('/src/api/client.js')
        await api.patchStrand(window.__NADOC_DBG__.store.getState().currentDesign.strands[0].id, { name: '__e2e__closed-edit' })
      })
      await expect.poll(() => part.evaluate(async () => {
        const { partDraftStorage } = await import('/src/ui/assembly_part_drafts.js')
        return (await partDraftStorage.list()).some(d => JSON.parse(d.content).strands[0].name === '__e2e__closed-edit')
      })).toBe(true)
      await part.reload()
      await part.waitForFunction(() => document.getElementById('mode-indicator')?.textContent.startsWith('PART EDIT —'))
      expect(await part.evaluate(() => window.__NADOC_DBG__.store.getState().currentDesign.strands[0].name)).toBe('__e2e__closed-edit')
      expect(await page.evaluate(() => window.__NADOC_DBG__.store.getState().currentAssembly.instances[0].source.design.strands[0].name)).toBe('__e2e__separate-edited')
    }
    await expect(page.locator('#assembly-edit-context-banner')).toHaveCount(0)
    expect(await page.evaluate(() => window.__NADOC_DBG__.store.getState().assemblyActive)).toBe(true)
    await part.close()
    await page.bringToFront()
    if (viaMenu) await expect.poll(() => page.evaluate(() => window.__NADOC_DBG__.store.getState().currentAssembly.instances[0].source.design.strands[0].name)).toBe('__e2e__closed-edit')
  }
  expect(errors).toEqual([])
})

test('collapsible part entries retain independent representation and coloring', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?doc=__e2e__part-display', { waitUntil: 'domcontentloaded' })
  await page.waitForFunction(() => !!window.__nadocTest)
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store } = await import('/src/state/store.js')
    await api.createBundle({ cells: [[0, 0]], lengthBp: 21, name: '__e2e__display-part' })
    const design = store.getState().currentDesign
    await api.createAssembly('__e2e__display-assembly')
    for (const name of ['Primary', 'Neighbor']) await api.addInstance({ name, source: { type: 'inline', design } })
    await window.__nadocTest.enterAssemblyMode()
  })
  const rows = page.locator('#assembly-instance-list [data-instance-id]')
  await expect(rows).toHaveCount(2)
  const details = page.locator('.assembly-part-details')
  await expect(details.nth(0)).toBeHidden()
  await expect(details.nth(1)).toBeHidden()
  await rows.nth(0).getByRole('button', { name: 'Expand part details: Primary', exact: true }).click()
  await expect(details.nth(0)).toBeVisible()
  await expect(details.nth(1)).toBeHidden()
  await page.getByLabel('Representation: Primary', { exact: true }).selectOption('beads')
  await expect(page.getByLabel('Representation: Primary', { exact: true })).toBeEnabled()
  await page.getByLabel('Coloring: Primary', { exact: true }).selectOption('base')
  await expect(page.getByLabel('Coloring: Primary', { exact: true })).toHaveValue('base')
  await expect.poll(() => page.evaluate(async () => {
    const { store, assemblyRenderer } = window.__NADOC_DBG__
    const assembly = store.getState().currentAssembly
    if (assembly.instances[0].coloring_mode !== 'base') return false
    await assemblyRenderer.whenReady(assembly)
    return assembly.instances.every(i => assemblyRenderer.getInstanceDesign(i.id))
  })).toBe(true)
  await rows.nth(1).getByRole('button', { name: 'Expand part details: Neighbor', exact: true }).click()
  await page.getByLabel('Representation: Neighbor', { exact: true }).selectOption('cylinders')
  await expect(page.getByLabel('Representation: Neighbor', { exact: true })).toBeEnabled()
  await page.getByLabel('Coloring: Neighbor', { exact: true }).selectOption('cluster')
  await expect.poll(() => page.evaluate(() => window.__NADOC_DBG__.store.getState().currentAssembly.instances.map(i => [i.representation, i.coloring_mode]))).toEqual([['beads', 'base'], ['cylinders', 'cluster']])
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const raw = await api.getAssemblyContent()
    await api.importAssembly(raw)
  })
  await expect(page.getByLabel('Representation: Primary', { exact: true })).toHaveValue('beads')
  await expect(page.getByLabel('Coloring: Primary', { exact: true })).toHaveValue('base')
  await expect(page.getByLabel('Representation: Neighbor', { exact: true })).toHaveValue('cylinders')
  await expect(page.getByLabel('Coloring: Neighbor', { exact: true })).toHaveValue('cluster')
  await rows.nth(0).getByRole('button', { name: 'Collapse part details: Primary', exact: true }).click()
  await expect(details.nth(0)).toBeHidden()
  await expect(details.nth(1)).toBeVisible()
  expect(errors).toEqual([])
})
