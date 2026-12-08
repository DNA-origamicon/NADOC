import { coloringFallbackMode } from './coloring_modes.js'
import { assemblyRenderSourceKey } from '../api/assembly_instance_design_cache.js'

/** Geometry may be shared only when the color buffers and render family agree. */
export function assemblyDisplaySourceKey(instance) {
  const repr = instance.representation ?? 'full'
  const family = ['full', 'beads', 'cylinders', 'hull-prism'].includes(repr) ? 'cg' : repr
  const color = instance.coloring_mode ?? 'inherit'
  const key = assemblyRenderSourceKey(instance)
  return family === 'cg' && color === 'inherit' ? key : `${key}:display:${JSON.stringify([family, color])}`
}

export function assemblyDisplayColor(entry, globalMode) {
  if (!entry.coloringMode || entry.coloringMode === 'inherit') return globalMode || 'strand'
  const mode = entry.coloringMode
  return coloringFallbackMode(entry.reprKey ?? entry.rep, mode, true) ?? mode
}
