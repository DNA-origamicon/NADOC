import { it, expect, vi } from 'vitest'
import * as THREE from 'three'
import { retainAssemblyContext } from './assembly_context_scene.js'

it('retains resident buffers and restores materials and placement after editing', async () => {
  const root = new THREE.Group()
  const material = new THREE.MeshBasicMaterial()
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(), material)
  material.userData.shader = { cyclic: material }
  material.onBeforeCompile = vi.fn()
  material.customProgramCacheKey = () => 'resident-shader'
  root.add(mesh)
  const rebuild = vi.fn(), dispose = vi.fn(), overlay = vi.fn()
  const renderer = retainAssemblyContext({ rebuild, dispose, setVisible: vi.fn(), setActiveInstance: vi.fn(), applyGroupVisibilityOverlay: overlay }, root)
  const assembly = { instances: [{ id: 'part' }, { id: 'hidden', visible: false }] }
  renderer.beginEditContext(assembly, 'part', new THREE.Matrix4().makeTranslation(-10,0,0))
  renderer.setContextOpacity(.2)
  await renderer.rebuild(assembly)
  expect(rebuild).not.toHaveBeenCalled()
  expect(dispose).not.toHaveBeenCalled()
  expect(mesh.parent).toBe(root)
  expect(overlay).toHaveBeenCalledWith(['hidden', 'part'])
  expect(mesh.material.opacity).toBe(.2)
  expect(material.opacity).toBe(1)
  expect(mesh.material.userData.shader).toBeUndefined()
  expect(mesh.material.onBeforeCompile).toBe(material.onBeforeCompile)
  expect(mesh.material.customProgramCacheKey()).toBe('resident-shader')
  renderer.endEditContext()
  expect(mesh.material).toBe(material)
  expect(root.matrix.equals(new THREE.Matrix4())).toBe(true)
  expect(overlay).toHaveBeenLastCalledWith(['hidden'])
  mesh.geometry.dispose(); material.dispose()
})
