/** One sibling refresh at a time; accumulated invalidations retain their scope. */
function merge(a, b) {
  if (!a) return b
  return {
    metadataOnly: a.metadataOnly && b.metadataOnly,
    geometry: a.geometry || b.geometry,
    helices: a.helices === null || b.helices === null ? null : [...new Set([...a.helices, ...b.helices])],
  }
}

export function createDesignRefreshQueue({ getDesign, getGeometry, setReloading }) {
  let pending = null, running = null, disposed = false
  async function drain() {
    setReloading(true)
    try {
      while (pending && !disposed) {
        const request = pending
        pending = null
        const design = await getDesign({ metadataOnly: request.metadataOnly, resetHistory: true })
        if (design === null) throw new Error('Shared part refresh did not complete')
        if (disposed) break
        if (pending) {
          // No geometry request for a design already superseded by a sibling
          // edit. Retain its invalidated helices for the next complete refresh.
          pending = merge(request, pending)
        } else if (request.geometry) {
          const geometry = await getGeometry(request.helices?.length ? request.helices : null)
          if (geometry === null) throw new Error('Shared part geometry refresh did not complete')
        }
      }
    } finally {
      setReloading(false)
      running = null
    }
  }
  return {
    request(data) {
      if (disposed) return Promise.resolve()
      const geometry = data.geometry_unchanged !== true
      const helices = Array.isArray(data.changed_helix_ids) ? data.changed_helix_ids.filter(Boolean) : []
      pending = merge(pending, {
        metadataOnly: !geometry || data.metadata_only === true,
        geometry,
        helices: geometry && !helices.length ? null : helices,
      })
      running ??= drain()
      return running
    },
    dispose() { disposed = true; pending = null },
  }
}
