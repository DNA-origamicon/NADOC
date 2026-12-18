import { test, expect } from '@playwright/test'
import { inspectViewport } from './helpers/viewport_validation.js'

// Only __e2e__ named parts and project revisions, covered by global-teardown.
// Screenshots use the runner output directory. No external exports or jobs.
test.use({ deviceScaleFactor: 0.6 })
const repeats = Number(process.env.NADOC_BRACE_REPEATS || 1)
async function braceSource(page, kind, size = 4, hc = false, narrow = false) {
  const name = '__e2e__brace_' + kind + (hc ? '_HC' : '') + (size === 4 ? '' : '_history')
  await page.goto('/?doc=' + name)
  await page.waitForFunction(() => Boolean(window.__nadocTest?.clusterJoin))
  await page.getByRole('button', { name: 'File', exact: true }).hover()
  await page.locator('#menu-file-new').click()
  await page.locator('#new-design-name').fill(name)
  const saved = page.waitForResponse(
    (r) => r.url().endsWith('/api/library/upload') && r.request().method() === 'POST'
  )
  await page.getByRole('button', { name: 'Create', exact: true }).click()
  await (await saved).finished()
  if (repeats === 1 && kind === 'H') expect((await inspectViewport(page)).status).toBe('empty-model')
  const ids = await page.evaluate(
    async ({ kind, name, size, hc, narrow }) => {
      const api = await import('/src/api/client.js')
      const cells = Array.from({ length: size * size }, (_, i) => [Math.floor(i / size), i % size])
      await api.createBundle({
        cells,
        lengthBp: kind === 'A' ? 321 : 161,
        latticeType: hc ? 'HONEYCOMB' : 'SQUARE',
        name,
        ligateAdjacent: false,
      })
      if (kind === 'A') {
        const f = await api.getClusterJoinFaces()
        await api._syncFromDesignResponse(
          await api._request('POST', '/design/phase-miter', {
            expected_design_id: f.design_id,
            expected_revision: f.revision,
            cluster_id: f.clusters[0].cluster_id,
            position_bp: 160,
            direction_deg: 0,
            angle_deg: 90,
            assignment: 'TT',
          })
        )
      } else
        await api.addBundleSegment({
          cells: cells.filter(([r,c]) => !narrow || (r < 2 && c < 2)).map(([r, c]) => [r + 20, c]),
          lengthBp: 161,
          ligateAdjacent: false,
        })
      await api.getDesign()
      const f = await api.getClusterJoinFaces()
      if (f.clusters.filter((c) => c.eligible).length !== 2)
        throw Error(JSON.stringify(f.clusters.map((c) => [c.name, c.reason])))
      window.__nadocTest.applyCameraPoseForTest({
        position: [112, kind === 'A' ? 26 : 24, 30],
        target: [3, 24, 28],
        up: kind === 'A' ? [0, -Math.SQRT1_2, Math.SQRT1_2] : [0, 0, 1],
      })
      return f.clusters.map((c) => c.cluster_id)
    },
    { kind, name, size, hc, narrow }
  )
  return ids
}
for (const kind of ['Join', 'H', 'A'])
  test('Brace · ' + kind, async ({ page }, info) => {
    test.setTimeout(240000 + repeats * 60000)
    page.setDefaultTimeout(45000)
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('response', async (r) => {
      if (!r.ok() && r.url().includes('/api/design/'))
        console.error(r.status(), r.url(), (await r.text()).slice(0, 270))
    })
    const ids = await braceSource(page, kind)
    // Optional warm trials keep the same browser and restore the original feature
    // prefix with one Undo between uses. Time the actual DOM event through paint.
    if (repeats > 1) {
      page.on('console', (m) => {
        if (m.text().startsWith('BRACE_TRIAL')) console.log(m.text())
      })
      const samples = await page.evaluate(
        async ({ kind, ids, repeats }) => {
          const api = await import('/src/api/client.js')
          const join = kind === 'Join',
            samples = []
          const q = (sel) => document.querySelector(sel)
          const frames = () =>
            new Promise((resolve) =>
              requestAnimationFrame(() => requestAnimationFrame(() => resolve(performance.now())))
            )
          async function until(condition) {
            const end = performance.now() + 30000
            while (!condition()) {
              if (performance.now() > end)
                throw Error(q(join ? '[data-join-status]' : '#brace-status').textContent)
              await new Promise((resolve) => setTimeout(resolve, 20))
            }
          }
          for (let trial = 0; trial < repeats; trial++) {
            if (trial && !(await api.undo())) throw Error('Undo did not complete')
            await frames()
            q(join ? '#menu-tools-join' : '#menu-tools-brace').click()
            const sel = q(join ? '#join-face-choice' : '#brace-choice')
            const button = q(join ? '[data-join-apply]' : '#brace-next')
            const select = (v) => {
              sel.value = v
              sel.dispatchEvent(new Event('change', { bubbles: true }))
            }
            await until(
              () => sel.offsetWidth > 0 && !sel.disabled && Array.from(sel.options).some((o) => o.value === ids[0])
            )
            select(ids[0])
            select('row+')
            select(ids[1])
            const start = await frames()
            if (!join) {
              select(kind === 'A' ? 'row+' : 'row-')
              for (const i of [0, 1]) {
                const input = q('#brace-bp-' + i)
                input.value = 80
                input.dispatchEvent(new Event('input', { bubbles: true }))
              }
            } else select('start')
            await until(() => !button.disabled)
            let ready = await frames()
            while (button.disabled) {
              await until(() => !button.disabled)
              ready = await frames()
            }
            const apply = performance.now()
            button.click()
            // A metadata acknowledgement can require an updated preview.
            // Count the entire delay from the first press, including confirmation.
            await until(() => !button.offsetWidth || (!join && !button.disabled))
            if (button.offsetWidth) {
              console.log('BRACE_TRIAL reconfirm', kind, trial)
              if (button.textContent !== 'Apply Brace' || !q('#brace-status').textContent.startsWith(kind + ' ·'))
                throw Error('Unexpected preview after metadata change')
              button.click()
              await until(() => !button.offsetWidth)
            }
            const done = await frames()
            const state = (await import('/src/state/store.js')).store.getState()
            if (state.currentDesign.feature_log.at(-1).params.method !== (join ? 'phase_join' : 'brace'))
              throw Error('Missing feature')
            if (!join && state.currentDesign.feature_log.at(-1).params.solution.case !== kind)
              throw Error('Incorrect brace type')
            const entry = [Math.round(ready - start), Math.round(done - apply)]
            console.log('BRACE_TRIAL', kind, trial, JSON.stringify(entry))
            if (trial) samples.push(entry)
          }
          return samples
        },
        { kind, ids, repeats }
      )
      console.log('BRACE_WARM', kind, JSON.stringify(samples))
      const median = (s) => {
        const v = [...s].sort((a, b) => a - b)
        return (v[Math.floor((v.length - 1) / 2)] + v[Math.floor(v.length / 2)]) / 2
      }
      console.log(
        'BRACE_MEDIAN_MS',
        kind,
        JSON.stringify([0, 1].map((i) => median(samples.map((pair) => pair[i]))))
      )
      expect(errors).toEqual([])
      return
    }
    const join = kind === 'Join'
    if (!join) {
      if (kind === 'H') {
        await page.evaluate(() =>
          window.__nadocTest.applyCameraPoseForTest({
            position: [112, 1024, 30],
            target: [3, 1024, 28],
            up: [0, 0, 1],
          })
        )
        expect((await inspectViewport(page)).status).toBe('out-of-view')
        await page.evaluate(() =>
          window.__nadocTest.applyCameraPoseForTest({
            position: [112, 24, 30],
            target: [3, 24, 28],
            up: [0, 0, 1],
          })
        )
      }
      const before = await inspectViewport(page)
      expect(before.status).toBe('visible')
      expect(before.features.length).toBeGreaterThanOrEqual(2)
      await page.screenshot({ path: info.outputPath('hosts.png') })
    }
    await page.getByRole('button', { name: 'Tools', exact: true }).hover()
    await page.locator(join ? '#menu-tools-join' : '#menu-tools-brace').click()
    const q = page.locator(join ? '#join-face-choice' : '#brace-choice')
    await expect(q).toBeVisible()
    if (kind === 'H') {
      const { x, y } = await page.evaluate(() => {
        const pts = window.__nadocTest.getBackboneBeadScreenPositions(140)
        return pts[Math.floor(pts.length / 2)]
      })
      await page.mouse.move(x, y)
      await expect(page.locator('#menu-tools-brace')).toBeHidden()
      await page.screenshot({ path: info.outputPath('highlight.png') })
      await expect
        .poll(() => page.evaluate(() => window.__nadocTest.scene.getObjectByName('previewGlow')?.count))
        .toBeGreaterThan(100)
      await page.mouse.click(x, y)
      await expect(page.locator('#brace-panel [data-stage="side-face"]')).toHaveAttribute('aria-current', 'true')
    } else await q.selectOption(ids[0])
    await q.selectOption('row+')
    await q.selectOption(ids[1])
    const apply = page.locator(join ? '[data-join-apply]' : '#brace-next')
    if (!join) {
      await q.selectOption(kind === 'A' ? 'row+' : 'column+')
      await expect(apply).toHaveText('Apply Brace')
      await expect(page.locator('#brace-panel canvas')).toBeHidden()
      if (kind === 'H') {
        await expect(apply).toBeEnabled({ timeout: 30000 })
        await expect(page.locator('#brace-status')).toContainText('16 sites')
        await expect(page.locator('#brace-roll-0 option[value="1"]')).toHaveJSProperty('disabled', true)
        await expect(page.locator('#brace-roll-1 option[value="0"]')).toHaveJSProperty('disabled', true)
        await page.locator('#brace-roll-0').selectOption('2')
        await page.locator('#brace-roll-1').selectOption('1')
        await page.locator('#brace-angle-0').fill('75')
        await page.locator('#brace-angle-1').fill('110')
        await page.locator('#brace-length').fill('172')
      } else {
        await expect(page.locator('#brace-length')).toBeHidden()
        await expect(page.locator('#brace-roll-0')).toBeHidden()
      }
      await page.locator('#brace-bp-0').fill('80')
      await page.locator('#brace-bp-1').fill('80')
      await expect(apply).toBeEnabled({ timeout: 30000 })
      const fits = await page
        .locator('#brace-panel .join-panel-body')
        .evaluate(
          (body) =>
            body.scrollWidth === body.clientWidth &&
            [...body.querySelectorAll('.join-angle label')].every(
              (label) => label.offsetHeight <= label.parentElement.querySelector('input[type=number]').offsetHeight
            )
        )
      expect(fits).toBe(true)
      await page.screenshot({ path: info.outputPath('motion.png') })
      await page.getByRole('button', { name: 'Edit cross-section', exact: true }).click()
      const grid = page.locator('#brace-panel canvas')
      await expect(grid).toBeVisible()
      await expect(apply).toHaveText('Done')
      const stockCount = () =>
        page.evaluate(() => window.__nadocTest.scene.getObjectByName('phase-join-drag')?.children[1]?.count)
      await expect.poll(stockCount, { timeout: 12000 }).toBe(16)
      await page.screenshot({ path: info.outputPath('painter.png') })
      const rect = await grid.boundingBox()
      const offset = Math.min(16, rect.width / 15.75, rect.height / 15.75) * 1.125
      await grid.click({ position: { x: rect.width / 2 + offset, y: rect.height / 2 + offset } })
      await expect.poll(stockCount).toBe(15)
      await page.screenshot({ path: info.outputPath('edit.png') })
      await page.locator('#brace-panel [data-restore]').click()
      await expect.poll(stockCount).toBe(16)
    }
    const frames = () =>
      page.evaluate(
        () =>
          new Promise((resolve) =>
            requestAnimationFrame(() => requestAnimationFrame(() => resolve(performance.now())))
          )
      )
    await page.evaluate((join) => {
      document
        .querySelector(join ? '#join-face-choice' : '#brace-next')
        .addEventListener(join ? 'change' : 'click', () => (window.braceStart = performance.now()), {
          capture: true,
          once: true,
        })
    }, join)
    if (join) await q.selectOption('start')
    else await apply.click()
    if (!join) await expect(apply).toHaveText('Apply Brace')
    const status = page.locator(join ? '[data-join-status]' : '#brace-status')
    await expect(apply)
      .toBeEnabled({ timeout: 30000 })
      .catch(async (e) => {
        throw Error((await status.innerText()) + e.message)
      })
    const end = await frames()
    if (!join) await expect(status).toContainText(kind + ' ·')
    if (kind === 'H') await expect(status).toContainText('75° / 110° · Depth 2 / 2 · 172 bp')
    if (kind === 'A') {
      await expect(status.locator('.scaffold-closure-warning')).toContainText('8 closed scaffolds')
      await expect(status).toContainText('8 staple midpoint nicks')
    } else await expect(status.locator('.scaffold-closure-warning')).toHaveCount(0)
    await page.screenshot({ path: info.outputPath('preview.png') })
    const begin = await page.evaluate(() => window.braceStart)
    await apply.evaluate((b) =>
      b.addEventListener('click', () => (window.braceClick = performance.now()), { capture: true, once: true })
    )
    await apply.click()
    await expect(apply).not.toBeVisible({ timeout: 30000 })
    const done = await frames()
    const click = await page.evaluate(() => window.braceClick)
    const state = await page.evaluate(async () => {
      const s = (await import('/src/state/store.js')).store.getState()
      return [s.currentDesign.feature_log.at(-1).params.method, s.currentDesign.cluster_transforms.length]
    })
    expect(state).toEqual([join ? 'phase_join' : 'brace', join ? 2 : 3])
    if (kind === 'H') {
      const solution = await page.evaluate(
        () => window.__nadocTest.store.getState().currentDesign.feature_log.at(-1).params.solution
      )
      expect(solution.moving_transform.id).toBe(ids[1])
      expect(solution.stock_bp).toBe(172)
      expect(solution.ends.map((e) => e.roll_deg)).toEqual([180, 270])
    }
    const visibleWarnings = () => page.evaluate(() => window.__nadocTest.scene.children.filter(
      obj => obj.name === 'strand-loop-warning' && obj.visible).length)
    await expect.poll(visibleWarnings).toBe(kind === 'A' ? 8 : 0)
    await expect(page.locator('.scaffold-closure-warning:visible')).toHaveCount(0)
    console.log('BRACE_MS', kind, Math.round(end - begin), Math.round(done - click))
    await page.screenshot({ path: info.outputPath('apply.png') })
    if (!join) {
      const after = await inspectViewport(page)
      expect(after.status).toBe('visible')
      expect(after.features.at(-1)).toBe('cluster-join')
    }
    if (!join) {
      await page.evaluate(async () => {
        await (await import('/src/api/client.js')).undo()
      })
      await expect.poll(visibleWarnings).toBe(0)
      const restored = await inspectViewport(page)
      expect(restored.status).toBe('visible')
      expect(
        await page.evaluate(() => window.__nadocTest.store.getState().currentDesign.cluster_transforms.length)
      ).toBe(2)
    }
    expect(errors).toEqual([])
  })

