import { showConfirm, showChoice } from './primitives/confirm.js'

export const hasFullRevolute = design => (design?.deformations ?? []).some(op =>
  op.id?.startsWith('revolute_') && op.type === 'bend' && op.params?.polymer_circle_count === 1)

export async function confirmRevoluteRadius(adjustments) {
  const changes = adjustments.filter(c => Math.abs(c.previous_radius_nm - c.realized_radius_nm) > 1e-8)
  if (!changes.length) return true
  return showConfirm({
    title: 'Revolute scaffold radius', vr: true,
    message: changes.map(c => `To route this scaffold properly, the radius must be adjusted from ${c.previous_radius_nm.toFixed(3)} nm to ${c.realized_radius_nm.toFixed(3)} nm. Proceed?`).join('\n\n'),
    cancelLabel: 'Cancel', confirmLabel: 'Proceed',
  })
}

export function chooseRevoluteSeam() {
  return showChoice({
    title: 'Revolute seam staples', size: 'sm', vr: true,
    message: 'Add staples to join revolute seam?',
    choices: [{ label: 'No', value: false }, { label: 'Yes', value: true, variant: 'primary' }],
  })
}
