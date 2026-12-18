/** Coalesce server invalidations with an operation's checked publication read. */
const owners = new Map()
const key = (doc, design) => JSON.stringify([doc ?? '__default__', design])

export function holdPartRefresh(doc, design) {
  const identity = key(doc, design)
  let resolve
  const done = new Promise(r => { resolve = r })
  const pending = owners.get(identity) ?? new Set()
  owners.set(identity, pending); pending.add(done)
  return () => {
    pending.delete(done)
    if (!pending.size) owners.delete(identity)
    resolve()
  }
}

export async function waitForPartRefresh(doc, design) {
  const pending = owners.get(key(doc, design))
  if (pending) await Promise.all([...pending])
}

// An SSE commit can precede even the first byte of a geometry response.
// Keep the originating tab's fetch and publication under one ownership hold.
// Unconsumed responses (previews, custom callers) release on the next task.
const publications = new WeakMap()
export function beginPartPublication(doc, design) {
  const finish = holdPartRefresh(doc, design)
  return response => {
    if (!response?.design) return finish()
    const timer = setTimeout(() => {
      publications.delete(response)
      finish()
    }, 0)
    publications.set(response, () => {
      clearTimeout(timer)
      publications.delete(response)
      return finish
    })
  }
}

export function takePartPublication(response) {
  return publications.get(response)?.()
}