for (const hc of [false, true])
  for (const kind of ['H', 'A'])
    test('Brace · ' + kind + (hc ? '-HC' : '') + '-history', async ({ page }, info) => {
      test.setTimeout(200000)
      const errors = []
      page.on('pageerror', (e) => errors.push(e.message))
      const ids = await braceSource(page, kind, 2, hc)
      const rows = () =>
        page.evaluate(() =>
          window.__nadocTest.store.getState().currentDesign.feature_log.map(({ id, label, params }) => ({
            id,
            label,
            sites: params?.sites?.map((s) => s.attachment_bp),
            depths: params?.sites?.map((s) => s.corner_depth),
            resolved: params?.solution?.ends?.map((s) => s.corner_depth),
          }))
        )
      const original = await rows()
      await page.locator('#view-tools [data-key="brace"]').click()
      const style = page.locator('#brace-panel [data-style="' + kind + '"]')
      await expect(style).toHaveAttribute('aria-pressed', 'true')
      await style.click()
      await page.screenshot({ path: info.outputPath('styles.png') })
      const choice = page.locator('#brace-choice')
      const [front, back] = hc ? ['hc-6', 'hc-0'] : ['row+', 'row-']
      for (const v of [ids[0], front, ids[1], kind === 'A' ? front : back]) await choice.selectOption(v)
      const action = page.locator('#brace-next')
      const first = page.locator('#brace-bp-0'),
        second = page.locator('#brace-bp-1')
      const label = page.locator('#brace-panel [data-positions] legend')
      await expect(label).toHaveText(kind === 'A' ? 'Offsets from apex' : 'Attachment locations')
      if (kind === 'A') {
        await expect(page.locator('#brace-angle-0')).toBeHidden()
        await expect(first).toHaveValue(hc ? '86' : '84')
        await expect(second).toHaveValue(hc ? '87' : '83')
      } else await expect(page.locator('#brace-angle-0')).toBeVisible()
      await first.fill('80')
      await second.fill('80')
      const ready = () =>
        expect(action)
          .toBeEnabled({ timeout: 30000 })
          .catch(async (e) => {
            throw Error((await page.locator('#brace-status').innerText()) + e.message)
          })
      await ready()
      const validColor = await first.evaluate((el) => getComputedStyle(el).backgroundColor)
      await first.fill('10')
      await expect(first).toHaveAttribute('aria-invalid', 'true')
      await expect(second).toHaveAttribute('aria-invalid', 'false')
      await expect(action).toBeDisabled()
      const tint = await first.evaluate((el) => getComputedStyle(el).backgroundColor)
      expect(tint).not.toBe(validColor)
      await page.screenshot({ path: info.outputPath('invalid-location.png') })
      await first.fill('80')
      await expect(first).toHaveAttribute('aria-invalid', 'false')
      if (kind === 'H') {
        const fixed = page.locator('#brace-slider-0')
        const moving = page.locator('#brace-slider-1')
        await first.fill('24')
        await expect.poll(async () => +(await fixed.getAttribute('min'))).toBeGreaterThan(5)
        await second.fill('136')
        await expect.poll(async () => +(await moving.getAttribute('max'))).toBeLessThan(175)
        expect(+(await fixed.getAttribute('min'))).toBeGreaterThan(+(await moving.getAttribute('min')))
        await page.screenshot({ path: info.outputPath('angle-limits.png') })
        await page.locator('#brace-angle-0').fill('15')
        await expect(first).toHaveAttribute('aria-invalid', 'true')
        await expect(second).toHaveAttribute('aria-invalid', 'false')
        await expect(action).toBeDisabled()
        await page.locator('#brace-angle-0').fill('90')
        await first.fill('80')
        await second.fill('80')
      }
      await ready()
      const depth = [0, 1].map((i) => page.locator('#brace-depth-' + i))
      const step = hc ? 0.5 : 1
      for (const field of depth) {
        await expect(field).toHaveValue('')
        await expect(field).toHaveAttribute('step', String(step))
        await expect(field).toHaveAttribute('min', String(step))
      }
      await depth[0].fill('1')
      await depth[1].fill(String(step))
      await ready()
      const status = page.locator('#brace-status')
      await expect(status).toContainText('Depth 1 / ' + step)
      if (hc) {
        await page.getByRole('button', { name: 'Edit cross-section', exact: true }).click()
        const grid = page.locator('#brace-panel canvas')
        const count = () =>
          page.evaluate(() => window.__nadocTest.scene.getObjectByName('phase-join-drag')?.children[1]?.count)
        await expect.poll(count, { timeout: 12000 }).toBe(4)
        await page.screenshot({ path: info.outputPath('painter.png') })
        const rect = await grid.boundingBox()
        // Lower left cell in the staggered 2 × 2 footprint.
        const dx = Math.sqrt(3) * 1.125,
          dy = 4 * 1.125
        const scale = Math.min(16, rect.width / (dx + 9), rect.height / (dy + 9))
        await grid.click({ position: { x: (rect.width - dx * scale) / 2, y: (rect.height + dy * scale) / 2 } })
        await expect.poll(count).toBe(3)
        await page.locator('#brace-panel [data-restore]').click()
        await expect.poll(count).toBe(4)
        await action.click()
        await ready()
        await expect(status).toContainText('Depth 1 / 0.5')
      }
      await action.click()
      await expect(action).toBeHidden({ timeout: 25000 })
      const record = (await rows()).at(-1)
      const clusters = () => page.evaluate(() =>
        window.__nadocTest.store.getState().currentDesign.cluster_transforms.map(({ id, name }) => ({ id, name }))
      )
      const applied = await clusters()
      expect(applied).toHaveLength(3)
      expect(applied[2].name).toMatch(/^Cluster [1-9]\d*$/)
      expect(applied.slice(0, 2).map(c => c.name)).not.toContain(applied[2].name)
      expect(record.depths).toEqual([1, step])
      expect(record.resolved).toEqual([1, step])
      expect(record.sites).toEqual(kind === 'A' ? [80, 240] : [80, 80])
      await page.locator('.left-tab-btn[data-tab="feature-log"]').click()
      await page.getByTitle('Edit ' + record.label + ' parameters', { exact: true }).click()
      await expect(action).toHaveText('Update Brace')
      await expect(first).toHaveValue('80')
      await expect(second).toHaveValue('80')
      await expect(depth[0]).toHaveValue('1')
      await expect(depth[1]).toHaveValue(String(step))
      await depth[0].fill(String(step))
      await depth[1].clear()
      await first.fill(kind === 'A' ? '82' : '78')
      await second.fill('82')
      await ready()
      await expect(status).toContainText('Depth ' + step + ' / 1')
      expect(
        await page.locator('#brace-panel .join-panel-body').evaluate((b) => b.scrollWidth === b.clientWidth)
      ).toBe(true)
      await page.screenshot({ path: info.outputPath('locations.png') })
      await action.click()
      await expect(action).toBeHidden({ timeout: 25000 })
      const edited = await rows()
      expect(await clusters()).toEqual(applied)
      expect(edited).toEqual([
        ...original,
        { ...record, depths: [step, null], resolved: [step, 1], sites: kind === 'A' ? [78, 242] : [78, 82] },
      ])
      await page.getByTitle('Revert to before ' + record.label, { exact: true }).click()
      await page.getByRole('button', { name: 'Revert', exact: true }).click()
      await expect.poll(rows, { timeout: 20000 }).toEqual(original)
      await page.evaluate(async () => (await import('/src/api/client.js')).undo())
      await expect.poll(rows, { timeout: 20000 }).toEqual(edited)
      await page.getByTitle('Delete this feature', { exact: true }).last().click()
      await expect.poll(rows, { timeout: 20000 }).toEqual(original)
      expect(errors).toEqual([])
    })

