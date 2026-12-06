/** Reattach the exact resident prefix; no history is discarded or synthesized. */
export function mergeContextReturn(resident, delta) {
  if (!resident || resident.id !== delta.assembly?.id ||
      (resident.feature_log?.length ?? 0) !== delta.history_base_count) {
    throw new Error('Assembly history changed during context editing; reopen the assembly.')
  }
  return { ...delta, assembly: { ...delta.assembly,
    feature_log: [...(resident.feature_log ?? []), ...delta.assembly.feature_log],
  } }
}
