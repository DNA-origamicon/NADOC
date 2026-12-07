import { expect, it, vi } from 'vitest'
import { beforeSceneRender } from './before_scene_render.js'

it('updates all subscribers before geometry upload and preserves existing hooks on teardown', () => {
  const order = [], previous = vi.fn(() => order.push('existing'))
  const scene = { onBeforeRender: previous }, camera = {}
  const removeA = beforeSceneRender(scene, (_renderer, _scene, activeCamera) => {
    expect(activeCamera).toBe(camera)
    order.push('dimensions')
  })
  const removeB = beforeSceneRender(scene, () => order.push('strands'))
  scene.onBeforeRender({}, scene, camera)
  order.push('upload')
  expect(order).toEqual(['existing', 'dimensions', 'strands', 'upload'])
  removeA()
  expect(scene.onBeforeRender).not.toBe(previous)
  removeB()
  expect(scene.onBeforeRender).toBe(previous)
})