test('Brace · honeycomb loop markers and complete scaffold routing', async ({ page, context }, info) => {
  test.setTimeout(220000)
  const ids = await braceSource(page, 'A', 4, true)
  const doc = await page.evaluate(async ids => {
    const api = await import('/src/api/client.js')
    const f = await api.getClusterJoinFaces()
    const body = {
      method: 'brace', expected_design_id: f.design_id, expected_revision: f.revision,
      sites: ids.map((id, i) => ({ cluster_id: id, side_face: 'hc-6', attachment_bp: i ? 240 : 80 })),
      cells: Array.from({ length: 16 }, (_, i) => [Math.floor(i / 4), i % 4]),
    }
    const preview = await api.previewClusterJoin(body)
    if (!preview?.valid) throw Error(JSON.stringify(preview?.errors))
    await api._syncFromDesignResponse(await api.applyClusterJoin({ ...body, preview_token: preview.preview_token }))
    return (await import('/src/shared/doc_id.js')).getDocId()
  }, ids)
  const markers = () => page.evaluate(() => window.__nadocTest.scene.children.filter(
    obj => obj.name === 'strand-loop-warning' && obj.visible).length)
  await expect.poll(markers).toBe(8)
  await expect(page.locator('.scaffold-closure-warning')).toHaveCount(0)
  await page.screenshot({ path: info.outputPath('ring-before.png') })
  const editor = await context.newPage()
  try {
    await editor.addInitScript(() => {
      const draw = CanvasRenderingContext2D.prototype.fillText
      window.drawnWarnings = new Set()
      CanvasRenderingContext2D.prototype.fillText = function (text, x, y, ...rest) {
        if (text === '⚠') window.drawnWarnings.add([x, y].join(','))
        return draw.call(this, text, x, y, ...rest)
      }
    })
    await editor.goto('/cadnano-editor.html?doc=' + encodeURIComponent(doc))
    await expect.poll(() => editor.evaluate(() => window.drawnWarnings.size), { timeout: 25000 }).toBe(8)
    await expect(editor.locator('.scaffold-closure-warning')).toHaveCount(0)
    await editor.screenshot({ path: info.outputPath('ring-path.png') })
  } finally {
    await editor.close()
  }
  await page.evaluate(async () => {
    const api = await import('/src/api/client.js')
    const preview = await api.previewAutoScaffold('seamed')
    await api.autoScaffoldSeamed(preview.confirmation)
  })
  await expect.poll(markers).toBe(0)
  expect(await page.evaluate(() => window.__nadocTest.store.getState().currentDesign.strands
    .filter(s => s.strand_type === 'scaffold').map(s => Boolean(s.circular)))).toEqual([false])
  await page.screenshot({ path: info.outputPath('ring-after.png') })
  await page.evaluate(async () => (await import('/src/api/client.js')).undo())
  await expect.poll(markers).toBe(8)
})

