import { it, expect, vi } from 'vitest'
import * as THREE from 'three'
import { createViewportDraw } from './viewport_draw.js'
import { registerDetailMesh } from './detail_draw.js'
import { installBoundedMeshDraws } from './bounded_mesh_draws.js'

function setup(mesh) {
  const scene = new THREE.Scene()
  const camera = new THREE.OrthographicCamera(-2, 2, 2, -2, .1, 50)
  camera.position.z = 10
  scene.add(mesh)
  registerDetailMesh(mesh)
  const drawer = createViewportDraw()
  const renderer = { xr: {}, render: () => {}, renderBufferDirect() {} }
  function draw(fn) {
    renderer.render = () => fn(scene.children[0])
    drawer.draw(renderer, scene, camera)
  }
  draw(first => expect(first).toBe(mesh))
  return { scene, camera, renderer, drawer, draw }
}

function instances() {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(), new THREE.MeshPhongMaterial(), 256)
  const alpha = new THREE.InstancedBufferAttribute(new Float32Array(256), 1)
  mesh.geometry.setAttribute('instanceAlpha', alpha)
  for (let i = 0; i < 256; i++) {
    mesh.setMatrixAt(i, new THREE.Matrix4().makeTranslation(i % 64 < 16 ? 10 : 0, 0, 0))
    mesh.setColorAt(i, new THREE.Color(i, 0, 0))
    alpha.setX(i, i / 256)
  }
  return mesh
}

it('keeps order, color, fade and selection synchronized and restores original pick IDs after errors', () => {
  const mesh = instances()
  const { scene, draw, camera, drawer } = setup(mesh)
  let saved
  draw(proxy => {
    saved = proxy
    expect(proxy.count).toBe(192)
    expect(proxy.instanceColor.getX(48)).toBe(80)
    expect(proxy.geometry.attributes.instanceAlpha.getX(48)).toBe(80 / 256)
  })
  const dispose = vi.spyOn(saved, 'dispose')
  mesh.instanceColor.setX(80, 9)
  mesh.instanceColor.needsUpdate = true
  draw(proxy => {
    expect(proxy).toBe(saved)
    expect(proxy.instanceColor.getX(48)).toBe(9)
  })
  const attr = new THREE.InstancedBufferAttribute(new Float32Array(256), 1)
  attr.setX(80, 1)
  mesh.geometry.setAttribute('instanceSelection', attr)
  draw(proxy => expect(proxy.geometry.attributes.instanceSelection.getX(48)).toBe(1))
  expect(dispose).toHaveBeenCalledOnce()
  camera.position.x = 10
  draw(proxy => expect(proxy.count).toBe(64))
  expect(() => draw(() => { throw Error('render') })).toThrow('render')
  expect(scene.children[0]).toBe(mesh)
  expect(mesh.count).toBe(256)
  expect(mesh.instanceColor.getX(48)).toBe(48)
  camera.position.x = 30
  draw(o => expect(o.visible).toBe(false))
  expect(mesh.visible).toBe(true)
  drawer.dispose()
})

it('handles changing poses, partial intersections, zoom out, and special passes', () => {
  const mesh = instances()
  const { draw, renderer, camera } = setup(mesh)
  draw(proxy => expect(proxy.count).toBe(192))
  mesh.setMatrixAt(0, new THREE.Matrix4().makeTranslation(2.4, 0, 0))
  for (let i = 16; i < 48; i++) mesh.setMatrixAt(i, new THREE.Matrix4().makeTranslation(10, 0, 0))
  mesh.instanceMatrix.needsUpdate = true
  draw(o => expect(o).toBe(mesh))
  draw(proxy => expect(proxy.count).toBe(176))
  renderer.xr.isPresenting = true
  draw(o => expect(o).toBe(mesh))
  renderer.xr.isPresenting = false
  camera.zoom = .1
  camera.updateProjectionMatrix()
  draw(o => expect(o).toBe(mesh))
})

it.each([true, false])('submits ordered surface spans, restoring ranges after exceptions (index=%s)', indexed => {
  const g = new THREE.BufferGeometry()
  const p = new THREE.BufferAttribute(new Float32Array(4800 * 3), 3)
  for (let i = 1200; i < 3600; i++) p.setX(i, 20)
  g.setAttribute('position', p)
  if (indexed) g.setIndex(Array.from({length: p.count}, (_, i) => i))
  const mesh = new THREE.Mesh(g, new THREE.MeshPhongMaterial({ transparent: true, opacity: .5 }))
  const { renderer, draw, scene, camera } = setup(mesh)
  const ranges = []
  renderer.renderBufferDirect = () => {
    ranges.push({ ...g.drawRange })
    if (ranges.length === 2) throw Error('GL')
  }
  installBoundedMeshDraws(renderer)
  const render = () => renderer.renderBufferDirect(camera, scene, g, mesh.material, mesh)
  expect(() => draw(render)).toThrow('GL')
  expect(ranges).toEqual([{ start: 0, count: 1200 }, { start: 3600, count: 1200 }])
  expect(g.drawRange).toEqual({start: 0, count: Infinity})
  render()
  expect(ranges.at(-1).count).toBe(Infinity)
  p.array.fill(0)
  p.needsUpdate = true
  draw(render)
  draw(render)
  expect(ranges.at(-1).count).toBe(Infinity)
})

it.each([true, false])('streams one ordered index for scattered visible triangles (indexed=%s)', indexed => {
  const g = new THREE.BufferGeometry()
  const p = new THREE.BufferAttribute(new Float32Array(4800 * 3), 3)
  for (let i = 0; i < 4800; i++) p.setX(i, i % 48 < 12 ? 0 : 20)
  g.setAttribute('position', p)
  if (indexed) g.setIndex(Array.from({length: p.count}, (_, i) => p.count - 1 - i))
  const mesh = new THREE.Mesh(g, new THREE.MeshPhongMaterial())
  const { draw, drawer, camera } = setup(mesh)
  let surface
  draw(o => {
    surface = o.geometry
    expect(surface.attributes.position).toBe(p)
    expect(surface.drawRange.count).toBe(1200)
    expect(surface.index.getX(12)).toBe(indexed ? 4715 : 48)
  })
  expect(mesh.geometry).toBe(g)
  const disposed = vi.spyOn(surface, 'dispose')
  camera.position.x = 20
  draw(o => expect(o.geometry.drawRange.count).toBe(3600))
  drawer.dispose()
  expect(disposed).toHaveBeenCalledOnce()
  expect(g.attributes.position).toBe(p)
})
