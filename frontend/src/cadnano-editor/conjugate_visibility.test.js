import { expect, it } from 'vitest'
import { editorViewDesign, fullHelixOrder } from './conjugate_visibility.js'

it('hides conjugates while preserving host, shared and empty rows and their numbering', () => {
  const strand = (id, ...rows) => ({ id, domains: rows.map(helix_id => ({ helix_id })) })
  const design = {
    helices: ['np', 'host', 'binder', 'empty'].map(id => ({ id })),
    strands: [strand('surface', 'np', 'host'), strand('protein', 'binder'),
      strand('biotin', 'host'), strand('overhang', 'host')],
    nanoparticle_conjugations: [{ nanoparticle_id: 'n', surface_strands: [{ strand_id: 'surface' }] }],
    nanoparticles: [{ id: 'n', biotin_dna: [{ strand_id: 'biotin' }] }],
    protein_attachments: [{ id: 'p', binder_strand_id: 'protein' }],
    crossovers: [{ half_a: { helix_id: 'np' }, half_b: { helix_id: 'host' } }],
  }
  const view = editorViewDesign(design, false)
  expect(view.strands.map(s => s.id)).toEqual(['overhang'])
  expect(view.helices).toEqual([{ id: 'host', label: 1 }, { id: 'empty', label: 3 }])
  expect(view.crossovers).toEqual([])
  expect(fullHelixOrder(design.helices, ['empty', 'host'])).toEqual(['np', 'empty', 'binder', 'host'])
  expect(editorViewDesign(design, true)).toBe(design)
  expect(design.strands).toHaveLength(4)
})

it('retains extruded grid cells even when only a conjugate occupies them', () => {
  const design = {
    helices: [{ id: 'grid', grid_pos: [3, 1] }, { id: 'free' }],
    strands: [{ id: 'binder', domains: [{ helix_id: 'grid' }, { helix_id: 'free' }] }],
    protein_attachments: [{ id: 'protein', binder_strand_id: 'binder' }],
  }
  const view = editorViewDesign(design, false)
  expect(view.strands).toEqual([])
  expect(view.helices.map(h => h.id)).toEqual(['grid'])
})
