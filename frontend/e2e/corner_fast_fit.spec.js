import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { test, expect } from '@playwright/test'

test('Corner lookup review exposes repair evidence without changing the native part', async ({ page }, testInfo) => {
  test.skip(process.env.NADOC_CORNER_LOOKUP_REVIEWS !== '1', 'Requires the explicitly prepared and replayed local lookup reviews')
  test.setTimeout(360000)
  await page.setViewportSize({ width: 1600, height: 1200 })
  const evidence = JSON.parse(gunzipSync(readFileSync(new URL('../../.development-artifacts/corner-lookup/lookup-2hb.json.gz', import.meta.url))))
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?doc=__e2e__corner-lookup')
  await page.waitForFunction(() => !!window.__nadocTest?.store)
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__corner-lookup')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await page.evaluate(async raw => {
    const api = await import('/src/api/client.js')
    if (!await api.importDesign(raw)) throw new Error('Native fixture import failed')
  }, JSON.stringify(evidence.current_design))
  const snapshot = () => page.evaluate(() => JSON.stringify(window.__nadocTest.store.getState().currentDesign))
  const before = await snapshot()
  await page.locator('.menu-item').filter({ hasText: 'Help' }).first().hover()
  await page.locator('#menu-help-geometry-review').click()
  const modal = page.locator('#geometry-review')
  for (const id of ['corner-exact-lookup', 'corner-lookup-2hb', 'corner-lookup-85-repair', 'corner-lookup-85']) {
    await modal.getByLabel('Review case', { exact: true }).selectOption(id)
    await expect.poll(async () => {
      const alert = modal.getByRole('alert')
      if (await alert.count()) throw new Error(await alert.innerText())
      return modal.getAttribute('data-case')
    }, { timeout: 120000 }).toBe(id)
    await expect(modal).toHaveAttribute('data-ready', 'true')
    await expect(modal.locator('canvas')).toHaveCount(4)
    await expect(modal.locator('[data-ref="process"]')).toContainText('F1: Review Corner Placement 1')
    await modal.getByRole('button', { name: 'Focus corner seams', exact: true }).click()
    if (id === 'corner-lookup-85-repair') {
      await expect(modal.locator('[data-ref="defects"]')).toContainText('PIERCING')
      await expect(modal.locator('[data-ref="notice"]')).toContainText('multistart repair')
    }
    if (id === 'corner-lookup-85-repair' || id === 'corner-lookup-85') {
      await modal.locator('[data-ref="junctions"] td:nth-child(7)').filter({ hasText: /[1-9]/ }).first().locator('..').getByRole('button').click()
      await modal.getByLabel('current representation', { exact: true }).selectOption('ballstick')
      await modal.getByLabel('defects representation', { exact: true }).selectOption('ballstick')
    }
    if (id === 'corner-lookup-2hb') await expect(modal.locator('[data-ref="phases"]')).toContainText('32')
    await modal.getByLabel('candidate representation', { exact: true }).selectOption('ballstick')
    if (process.env.NADOC_REVIEW_INSPECTION_MS) {
      const path = testInfo.outputPath(`${id}.png`)
      await modal.locator('.gr-grid').scrollIntoViewIfNeeded()
      await modal.screenshot({ path })
      console.log('Transient lookup review image:', path)
    }
    expect(await snapshot()).toBe(before)
  }
  if (process.env.NADOC_REVIEW_INSPECTION_MS) await page.waitForTimeout(Math.min(60000, Number(process.env.NADOC_REVIEW_INSPECTION_MS)))
  await modal.getByRole('button', { name: 'Close', exact: true }).click()
  expect(await snapshot()).toBe(before)
  expect(errors).toEqual([])
})

test('Corner lookup rejected contact is directly linked and inspectable at its junction', async ({ page }, testInfo) => {
  test.skip(process.env.NADOC_CORNER_LOOKUP_REVIEWS !== '1', 'Requires prepared local lookup evidence')
  test.setTimeout(180000)
  await page.setViewportSize({ width: 1600, height: 1200 })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?doc=__e2e__corner-lookup-link&geometryReview=corner-lookup-85-contact')
  const modal = page.locator('#geometry-review')
  await expect(modal).toHaveAttribute('data-case', 'corner-lookup-85-contact', { timeout: 120000 })
  await expect(modal).toHaveAttribute('data-ready', 'true')
  await expect(modal.locator('[data-ref="defects"]')).toContainText('CLASH')
  await expect(modal.locator('canvas')).toHaveCount(4)
  await modal.locator('[data-ref="junctions"] td:nth-child(6)').filter({ hasText: /[1-9]/ }).first().locator('..').getByRole('button').click()
  for (const side of ['current', 'candidate', 'defects']) await modal.getByLabel(`${side} representation`, { exact: true }).selectOption('ballstick')
  if (process.env.NADOC_REVIEW_INSPECTION_MS) {
    const path = testInfo.outputPath('corner-lookup-contact-closeup.png')
    await modal.locator('.gr-grid').scrollIntoViewIfNeeded()
    await modal.screenshot({ path })
    console.log('Transient lookup contact close-up:', path)
    await page.waitForTimeout(Math.min(60000, Number(process.env.NADOC_REVIEW_INSPECTION_MS)))
  }
  await modal.getByRole('button', { name: 'Close', exact: true }).click()
  expect(errors).toEqual([])
})

