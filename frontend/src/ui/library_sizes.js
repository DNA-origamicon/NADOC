import { formatBytes } from './format_bytes.js'

export function hasLargeSimulationData(simBytes) {
  return Number(simBytes) > 0.5 * 1024 ** 3
}

export function updateLibrarySize(element, file) {
  const diskBytes = file.disk_bytes ?? file.size_bytes ?? 0
  const simBytes = file.sim_bytes ?? 0
  element.textContent = file.disk_usage_pending ? 'Calculating…' : (diskBytes ? formatBytes(diskBytes) : '')
  element.classList.toggle('lib-row-size-sim', hasLargeSimulationData(simBytes))
  element.title = simBytes > 0
    ? `File ${formatBytes(file.size_bytes ?? 0)} + simulation data ${formatBytes(simBytes)}`
    : (diskBytes ? `File ${formatBytes(diskBytes)}` : '')
}

// Background enrichment must preserve row identity, focus and ordering, even
// with Size selected. Explicit sorting uses the latest values on the next render.
export function updateLibrarySizes(tree, entries) {
  const byPath = new Map(entries.map(entry => [entry.path, entry]))
  for (const row of tree.querySelectorAll('.lib-file-row')) {
    const file = byPath.get(row.dataset.libraryPath)
    if (file) updateLibrarySize(row.querySelector('.lib-row-size'), file)
  }
}
