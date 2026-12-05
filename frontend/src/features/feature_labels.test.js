import { expect, it } from 'vitest'
import { featureLabels } from './feature_labels.js'

it('names Revolute independently from Extrude and numbers its occurrences', () => {
  expect(featureLabels([{ op_kind: 'revolute' }, { op_kind: 'extrude-segment' }, { op_kind: 'revolute' }]))
    .toEqual(['F1: Revolute 1', 'F2: Extrude 1', 'F3: Revolute 2'])
})

it('labels recorded gear updates and resolution in the gear family', () => {
  expect(featureLabels([
    { op_kind: 'assembly-create-gear' }, { op_kind: 'assembly-patch-gear' },
    { op_kind: 'assembly-resolve-gear' }, { op_kind: 'assembly-delete-gear' },
  ])).toEqual(['F1: Gear 1', 'F2: Gear 2', 'F3: Gear 3', 'F4: Gear 4'])
})

it('names Corners and refreshes generated parameter text after an edit', () => {
  expect(featureLabels([{ op_kind: 'corner', label: 'Corner: 90° at 84 bp', params: { angle_deg: 75, position_bp: 91 } },
    { op_kind: 'corner', label: 'Upper corner' }])).toEqual(['F1: Corner 1 [Corner: 75° at 91 bp]', 'F2: Corner 2 [Upper corner]'])
})

it('names recorded diagnostic stages by their actual operations', () => {
  expect(featureLabels([
    { op_kind: 'diagnostic-process', params: { action: 'assembly-add' }, label: 'Logged source' },
    { op_kind: 'diagnostic-process', params: { action: 'assembly-polymerize' }, label: 'Three repeats' },
    { op_kind: 'diagnostic-process', params: { action: 'assembly-flatten' }, label: 'No simulation' },
    { op_kind: 'diagnostic-process', params: { action: 'terminal-candidate' }, label: 'Isolated candidate' },
  ])).toEqual(['F1: Add Part 1 [Logged source]', 'F2: Polymerize Origami 1 [Three repeats]',
    'F3: Prepare NAMD 1 [No simulation]', 'F4: Molecular Placement Audit 1 [Isolated candidate]'])
})

it('numbers tools independently of history positions and keeps user elaboration', () => {
  expect(featureLabels([
    { feature_type: 'snapshot', op_kind: 'bundle-create', label: 'Two helices' },
    { feature_type: 'snapshot', op_kind: 'nucleotide-transform', label: 'Move selected base' },
    { feature_type: 'snapshot', op_kind: 'extrude-continuation', label: 'Extend 8 bp', suppressed: true },
    { feature_type: 'snapshot', op_kind: 'nucleotide-transform-delete', label: 'Reset base pose' },
  ])).toEqual(['F1: Extrude 1 [Two helices]', 'F2: Move/Rotate 1 [Move selected base]',
    'F3: Extrude 2 [Extend 8 bp]', 'F4: Move/Rotate 2 [Reset base pose]'])
})
it('covers delta, grouped routing, and assembly entries without leaking recipe identifiers', () => {
  expect(featureLabels([
    { feature_type: 'deformation', op_snapshot: { type: 'bend' } },
    { feature_type: 'cluster_op' },
    { feature_type: 'snapshot', op_kind: 'assembly-transform-instance' },
    { feature_type: 'snapshot', op_kind: 'future-internal-kind', label: 'Useful explanation' },
  ])).toEqual(['F1: Bend 1', 'F2: Move/Rotate 1', 'F3: Move/Rotate 2', 'F4: Feature 1 [Useful explanation]'])
  expect(featureLabels([{ feature_type: 'minor', op_subtype: 'nick', label: 'nick' }], 'F2-'))
    .toEqual(['F2-1: Nick 1'])
})
it('recomputes numbering after reorder without changing stored elaboration', () => {
  const log = [{ op_kind: 'bundle-create', label: 'Initial' }, { op_kind: 'extrude-segment', label: 'Other' }]
  expect(featureLabels(log.toReversed())).toEqual(['F1: Extrude 1 [Other]', 'F2: Extrude 2 [Initial]'])
  expect(log[0].label).toBe('Initial')
})

it('labels recorded folding assignments separately from moves', () => {
  expect(featureLabels([{ feature_type: 'cluster_op', source: 'folding-order' },
    { feature_type: 'cluster_op' }])).toEqual(['F1: Folding Order 1', 'F2: Move/Rotate 1'])
})

it('labels cluster renames without implying a placement change', () => {
  expect(featureLabels([{ feature_type: 'cluster_op', source: 'rename' },
    { feature_type: 'cluster_op' }])).toEqual(['F1: Rename Cluster 1', 'F2: Move/Rotate 1'])
})

it('labels recorded joint edits and mate refreshes in their tool families', () => {
  expect(featureLabels([
    { op_kind: 'assembly-add-joint' }, { op_kind: 'assembly-patch-joint' },
    { op_kind: 'assembly-create-mate' }, { op_kind: 'assembly-refresh-mate' },
  ])).toEqual(['F1: Joint 1', 'F2: Joint 2', 'F3: Mate 1', 'F4: Mate 2'])
})

it('labels recorded belt patches in the belt family', () => {
  expect(featureLabels([{ op_kind: 'assembly-create-belt' }, { op_kind: 'assembly-patch-belt' }]))
    .toEqual(['F1: Belt 1', 'F2: Belt 2'])
})


it('labels assembly source revision replacement', () => {
  expect(featureLabels([{ op_kind: 'assembly-replace-instance-source' }])).toEqual(['F1: Source Revision 1'])
})

it('labels instance properties and kinematic propagation', () => {
  expect(featureLabels([{ op_kind: 'assembly-patch-instance' }, { op_kind: 'assembly-propagate-fk' }]))
    .toEqual(['F1: Instance 1', 'F2: Move/Rotate 1'])
})


it('shows the edited Revolute radius and angle in its default label', () => {
  expect(featureLabels([{ op_kind: 'revolute', label: 'Revolute: 20 nm · 360°', params: { radius_nm: 19, degrees: 180 } }]))
    .toEqual(['F1: Revolute 1 [Revolute: 19 nm · 180°]'])
})
