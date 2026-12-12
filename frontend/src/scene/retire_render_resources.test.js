import { expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { retireAfterReplacementDraw } from './retire_render_resources.js'

it('retains old resources through all replacement draws and preserves existing callbacks', async () => {
  const root = new THREE.Group(), first = new THREE.Mesh(), last = new THREE.Mesh()
  root.add(first, last)
  const dispose = vi.fn(), firstDraw = vi.fn(), lastDraw = vi.fn()
  first.onAfterRender = firstDraw; last.onAfterRender = lastDraw
  const release = retireAfterReplacementDraw(root, dispose)
  expect(dispose).not.toHaveBeenCalled()
  first.onAfterRender('first')
  last.onAfterRender('last')
  expect(dispose).not.toHaveBeenCalled()
  expect(firstDraw).toHaveBeenCalledExactlyOnceWith('first')
  expect(lastDraw).toHaveBeenCalledExactlyOnceWith('last')
  await Promise.resolve()
  expect(dispose).toHaveBeenCalledTimes(1)
  expect(first.onAfterRender).toBe(firstDraw)
  expect(last.onAfterRender).toBe(lastDraw)
  release()
  expect(dispose).toHaveBeenCalledTimes(1)
})

it('cleans up an undrawn replacement immediately on the next edit or teardown', async () => {
  const root = new THREE.Group(), mesh = new THREE.Mesh(), dispose = vi.fn()
  root.add(mesh)
  const original = mesh.onAfterRender
  const release = retireAfterReplacementDraw(root, dispose)
  release()
  mesh.onAfterRender()
  await Promise.resolve()
  expect(dispose).toHaveBeenCalledTimes(1)
  expect(mesh.onAfterRender).toBe(original)
})

it('does not overwrite a later callback owner or retain resources for an empty root', async () => {
  const root = new THREE.Group(), mesh = new THREE.Mesh(), dispose = vi.fn()
  root.add(mesh)
  const release = retireAfterReplacementDraw(root, dispose)
  mesh.onAfterRender()
  const changed = vi.fn()
  mesh.onAfterRender = changed
  release()
  await Promise.resolve()
  expect(dispose).toHaveBeenCalledTimes(1)
  expect(mesh.onAfterRender).toBe(changed)
  const empty = vi.fn()
  retireAfterReplacementDraw(new THREE.Group(), empty)
  expect(empty).toHaveBeenCalledTimes(1)
})