test.describe('Placement', () => {
  test.use({ deviceScaleFactor: 0.35 })
  test('Brace face placement snaps across a wide host and records both ends', async ({ page }) => {
    test.setTimeout(360000)
    page.setDefaultTimeout(45000)
    const ids = await braceSource(page, 'H', 4, false, true)
    await page.evaluate(() => document.querySelector('#menu-tools-brace').click())
    const choice = page.locator('#brace-choice')
    await expect(choice).toBeVisible({ timeout: 45000 })
    await choice.evaluate((select, ids) => {
      for (const v of [ids[0], 'row+', ids[1], 'row-']) {
        select.value = v
        select.dispatchEvent(new Event('change', { bubbles: true }))
      }
    }, ids)
    const map = page.locator('#brace-placement svg')
    const adjust = (i) => page.locator('#brace-panel [data-place="' + i + '"]')
    const lanes = page.locator('#brace-lane option')
    await expect(page.locator('#brace-next')).toBeEnabled({ timeout: 45000 })
    await adjust(0).evaluate(b => b.click())
    await expect(map).toBeVisible({ timeout: 30000 })
    await expect(lanes).toHaveCount(4)
    await map.scrollIntoViewIfNeeded()
    const box = await map.boundingBox()
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2)
    await page.mouse.down()
    await page.mouse.move(box.x - 5, box.y - 5)
    await page.mouse.up()
    await expect(page.locator('#brace-bp-0')).toHaveValue('24')
    await expect(adjust(0)).toContainText('1 layer')
    await adjust(1).evaluate(b => {
      document.querySelector('#brace-panel [data-center="0"]').click()
      b.click()
    })
    await expect(map).toBeVisible({ timeout: 45000 })
    await expect(lanes).toHaveCount(2, { timeout: 30000 })
    await map.press('ArrowRight')
    await expect(page.locator('#brace-bp-1')).toHaveValue('81')
    await expect(page.locator('#brace-next')).toBeEnabled({ timeout: 45000 })
    await page.locator('#brace-next').evaluate(b => b.click())
    await expect(page.locator('#brace-panel')).toBeHidden({ timeout: 45000 })
    const params = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign.feature_log.at(-1).params)
    expect(params.method).toBe('brace')
    expect(params.sites.map(s => [s.attachment_bp, s.lateral_layer])).toEqual([[80,1],[81,0]])
    expect(params).not.toHaveProperty('placement_end')
  })
})

