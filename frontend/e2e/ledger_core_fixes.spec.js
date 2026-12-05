import { test, expect } from '@playwright/test'
import path from 'node:path'
import { readFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'

// Artifact inventory: read existing fixtures only; no source or assembly saves.
// Configuration/animation commands affect only the isolated in-memory session.
// Standard config disables session cache, tears down test cache/bridge files,
// and deletes reports. Downloads are deleted in finally; no saveAs or screenshots.
const fixtures = ['workspace/bench_fixtures/bench_hinge_001.nass', 'workspace/Ultimate Polymer Hinge.nadoc', 'Examples/2hb_xover_atoms_test.nadoc', 'workspace/2hb_1xT.nadoc']
const digest = async file => createHash('sha256').update(await readFile(path.resolve('..', file))).digest('hex')
let hashes
test.beforeAll(async () => { hashes = await Promise.all(fixtures.map(digest)) })
test.afterAll(async () => { expect(await Promise.all(fixtures.map(digest))).toEqual(hashes) })
test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('nadoc:preferences:v1', JSON.stringify({ autosave: false }))
    window.showSaveFilePicker = undefined
  })
  await page.route(/\/api\/(design|assembly)\/save/, route => route.fulfill({ status: 403, json: { detail: 'Read-only validation' } }))
})

test('real WebM and MP4 muxing preserve a partial final frame', async ({ page }) => {
  await page.goto('/?doc=__e2e__partial-video-duration')
  const durations = await page.evaluate(async () => {
    const { encodeVideo } = await import('/src/scene/encode_video.js')
    const { Input, BlobSource, ALL_FORMATS } = await import('/node_modules/mediabunny/dist/modules/src/index.js')
    const canvas = Object.assign(document.createElement('canvas'), { width: 64, height: 64 })
    const ctx = canvas.getContext('2d'), results = []
    for (const format of ['webm', 'mp4']) for (const totalDur of [.25, .3]) {
      const blob = await encodeVideo({ format, canvas, fps: 10, totalDur,
        renderFrame: time => { ctx.fillStyle = time < .2 ? 'red' : 'blue'; ctx.fillRect(0, 0, 64, 64) } })
      const input = new Input({ source: new BlobSource(blob), formats: ALL_FORMATS })
      try { results.push({ format, expected: totalDur, actual: await input.computeDuration() }) }
      finally { input.dispose() }
    }
    return results
  })
  for (const result of durations) expect(result.actual, JSON.stringify(result)).toBeCloseTo(result.expected, 3)
  console.log('Encoded durations:', durations)
})

test('assembly configuration playback and export restore the saved whole-part pose', async ({ page }) => {
  test.setTimeout(120000)
  page.setDefaultTimeout(15000)
  await page.goto('/?doc=__e2e__assembly-configuration&open=bench_fixtures%2Fbench_hinge_001.nass&open-type=assembly')
  await page.waitForFunction(() => window.__nadocTest?.store.getState().currentAssembly?.instances?.length === 1)
  const data = await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const { store, assemblyRenderer } = window.__NADOC_DBG__
    await assemblyRenderer.whenReady(store.getState().currentAssembly)
    const instance = store.getState().currentAssembly.instances[0]
    const original = [...instance.transform.values]
    await api.createAssemblyConfiguration('__e2e__base')
    const base = store.getState().currentAssembly.configurations.at(-1).id
    const moved = [...original]; moved[3] += 20
    await api.patchInstance(instance.id, { transform: { values: moved } })
    await api.createAssemblyConfiguration('__e2e__moved')
    const configuration = store.getState().currentAssembly.configurations.at(-1).id
    await api.restoreAssemblyConfiguration(base)
    await api.createAssemblyAnimation('__e2e__configuration', 10, false)
    const animation = store.getState().currentAssembly.animations.at(-1).id
    await api.createAssemblyKeyframe(animation, { configuration_id: configuration, transition_duration_s: 1, hold_duration_s: .2, easing: 'linear' })
    await assemblyRenderer.whenReady(store.getState().currentAssembly)
    return { instance: instance.id, animation, x: original[3] }
  })
  while (await page.locator('#right-panel .sidebar-close').count()) await page.locator('#right-panel .sidebar-close').first().click()
  if (!await page.locator('#animation-select').isVisible()) await page.locator('.left-tab-btn[data-tab="scene"]').click()
  if (!await page.locator('#animation-panel-body').isVisible()) await page.locator('#animation-panel-heading').click()
  await page.locator('#animation-select').selectOption(data.animation)
  await page.locator('#anim-playpause-btn').click()
  await page.waitForFunction(() => window.__nadocTest.animPlayer.isPlaying())
  const poses = await page.evaluate(async data => {
    const { animPlayer, store } = window.__nadocTest
    const { assemblyRenderer } = window.__NADOC_DBG__
    const before = JSON.stringify(store.getState().currentAssembly)
    animPlayer.pause(); animPlayer.seekTo(.5); await animPlayer.settleFrame()
    const halfway = assemblyRenderer.getLiveTransform(data.instance).elements[12]
    animPlayer.seekTo(1); await animPlayer.settleFrame()
    const end = assemblyRenderer.getLiveTransform(data.instance).elements[12]
    animPlayer.stop()
    return { halfway, end, restored: assemblyRenderer.getLiveTransform(data.instance).elements[12], unchanged: before === JSON.stringify(store.getState().currentAssembly) }
  }, data)
  expect(poses).toEqual({ halfway: data.x + 10, end: data.x + 20, restored: data.x, unchanged: true })
  await page.locator('#anim-export-format').selectOption('webm')
  const downloading = page.waitForEvent('download')
  await page.locator('#anim-export-btn').click()
  const download = await downloading
  try { expect(await download.failure()).toBeNull() }
  finally { await download.delete() }
  expect(await page.evaluate(id => window.__NADOC_DBG__.assemblyRenderer.getLiveTransform(id).elements[12], data.instance)).toBe(data.x)
})

