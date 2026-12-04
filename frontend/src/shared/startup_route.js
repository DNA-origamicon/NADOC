/** Direct document links bypass welcome and retain their existing editor boot. */
export function isDirectEditorStart(search) {
  const params = new URLSearchParams(search)
  return ['new', 'open', 'part-instance', 'shared'].some(key => !!params.get(key))
}
