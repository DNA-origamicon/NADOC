import { segmentAxisSamples } from './native_axis_samples.js'

/** Preview and hit-test occupied material using the renderer's native intervals. */
export function joinAxisPaths(axis, helix) {
  if (!axis) return []
  if (!axis.segments || !helix) return [axis.samples?.length > 1 ? axis.samples : [axis.start, axis.end]]
  const seen = new Set(), paths = []
  for (const segment of axis.segments) {
    const points = segmentAxisSamples(helix, segment, segment.samples ?? axis.samples, segment.start, segment.end)
    const key = JSON.stringify(points)
    if (!seen.has(key)) { seen.add(key); paths.push(points) }
  }
  return paths
}
