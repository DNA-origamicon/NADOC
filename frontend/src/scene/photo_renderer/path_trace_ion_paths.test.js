import { it, expect } from 'vitest'
import * as T from 'three'
import { initMdIonPaths } from '../md_ion_paths.js'
import { swapToFlatMaterials } from '../photo_mode.js'
import { traceSnapshot, traceSnapshotAsync } from './path_trace_snapshot.js'
import { tracePreparationKey } from './path_trace_preparation.js'
import { nativeTracePayload } from './path_trace_native_payload.js'
import { ionPathTraceVertices, ionPathTraceTriangles } from './path_trace_ion_paths.js'
import { FigurePass } from './figure_pass.js'
import { isShadowExcluded } from './shadow_bounds.js'

function fixture() {
  const scene = new T.Scene(), camera = new T.OrthographicCamera(-5, 5, 5, -5, .1, 100)
  camera.position.z = 10; camera.updateMatrixWorld()
  const overlay = initMdIonPaths(scene)
  overlay.setData({ paths: [{ ion_serial: 1, crossing_frame: 1, direction: 1, species: 'NA',
    start_frame: 0, positions: [0, 0, 0, 0, 1, 0, 1, 2, 0] }], pore: { radius_nm: 1, normal: [0, 0, 1] } })
  const line = scene.getObjectByName('ionPaths-NA')
  return { scene, camera, overlay, line }
}

it('retains the wide-line shader in Lighting & Appearance and bakes all selected segments as lit geometry', () => {
  const { scene, camera, overlay, line } = fixture(), original = line.material
  const swap = swapToFlatMaterials(scene)
  expect(line.material).toBe(original)
  line.parent.matrix.makeTranslation(3, 0, 0)
  const snapshot = traceSnapshot(scene, camera, 100)
  try {
    const mesh = snapshot.root.children.find(o => o.userData.ionPath)
    expect(mesh.geometry.attributes.position.count).toBe(2 * ionPathTraceVertices)
    expect(mesh.geometry.index.count).toBe(2 * ionPathTraceTriangles * 3)
    expect(mesh.material.isMeshStandardMaterial).toBe(true)
    expect(mesh.material.vertexColors).toBe(true)
    expect(mesh.material.emissiveIntensity).toBe(.15)
    expect(mesh.material.emissiveMap.image.data.slice(0, 4)).toEqual(mesh.geometry.attributes.color.array.slice(0, 4))
    mesh.geometry.computeBoundingBox()
    expect(mesh.geometry.boundingBox.min.x).toBeCloseTo(2.9)
    expect(mesh.geometry.boundingBox.max.x).toBeCloseTo(4.1)
    const colors = line.geometry.attributes.instanceColorStart
    expect(mesh.geometry.attributes.color.getX(0)).toBeCloseTo(colors.getX(0))
    const environment = new T.DataTexture(new Float32Array([1, 1, 1, 1]), 1, 1, T.RGBAFormat, T.FloatType)
    const payload = nativeTracePayload(snapshot, environment, scene, {})
    expect(payload.meshes.some(m => m.index.byteLength === mesh.geometry.index.array.byteLength)).toBe(true)
    const traced = payload.meshes.find(m => m.index.byteLength === mesh.geometry.index.array.byteLength)
    expect(traced.materials[0].emission).toEqual([.15, .15, .15])
    expect(traced.materials[0].palette).not.toBeNull()
    environment.dispose()
  } finally { snapshot.dispose(); swap.restore(); overlay.dispose() }
  expect(line.material).toBe(original)
})

it('honors percentage, mode, width, time colors and camera-dependent preparation', async () => {
  const { scene, camera, overlay, line } = fixture()
  const options = { scene, camera, viewHeight: 100, settings: {} }, key = () => tracePreparationKey(options)
  let before = key()
  overlay.setWidth(6); expect(key()).not.toBe(before)
  const snapshot = traceSnapshot(scene, camera, 100)
  const mesh = snapshot.root.children.find(o => o.userData.ionPath)
  mesh.geometry.computeBoundingBox(); expect(mesh.geometry.boundingBox.min.x).toBeCloseTo(-.3)
  snapshot.dispose()
  before = key(); camera.zoom = 2; camera.updateProjectionMatrix(); expect(key()).not.toBe(before)
  before = key(); overlay.setPathColorMode('time', { lo: 0, hi: 2 }); expect(key()).not.toBe(before)
  const colored = await traceSnapshotAsync(scene, camera, 100)
  const output = colored.root.children.find(o => o.userData.ionPath).geometry.attributes.color
  expect(output.array.some((v, i) => i % 4 === 0 && v !== output.getX(0))).toBe(true)
  colored.dispose()
  const source = line.geometry.attributes.instanceStart.array.slice()
  for (const hide of [() => overlay.setPercentage(0), () => { overlay.setPercentage(100); overlay.setMode('vector-field') }]) {
    hide()
    const hidden = traceSnapshot(scene, camera, 100)
    expect(hidden.root.children.some(o => o.userData.ionPath)).toBe(false)
    hidden.dispose()
  }
  expect(line.geometry.attributes.instanceStart.array).toEqual(source)
  overlay.dispose()
})

it('checks device limits before allocating path geometry and leaves the original intact', () => {
  const { scene, camera, overlay, line } = fixture()
  expect(() => traceSnapshot(scene, camera, 100, { maxTextureSize: 1 })).toThrow(/device reports/)
  expect(line.geometry.instanceCount).toBe(2)
  overlay.dispose()
})

it('keeps the shader-only lines out of raster mesh depth/shadow overrides', () => {
  const { scene, camera, overlay, line } = fixture()
  const pass = new FigurePass(scene, camera)
  expect(isShadowExcluded(line)).toBe(true)
  pass._hideNonSurfaces(); expect(line.visible).toBe(false)
  pass._restoreHidden(); expect(line.visible).toBe(true)
  pass.dispose(); overlay.dispose()
})

it('preserves screen thickness with perspective distance and orthographic zoom', () => {
  const { scene, camera, overlay } = fixture()
  const radius = view => {
    const snapshot = traceSnapshot(scene, view, 100)
    try {
      const geometry = snapshot.root.children.find(o => o.userData.ionPath).geometry
      geometry.computeBoundingBox()
      return -geometry.boundingBox.min.x
    } finally { snapshot.dispose() }
  }
  expect(radius(camera)).toBeCloseTo(.1)
  camera.zoom = 2; camera.updateProjectionMatrix()
  expect(radius(camera)).toBeCloseTo(.05)
  const perspective = new T.PerspectiveCamera(60, 1, .1, 100)
  perspective.position.z = 10
  const near = radius(perspective)
  perspective.position.z = 20
  expect(radius(perspective)).toBeCloseTo(near * 2)
  overlay.dispose()
})
