import { computeGroupHiddenInstanceIds } from './assembly_groups_util.js'

/** Retain the resident assembly buffers during an in-place part edit. */
export function retainAssemblyContext(renderer, root) {
  let context = null
  const setVisible = renderer.setVisible.bind(renderer)
  const rebuild = renderer.rebuild.bind(renderer)
  const originalMaterials = new Map()
  function restoreMaterials() {
    for (const [object, material] of originalMaterials) {
      for (const copy of [].concat(object.material)) copy.dispose()
      object.material = material
    }
    originalMaterials.clear()
  }
  return Object.assign(renderer, {
    contextRoot: root,
    async rebuild(assembly, options) {
      if (context?.assembly === assembly) return
      return rebuild(assembly, options)
    },
    setVisible(value) { setVisible(context ? true : value) },
    beginEditContext(assembly, instanceId, inverse) {
      context = { assembly, instanceId }
      renderer.setActiveInstance(null)
      root.matrixAutoUpdate = false
      root.matrix.copy(inverse); root.matrixWorldNeedsUpdate = true
      renderer.applyGroupVisibilityOverlay([
        ...assembly.instances.filter(i => i.visible === false).map(i => i.id), ...computeGroupHiddenInstanceIds(assembly), instanceId,
      ])
      setVisible(true)
    },
    setContextOpacity(value) {
      root.traverse(object => {
        if (!object.material) return
        if (!originalMaterials.has(object)) {
          originalMaterials.set(object, object.material)
          const copy = material => {
            // Compiled shader diagnostics contain textures and large typed
            // arrays. Material.clone JSON-copies userData; never serialize GPU
            // caches merely to change opacity.
            const source = Object.create(material)
            source.userData = {}
            const cloned = new material.constructor().copy(source)
            cloned.userData = { ...material.userData }
            delete cloned.userData.shader
            // Three's Material.copy deliberately omits custom shader hooks.
            // Shared assemblies need these for source/instance transform textures.
            cloned.onBeforeCompile = material.onBeforeCompile
            cloned.customProgramCacheKey = material.customProgramCacheKey
            return cloned
          }
          object.material = Array.isArray(object.material) ? object.material.map(copy) : copy(object.material)
        }
        for (const material of [].concat(object.material)) {
          material.transparent = true; material.opacity = value; material.depthWrite = false
        }
      })
      root.visible = value > 0
    },
    endEditContext() {
      restoreMaterials()
      root.matrix.identity(); root.matrixWorldNeedsUpdate = true; root.visible = true
      const assembly = context?.assembly
      context = null
      if (assembly) renderer.applyGroupVisibilityOverlay([...assembly.instances.filter(i => i.visible === false).map(i => i.id), ...computeGroupHiddenInstanceIds(assembly)])
      setVisible(true)
    },
  })
}
