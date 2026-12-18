import { parseLineKey, parseEndKey, parseLoopSkipKey } from './element_keys.js'

// Use the actual highlighted elements, including connected strand expansion.
// A continued path row can have several helix IDs for one visible cell.
export function sliceSelection(elements, bases, rows) {
  const ids = new Set()
  function add(id) {
    if (!id || ids.has(id)) return
    for (const member of rows.get(id)?.hids ?? [id]) ids.add(member)
  }
  for (const key of elements) {
    add((parseLineKey(key) ?? parseEndKey(key) ?? parseLoopSkipKey(key))?.helix_id)
  }
  for (const range of bases?.ranges ?? []) add(range.helix_id)
  return ids
}
