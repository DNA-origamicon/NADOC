/** The app facade exists before asynchronous document opening has finished. */
export async function prepareVideoView(spec, {
  getLoad, getDesign, setRepresentation, settleGeometry, setColoring, selected,
  timeout = 180000, now = () => performance.now(),
  delay = () => new Promise(resolve => setTimeout(resolve, 25)),
}) {
  const start = now()
  while (true) {
    const load = getLoad()
    if (load?.status && load.status !== 'Completed') throw new Error(`Video document load ${load.status.toLowerCase()}`)
    if (load?.ready && getDesign()?.id === spec.document.id) break
    if (now() - start > timeout) throw new Error('Video document did not finish loading')
    await delay()
  }
  setColoring(spec.coloring_mode ?? 'strand')
  const representation = spec.representation ?? 'full'
  if (await setRepresentation(representation) === false) throw new Error(`Video representation ${representation} was cancelled`)
  await settleGeometry()
  if (!selected(representation)) throw new Error(`Video representation ${representation} is not active; export stopped`)
}

export function videoRepresentationSelected(representation, doc = document) {
  const ids = { full: 'detail-full', beads: 'detail-beads', cylinders: 'detail-cylinders',
    vdw: 'atomistic-vdw', ballstick: 'atomistic-ballstick', stick: 'atomistic-stick',
    surface: 'surface', 'surface-detail': 'surface-detail', 'hull-prism': 'hull-prism' }
  return !!doc.getElementById(`menu-view-${ids[representation]}`)?.classList.contains('is-checked')
}
