import { test, expect } from '@playwright/test'

// Persistence inventory: only the standard __e2e__ display cache (removed by
// global teardown). Parts use recorded public commands and remain in memory;
// autosave is blocked, session persistence is disabled by the test server.
// Both browser contexts and backend handles are closed in finally after failure.
test('independent windows share part edits and undo across loadouts', async ({ browser, request }) => {
  test.setTimeout(120_000)
  const api = `${process.env.NADOC_E2E_API_BASE}/api`
  const docs = ['__e2e__shared-history-one', '__e2e__shared-history-two']
  const headers = doc => ({ 'X-NADOC-Doc': doc })
  const contexts = []
  const errors = []
  const post = async (doc, path, data) => {
    const response = await request.post(`${api}${path}`, { headers: headers(doc), data })
    expect(response.ok(), await response.text()).toBeTruthy()
    return response.json()
  }
  try {
    await post(docs[0], '/design', { name: '__e2e__shared-history' })
    await post(docs[0], '/design/bundle', { cells: [[0, 0]], length_bp: 21, name: '__e2e__shared-history' })
    const created = await post(docs[0], '/design/loadouts', { name: 'Alternative' })
    const first = created.design.loadouts[0].id
    const second = created.design.active_loadout_id
    await post(docs[0], `/design/loadouts/${first}/select`, {})
    const exported = await request.get(`${api}/design/export`, { headers: headers(docs[0]) })
    const portable = await exported.text()
    const baselineName = JSON.parse(portable).metadata.name
    await post(docs[1], '/design/import', { content: portable })
    const pages = []
    for (const doc of docs) {
      const context = await browser.newContext()
      contexts.push(context)
      const page = await context.newPage()
      page.on('pageerror', error => errors.push(error.message))
      await page.route('**/api/design/save-workspace', route => route.abort())
      await page.goto(`/?doc=${doc}&readiness=simulation`)
      await expect(page.locator('#canvas')).toBeVisible()
      await expect(page.locator('#welcome-screen')).not.toBeVisible()
      await expect(page.locator('select[title="Select loadout"]')).toHaveValue(first)
      pages.push(page)
    }
    const editorContext = await browser.newContext()
    contexts.push(editorContext)
    const editor = await editorContext.newPage()
    editor.on('pageerror', error => errors.push(error.message))
    await editor.goto(`/cadnano-editor.html?doc=${docs[1]}`)
    const editorName = () => editor.evaluate(async () =>
      (await import('/src/cadnano-editor/store.js')).editorStore.getState().design?.metadata.name)
    await expect.poll(editorName).toBe(baselineName)
    const name = page => page.evaluate(async () =>
      (await import('/src/state/store.js')).store.getState().currentDesign?.metadata.name)
    const rename = (page, value) => page.evaluate(async name =>
      (await import('/src/api/client.js')).updateMetadata({ name }, { skipGeometry: true }), value)
    const shortcut = async (page, key) => {
      const response = page.waitForResponse(r => /\/design\/(undo|redo)$/.test(r.url()))
      await page.locator('#canvas').click({ position: { x: 10, y: 10 } })
      await page.keyboard.press(key)
      expect((await response).ok()).toBeTruthy()
    }
    const syncStart = Date.now()
    await rename(pages[0], '__e2e__Main edit')
    await expect.poll(() => name(pages[1])).toBe('__e2e__Main edit')
    await expect.poll(editorName).toBe('__e2e__Main edit')
    console.log(`Independent 3D + cadnano observed edit in ${Date.now() - syncStart} ms (includes mutation and assertion polling)`)
    await pages[0].locator('select[title="Select loadout"]').selectOption(second)
    await expect(pages[1].locator('select[title="Select loadout"]')).toHaveValue(second)
    await rename(pages[1], '__e2e__Other edit')
    await expect.poll(() => name(pages[0])).toBe('__e2e__Other edit')
    await shortcut(pages[0], 'Control+z')
    await expect.poll(() => name(pages[1])).toBe(baselineName)
    await shortcut(pages[1], 'Control+z')
    await expect(pages[0].locator('select[title="Select loadout"]')).toHaveValue(first)
    await expect.poll(() => name(pages[0])).toBe(baselineName)
    await shortcut(pages[0], 'Control+y')
    await shortcut(pages[0], 'Control+y')
    await expect.poll(() => name(pages[1])).toBe('__e2e__Other edit')
    await expect.poll(editorName).toBe('__e2e__Other edit')
    await editor.evaluate(async () => (await import('/src/cadnano-editor/api.js')).undoDesign())
    await expect.poll(() => name(pages[0])).toBe(baselineName)
    await expect.poll(() => name(pages[1])).toBe(baselineName)
    expect(errors).toEqual([])
  } finally {
    await Promise.all(contexts.map(context => context.close()))
    for (const doc of docs) await request.delete(`${api}/documents/${doc}`)
  }
})
