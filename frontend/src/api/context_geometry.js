import { assemblyRenderSourceKey } from './assembly_instance_design_cache.js'

/** Reuse only a server-confirmed part revision in its unchanged local frame. */
export function createContextGeometryCache(getContext) {
  let documentId, assemblyId, entries = new Map()
  function eligible(instance) {
    return instance && !(instance.cluster_transform_overrides?.length) &&
      !Object.keys(instance.joint_states ?? {}).length
  }
  return {
    prime(assembly, targetIds, data) {
      entries = new Map()
      documentId = getContext().docId; assemblyId = assembly.id
      if (!data?.nucleotides?.length || data.design?.strands?.some(s => s.is_reference)) return
      const targets = new Set(targetIds)
      for (const instance of assembly.instances ?? []) {
        const published = instance.source?.revision ?? instance.source?.design
        if (targets.has(instance.id) && eligible(instance) && published?.id === data.design?.id) {
          entries.set(assemblyRenderSourceKey(instance), data)
        }
      }
    },
    get(id) {
      const context = getContext()
      if (context.docId !== documentId || context.assembly?.id !== assemblyId) { entries.clear(); return null }
      const instance = context.assembly.instances.find(i => i.id === id)
      return eligible(instance) ? entries.get(assemblyRenderSourceKey(instance)) ?? null : null
    },
  }
}
