/** Run display updates before Three.js projects objects and uploads geometry. */
const sceneListeners = new WeakMap()
export function beforeSceneRender(scene, sync) {
  let listeners = sceneListeners.get(scene)
  if (!listeners) {
    const previous = scene.onBeforeRender, callbacks = new Set()
    const hook = function (...args) {
      previous?.apply(this, args)
      for (const callback of callbacks) callback(...args)
    }
    listeners = { previous, hook, callbacks }
    sceneListeners.set(scene, listeners); scene.onBeforeRender = hook
  }
  listeners.callbacks.add(sync)
  return () => {
    listeners.callbacks.delete(sync)
    if (!listeners.callbacks.size) {
      if (scene.onBeforeRender === listeners.hook) scene.onBeforeRender = listeners.previous
      sceneListeners.delete(scene)
    }
  }
}
