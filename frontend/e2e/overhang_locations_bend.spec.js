import { test, expect } from '@playwright/test'
import { withHistoryFixture } from './helpers/deformation_history.js'

// Run with NADOC_HISTORY_E2E_GREP="overhang location arrows" via
// scripts/validation_guard.sh .venv/bin/python scripts/run_deformation_history_e2e.py.
// Isolated history launcher owns all workspace, cache, and browser output and
// removes it in finally; withHistoryFixture closes the document even on failure.
test('overhang location arrows follow a bent helix in the viewer', async ({ page, request }) => {
  await withHistoryFixture({ page, request }, 'bend', async () => {
    await page.evaluate(() => {
      const store = window.__nadocTest.store
      store.setState({ toolFilters: { ...store.getState().toolFilters, overhangLocations: true } })
    })
    await page.waitForFunction(() => window.__nadocTest.scene.getObjectByName('overhang-locations')?.children.length > 0)
    const result = await page.evaluate(async () => {
      const THREE = await import('/node_modules/three/build/three.module.js')
      const { scene, store } = window.__nadocTest
      const geometry = store.getState().currentGeometry
      const arrows = scene.getObjectByName('overhang-locations').children
      return arrows.map(arrow => {
        const nuc = geometry.reduce((best, n) => {
          const d = arrow.position.distanceToSquared(new THREE.Vector3(...n.backbone_position))
          return !best || d < best.d ? { n, d } : best
        }, null).n
        const tangent = new THREE.Vector3(...nuc.axis_tangent)
        return { dot: new THREE.Vector3(0, 1, 0).applyQuaternion(arrow.quaternion).dot(tangent), tilt: Math.hypot(tangent.x, tangent.y) }
      })
    })
    expect(result.some(r => r.tilt > 0.1)).toBe(true)
    expect(Math.max(...result.map(r => Math.abs(r.dot)))).toBeLessThan(1e-6)
    const point = await page.evaluate(async () => {
      const THREE = await import('/node_modules/three/build/three.module.js')
      const { scene, camera } = window.__nadocTest
      const arrow = scene.getObjectByName('overhang-locations').children[0]
      const center = arrow.localToWorld(new THREE.Vector3(0, 1.1, 0))
      window.__nadocTest.applyCameraPoseForTest({ target: center.toArray(),
        position: center.clone().add(new THREE.Vector3(10, -15, 20)).toArray(), up: [0, 0, 1] })
      camera.updateMatrixWorld()
      const projected = center.project(camera)
      const rect = document.querySelector('#canvas').getBoundingClientRect()
      return { x: rect.left + (projected.x + 1) * rect.width / 2 + 8,
        y: rect.top + (1 - projected.y) * rect.height / 2 }
    })
    await page.mouse.move(point.x, point.y)
    await expect.poll(() => page.evaluate(() => window.__nadocTest.scene
      .getObjectByName('overhang-locations').children.filter(a => a.cone.material.color.getHex() === 0xffe066).length)).toBe(1)
    await page.mouse.click(point.x, point.y, { button: 'right' })
    await expect(page.locator('#overhang-length-dialog')).toBeVisible()
    await page.keyboard.press('Escape')

  })
})
