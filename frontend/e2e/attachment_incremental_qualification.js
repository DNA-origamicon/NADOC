import { expect } from '@playwright/test'

export async function captureIncrementalScene(page) {
  await page.evaluate(() => {
    const renderer = window.__nadocTest.getDesignRenderer()
    window.__attachmentIncrementalBefore = {
      controller: renderer.getHelixCtrl(), entries: renderer.getBackboneEntries().map(entry => ({
        entry, buffer: entry.instMesh.instanceMatrix.array,
        matrix: Array.from(entry.instMesh.instanceMatrix.array.slice(entry.id * 16, entry.id * 16 + 16)),
      })),
    }
  })
}

export async function qualifyIncrementalScene(page, request, headers, output) {
  const result = await page.evaluate(async () => {
    const { Matrix4, Vector3 } = await import('/node_modules/three/build/three.module.js')
    const t = window.__nadocTest, renderer = t.getDesignRenderer(), state = t.store.getState()
    const before = window.__attachmentIncrementalBefore, changed = new Set(state.lastPartialChangedHelixIds)
    const active = new Set(renderer.getBackboneEntries()), retained = before.entries.filter(r => !changed.has(r.entry.nuc.helix_id))
    const errors = []
    for (const row of retained) {
      const { entry } = row, array = entry.instMesh.instanceMatrix.array
      if (!active.has(entry) || row.buffer !== array || row.matrix.some((v, i) => v !== array[entry.id * 16 + i]))
        errors.push('retained entry/buffer/matrix changed')
    }
    const retired = before.entries.filter(r => changed.has(r.entry.nuc.helix_id)).map(r => r.entry)
    for (const entry of retired) {
      renderer.setBeadScale(entry, 2) // a stale selection must have no writer
      const matrix = new Matrix4(); entry.instMesh.getMatrixAt(entry.id, matrix)
      if (active.has(entry) || new Vector3().setFromMatrixScale(matrix).length() > 1e-8) errors.push('retired entry resurrected')
    }
    const marks = window.__attachmentRenderMarks ?? []
    const rebuilds = () => marks.filter(m => m.name === 'scene-rebuild-start').length
    const count = rebuilds(), ctrl = renderer.getHelixCtrl(), entries = renderer.getBackboneEntries()
    // Longer than the removed 750 ms consolidation + idle timeout. No authoring,
    // forced draw or geometry refresh occurs while waiting for the idle control.
    await new Promise(resolve => setTimeout(resolve, 3500))
    const delayedRebuilds = rebuilds() - count
    delete window.__attachmentIncrementalBefore
    return { errors: errors.slice(0, 5), errorCount: errors.length, retainedEntries: retained.length, retiredEntries: retired.length,
      controllerRetained: ctrl === before.controller, controllerCount: ctrl.controllerCount(),
      activeEntries: entries.length, entriesRetainedAfterIdle: entries === renderer.getBackboneEntries(), delayedRebuilds }
  })
  expect(result.errors).toEqual([])
  expect(result.controllerRetained).toBe(true)
  expect(result.retainedEntries).toBeGreaterThan(0)
  expect(result.retiredEntries).toBeGreaterThan(0)
  expect(result.controllerCount).toBeGreaterThan(1)
  expect(result.entriesRetainedAfterIdle).toBe(true)
  expect(result.delayedRebuilds).toBe(0)
  const straightResponse = await request.get('http://127.0.0.1:8004/api/design/geometry?apply_deformations=false', { headers })
  expect(straightResponse.ok()).toBe(true)
  const straight = (await straightResponse.json()).nucleotides
  async function audit(expected) {
    return page.evaluate(async expected => {
      const { Matrix4, Quaternion, Vector3 } = await import('/node_modules/three/build/three.module.js')
      const t = window.__nadocTest, renderer = t.getDesignRenderer()
      const key = n => JSON.stringify([n.helix_id, n.bp_index, n.direction, n.copy_k ?? n.copy ?? 0])
      const byKey = new Map(expected.map(n => [key(n), n])), errors = []
      let beads = 0, slabs = 0, maxPosition = 0, maxRotation = 0
      for (const [entries, field] of [[renderer.getBackboneEntries(), 'backbone_position'], [renderer.getSlabEntries(), 'slab_position']]) {
        for (const e of entries) {
          const n = byKey.get(key({ ...e.nuc, copy_k: e._copy ?? 0 }))
          if (!n) { errors.push('unowned entry'); continue }
          const m = new Matrix4(); e.instMesh.getMatrixAt(e.id, m)
          const p = new Vector3(), q = new Quaternion(), scale = new Vector3(); m.decompose(p, q, scale)
          const distance = p.distanceTo(new Vector3(...n[field]))
          const angle = field === 'slab_position' ? q.angleTo(new Quaternion(...n.slab_quaternion)) : 0
          maxPosition = Math.max(maxPosition, distance); maxRotation = Math.max(maxRotation, angle)
          if (distance > 1e-4 || angle > 1e-3) errors.push({ key: key(n), distance, angle })
          if (field === 'slab_position') slabs++; else beads++
        }
      }
      return { beads, slabs, maxPosition, maxRotation, errors: errors.slice(0, 5) }
    }, expected)
  }
  await page.locator('#menu-item-view > button').click()
  await page.locator('#menu-view-deform').click()
  await page.waitForFunction(() => window.__nadocTest.store.getState().deformVisuActive === false)
  await page.keyboard.press('Escape')
  result.straight = await audit(straight)
  expect(result.straight.errors).toEqual([])
  await page.screenshot({ path: output.replace(/\.json$/, '-straight.png') })
  await page.locator('#menu-item-view > button').click()
  await page.locator('#menu-view-deform').click()
  await page.waitForFunction(() => window.__nadocTest.store.getState().deformVisuActive === true)
  await page.keyboard.press('Escape')
  await page.waitForTimeout(700)
  result.deformed = await audit(await page.evaluate(() => window.__nadocTest.store.getState().currentGeometry))
  expect(result.deformed.errors).toEqual([])
  result.picking = await page.evaluate(async () => {
    const t = window.__nadocTest, renderer = t.getDesignRenderer(), changed = new Set(t.store.getState().lastPartialChangedHelixIds)
    const found = { retained: null, replaced: null }, rect = document.querySelector('#canvas').getBoundingClientRect()
    for (const e of renderer.getBackboneEntries()) {
      const kind = changed.has(e.nuc.helix_id) ? 'replaced' : 'retained'
      if (found[kind]) continue
      const p = e.pos.clone().project(t.camera)
      if (Math.abs(p.x) > .95 || Math.abs(p.y) > .95 || Math.abs(p.z) > 1) continue
      const x = rect.left + (p.x + 1) * rect.width / 2, y = rect.top + (1 - p.y) * rect.height / 2
      if (document.elementFromPoint(x, y)?.id !== 'canvas') continue
      const hit = t.pickBeadAt(x, y)
      if (hit?.helix_id === e.nuc.helix_id && hit.bp_index === e.nuc.bp_index && hit.direction === e.nuc.direction)
        found[kind] = { x, y, strandId: hit.strand_id }
      if (found.retained && found.replaced) break
    }
    return found
  })
  expect(result.picking.retained).not.toBeNull()
  expect(result.picking.replaced).not.toBeNull()
  result.selection = await page.evaluate(async picking => {
    const t = window.__nadocTest, renderer = t.getDesignRenderer()
    const previous = t.getCanonicalSelection().items, checks = []
    for (const [kind, point] of Object.entries(picking)) {
      t.selectRefsForTest([{ kind: 'strand', id: point.strandId }])
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
      checks.push({ kind, selected: t.getCanonicalSelection().items.some(r => r.kind === 'strand' && r.id === point.strandId),
        entries: renderer.getBackboneEntries().filter(e => e.nuc.strand_id === point.strandId).length })
    }
    t.selectRefsForTest(previous)
    return checks
  }, result.picking)
  for (const check of result.selection) { expect(check.selected).toBe(true); expect(check.entries).toBeGreaterThan(0) }
  return result
}
