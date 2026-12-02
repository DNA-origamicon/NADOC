import { test, expect } from '@playwright/test'

// Read-only legacy input. No structure, render job or video is written: surface
// responses are graphics fixtures and all video endpoints are intercepted.
// Saves are denied, session persistence is disabled by the test server, and
// afterEach removes the document. Global teardown removes bridge credentials.
const doc = '__e2e__video-surface-detail'
test.afterEach(async ({ page, request }) => {
  await page.close()
  await request.delete(`${process.env.NADOC_E2E_API_BASE}/api/documents/${doc}`)
})
test('native video submission preserves high and low surface detail', async ({ page }) => {
  test.setTimeout(90000)
  const submitted = [], details = []
  await page.addInitScript(() => localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave: false })))
  await page.route('**/api/design/save*', r => r.fulfill({ status: 403, json: { detail: 'Read-only check' } }))
  const mesh = Buffer.alloc(68)
  mesh.writeUInt32LE(0x4E535246, 0); mesh.writeUInt32LE(3, 4); mesh.writeUInt32LE(1, 8)
  ;[0, 0, 0, 1, 0, 0, 0, 1, 0].forEach((v, i) => mesh.writeFloatLE(v, 16 + i * 4))
  ;[0, 1, 2].forEach((v, i) => mesh.writeUInt32LE(v, 52 + i * 4))
  await page.route('**/api/design/surface-bin?*', r => {
    details.push(new URL(r.request().url()).searchParams.get('detail'))
    return r.fulfill({ contentType: 'application/octet-stream', body: mesh })
  })
  await page.route('**/api/video-jobs**', r => {
    if (new URL(r.request().url()).pathname.endsWith('/local-render')) {
      submitted.push(r.request().postDataJSON())
      return r.fulfill({ json: { id: 'b'.repeat(32), status: 'queued' } })
    }
    return r.fulfill({ json: { jobs: [] } })
  })
  await page.goto(`/?doc=${doc}&open=Plasmonic_test.nadoc`)
  await page.waitForFunction(() => window.__nadocTest?.animPlayer && window.__photoMode)
  await expect(page.locator('#welcome-screen')).toHaveClass(/hidden/)
  await page.locator('#photo-tab-btn').click()
  await page.locator('#photo-lighting-enabled').check()
  await page.evaluate(() => {
    window.__nadocTest.pauseViewerRenderingForTest()
    window.__photoMode.setPathTracing(true)
    window.__photoMode.setPathTraceExportBackend('optix')
  })
  for (const [representation, detail] of [['surface-detail', 'chimerax'], ['surface', 'coarse']]) {
    await page.evaluate(rep => window.__nadocTest.setRepresentation(rep), representation)
    await page.locator('#photo-video-btn').click()
    await expect.poll(() => submitted.length).toBe(representation === 'surface-detail' ? 1 : 2)
    expect(submitted.at(-1)).toMatchObject({ representation, execution: 'local', renderer: 'dedicated' })
    expect(details).toContain(detail)
    await expect(page.locator('#photo-video-btn')).toBeEnabled()
  }
})
