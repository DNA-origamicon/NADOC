import { describe, expect, it } from 'vitest'
import { buildNucLetterMap } from '../scene/helix_renderer/palette.js'
import { frameSites } from '../scene/oxdna_input_overlay.js'
import { activeDesignGeometry, applySimulationToOxdnaFrames, buildOxdnaInputPreview, nadocToOxdnaFrames, oxdnaFramesToNadoc } from './oxdna_input_preview.js'

const geometry = [
  { helix_id: 'h0', bp_index: 10, direction: 'FORWARD', copy: 0, strand_id: 's0', domain_index: 0,
    backbone_position: [1, 2, 3], base_normal: [2, 0, 0], axis_tangent: [0, 0, 4], nucleobase: 'A' },
  { helix_id: 'h0', bp_index: 11, direction: 'FORWARD', copy: 0, strand_id: 's0', domain_index: 0,
    backbone_position: [1, 2, 3.34], base_normal: [0, 2, 0], axis_tangent: [0, 0, 4] },
  { helix_id: 'h0', bp_index: 10, direction: 'REVERSE', copy: 0, strand_id: 's1', domain_index: 0,
    backbone_position: [-1, 2, 3], base_normal: [-2, 0, 0], axis_tangent: [0, 0, 4] },
]

describe('oxDNA input preview mapping', () => {
  it('maps r/a1/a3 with oxDNA strand orientation and nucleotide topology', () => {
    const preview = buildOxdnaInputPreview(geometry)
    expect(preview.points).toEqual([
      { x: 1, y: 2, z: 3 }, { x: 1, y: 2, z: 3.34 }, { x: -1, y: 2, z: 3 },
    ])
    expect(preview.frames[0].a1).toEqual([1, 0, 0])
    expect(preview.frames[0].a3).toEqual([0, 0, 1])
    expect(preview.frames[0].nucleobase).toBe('A')
    expect(preview.frames[2].a3).toEqual([0, 0, -1])
    expect(preview.edges).toEqual([[0, 1]])
  })

  it('round trips oxDNA frames back to NADOC position and orientation', () => {
    const decoded = oxdnaFramesToNadoc(nadocToOxdnaFrames(geometry))
    expect(decoded).toHaveLength(geometry.length)
    decoded.forEach((row, i) => {
      expect(row.backbone_position).toEqual(geometry[i].backbone_position)
      expect(row.base_normal).toEqual(geometry[i].base_normal.map(v => v / 2))
      expect(row.axis_tangent).toEqual([0, 0, 1])
      expect(row.direction).toBe(geometry[i].direction)
    })
  })

  it('rejects incomplete rigid frames rather than misaligning particle indices', () => {
    expect(nadocToOxdnaFrames([{ backbone_position: [0, 0, 0] }])).toEqual([])
    expect(buildOxdnaInputPreview(null)).toEqual({ frames: [], points: [], edges: [] })
  })

  it('excludes inactive reference strands from simulation representations', () => {
    const mixed = [...geometry, { ...geometry[0], strand_id: 'reference', bp_index: 99 }]
    const design = { strands: [{ id: 's0' }, { id: 's1' }, { id: 'reference', is_reference: true }] }
    expect(activeDesignGeometry(mixed, design)).toEqual(geometry)
    expect(activeDesignGeometry(mixed, design, false)).toEqual(mixed)
    expect(activeDesignGeometry(mixed, null)).toEqual(mixed)
  })

  it('replaces matching preview frames with simulated oxDNA centres and axes', () => {
    const frames = nadocToOxdnaFrames(geometry)
    const updated = applySimulationToOxdnaFrames(frames, [{
      helix_id: 'h0', bp_index: 10, direction: 'FORWARD', copy: 0,
      cm_position: [9, 8, 7], nx: 0, ny: 1, nz: 0, tx: 0, ty: 0, tz: 1,
    }])
    expect(updated[0].r).toEqual([9, 8, 7])
    expect(updated[0].a1).toEqual([0, 1, 0])
    expect(updated[0].a3).toEqual([0, 0, 1])
    expect(updated[0].strand_id).toBe('s0')
    expect(updated[1]).toBe(frames[1])
  })
})

describe('oxDNA inter-domain inserts', () => {
  const link = {
    id: 'join_a:face-seam:1', extra_bases: 'TC',
    three_prime_helix_id: 'h0', three_prime_bp: 11, three_prime_direction: 'FORWARD',
    five_prime_helix_id: 'h1', five_prime_bp: 7, five_prime_direction: 'REVERSE',
  }
  const next = { ...geometry[2], strand_id: 's0', domain_index: 1, helix_id: 'h1', bp_index: 7 }
  const rows = [geometry[1], next]
  it('replaces the direct join edge and addresses the simulated inserts in chemical order', () => {
    const { frames, edges } = buildOxdnaInputPreview(rows, { forced_ligations: [link] })
    expect(edges).toEqual([[0, 2], [2, 3], [3, 1]])
    expect(frames.slice(2).map(f => f.nucleobase)).toEqual(['T', 'C'])
    const letters = buildNucLetterMap({ strands: [{ id: 's0', sequence: 'AG' }] }, frames)
    expect(frames.map(f => letters.get(f))).toEqual(['A', 'G', 'T', 'C'])
    const sites = frames.map(f => frameSites(f).backbone)
    const lengths = edges.map(([i, j]) => sites[i].distanceTo(sites[j]))
    expect(Math.max(...lengths) - Math.min(...lengths)).toBeLessThan(1e-6)
    const updated = applySimulationToOxdnaFrames(frames, [{
      helix_id: '__xb__', bp_index: link.id, direction: 0, cm_position: [4, 5, 6],
    }])
    expect(updated[2].r).toEqual([4, 5, 6])
    expect(updated[3]).toBe(frames[3])
    expect(buildOxdnaInputPreview(rows, { forced_ligations: [{ ...link, five_prime_direction: 'FORWARD' }] }).edges).toEqual([[0, 1]])
  })

  it('threads an ordinary crossover from its owning half even when it is half B', () => {
    const design = {
      strands: [{ domains: [{ helix_id: 'h0', end_bp: 11, direction: 'FORWARD' }] }],
      crossovers: [{ id: 'xo', extra_bases: 'T',
        half_b: { helix_id: 'h0', index: 11, strand: 'FORWARD' },
        half_a: { helix_id: 'h1', index: 11, strand: 'REVERSE' } }],
    }
    const { edges } = buildOxdnaInputPreview([rows[0], { ...next, bp_index: 11 }], design)
    expect(edges).toEqual([[0, 2], [2, 1]])
  })
})
