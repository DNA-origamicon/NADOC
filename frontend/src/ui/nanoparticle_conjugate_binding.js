import { reverseComplement } from './conjugate_manager_logic.js'
import { overhangDomainLength } from '../scene/design_queries.js'

export function conjugateTargetLength(design, target) {
  return overhangDomainLength(design, target.id)
    ?? (target.sub_domains?.reduce((sum, domain) => sum + domain.length_bp, 0) || target.sequence?.length || 0)
}

/** Compose recorded editor commands; never substitute a displayed binding flag. */
export async function applyConjugateHandle({ api, store, designId, nanoparticleId, target, spec }) {
  const current = () => {
    const design = store.getState().currentDesign
    if (design?.id !== designId) throw new Error('Design changed. Reopen Conjugate Manager.')
    return design
  }
  if (target) {
    const design = current(), live = design.overhangs?.find(item => item.id === target.id)
    if (!live || live.auxiliary_endpoint) throw new Error('Selected overhang is no longer available.')
    if (conjugateTargetLength(design, live) !== spec.sequence.length)
      throw new Error('Handle length must match the selected overhang.')
    const complement = reverseComplement(spec.sequence)
    if (live.sequence && live.sequence.toUpperCase() !== complement)
      throw new Error('Selected overhang sequence changed. Select it again.')
    if (!live.sequence && !await api.patchOverhang(live.id, { sequence: complement }))
      throw new Error('Could not assign the overhang sequence; conjugation was not created.')
  }
  current()
  const result = await api.putNanoparticleConjugation(nanoparticleId, spec)
  if (!result) throw new Error('Conjugation could not be created.')
  if (target) {
    current()
    if (!result.strand_ids?.[0]) throw new Error('Conjugation returned no strand to attach.')
    if (!await api.attachNanoparticleToOverhang(nanoparticleId, target.id, { strand_id: result.strand_ids[0] }))
      throw new Error('Conjugate was created, but attachment failed. The overhang is not bound.')
  }
  return result
}
