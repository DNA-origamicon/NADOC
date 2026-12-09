import { enterAssemblyContext } from './helpers/assembly_context.js'
import { test, expect } from '@playwright/test'
import { copyFileSync, readFileSync } from 'node:fs'
import path from 'node:path'
import { createHash } from 'node:crypto'

// Exact input copies and all server writes live in the isolated launcher's root.
// Its finally cleans workspace/revisions/browser caches even after test failure.
// No structure is synthesized, no screenshots/downloads, no production writes.
const root = process.env.NADOC_HISTORY_E2E_ROOT
const source = path.resolve('..', 'workspace')
test.skip(!root, 'Requires isolated history launcher')
const count = Number(process.env.NADOC_BIGO_CONTEXT_COUNT)
if (![2, 10, 30].includes(count)) throw new Error('Set NADOC_BIGO_CONTEXT_COUNT to 2, 10 or 30; each size requires a fresh isolated server/revision store')
{
  test(`BigO context benchmark ${count} monomers`, async ({ page }) => {
    test.setTimeout(600000)
    page.on('response', response => { if (response.status() >= 400 && response.url().includes('/api/')) console.log('BIGO_HTTP_ERROR', response.status(), response.url()) })
    const assemblyFile = `BigO-poly-${count}monomer.nass`
    const hashes = {}
    for (const file of ['BigO-rebuilt.nadoc', assemblyFile]) {
      hashes[file] = createHash('sha256').update(readFileSync(path.join(source, file))).digest('hex')
      copyFileSync(path.join(source, file), path.join(root, 'workspace', file))
    }
    await page.bringToFront()
    await page.goto(`/?doc=__e2e__bigo-${count}&open=${assemblyFile}&open-type=assembly`)
    await page.waitForFunction(n => window.__NADOC_DBG__?.store.getState().assemblyActive && window.__NADOC_DBG__.store.getState().currentAssembly?.instances.length === n, count, { timeout: 120000 })
    await page.evaluate(async () => {
      const api = await import('/src/api/client.js')
      const instances = window.__NADOC_DBG__.store.getState().currentAssembly.instances
      const changes = instances.filter(i => i.representation !== 'cylinders').map(i => ({ id: i.id, representation: 'cylinders' }))
      if (changes.length) await api.batchPatchInstances(changes)
    })
    await page.waitForFunction(() => {
      const { store, assemblyRenderer } = window.__NADOC_DBG__
      return store.getState().currentAssembly.instances.every(i => assemblyRenderer.getInstanceBackboneEntries(i.id).nucleotides?.length > 0)
    }, null, { timeout: 120000 })
    for (const mode of ['unchanged', 'edited', 'unchanged-after-edit']) {
      console.log('BIGO_STAGE', count, mode, 'enter')
      await page.waitForFunction(() => !window.__NADOC_DBG__.store.getState().busy)
      await enterAssemblyContext(page)
      await expect(page.locator('#assembly-edit-context-banner')).toBeVisible({ timeout: 120000 })
      const expectedName = await page.evaluate(async ({ mode, count }) => {
        const api = await import('/src/api/client.js')
        const design = window.__NADOC_DBG__.store.getState().currentDesign
        if (mode === 'edited') await api.patchStrand(design.strands[0].id, { name: `__e2e__bigo-edit-${count}` })
        return window.__NADOC_DBG__.store.getState().currentDesign.strands[0].name
      }, { mode, count })
      await page.waitForFunction(() => !window.__NADOC_DBG__.store.getState().busy)
      await page.waitForTimeout(1000) // Let edit presentation and debounced view saves settle before timing.
      if (process.env.NADOC_CONTEXT_PROFILE === '1') await page.evaluate(() => {
        window.__contextJSONProfile = []
        window.__contextJSONStringify = JSON.stringify
        JSON.stringify = function (...args) {
          const start = performance.now()
          const value = window.__contextJSONStringify.apply(this, args)
          const ms = performance.now() - start
          if (ms > 20) window.__contextJSONProfile.push({ ms, bytes: value?.length, stack: new Error().stack?.split('\n').slice(2, 5) })
          return value
        }
      })
      console.log('BIGO_STAGE', count, mode, 'save', new Date().toISOString())
      let deadline
      const timedOut = new Promise((_, reject) => { deadline = setTimeout(() => reject(new Error('Save & return exceeded 240 seconds (runner clock)')), 240000) })
      const result = await Promise.race([timedOut, page.getByRole('button', { name: 'Save & return', exact: true }).evaluate(async (button, expectedName) => {
        const started = performance.now()
        const requests = []
        const observer = new PerformanceObserver(list => {
          for (const e of list.getEntries()) if (e.name.includes('/api/')) requests.push({ path: new URL(e.name).pathname, ms: e.duration, startMs: e.startTime - started })
        })
        observer.observe({ type: 'resource' })
        button.click()
        await new Promise((resolve, reject) => {
          const check = () => {
            const { store, assemblyRenderer } = window.__NADOC_DBG__
            const state = store.getState()
            const status = document.querySelector('#assembly-edit-context-banner [data-status]')?.textContent
            if (status && status !== 'Saving source and updating assembly…' && status !== 'Saved') { reject(new Error(status)); return }
            if (state.assemblyActive && !document.getElementById('assembly-edit-context-banner') && state.currentAssembly.instances.every(i => assemblyRenderer.getInstanceDesign(i.id)?.strands[0].name === expectedName)) requestAnimationFrame(() => requestAnimationFrame(resolve))
            else if (performance.now() - started > 240000) reject(new Error('Save & return exceeded four minutes'))
            else requestAnimationFrame(check)
          }
          requestAnimationFrame(check)
        })
        observer.disconnect()
        return { totalMs: performance.now() - started, requests: requests.filter(r => /assembly/.test(r.path)) }
      }, expectedName)]).finally(() => clearTimeout(deadline))
      if (process.env.NADOC_CONTEXT_PROFILE === '1') console.log('BIGO_JSON_PROFILE', await page.evaluate(() => { JSON.stringify = window.__contextJSONStringify; return window.__contextJSONProfile }))
      console.log('BIGO_CONTEXT_RESULT ' + JSON.stringify({ count, mode, hashes, ...result }))
    }
    for (const [file, hash] of Object.entries(hashes)) expect(createHash('sha256').update(readFileSync(path.join(source, file))).digest('hex')).toBe(hash)
  })
}