for (const stage of ['response', 'geometry']) test(`Close Session retires progress during rolled ${stage}`, async ({ page }) => {
  test.setTimeout(60000)
  await page.goto('/?doc=__e2e__close-ledger')
  await page.waitForFunction(() => !!window.__nadocTest)
  await page.evaluate(async source => {
    const api = await import('/src/api/client.js')
    await api.loadDesign(source)
    document.getElementById('welcome-screen').classList.add('hidden')
  }, path.resolve('..', 'Examples/2hb_xover_atoms_test.nadoc'))
  let release
  const held = new Promise(resolve => { release = resolve })
  const oldDesign = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign)
  await page.route('**/api/oxdna/jobs/__e2e__late/roll-design', async route => {
    if (stage === 'response') await held
    await route.fulfill({ json: stage === 'response' ? { design: oldDesign, nucleotides: [], helix_axes: [] } : { design: oldDesign, matches_job: true } }).catch(() => {})
  })
  let geometryStarted = false
  await page.route('**/api/design/geometry*', async route => {
    geometryStarted = true
    await held
    await route.fulfill({ json: { nucleotides: [], helix_axes: [] } }).catch(() => {})
  })
  try {
    await page.evaluate(async stage => {
      const api = await import('/src/api/client.js')
      if (stage === 'response') window.__heldGeometry = api.getGeometry()
      window.__lateRoll = api.rollOxdnaJobDesign('__e2e__late')
    }, stage)
    await expect.poll(() => geometryStarted).toBe(true)
    await expect(page.locator('#op-progress')).toHaveClass(/visible/, { timeout: 8000 })
    await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
    await page.locator('#menu-file-close-session').click()
    await expect(page.locator('#welcome-screen')).toBeVisible()
    await expect(page.locator('#op-progress')).not.toHaveClass(/visible/)
    release()
    expect(await page.evaluate(() => window.__lateRoll)).toBeNull()
    expect(await page.evaluate(() => window.__nadocTest.store.getState().currentDesign)).toBeNull()
  } finally { release() }
})

test('unsupported part histories have warning symbols with explanatory hover text', async ({ page }) => {
  test.setTimeout(60000)
  await page.goto('/?doc=__e2e__history-warning&open=2hb_1xT.nadoc&open-type=part')
  await page.waitForFunction(() => !!window.__nadocTest?.store.getState().currentDesign)
  const text = 'This part may load, but its history is not replayable and may result in errors.'
  const part = page.locator('#feature-log-panel .part-history-warning')
  await expect(part).toBeVisible()
  await expect(part).toHaveAttribute('title', text)
  while (await page.locator('#right-panel .sidebar-close').count()) await page.locator('#right-panel .sidebar-close').first().click()
  await part.hover({ timeout: 5000 })
  await page.goto('/?doc=__e2e__history-warning-assembly&open=bench_fixtures%2Fbench_hinge_001.nass&open-type=assembly')
  const row = page.locator('#assembly-instance-list [data-instance-id] .part-history-warning').first()
  await expect(row).toBeAttached({ timeout: 30000 })
  await expect(row).toHaveAttribute('title', text)
})
