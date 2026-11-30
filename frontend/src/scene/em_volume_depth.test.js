import {it, expect, vi} from 'vitest'
import * as T from 'three'
import {acquireVolumeDepth, volumeDepthDiagnostics} from './em_volume_depth.js'

it('shares depth across fields, invalidates camera/geometry, and releases the last owner', () => {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(), size = new T.Vector2(32,32)
  const mesh = new T.Mesh(new T.BoxGeometry(), new T.MeshBasicMaterial()), field = new T.Mesh(new T.BoxGeometry(), new T.MeshBasicMaterial())
  field.userData.emVolume = true; scene.add(mesh, field)
  const renderer = {autoClear: false, getRenderTarget: () => null, getViewport: v => v.set(0,0,32,32), getScissor: v => v.set(0,0,32,32), getScissorTest: () => true,
    setRenderTarget: vi.fn(), setViewport: vi.fn(), setScissor: vi.fn(), setScissorTest: vi.fn(), render: vi.fn(() => expect(field.visible).toBe(false))}
  const a = acquireVolumeDepth(scene, renderer), b = acquireVolumeDepth(scene, renderer)
  const target = a.get(camera,size), dispose = vi.spyOn(target, 'dispose')
  expect(b.get(camera,size)).toBe(target); expect(renderer.render).toHaveBeenCalledTimes(1)
  field.material.opacity = .4; field.position.x = 3
  b.get(camera,size); expect(renderer.render).toHaveBeenCalledTimes(1)
  camera.position.x = 2; camera.updateMatrixWorld(); a.get(camera,size)
  mesh.position.x = 1; mesh.updateMatrixWorld(); b.get(camera,size)
  expect(volumeDepthDiagnostics(scene, renderer)).toEqual({renders:3,references:2})
  expect(field.visible).toBe(true); expect(renderer.autoClear).toBe(false)
  a.release(); a.release(); expect(dispose).not.toHaveBeenCalled()
  b.release(); expect(dispose).toHaveBeenCalledOnce(); expect(volumeDepthDiagnostics(scene,renderer)).toBeNull()
  for(const o of [mesh,field]){o.geometry.dispose();o.material.dispose()}
})
