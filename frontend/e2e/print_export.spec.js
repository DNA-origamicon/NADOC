import { test, expect } from '@playwright/test'
import path from 'node:path'

// Read-only fixture. Saves are blocked, session recovery disabled by config.
// Downloads live in the temporary browser context and are deleted in finally.
// Global teardown removes the isolated bridge credential and display cache.
// No playback, project, screenshot or export files are saved by the test.
test('3D Printing downloads STL and 3MF with the print report', async ({ page }) => {
  test.setTimeout(90000)
  await page.addInitScript(() => {
    localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave: false }))
  })
  await page.route('**/api/design/save*', route => route.abort())
  await page.goto('/?doc=__e2e__print-export')
  await page.waitForFunction(() => !!window.__nadocTest)
  await page.evaluate(async source => {
    const api = await import('/src/api/client.js')
    await api.loadDesign(source)
    document.getElementById('welcome-screen').classList.add('hidden')
  }, path.resolve(process.cwd(), '..', 'Examples', '2hb_xover_atoms_test.nadoc'))
  for (const mode of ['stl', '3mf', 'flex']) {
    const flex = mode === 'flex'
    const format = flex ? '3mf' : mode
    if (flex) {
      await page.route('**/api/oxdna/jobs/__print__/display*', route => route.fulfill({ json: { ready: true } }))
      await page.evaluate(async () => {
        const { store } = await import('/src/state/store.js')
        const geometry = store.getState().currentGeometry
        const positions = (geometry.nucleotides ?? geometry).map(n => ({
          ...n, copy: n.copy_k ?? 0, rmsf: n.direction === 'FORWARD' ? 0 : 1,
        }))
        await window.__nadocOxdnaDisplay.displayRmsf('__print__', {
          response: { ready: true, n_frames: 10, min_rmsf: 0, max_rmsf: 1, positions },
        })
      })
    }
    await page.locator('#menu-item-export > button').click()
    await page.locator('#menu-item-export .submenu-item').filter({ hasText: '3D Printing' }).hover()
    await page.locator('#menu-file-export-' + format).click()
    const dialog = page.getByRole('dialog', { name: /for 3D printing/ })
    await expect(dialog).toBeVisible()
    if (flex) {
      await expect(dialog.getByLabel('Print source')).toHaveValue('view')
      await expect(dialog.getByLabel('Color scheme')).toHaveValue('map')
      await dialog.getByLabel('Available filaments').selectOption('2')
    } else if (format === 'stl') {
      await dialog.getByRole('checkbox').check()
      await dialog.getByRole('spinbutton').fill('1.25')
      await expect(dialog.getByLabel('Color scheme')).toHaveCount(0)
    } else {
      const scheme = dialog.getByLabel('Color scheme')
      await expect(scheme).toHaveValue('structural')
      await scheme.selectOption('architecture')
      await dialog.getByLabel('Available filaments').selectOption('3')
      await dialog.getByLabel('Extra crossover bases filament').selectOption('2')
      await dialog.getByLabel('Extra crossover bases color').fill('#a325db')
      await dialog.getByLabel('Simplify small color regions').check()
      await dialog.getByLabel('Merge regions below').fill('0.1')
      await expect(dialog.getByLabel('Proteins filament')).toHaveCount(0)
    }
    let release
    const gate = new Promise(resolve => { release = resolve })
    const endpoint = '/design/export/' + (flex ? 'print/3mf/visualized' : format)
    await page.route(url => url.pathname.endsWith(endpoint), async route => {
      await gate
      await route.continue()
    }, { times: 1 })
    const downloading = page.waitForEvent('download')
    const response = page.waitForResponse(r => new URL(r.url()).pathname.endsWith(endpoint))
    await dialog.getByRole('button', { name: 'Export ' + format.toUpperCase() }).click()
    const bar = page.getByRole('progressbar', { name: new RegExp(format, 'i') })
    try {
      await expect(bar).toBeVisible()
      await expect(page.locator('.toast').filter({ has: bar }).locator('.nadoc-spinner')).toBeVisible()
    } finally {
      release()
    }
    const result = await response
    expect(new URL(result.url()).searchParams.get('min_thickness_mm')).toBe(format === 'stl' ? '1.25' : null)
    if (!result.ok()) throw new Error(await result.text())
    if (flex) {
      expect(result.request().postDataJSON().coloring.attribute).toBe('rmsf')
      expect(result.headers()['x-nadoc-coloring']).toContain('2 filaments')
    } else if (format === '3mf') {
      const plan = JSON.parse(new URL(result.url()).searchParams.get('color_plan'))
      expect(plan.palette[plan.slots.insert]).toBe('#a325db')
      expect(plan.island_mm3).toBe(0.1)
      expect(result.headers()['x-nadoc-coloring']).toContain('3 filaments')
    }
    expect(result.headers()['x-nadoc-print']).toContain('0 non-manifold edges')
    const download = await downloading
    try {
      await expect(bar).toHaveCount(0)
      expect(download.suggestedFilename()).toMatch(new RegExp('[.]' + format + '$'))
      const chunks = []
      for await (const chunk of await download.createReadStream()) chunks.push(chunk)
      const bytes = Buffer.concat(chunks)
      expect(bytes.length).toBeGreaterThan(1000)
      if (format === 'stl') expect(bytes.length).toBe(84 + 50 * bytes.readUInt32LE(80))
      else expect(bytes.subarray(0, 2).toString()).toBe('PK')
      await expect(page.locator('.toast-message').filter({ hasText: '0 boundary edges' }).last()).toBeVisible()
    } finally {
      await download.delete()
    }
  }
})