test('Brace · swept span, fixed faces and history', async ({page}, info) => {
  test.setTimeout(340000)
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  const ids = await braceSource(page, 'H', 2)
  const camera = y => page.evaluate(y => window.__nadocTest.applyCameraPoseForTest({
    position: [112,y,30], target: [3,y,28], up: [0,0,1],
  }), y)
  await camera(1024)
  expect((await inspectViewport(page)).status).toBe('out-of-view')
  await camera(24)
  expect((await inspectViewport(page)).status).toBe('visible')
  const click = locator => locator.evaluate(el => el.click())
  await click(page.locator('#view-tools [data-key="brace"]'))
  await expect(page.locator('#brace-choice')).toBeEnabled()
  await page.locator('#brace-choice').evaluate((select, ids) => {
    for (const value of [ids[0], 'row+', ids[1], 'row-']) {
      select.value = value
      select.dispatchEvent(new Event('change', { bubbles: true }))
    }
  }, ids)
  const action = page.locator('#brace-next')
  const root = page.locator('#brace-panel [data-sweep]')
  const modify = root.getByText('Modify sweep path')
  const add = root.getByLabel('Add sweep point')
  const ready = () => expect(action).toBeEnabled({timeout:30000}).catch(async e => {
    throw Error((await page.locator('#brace-status').innerText()) + e.message)
  })
  await ready()
  await page.screenshot({path:info.outputPath('straight.png')})
  await expect(add).toBeHidden()
  await click(modify)
  const y = root.getByLabel('Point Y (nm)')
  await expect(y).toBeDisabled()
  await click(add)
  await y.fill('4')
  await click(root.getByLabel('Control point orientation'))
  await root.getByLabel('Twist (degrees)').fill('12')
  await root.getByLabel('Twist (degrees)').blur()
  await ready()
  await expect(page.locator('#brace-status')).toContainText('Sweep ')
  await page.screenshot({path:info.outputPath('sweep.png')})
  await click(root.getByText('Done',{exact:true}))
  await expect(add).toBeHidden()
  await click(action)
  await expect(action).toBeHidden({timeout:30000})
  const entry = await page.evaluate(()=>window.__nadocTest.store.getState().currentDesign.feature_log.at(-1))
  expect(entry.params.sweep_path[0].xyz[1]).toBe(4)
  expect(entry.params.sweep_path[0].angles[2]).toBe(12)
  expect((await inspectViewport(page)).status).toBe('visible')
  await page.screenshot({path:info.outputPath('applied.png')})
  await click(page.locator('.left-tab-btn[data-tab="feature-log"]'))
  await click(page.getByTitle('Edit '+entry.label+' parameters',{exact:true}))
  await ready()
  await expect(add).toBeHidden()
  await click(modify)
  await expect(y).toHaveValue('4')
  await y.fill('2')
  await click(root.getByText('Discard',{exact:true}))
  await ready()
  await click(modify)
  await expect(y).toHaveValue('4')
  await click(root.getByLabel('Delete point 1'))
  await ready()
  await click(action)
  await expect(action).toBeHidden({timeout:30000})
  expect(await page.evaluate(()=>window.__nadocTest.store.getState().currentDesign.deformations.length)).toBe(0)
  expect(errors).toEqual([])
})

