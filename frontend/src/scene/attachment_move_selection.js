import { canonicalSelection } from './selection_model.js'
import { conjugateStrandRefs } from './element_clipboard.js'

/** Auto-selected conjugate strands belong to their rigid owner's move session. */
export function attachmentMoveSelection(state) {
  const { primary, items } = canonicalSelection(state)
  if (!['protein', 'nanoparticle'].includes(primary?.kind)) return null
  const owned = new Set(conjugateStrandRefs(state.currentDesign, [primary]).map(r => r.id))
  return items.every(ref => (ref.kind === primary.kind && ref.id === primary.id)
    || (ref.kind === 'strand' && owned.has(ref.id))) ? primary : null
}
