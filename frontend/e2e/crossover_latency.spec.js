import { readFileSync } from 'node:fs'
import { test, expect } from '@playwright/test'

// Run via the isolated history launcher. All server stores, browser profiles,
// caches and autosaves live under its owned root and are removed in finally.
// Source file is read only; no authored structure is published by this benchmark.
for (const mode of ['2d', '3d', 'paired', 'pointer']) for (const model of ['6hb', '18hb_corner']) {
  test(`${model} ${mode} scaffold delete/remake latency`, async ({ page, request }) => {
    const doc = `__e2e__latency-${model}-${mode}`
    const headers = { 'X-NADOC-Doc': doc, 'X-NADOC-Skip-Geometry': '1' }
    const post = async (path, data) => {
      const r = await request.post(`http://127.0.0.1:8004/api${path}`, { headers, data, timeout: 180000 })
      expect(r.ok(), await r.text()).toBe(true)
      return r.json()
    }
    let source
    if (model === '18hb_corner') {
      source = await post('/design/import', { content: readFileSync(new URL('../../workspace/18hb_corner_test.nadoc', import.meta.url), 'utf8') })
    } else {
      await post('/design/bundle', { cells: [[0,1],[1,1],[1,2],[1,3],[0,3],[0,2]], length_bp: 189,
        name: doc, plane: 'XY', lattice_type: 'HONEYCOMB' })
      source = await post(mode === 'pointer' ? '/design/auto-scaffold-seamed' : '/design/auto-scaffold-seamless', {})
    }
    const design = source.design
    const isScaffold = half => design.strands.some(s => s.strand_type === 'scaffold' && s.domains.some(d =>
      d.helix_id === half.helix_id && d.direction === half.strand &&
      half.index >= Math.min(d.start_bp,d.end_bp) && half.index <= Math.max(d.start_bp,d.end_bp)))
    const xo = design.crossovers.find(x => isScaffold(x.half_a) && isScaffold(x.half_b) && !x.extra_bases && (mode !== 'pointer' || x.half_a.index >= 0))
    expect(xo).toBeTruthy()
    if (mode === 'pointer') await page.route('**/src/cadnano-editor/pathview.js', async route => {
      const response = await route.fetch()
      await route.fulfill({ response, body:(await response.text()).replace('  // ── Public interface', `
      window.__latencyPoints = xo => {
        const a = _rowMap.get(xo.half_a.helix_id), b = _rowMap.get(xo.half_b.helix_id)
        const ya = xo.half_a.strand === 'FORWARD' ? a.fwdY : a.revY
        const yb = xo.half_b.strand === 'FORWARD' ? b.fwdY : b.revY
        const x = _bpCenterX(xo.half_a.index)
        const bow = _xoverBowDir(xo.half_a.index,true)*Math.max(BP_W*.27,Math.abs(yb-ya)*.07)
        const p = (x,y) => ({x:x*_zoom+_panX,y:y*_zoom+_panY})
        const sprite = _xoverSprites.find(s => s.isScaffold && s.hid === xo.half_a.helix_id && s.targetHid === xo.half_b.helix_id && s.bp === xo.half_a.index)
        return { zoom:_zoom, arc:p(x+bow/2,(ya+yb)/2), track:p(x,ya), sprite:sprite ? p(sprite.cx,sprite.indY) : null }
      }
      // ── Public interface`) })
    })
    if (mode === 'pointer') await page.setViewportSize({width:1800,height:1400})
    await page.goto(`${['2d','pointer'].includes(mode) ? '/cadnano-editor.html' : '/'}?doc=${doc}`)
    if (!['2d','pointer'].includes(mode)) {
      await page.waitForFunction(() => !!window.__nadocTest?.store)
      await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
      await page.locator('#menu-file-new').click()
      await page.locator('#new-design-name').fill(doc)
      await page.getByRole('button', { name: 'Create', exact: true }).click()
      await expect(page.locator('#welcome-screen')).not.toBeVisible()
      await page.evaluate(async content => {
        const api = await import('/src/api/client.js')
        if (!await api.importDesign(content)) throw new Error('Import failed')
      }, JSON.stringify(design))
    }
    const viewer = page
    if (mode === 'paired') {
      const activeDoc = await viewer.evaluate(async () => (await import('/src/shared/doc_id.js')).getDocId())
      let syncCompleted = 0, expectedSyncs = 0
      viewer.on('console', message => { if (message.text().startsWith('[cross-tab-sync] end ')) syncCompleted++ })
      page = await page.context().newPage()
      await page.goto(`/cadnano-editor.html?doc=${activeDoc}`)
      await page.exposeFunction('__waitViewer', async (half, expectedId) => {
        expectedSyncs++
        await expect.poll(() => syncCompleted, { timeout:60000 }).toBeGreaterThanOrEqual(expectedSyncs)
        await expect.poll(() => viewer.evaluate(half => {
          const d = window.__nadocTest.store.getState().currentDesign
          return d?.crossovers.find(x => JSON.stringify(x.half_a) === JSON.stringify(half))?.id ?? null
        }, half), { timeout:60000 }).toBe(expectedId)
        await viewer.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
      })
    }
    await page.waitForFunction(async mode => {
      if (mode === '3d') return !!window.__nadocTest?.store?.getState().currentDesign?.crossovers?.length
      const { editorStore } = await import('/src/cadnano-editor/store.js')
      return !!editorStore.getState().design?.crossovers?.length
    }, mode)
    if (mode === 'pointer') {
      await page.keyboard.press('f')
      const box = await page.locator('#pathview-canvas').boundingBox()
      const points = () => page.evaluate(xo => window.__latencyPoints(xo), xo)
      const click = (p, options) => page.mouse.click(box.x+p.x,box.y+p.y,options)
      for (let step=0; step<12 && (await points()).zoom < 0.8; step++) {
        const p = (await points()).arc
        await page.mouse.move(box.x+p.x,box.y+p.y)
        await page.mouse.wheel(0,-300)
        await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))
      }
      console.log('POINTER_SETUP '+JSON.stringify({model,box,points:await points()}))
      expect((await points()).zoom).toBeGreaterThanOrEqual(0.55)
      const rows = []
      for (let i=0;i<3;i++) {
        await page.evaluate(() => { window.__lastLatencyEdit = null })
        await page.evaluate(() => {
          window.__latencyStart = performance.now()
        })
        await click((await points()).arc, { button:'right' })
        await expect(page.locator('#xover-menu-delete')).toBeVisible()
        const deleteResponse = page.waitForResponse(r => r.request().method()==='DELETE' && r.url().includes('/design/crossovers/'))
        await page.locator('#xover-menu-delete').click()
        expect((await deleteResponse).ok()).toBe(true)
        await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))
        const deleteMs = await page.evaluate(() => performance.now()-window.__latencyStart)
        const p = (await points()).track
        await page.evaluate(() => { window.__latencyStart = performance.now() })
        await page.mouse.move(box.x+p.x,box.y+p.y)
        await page.keyboard.down('Shift')
        await expect.poll(async () => !!(await points()).sprite).toBe(true)
        const indicatorMs = await page.evaluate(() => performance.now()-window.__latencyStart)
        const remakeResponse = page.waitForResponse(r => r.request().method()==='POST' && r.url().endsWith('/design/crossovers/place'))
        await click((await points()).sprite)
        expect((await remakeResponse).ok()).toBe(true)
        await page.keyboard.up('Shift')
        await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))
        const remakeMs = await page.evaluate(() => performance.now()-window.__latencyStart)
        rows.push({ trial:i+1,deleteMs,indicatorMs,remakeMs })
      }
      console.log('CROSSOVER_POINTER '+JSON.stringify({model,rows}))
      return
    }
    const results = await page.evaluate(async ({ mode, xo }) => {
      const api = await import(mode !== '3d' ? '/src/cadnano-editor/api.js' : '/src/api/client.js')
      const getDesign = mode !== '3d'
        ? () => editorStore.getState().design : () => window.__nadocTest.store.getState().currentDesign
      const { editorStore } = await import('/src/cadnano-editor/store.js')
      const rows = []
      const frames = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
      await frames()
      for (let i = 0; i < 3; i++) {
        const current = getDesign().crossovers.find(x => JSON.stringify(x.half_a) === JSON.stringify(xo.half_a) && JSON.stringify(x.half_b) === JSON.stringify(xo.half_b))
        if (!current) throw new Error('Missing original crossover')
        for (const op of ['delete', 'remake']) {
          performance.clearResourceTimings()
          const started = performance.now()
          if (op === 'delete') await api.deleteCrossover(current.id)
          else {
            const bp = xo.half_a.index, m = ((bp % 21) + 21) % 21
            const lower = [2,5,9,12,16,19].includes(m) ? bp - 1 : bp
            await api.placeCrossover(xo.half_a, xo.half_b,
              lower + (xo.half_a.strand === 'REVERSE' ? 1 : 0), lower + (xo.half_b.strand === 'REVERSE' ? 1 : 0))
          }
          const syncedMs = performance.now() - started
          await frames()
          const found = getDesign().crossovers.some(x => JSON.stringify(x.half_a) === JSON.stringify(xo.half_a) && JSON.stringify(x.half_b) === JSON.stringify(xo.half_b))
          if (found !== (op === 'remake')) throw new Error(`Failed ${op}`)
          const paintedMs = performance.now()-started
          if (mode === 'paired') await window.__waitViewer(xo.half_a,
            getDesign().crossovers.find(x => JSON.stringify(x.half_a) === JSON.stringify(xo.half_a))?.id ?? null)
          rows.push({ trial:i+1, op, syncedMs, paintedMs, viewerSettledMs:performance.now()-started,
            requests:performance.getEntriesByType('resource').filter(r => r.name.includes('/api/')).map(r => ({ path:new URL(r.name).pathname, ms:r.duration, bytes:r.encodedBodySize })) })
        }
      }
      return rows
    }, { mode, xo })
    if (mode === 'paired') {
      await expect.poll(() => viewer.evaluate(() => window.__nadocTest.store.getState().currentDesign.crossovers.length), { timeout:60000 }).toBe(design.crossovers.length)
    }
    console.log('CROSSOVER_LATENCY ' + JSON.stringify({ model, mode, helices:design.helices.length,
      bp:design.helices.reduce((n,h) => n+h.length_bp,0), results }))
  })
}