test('Brace · keep both clusters fixed across an automatic sweep', async ({page}, info) => {
  test.setTimeout(180000)
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  const ids = await braceSource(page, 'H', 2)
  const hosts = () => page.evaluate(() => window.__nadocTest.store.getState().currentDesign.cluster_transforms.slice(0,2))
  const before = await hosts()
  await page.locator('#view-tools [data-key="brace"]').click()
  const keep = page.locator('#brace-keep-fixed')
  await expect(keep).not.toBeChecked()
  await keep.check()
  await page.locator('#brace-choice').evaluate((select, ids) => {
    for (const value of [ids[0], 'row+', ids[1], 'row-']) {
      select.value = value
      select.dispatchEvent(new Event('change', { bubbles: true }))
    }
    for (const [i, value] of [48,112].entries()) {
      const input = document.querySelector('#brace-bp-'+i)
      input.value = value
      input.dispatchEvent(new Event('input', { bubbles: true }))
    }
  }, ids)
  const action = page.locator('#brace-next')
  await expect(page.locator('#brace-status')).toContainText('Auto sweep', { timeout:30000 })
  await expect(action).toBeEnabled()
  await expect(page.locator('#brace-length')).toBeHidden()
  await expect(page.locator('#brace-panel [data-sweep] fieldset')).toBeHidden()
  expect(await hosts()).toEqual(before)
  await page.screenshot({path:info.outputPath('fixed-sweep.png')})
  await action.click()
  await expect(action).toBeHidden({timeout:30000})
  expect(await hosts()).toEqual(before)
  const entry = await page.evaluate(() => window.__nadocTest.store.getState().currentDesign.feature_log.at(-1))
  expect(entry.params.keep_clusters_fixed).toBe(true)
  expect(entry.params.solution.sweep.params.points_nm).toHaveLength(2)
  expect(entry.params.solution.moving_transform).toBeUndefined()
  await page.getByTitle('Edit '+entry.label+' parameters',{exact:true}).evaluate(el => el.click())
  await expect(keep).toBeChecked({timeout:30000})
  await expect(page.locator('#brace-status')).toContainText('Auto sweep', { timeout:30000 })
  const click = locator => locator.evaluate(el => el.click())
  const root = page.locator('#brace-panel [data-sweep]')
  await expect(root.locator('fieldset')).toBeHidden()
  await click(root.getByText('Modify sweep path'))
  await click(root.getByLabel('Add sweep point'))
  await click(root.getByText('Done', {exact:true}))
  await expect(action).toBeEnabled({timeout:30000})
  await click(action)
  await expect(action).toBeHidden({timeout:30000})

  const read = () => page.evaluate(id => {
    const design = window.__nadocTest.store.getState().currentDesign
    const row = design.feature_log.find(e => e.id === id)
    return {
      fixed: row?.params.keep_clusters_fixed ?? false,
      points: design.deformations.map(op => op.params.points_nm.length),
      clusters: design.cluster_transforms.length,
    }
  }, entry.id)
  const history = op => page.evaluate(async op => {
    await (await import('/src/api/client.js'))[op]()
  }, op)
  const edited = {fixed:true, points:[3], clusters:3}
  const removed = {fixed:false, points:[], clusters:2}
  expect(await read()).toEqual(edited)
  await history('undo')
  expect(await read()).toEqual({...edited, points:[2]})
  await history('redo')
  expect(await read()).toEqual(edited)
  await click(page.getByTitle('Revert to before '+entry.label, {exact:true}))
  await click(page.getByRole('button', {name:'Revert', exact:true}))
  await expect.poll(read, {timeout:20000}).toEqual(removed)
  await history('undo')
  expect(await read()).toEqual(edited)
  await click(page.getByTitle('Delete this feature', {exact:true}).last())
  await expect.poll(read, {timeout:20000}).toEqual(removed)
  await history('undo')
  expect(await read()).toEqual(edited)
  await history('redo')
  expect(await read()).toEqual(removed)
  expect(await hosts()).toEqual(before)
  expect(errors).toEqual([])
})
