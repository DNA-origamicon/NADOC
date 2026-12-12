/** Keep compiled resources alive until the replacement has drawn once.
 * The returned release also handles replacement-before-draw and teardown.
 */
export function retireAfterReplacementDraw(root, dispose) {
  let active = true, queued = false
  const hooks = []
  const release = () => {
    if (!active) return
    active = false
    for (const [object, previous, installed] of hooks) {
      if (object.onAfterRender === installed) object.onAfterRender = previous
    }
    hooks.length = 0
    dispose()
  }
  root.traverse(object => {
    if (!object.isMesh && !object.isLine && !object.isPoints && !object.isSprite) return
    const previous = object.onAfterRender
    const installed = function (...args) {
      try { return previous?.apply(this, args) }
      finally {
        if (active && !queued) {
          queued = true
          // The whole synchronous draw, including later material acquisition,
          // finishes before this cleanup. No extra frame or timer is required.
          queueMicrotask(release)
        }
      }
    }
    object.onAfterRender = installed
    hooks.push([object, previous, installed])
  })
  if (!hooks.length) release()
  return release
}
