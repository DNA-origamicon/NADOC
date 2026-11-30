import * as THREE from 'three'
import {volumeViewKey} from './em_volume_cache.js'

const scenes = new WeakMap()
/** One depth image per scene/renderer, shared by all Smooth EM fields. */
export function acquireVolumeDepth(scene, renderer) {
  let renderers = scenes.get(scene)
  if (!renderers) scenes.set(scene, renderers = new WeakMap())
  let entry = renderers.get(renderer)
  if (!entry) {
    entry = { refs: 0, key: null, renders: 0,
      target: new THREE.WebGLRenderTarget(1, 1, {depthTexture: new THREE.DepthTexture(1, 1)}) }
    renderers.set(renderer, entry)
  }
  entry.refs++
  let released = false
  return {
    get(camera, size) {
      const key = volumeViewKey(scene, camera, size, {version: 0}, renderer)
      if (entry.key === key) return entry.target
      const hidden = [], target = renderer.getRenderTarget(), background = scene.background
      const autoClear = renderer.autoClear, viewport = renderer.getViewport(new THREE.Vector4())
      const scissor = renderer.getScissor(new THREE.Vector4()), scissorTest = renderer.getScissorTest()
      scene.traverseVisible(o => { if (o.userData.emVolume) { hidden.push(o); o.visible = false } })
      try {
        if (entry.target.width !== size.x || entry.target.height !== size.y) entry.target.setSize(size.x, size.y)
        scene.background = null; renderer.autoClear = true
        renderer.setRenderTarget(entry.target); renderer.setScissorTest(false)
        renderer.render(scene, camera)
        entry.key = key; entry.renders++
        return entry.target
      } finally {
        hidden.forEach(o => o.visible = true); scene.background = background; renderer.autoClear = autoClear
        renderer.setRenderTarget(target); renderer.setViewport(viewport); renderer.setScissor(scissor); renderer.setScissorTest(scissorTest)
      }
    },
    release() {
      if (released) return
      released = true
      if (--entry.refs === 0) { entry.target.dispose(); renderers.delete(renderer) }
    },
  }
}

export function volumeDepthDiagnostics(scene, renderer) {
  const entry = scenes.get(scene)?.get(renderer)
  return entry ? { renders: entry.renders, references: entry.refs } : null
}