test('Corner fitting review is inspectable and never changes the open part', async ({ page }, testInfo) => {
  test.setTimeout(240000)
  await page.setViewportSize({ width: 1600, height: 1200 })
  const evidence = JSON.parse(gunzipSync(readFileSync(new URL('../src/ui/geometry_review_data/corner-closure.json.gz', import.meta.url))))
  const source = JSON.stringify(evidence.controls.hc2.current_design)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto('/?doc=__e2e__corner-fast-fit')
  await page.waitForFunction(() => !!window.__nadocTest?.store)
  await page.locator('.menu-item').filter({ hasText: 'File' }).first().hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill('__e2e__corner-fast-fit')
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await page.evaluate(async raw => {
    const api = await import('/src/api/client.js')
    if (!await api.importDesign(raw)) throw new Error('Native fixture import failed')
  }, source)
  const snapshot = () => page.evaluate(() => JSON.stringify(window.__nadocTest.store.getState().currentDesign))
  const before = await snapshot()
  await page.locator('.menu-item').filter({ hasText: 'Help' }).first().hover()
  await page.locator('#menu-help-geometry-review').click()
  const modal = page.locator('#geometry-review')
  const responsePromise = page.waitForResponse(r => r.url().includes('/design/corner/placement-review') && r.request().method() === 'POST')
  await modal.getByLabel('Review case', { exact: true }).selectOption('corner-fast-fit')
  const response = await responsePromise
  expect(response.ok()).toBe(true)
  expect(response.request().postDataJSON().profile).toBe('screened-closure-v1')
  await expect.poll(async () => {
    const alert = modal.getByRole('alert')
    if (await alert.count()) throw new Error(await alert.innerText())
    return modal.getAttribute('data-case')
  }, { timeout: 90000 }).toBe('corner-fast-fit')
  await expect(modal).toHaveAttribute('data-ready', 'true')
  await expect(modal.locator('canvas')).toHaveCount(4)
  await expect(modal.locator('[data-ref="notice"]')).toContainText('non-planar')
  await expect(modal.locator('[data-ref="process"]')).toContainText('F1: Review Corner Placement 1')
  await expect(modal.locator('[data-ref="phases"]')).toContainText('not completed')
  await modal.locator('[data-ref="junctions"] button').first().click()
  await modal.getByLabel('candidate representation', { exact: true }).selectOption('ballstick')
  expect(await snapshot()).toBe(before)
  if (process.env.NADOC_CORNER_PREPARED_REVIEWS === '1') {
    for (const id of ['corner-fast-fit-6hb', 'corner-fast-fit-hc2', 'corner-fast-fit-rejected']) {
      await modal.getByLabel('Review case', { exact: true }).selectOption(id)
      await expect.poll(async () => {
        const alert = modal.getByRole('alert')
        if (await alert.count()) throw new Error(await alert.innerText())
        return modal.getAttribute('data-case')
      }, { timeout: 90000 }).toBe(id)
      await expect(modal.locator('canvas')).toHaveCount(4)
      await modal.getByRole('button', { name: 'Focus corner seams', exact: true }).click()
      if (id === 'corner-fast-fit-hc2') await expect(modal.locator('[data-ref="notice"]')).toContainText('retains Current placement exactly')
      if (id === 'corner-fast-fit-rejected') await expect(modal.locator('[data-ref="defects"]')).toContainText('PIERCING')
      if (process.env.NADOC_REVIEW_INSPECTION_MS) {
        const path = testInfo.outputPath(`${id}.png`)
        await modal.screenshot({ path })
        console.log('Transient Corner review image:', path)
      }
      expect(await snapshot()).toBe(before)
    }
    if (process.env.NADOC_REVIEW_INSPECTION_MS) await page.waitForTimeout(Math.min(60000, Number(process.env.NADOC_REVIEW_INSPECTION_MS)))
  }
  await modal.getByRole('button', { name: 'Close', exact: true }).click()
  expect(await snapshot()).toBe(before)
  expect(errors).toEqual([])
})
