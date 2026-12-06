import { test, expect } from '@playwright/test'
import path from 'node:path'

// Artifact inventory: existing molecular fixture is read-only; only animation
// metadata changes in the isolated server session. Autosave is disabled and save
// requests refused. Standard config disables session recovery writes; teardown
// removes its playback cache and bridge credentials. Downloads use Playwright's
// temporary storage and are deleted in finally (also on context shutdown).
// No saveAs, screenshots, or files outside the configured output directories.
test('Animations tab exports playable ordinary MP4 and WebM files', async ({ page }) => {
  test.setTimeout(90_000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.addInitScript(() => {
    localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave: false }))
    // Exercise the browser-download fallback, without an interactive OS picker.
    window.showSaveFilePicker = undefined
  })
  await page.route('**/api/design/save*', route => route.fulfill({ status: 403, json: { detail: 'Read-only fixture' } }))
  await page.goto('/?doc=__e2e__ordinary-video-export')
  await page.waitForFunction(() => !!window.__nadocTest)
  const animationId = await page.evaluate(async source => {
    const api = await import('/src/api/client.js')
    await api.loadDesign(source)
    document.getElementById('welcome-screen').classList.add('hidden')
    document.getElementById('left-panel').classList.remove('locked-hidden')
    for (const button of document.querySelectorAll('#left-tab-strip button')) button.disabled = false
    window.__leftSidebar.refresh()
    await api.createAnimation('__e2e__ordinary-video', 10, false)
    const animation = window.__nadocTest.store.getState().currentDesign.animations.find(a => a.name === '__e2e__ordinary-video')
    await api.createKeyframe(animation.id, { transition_duration_s: 0, hold_duration_s: .4 })
    return animation.id
  }, path.resolve(process.cwd(), '..', 'Examples', '2hb_xover_atoms_test.nadoc'))
  await page.locator('.left-tab-btn[data-tab="scene"]').click()
  await page.locator('#animation-select').selectOption(animationId)
  await page.locator('#anim-export-fps').fill('10')
  for (const format of ['mp4', 'webm']) {
    await page.locator('#anim-export-format').selectOption(format)
    const downloading = page.waitForEvent('download', { timeout: 30_000 })
    await page.locator('#anim-export-btn').click()
    const download = await downloading
    try {
      expect(await download.failure()).toBeNull()
      expect(download.suggestedFilename()).toBe(`__e2e__ordinary-video.${format}`)
      const chunks = []
      for await (const chunk of await download.createReadStream()) chunks.push(chunk)
      const bytes = Buffer.concat(chunks)
      expect(bytes.length).toBeGreaterThan(100)
      const decoded = await page.evaluate(async ({ data, format }) => {
        const url = URL.createObjectURL(new Blob([Uint8Array.from(atob(data), c => c.charCodeAt(0))], { type: `video/${format}` }))
        const video = document.createElement('video')
        video.muted = true
        try {
          await new Promise((resolve, reject) => {
            video.onloadeddata = resolve
            video.onerror = () => reject(new Error(video.error?.message || 'Video decode failed'))
            video.src = url
          })
          await video.play()
          await new Promise(resolve => { video.onended = resolve })
          return { duration: video.duration, width: video.videoWidth, height: video.videoHeight }
        } finally {
          video.pause(); video.removeAttribute('src'); video.load(); URL.revokeObjectURL(url)
        }
      }, { data: bytes.toString('base64'), format })
      expect(decoded.duration).toBeCloseTo(.4, 1)
      expect(decoded.width).toBeGreaterThan(0)
      expect(decoded.height).toBeGreaterThan(0)
      await expect(page.locator('#anim-export-btn')).toBeEnabled()
      console.log(`${format}: ${bytes.length} bytes, ${decoded.width}x${decoded.height}, ${decoded.duration}s; decoded and played to end`)
    } finally {
      await download.delete()
    }
  }
  expect(errors).toEqual([])
})
