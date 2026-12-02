import { reverseComplement } from '../ui/conjugate_manager_logic.js'

/** Surface strands are never origami targets; occupied targets cannot be reused. */
export function attachmentExclusions(design, nanoparticleId) {
  const strandIds = new Set((design?.nanoparticle_conjugations ?? [])
    .filter(c => c.nanoparticle_id === nanoparticleId)
    .flatMap(c => c.surface_strands.map(r => r.strand_id)))
  const overhangIds = new Set((design?.overhangs ?? [])
    .filter(o => o.auxiliary_endpoint || strandIds.has(o.strand_id)).map(o => o.id))
  for (const c of design?.nanoparticle_conjugations ?? [])
    for (const r of c.surface_strands) if (r.bound_overhang_id) overhangIds.add(r.bound_overhang_id)
  for (const v of design?.nanoparticle_connection_versions ?? [])
    if (v.applied) overhangIds.add(v.overhang_id)
  for (const s of design?.strands ?? [])
    for (const d of s.domains ?? []) if (d.binds_overhang_id) overhangIds.add(d.binds_overhang_id)
  for (const d of design?.duplexes ?? []) if (d.bound)
    for (const end of [d.left, d.right]) if (end?.overhang_id) overhangIds.add(end.overhang_id)
  return { strandIds: [...strandIds], overhangIds: [...overhangIds] }
}

export function excludedAttachmentRef(filters, ref) {
  const excluded = filters?.nanoparticleAttachmentExclusions
  return !!excluded && (ref?.kind === 'overhang' ? excluded.overhangIds.includes(ref.id)
    : ['strand', 'domain', 'base'].includes(ref?.kind) && excluded.strandIds.includes(ref.strandId ?? ref.id))
}

export function excludedAttachmentNucleotide(filters, nuc) {
  return excludedAttachmentRef(filters, { kind: 'strand', id: nuc?.strand_id })
    || excludedAttachmentRef(filters, { kind: 'overhang', id: nuc?.overhang_id })
}

/** Prefer a matching free conjugation; otherwise offer its explicit complement. */
export function attachmentSequenceChoice(design, nanoparticleId, target) {
  const used = new Set((design.nanoparticle_connection_versions ?? []).filter(v => v.applied).map(v => v.strand_id))
  const owners = (design.nanoparticle_conjugations ?? []).filter(c => c.nanoparticle_id === nanoparticleId
    && /^[ACGT]+$/i.test(c.sequence ?? '')
    && c.surface_strands.some(r => !r.bound_overhang_id && !used.has(r.strand_id)))
  const matching = owners.find(c => reverseComplement(c.sequence) === target.sequence?.toUpperCase())
  const owner = matching ?? owners[0]
  if (!owner) throw new Error('No free conjugate strand. Create one in Conjugate Manager first.')
  return { sequence: reverseComplement(owner.sequence), mismatch: !matching }
}
