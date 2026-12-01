import { test, expect } from '@playwright/test'
import { readFile, mkdir, symlink, unlink } from 'node:fs/promises'
import path from 'node:path'

// Inventory: one read-only dependency symlink inside the isolated workspace.
// No designs, screenshots, downloads or traces are written. The link is removed
// in finally; the launcher also removes its entire owned root on failure.
test.skip(!process.env.NADOC_HISTORY_E2E_ROOT, 'Requires isolated launcher')
test('existing HC24 assembly refreshes retain meshes and expose local metrics', async ({ page }) => {
  test.setTimeout(120000)
  const repo = path.resolve('..')
  const source = path.join(repo, 'workspace/Shared Designs/HC24-polymerization.nadoc')
  const assembly = await readFile(path.join(repo, 'workspace/Shared Designs/HC24-30mer.nass'), 'utf8')
  const sourceBefore = await readFile(source)
  const link = path.join(process.env.NADOC_HISTORY_E2E_ROOT,
    'workspace/Shared Designs/Desktop Benchmarks/HC24-30mer-20261124/HC24-polymerization.nadoc')
  await mkdir(path.dirname(link), { recursive: true })
  await symlink(source, link)
  try {
    await page.goto('/?doc=__e2e__assembly-refresh-metrics')
    await page.waitForFunction(() => !!window.__nadocTest)
    // This is a renderer-readiness check, not a software-GPU throughput test.
    // Avoid continuously rasterizing the 30-mer on headless SwiftShader.
    await page.evaluate(() => window.__nadocTest.pauseViewerRenderingForTest())
    await page.evaluate(async content => {
      const api = await import('/src/api/client.js')
      if (!await api.importAssembly(content)) throw new Error('Import failed')
      await window.__nadocTest.enterAssemblyMode()
    }, assembly)
    await page.waitForFunction(() => window.__NADOC_OPERATION_METRICS__?.snapshot()
      .some(row => row.operation === 'assembly.rebuild' && row.status === 'complete'), null, { timeout: 60000 })
    const initial_build = await page.evaluate(() => window.__NADOC_OPERATION_METRICS__.snapshot())
    const selected = await page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      const ids = window.__nadocTest.store.getState().currentAssembly.instances.slice(0, 3).map(i => i.id)
      const result = await api.getAssemblyGeometry(ids)
      return { ids, received: Object.keys(result.instances), metrics: window.__NADOC_OPERATION_METRICS__.snapshot()
        .filter(row => row.operation === 'assembly.geometry_request_decode') }
    })
    expect(selected.received.sort()).toEqual(selected.ids.sort())
    const phases = []
    for (const representation of ['full', 'beads', 'cylinders', 'full']) {
      await page.evaluate(async representation => {
        window.__NADOC_OPERATION_METRICS__.clear()
        const api = await import('/src/api/client.js')
        const instances = window.__nadocTest.store.getState().currentAssembly.instances
        if (!await api.batchPatchInstances(instances.map(i => ({ id: i.id, representation })))) throw new Error('Representation failed')
      }, representation)
      await page.waitForFunction(() => window.__NADOC_OPERATION_METRICS__.snapshot()
        .some(row => row.operation === 'assembly.rebuild' && row.status === 'complete'))
      const rows = await page.evaluate(() => window.__NADOC_OPERATION_METRICS__.snapshot())
      phases.push({ representation, rows })
    }
    for (const phase of phases.slice(1)) {
      const row = phase.rows.find(row => row.operation === 'assembly.rebuild' && row.status === 'complete')
      expect(row.built_sources).toBe(0)
      expect(row.fetched_sources).toBe(0)
      expect(row.reused_sources).toBe(1)
    }
    await page.evaluate(async () => {
      window.__NADOC_OPERATION_METRICS__.clear()
      const api = await import('/src/api/client.js')
      await api.batchPatchInstances(window.__nadocTest.store.getState().currentAssembly.instances
        .map(i => ({ id: i.id, representation: 'cylinders' })))
    })
    await page.waitForFunction(() => window.__NADOC_OPERATION_METRICS__.snapshot()
      .some(row => row.operation === 'assembly.rebuild' && row.status === 'complete'))
    const beforeFrame = await page.evaluate(() => window.__nadocTest.viewerFrameState().rendered)
    await page.evaluate(() => window.__nadocTest.renderViewerFrameForTest())
    expect(await page.evaluate(() => window.__nadocTest.viewerFrameState().rendered)).toBeGreaterThan(beforeFrame)
    console.log('ASSEMBLY_REFRESH_METRICS=' + JSON.stringify({ initial_build, phases, selected_request: selected.metrics, instances: 30,
      boundary: 'Browser renderer-ready; excludes compositor pixels. One sample per phase.' }))
    expect(await readFile(source)).toEqual(sourceBefore)
  } finally {
    await unlink(link)
  }
})
