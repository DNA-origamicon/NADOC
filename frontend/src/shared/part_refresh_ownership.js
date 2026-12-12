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
