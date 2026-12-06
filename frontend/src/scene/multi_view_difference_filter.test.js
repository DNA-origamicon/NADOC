import { expect, it } from 'vitest'
import * as THREE from 'three'
import { prepareDifferenceFilter, differenceSiteKey } from './multi_view_difference_filter.js'
const scene = points => Object.assign(new THREE.Scene(), { comparisonGeometry: { points: new Map(points), edges: new Map() } })

it('filters small ripples, reuses GPU geometry and leaves additions/removals visible', async () => {
  const scenes = [scene([['ripple', [0, 0, 0]], ['bend', [2, 0, 0]], ['removed', [4, 0, 0]]]), scene([['ripple', [.01, 0, 0]], ['bend', [4, 0, 0]], ['added', [8, 0, 0]]])]
  const filter = await prepareDifferenceFilter(scenes)
  expect(filter.maxDistance).toBe(2)
  expect(await filter.apply(.001)).toContain('2 moved, 2 one-sided')
  const geometry = scenes[0].children[0].children[0].geometry
  const shader = { uniforms: {}, vertexShader: '#include <begin_vertex>', fragmentShader: 'void main() {' }
  scenes[0].children[0].children[0].material.onBeforeCompile(shader)
  expect(await filter.apply(.1)).toContain('1 moved, 2 one-sided')
  expect(shader.uniforms.differenceLimit.value).toBeCloseTo(.1)
  expect(scenes[0].children[0].children[0].geometry).toBe(geometry)
  expect(await filter.apply(2)).toContain('0 moved, 2 one-sided')
  filter.dispose(); expect(scenes.every(s => !s.children.length)).toBe(true)
})
it('yields during large comparisons and cancels without attaching partial overlays', async () => {
  const points = Array.from({ length: 50000 }, (_, i) => [String(i), [i, 0, 0]])
  const scenes = [scene(points), scene(points.map(([id, p]) => [id, [p[0] + 1, 0, 0]]))]
  const controller = new AbortController()
  const pending = prepareDifferenceFilter(scenes, controller.signal)
  setTimeout(() => controller.abort(), 0)
  await expect(pending).rejects.toMatchObject({ name: 'AbortError' })
  expect(scenes.every(s => !s.children.length)).toBe(true)
})
it('cancels a threshold update without publishing obsolete counts or uniforms', async () => {
  const scenes = [scene([['p', [0, 0, 0]]]), scene([['p', [1, 0, 0]]])]
  const filter = await prepareDifferenceFilter(scenes)
  await filter.apply(.001)
  const controller = new AbortController(); controller.abort()
  await expect(filter.apply(.5, controller.signal)).rejects.toMatchObject({ name: 'AbortError' })
  expect(await filter.apply(2)).toContain('0 moved')
  filter.dispose()
})

it('draws one maximum-displacement marker per nucleotide without losing atomic counts', async () => {
  expect(differenceSiteKey('part/a/h:1:FORWARD/P')).toBe(differenceSiteKey('part/n/h:1:FORWARD/backbone_position'))
  const keys = ['part/a/h:1:FORWARD/P', 'part/a/h:1:FORWARD/O', 'part/n/h:1:FORWARD/base_position']
  const scenes = [scene(keys.map(k => [k, [0, 0, 0]])), scene(keys.map((k, i) => [k, [i + 1, 0, 0]]))]
  const filter = await prepareDifferenceFilter(scenes)
  expect(await filter.apply(.1)).toContain('3 moved')
  const marker = scenes[0].children[0].children[0]
  expect(marker.geometry.getAttribute('position').count).toBe(1)
  expect(marker.geometry.getAttribute('differenceDistance').getX(0)).toBe(3)
  expect(await filter.apply(2)).toContain('1 moved')
  filter.dispose()
})
it('counts exact thresholds across multiple sorted blocks of unsorted displacements', async () => {
  const values = Array.from({ length: 20000 }, (_, i) => [String(i), [(i * 17 % 1000) / 1000, 0, 0]])
  const scenes = [scene(values.map(([key]) => [key, [0, 0, 0]])), scene(values)]
  const filter = await prepareDifferenceFilter(scenes)
  expect(await filter.apply(.5)).toContain('9980 moved')
  expect(await filter.apply(1)).toContain('0 moved')
  filter.dispose()
})
