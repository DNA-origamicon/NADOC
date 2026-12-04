import { existsSync, readFileSync } from 'node:fs'
import { test, expect } from '@playwright/test'

// The isolated launcher owns all caches, browser state and server state. Source
// documents are read only: substitute import at the file-read boundary, keeping
// the ordinary welcome click, reset, geometry, camera fit and render lifecycle.
test.skip(!process.env.NADOC_HISTORY_E2E_ROOT, 'Requires the isolated history launcher')
for (const name of ['2hb_1xT', '18hb', 'Hinge', 'corner_test', '18hb2']) {
  test(`welcome to rendered part: ${name}`, async ({ page }) => {
    test.setTimeout(120000)
    const source = new URL(`../../workspace/${name}.nadoc`, import.meta.url)
    test.skip(!existsSync(source), `Local benchmark input ${name} is unavailable`)
    const original = readFileSync(source, 'utf8')
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    await page.addInitScript(({ name, original }) => {
      const nativeFetch = window.fetch.bind(window)
      window.fetch = async (input, options) => {
        const path = new URL(typeof input === 'string' ? input : input.url, location.href).pathname
        if (path === '/api/library/files') return new Response(JSON.stringify([
          { path: `${name}.nadoc`, name, type: 'part', size_bytes: original.length },
        ]), { headers: { 'Content-Type': 'application/json' } })
        if (path === '/api/library/open-part') {
          void import('/src/api/client.js').then(api => api.holdFeatureEditSaves().ready)
          return nativeFetch('/api/design/import', { ...options, body: JSON.stringify({ content: original }) })
        }
        return nativeFetch(input, options)
      }
    }, { name, original })
    await page.goto('/?doc=__e2e__part-load&desktop-debug=1', { waitUntil: 'commit' })
    const row = page.locator('.lib-file-row').first()
    await row.waitFor()
    await row.evaluate(element => { window.__partClick = performance.now(); element.click() })
    await page.waitForFunction(() => window.nadocDesktopDiagnostics?.loads().current?.status === 'Completed', null, { timeout: 90000 })
    const result = await page.evaluate(() => {
      const load = window.nadocDesktopDiagnostics.loads().current
      return { clickMs: window.__partClick, preparationAndEditorWaitMs: load.startedAt - window.__partClick,
        clickToRenderedMs: load.startedAt + load.marks.at(-1).elapsedMs - window.__partClick,
        load, bases: window.__nadocTest.store.getState().currentGeometry.length }
    })
    console.log('PART_LOAD', JSON.stringify({ name, ...result }))
    expect(result.bases).toBeGreaterThan(0)
    expect(result.bases).toBeLessThan(16000)
    expect.soft(result.clickToRenderedMs, `${name}: fresh welcome click to visible render`).toBeLessThan(5000)
    expect(errors).toEqual([])
    expect(readFileSync(source, 'utf8')).toBe(original)
  })
}
