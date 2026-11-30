import { it, expect } from 'vitest'
import * as T from 'three'
import { tracePreparationKey } from './path_trace_preparation.js'
import {traceSnapshot,traceLights} from './path_trace_snapshot.js'

it('keeps light sampling identities and world targets stable across rebuilds', () => {
  const scene=new T.Scene(),camera=new T.PerspectiveCamera(),parent=new T.Group(),light=new T.DirectionalLight()
  parent.position.x=4;parent.add(light);scene.add(parent,light.target);light.target.position.y=2
  scene.updateMatrixWorld(true)
  const snapshot=traceSnapshot(scene,camera,64),[updated]=traceLights(scene)
  try {
    const initial=snapshot.root.children.find(o=>o.isLight)
    expect(initial.uuid).toBe(light.uuid);expect(updated.uuid).toBe(light.uuid)
    expect(updated.position.toArray()).toEqual([4,1,0]);expect(initial.position.toArray()).toEqual(updated.position.toArray())
    expect(initial.target.position.toArray()).toEqual([0,2,0]);expect(updated.target.position.toArray()).toEqual([0,2,0])
    expect(initial).not.toBe(light);expect(updated).not.toBe(light)
  } finally {snapshot.dispose()}
})

it('strict preparation keys distinguish light changes from camera movement', () => {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(), light = new T.DirectionalLight()
  scene.add(light)
  const options = {scene, camera, settings: {}, viewHeight: 64, ignoreTraceLighting: false}
  const before = tracePreparationKey(options)
  camera.position.x = 4
  expect(tracePreparationKey(options)).toBe(before)
  light.intensity = 3
  expect(tracePreparationKey(options)).not.toBe(before)
})

it('retains preparation across camera/pinned-light motion, invalidating scene and environment edits', () => {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera()
  const mesh = new T.Mesh(new T.BoxGeometry(), new T.MeshStandardMaterial())
  const light = new T.DirectionalLight(), ambient = new T.AmbientLight()
  scene.add(mesh, light, ambient)
  const options = { scene, camera, settings: {}, viewHeight: 100 }, key = () => tracePreparationKey(options)
  let prior = key()
  camera.position.x = 4; light.position.y = 2; light.intensity = 3; scene.environmentRotation.y = 1
  expect(key()).toBe(prior)
  for (const change of [() => mesh.position.x++, () => mesh.material.roughness = .4, () => ambient.intensity++, () => options.settings.studioEnvironmentIntensity = 2,
    () => { mesh.geometry.attributes.position.setX(0, 2); mesh.geometry.attributes.position.needsUpdate = true },
    () => options.camera = new T.OrthographicCamera()]) {
    change(); expect(key()).not.toBe(prior); prior = key()
  }
  mesh.geometry.dispose(); mesh.material.dispose()
})

it('rebuilds view-dependent EM point geometry when the camera moves', () => {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera()
  const points = new T.Points(new T.BufferGeometry(), new T.PointsMaterial())
  points.userData.emSamples = true; scene.add(points)
  const options = { scene, camera, settings: {}, viewHeight: 100 }
  const before = tracePreparationKey(options)
  camera.position.z = 3
  expect(tracePreparationKey(options)).not.toBe(before)
  points.geometry.dispose(); points.material.dispose()
})
