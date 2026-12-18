/** History replay is server-side work. Keep the existing scene interactive;
 * revision checks still reject a result superseded by a later edit.
 */
export function quietHistoryRequest(method, path) {
  if (method === 'GET') return false
  return (method === 'POST' && /^\/design\/assign-(?:scaffold-sequence|staple-sequences|unpaired-t)(?:\?|$)/.test(path))
    || /^\/(?:design|assembly)\/features(?:\/|$)/.test(path)
    || /^\/(?:design|assembly)\/(?:undo|redo)(?:\?|$)/.test(path)
}
