import { describe, expect, it } from 'vitest'
import { crossoverCellKey, indexCrossoverNeighbors } from './crossover_cells.js'

describe('crossover neighbor cell identity', () => {
  it('keeps original and swept sections separate at identical local cells', () => {
    const original = { lattice_frame_id: 'original' }
    const sweep = { lattice_frame_id: 'sweep' }
    const cells = new Map([
      [crossoverCellKey(original, 0, 1), 'original-neighbor'],
      [crossoverCellKey(sweep, 0, 1), 'swept-neighbor'],
    ])
    expect(cells.get(crossoverCellKey(original, 0, 1))).toBe('original-neighbor')
    expect(cells.get(crossoverCellKey(sweep, 0, 1))).toBe('swept-neighbor')
    expect(cells.get(crossoverCellKey({ lattice_frame_id: 'other' }, 0, 1))).toBeUndefined()
  })

  it('preserves legacy unframed neighbor lookup without aliasing explicit frames', () => {
    expect(crossoverCellKey({}, 0, 1)).toBe(crossoverCellKey({ lattice_frame_id: null }, 0, 1))
    expect(crossoverCellKey({}, 0, 1)).not.toBe(crossoverCellKey({ lattice_frame_id: 'null' }, 0, 1))
    expect(crossoverCellKey({}, 0, 1)).not.toBe(crossoverCellKey({}, 1, 0))
  })
})

describe('crossover indicator targets', () => {
  function lookup(entries, clusters) {
    const rows = new Map(entries.map(([id, row]) => [id, { cell: { row, col: 1 } }]))
    const helices = new Map(entries.map(([id, , lattice_frame_id]) => [id, { id, lattice_frame_id }]))
    const neighbors = indexCrossoverNeighbors(rows, helices, clusters)
    return (id, row) => neighbors(id, row, 1).map(target => target.hid)
  }

  it('keeps both wheel and brace neighbors when unframed cells repeat in different clusters', () => {
    const entries = [['1', 0], ['3', 1], ['braceA', 0], ['braceB', 1]]
    for (const order of [entries, [...entries].reverse()]) {
      const targets = lookup(order, [
        { id: 'ring', helix_ids: ['1', '3'] },
        { id: 'brace', helix_ids: ['braceA', 'braceB'] },
      ])
      expect(targets('1', 1)).toEqual(['3'])
      expect(targets('3', 0)).toEqual(['1'])
      expect(targets('braceA', 1)).toEqual(['braceB'])
    }
  })

  it('keeps all continued segments for coverage filtering and excludes other frames', () => {
    const targets = lookup([['a', 0], ['left', 1], ['right', 1], ['elsewhere', 1, 'sweep']])
    expect(targets('a', 1)).toEqual(['left', 'right'])
  })

  it('does not pick a different cluster when only the source cell repeats', () => {
    const targets = lookup([['a', 0], ['b', 1], ['brace', 0]], [
      { id: 'ring', helix_ids: ['a', 'b'] }, { id: 'brace', helix_ids: ['brace'] },
    ])
    expect(targets('brace', 1)).toEqual([])
    expect(targets('a', 1)).toEqual(['b'])
  })
})
