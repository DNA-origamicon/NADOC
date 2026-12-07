import { test, expect } from '@playwright/test'
import { writeFile } from 'node:fs/promises'
import path from 'node:path'

for (const name of (process.env.NADOC_FINE_CASES || 'seamless6,hcjoin-seamed').split(',')) {
  test(`${name}: native cadnano edits alone and with 3D`, async ({ page, context }, testInfo) => {
    const errors = [], timings = [], reads = [], syncs = [], geometryResponses = [], failedReads = []
    await context.addInitScript(() => performance.setResourceTimingBufferSize(20000))
    if (process.env.NADOC_FINE_LEGACY_SYNC === '1') {
      // Performance-only control; native topology/geometry providers are identical.
      await context.route('**/src/app/cross_tab_sync.js', async route => {
        const response = await route.fetch()
        await route.fulfill({ response, body: (await response.text()).replace(
          'await refreshQueue.request(data)',
          'await api.getDesign({ metadataOnly: geometryUnchanged || data.metadata_only === true }); if (!geometryUnchanged) await api.getGeometry(changedHelixIds.length ? changedHelixIds : null)',
        ) })
      })
    }
    page.on('pageerror', e => errors.push(e.message))
    await page.goto(`/cadnano-editor.html?doc=__e2e__fine_${name}`)
    await page.waitForFunction(async () => Boolean((await import('/src/cadnano-editor/api.js')).fetchDesign))
    let viewer, pendingSync = 0
    try {
      for (const paired of [false, true]) {
        const selection = await page.evaluate(async name => {
          const api = await import('/src/cadnano-editor/api.js')
          const result = await api.mutate(req => req('POST', `/test/fine-routing/source?case=${name}`, {}))
          if (!result) throw new Error('Source load failed')
          return result.benchmark
        }, name)
        if (paired) {
          viewer = await context.newPage()
          viewer.on('pageerror', e => errors.push(e.message))
          viewer.on('response', response => {
            if (new URL(response.url()).pathname === '/api/design/geometry') geometryResponses.push({ status: response.status(), url: response.url() })
          })
          viewer.on('requestfailed', request => {
            if (request.url().includes('/api/design')) failedReads.push({ url: request.url(), reason: request.failure()?.errorText })
          })
          viewer.on('console', msg => {
            if (msg.text().includes('[cross-tab-sync]')) {
              syncs.push({ t: Date.now(), text: msg.text() })
              if (msg.text().includes(' start ')) pendingSync++
              if (msg.text().includes(' end ')) pendingSync--
            }
          })
          viewer.on('requestfinished', async request => {
            if (!request.url().includes('/api/design')) return
            const timing = request.timing()
            reads.push({ url: new URL(request.url()).pathname, ms: timing.responseEnd })
          })
          // Native same-document handoff reveals the real viewer. A bare ?doc
          // boots Welcome even if background subscribers have populated its store.
          await viewer.goto(`/?doc=__e2e__fine_${name}&readiness=simulation`)
          await expect(viewer.locator('#welcome-screen')).toBeHidden({ timeout: 120000 })
          await viewer.waitForFunction(async () => Boolean((await import('/src/state/store.js')).store.getState().currentDesign?.helices?.length))
          await viewer.waitForFunction(async () => Object.keys((await import('/src/state/store.js')).store.getState().currentHelixAxes ?? {}).length > 0, null, { timeout: 120000 })
          if (name === 'hcjoin-seamed') {
            await viewer.waitForFunction(async () => (await import('/src/state/store.js')).store.getState().cornerBackground?.status === 'validated', null, { timeout: 120000 })
          }
          await viewer.evaluate(async () => { await (await import('/src/main.js')).editorReady })
          await viewer.evaluate(async () => {
            const { store } = await import('/src/state/store.js')
            const points = store.getState().currentGeometry.map(n => n.backbone_position).filter(Boolean)
            const low = [0, 1, 2].map(i => Math.min(...points.map(p => p[i])))
            const high = [0, 1, 2].map(i => Math.max(...points.map(p => p[i])))
            const target = low.map((v, i) => (v + high[i]) / 2)
            const distance = Math.hypot(...high.map((v, i) => v - low[i])) * 1.8
            window.__nadocTest.applyCameraPoseForTest({ target,
              position: target.map((v, i) => v + [0.7, 0.45, 0.7][i] * distance), up: [0, 1, 0], fov: 40 })
            await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
          })
          await page.bringToFront()
        }
        let xo = selection.crossover_id
        for (let cycle = 0; cycle < Number(process.env.NADOC_FINE_CYCLES || 5); cycle++) {
          for (const op of ['nick', 'ligate', 'crossover-delete', 'crossover-create']) {
            const row = await page.evaluate(async ({ op, selection, xo }) => {
              const api = await import('/src/cadnano-editor/api.js')
              const { editorStore } = await import('/src/cadnano-editor/store.js')
              const before = editorStore.getState().design
              const start = performance.now()
              const n = selection.nick, p = selection.place
              let result
              if (op === 'nick') result = await api.nickStrand(n.helix_id, n.bp_index, n.direction)
              else if (op === 'ligate') result = await api.ligateStrand(n.helix_id, n.bp_index, n.direction)
              else if (op === 'crossover-delete') result = await api.deleteCrossover(xo)
              else result = await api.placeCrossover(p.half_a, p.half_b, p.nick_bp_a, p.nick_bp_b)
              const applied = performance.now()
              if (!result) throw new Error(JSON.stringify(editorStore.getState().lastError))
              await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
              const resource = performance.getEntriesByType('resource').filter(r => r.startTime >= start && r.name.includes('/api/design/')).at(-1)
              return { operation: op, applied_ms: applied-start, painted_ms: performance.now()-start,
                request_ms: resource?.duration, response_wait_ms: resource ? resource.responseStart-resource.requestStart : null,
                response_decode_apply_ms: resource ? applied-resource.responseEnd : null,
                revised: editorStore.getState().design !== before, crossover_id: result.crossover?.id,
                strands: result.design.strands.length, crossovers: result.design.crossovers.length }
            }, { op, selection, xo })
            expect(row.revised).toBe(true)
            if (row.crossover_id) xo = row.crossover_id
            timings.push({ ...row, cycle, paired })
            if (row.painted_ms > 200) console.log('FINE_EDIT_OVER_200MS', name, paired, cycle, op, row.applied_ms.toFixed(1), row.painted_ms.toFixed(1))
            await writeFile(path.join(process.env.NADOC_T_JOIN_E2E_ROOT, `${name}-timings.json`), JSON.stringify({ timings, reads, syncs, errors, geometryResponses, failedReads }, null, 2))
          }
        }
        await page.screenshot({ path: testInfo.outputPath(`${name}-cadnano.png`) })
        if (paired) {
          await expect.poll(() => pendingSync, { timeout: 120000 }).toBe(0)
          const editorDesign = await page.evaluate(async () => (await import('/src/cadnano-editor/store.js')).editorStore.getState().design)
          const viewerDesign = await viewer.evaluate(async () => (await import('/src/state/store.js')).store.getState().currentDesign)
          expect(viewerDesign.strands).toEqual(editorDesign.strands)
          expect(viewerDesign.crossovers).toEqual(editorDesign.crossovers)
          expect(geometryResponses.every(r => r.status === 200), JSON.stringify(geometryResponses)).toBe(true)
          await viewer.screenshot({ path: testInfo.outputPath(`${name}-viewer.png`) })
          const audit = await page.evaluate(async () => {
            const api = await import('/src/cadnano-editor/api.js')
            return api.mutate(req => req('GET', '/test/fine-routing/audit'))
          })
          await writeFile(path.join(process.env.NADOC_T_JOIN_E2E_ROOT, `${name}-audit-timings.json`), JSON.stringify(audit, null, 2))
          expect(audit?.status).toBe('verified')
          expect(audit.undo_steps).toBeLessThanOrEqual(audit.undo_limit)
          const profile = await page.evaluate(async () => {
            const api = await import('/src/cadnano-editor/api.js')
            return api.mutate(req => req('GET', '/test/fine-routing/profile'))
          })
          await writeFile(path.join(process.env.NADOC_T_JOIN_E2E_ROOT, `${name}-geometry-profile.json`), JSON.stringify(profile, null, 2))
        }
      }
      expect(errors).toEqual([])
    } finally {
      const metrics = await page.request.get('/api/test/fine-routing/metrics')
      await writeFile(path.join(process.env.NADOC_T_JOIN_E2E_ROOT, 'server-timings.json'), await metrics.text())
      await writeFile(path.join(process.env.NADOC_T_JOIN_E2E_ROOT, `${name}-timings.json`), JSON.stringify({ timings, reads, syncs, errors, geometryResponses, failedReads }, null, 2))
      await viewer?.close()
    }
  })
}
