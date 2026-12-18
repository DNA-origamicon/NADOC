import { it, expect, vi } from 'vitest'
import * as THREE from 'three'
import { createViewportDraw, registerCylinderGroup } from './viewport_draw.js'

function setup() {
  const scene = new THREE.Scene(), group = new THREE.Group()
  registerCylinderGroup(group)
  scene.add(group)
  const geometry = new THREE.CylinderGeometry(1, 1, 1, 8)
  for (let i = 0; i < 35; i++) group.add(new THREE.Mesh(geometry, new THREE.MeshLambertMaterial()))
  const draw = createViewportDraw()
  return { group, meshes: group.children, draw,
    render(fn) { draw.draw({xr:{}, render: () => fn(group.children)}, scene, new THREE.Camera()) } }
}

it('keeps editing objects, preserves triangle counts, refreshes colors and releases superseded buffers', () => {
  const {group, meshes, draw, render} = setup()
  const disposed = vi.fn()
  let buffer
  render(batch => {
    expect(batch).toHaveLength(1)
    buffer = batch[0].geometry
    expect(buffer.index.count).toBe(meshes.length * meshes[0].geometry.index.count)
    buffer.addEventListener('dispose', disposed)
  })
  expect(group.children).toBe(meshes)
  meshes[1].material.color.setRGB(.25,.5,.75)
  render(batch => {
    expect(batch[0].geometry).toBe(buffer)
    const start = meshes[0].geometry.attributes.position.count
    expect(buffer.attributes.color.getX(start)).toBe(.25)
    expect(buffer.attributes.color.getX(start-1)).toBe(1)
  })
  meshes[1].geometry = new THREE.CylinderGeometry()
  render(batch => expect(batch[0].geometry).not.toBe(buffer))
  expect(disposed).toHaveBeenCalledOnce()
  expect(() => render(() => { throw new Error('draw') })).toThrow('draw')
  expect(group.children).toBe(meshes)
  draw.dispose()
})

it.each(['faded','hidden','moved','clipped','hooked'])('uses the original meshes when %s', kind => {
  const { meshes, render, draw } = setup()
  const first = meshes[0]
  if (kind === 'faded') first.material.transparent = true
  if (kind === 'hidden') first.visible = false
  if (kind === 'moved') first.position.x = 42
  if (kind === 'clipped') first.geometry.setDrawRange(1, 3)
  if (kind === 'hooked') first.onAfterRender = vi.fn()
  render(objects => expect(objects).toBe(meshes))
  draw.dispose()
})

it('keeps opaque batch submission order fixed for coplanar caps and releases each material', () => {
  const { group, meshes, render, draw } = setup()
  while (meshes.length < 260) group.add(meshes[0].clone())
  const disposed = vi.fn()
  render(batches => {
    expect(batches.length).toBeGreaterThan(1)
    const ids = batches.map(b => b.material.id)
    expect(ids).toEqual([...new Set(ids)].sort((a,b) => a-b))
    for (const batch of batches) batch.material.addEventListener('dispose', disposed)
  })
  group.visible = false
  render(objects => expect(objects).toBe(meshes))
  expect(disposed).toHaveBeenCalledTimes(3)
  draw.dispose()
})
