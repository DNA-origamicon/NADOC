/** Scene-owned optical overlays must settle before offline capture, independent of RAF. */
const registrations = new WeakMap()
const cloudInputs = new WeakMap()
export function registerEMCloud(scene, capture) {
  if (!cloudInputs.has(scene)) cloudInputs.set(scene, new Set())
  cloudInputs.get(scene).add(capture)
  return () => cloudInputs.get(scene)?.delete(capture)
}
export async function captureEMCloud(scene) {
  await settleEMExport(scene)
  const inputs = [...(cloudInputs.get(scene) ?? [])].map(capture => capture()).filter(Boolean)
  if (inputs.length > 1 || (hasEMRenderField(scene) && !inputs.length)) throw new Error('This EM display requires a portable simulation dependency before cloud export. Use local export for now.')
  return inputs[0] ?? {em:null, overlay:{}}
}
export function registerEMExport(scene, prepare) {
  if (!registrations.has(scene)) registrations.set(scene, new Set())
  const entries = registrations.get(scene)
  entries.add(prepare)
  return () => entries.delete(prepare)
}
export async function settleEMExport(scene) {
  for (const prepare of registrations.get(scene) ?? []) await prepare()
}

export function hasVisibleEM(scene) {
  let visible = false
  scene?.traverseVisible?.(obj => {
    if (((obj.isPoints && obj.userData.emSamples) || obj.userData.emVolume)
      && obj.geometry?.attributes.position?.count && obj.material?.visible !== false
      && (obj.material?.opacity ?? 1) > 0) visible = true
  })
  return visible
}

/** Preserve apparent dot/glow size across tiled high-resolution exports. */
export function prepareEMExportSize(scene, scale) {
  const saved = new Map()
  scene.traverseVisible(obj => {
    if (!obj.isPoints || !obj.userData.emSamples || saved.has(obj.material)) return
    saved.set(obj.material, obj.material.size)
    obj.material.size *= scale
  })
  return () => { for (const [material, size] of saved) material.size = size }
}

const clearers = new WeakMap()
export function registerEMClear(scene, clear) {
  if(!clearers.has(scene))clearers.set(scene,new Set())
  clearers.get(scene).add(clear)
  return ()=>clearers.get(scene)?.delete(clear)
}
export function clearEMFields(scene) { for(const clear of clearers.get(scene)??[])clear() }
export function hasEMRenderField(scene) {
  let found=false
  scene?.traverseVisible?.(obj=>{if((obj.userData.emSamples||obj.userData.emVolume)&&obj.geometry?.attributes.position?.count&&obj.material?.visible!==false)found=true})
  return found
}
