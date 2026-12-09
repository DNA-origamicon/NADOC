/** Keep a drilled Base selection at Base granularity for a modifier gesture. */
export function createModifierBaseDrill(getLevel, getItems) {
  let held = false
  function reset() { held = false }
  function level(event) {
    const fixed = getLevel(), items = getItems() ?? []
    if (fixed !== 'default' || event.altKey || !(event.ctrlKey || event.metaKey || event.shiftKey)) {
      reset()
      return fixed
    }
    if (items.length) held = items.every(ref => ref.kind === 'base')
    return held ? 'base' : fixed
  }
  return { level, reset }
}
