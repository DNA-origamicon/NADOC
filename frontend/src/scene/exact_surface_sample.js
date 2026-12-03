/** Await a remeshed NAMD sample without publishing stale async results. */
export async function exactSurfaceSample({ api, jobId, from, to, t, neighbors, source,
  params, align, scope, live, apply }) {
  const frames = await api.getOxdnaFramesSurface(jobId, [source(from)], {
    ...params, sample: { to: source(to), t, before: source(neighbors.before), after: source(neighbors.after) },
  }, align, scope)
  if (!live()) return false
  const mesh = frames?.[String(source(from))]
  if (!mesh) throw new Error('Interpolated trajectory surface is unavailable')
  apply(mesh)
  return true
}
