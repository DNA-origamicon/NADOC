import { expect, it } from 'vitest'
import * as THREE from 'three'
import { comparisonGeometry, compareGeometry, mountDifferenceHighlights } from './multi_view_differences.js'

const atom = (name, x) => ({ name, x, y: 0, z: 0, helix_id: 'h', bp_index: 0, direction: 'FORWARD' })
const payload = atoms => ({ part: { design: {}, atoms: { atoms, bonds: [] } } })
it('detects movement, additions and removals by molecular identity with a numerical tolerance', () => {
  const a = comparisonGeometry(payload([atom('P', 0), atom('O', 2)]))
  const b = comparisonGeometry(payload([atom('P', .1), atom('C', 3)]))
  expect(compareGeometry(a, b)).toEqual({ moved: [[[0, 0, 0], [.1, 0, 0]]], onlyReference: [[2, 0, 0]], onlyCandidate: [[3, 0, 0]], changedEdges: [] })
  expect(compareGeometry(a, comparisonGeometry(payload([atom('O', 2.0001), atom('P', 0)]))).moved).toEqual([])
})
it('detects bond changes even when all atom positions are unchanged', () => {
  const p = payload([atom('P', 0), atom('O', 2)]), q = structuredClone(p)
  q.part.atoms.bonds = [[0, 1]]
  expect(compareGeometry(comparisonGeometry(p), comparisonGeometry(q)).changedEdges).toEqual([[[2, 0, 0], [0, 0, 0]]])
})
it('compares assembly placement in world coordinates and ignores hidden instances', () => {
  const record = payload([atom('P', 0)]).part
  record.design.helices = [{ axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 10 } }]
  const p = { assembly: { instances: [{ id: 'a', transform: { values: new THREE.Matrix4().makeTranslation(3, 0, 0).transpose().toArray() } }, { id: 'hidden', visible: false }], groups: [] }, instances: { a: record } }
  const result = comparisonGeometry(p)
  expect([...result.points.values()]).toEqual([[3, 0, 0]])
  expect([...result.navigationSegments]).toEqual([3, 0, 0, 3, 0, 10])
})
it('detects sphere radius and protein coating changes without confusing sphere rotations', () => {
  const a = { part: { design: { nanoparticles: [{ id: 'p', diameter_nm: 4 }] } } }
  const b = structuredClone(a); b.part.design.nanoparticles[0].diameter_nm = 6
  expect(compareGeometry(comparisonGeometry(a), comparisonGeometry(b)).moved).toHaveLength(6)
  const c = structuredClone(a); c.part.design.nanoparticles[0].pose = { values: new THREE.Matrix4().makeRotationY(.5).transpose().toArray() }
  expect(compareGeometry(comparisonGeometry(a), comparisonGeometry(c)).moved).toHaveLength(0)
})
it('cleans overlays without changing underlying materials and includes removed-state ghosts', () => {
  const scenes = [new THREE.Scene(), new THREE.Scene(), new THREE.Scene()]
  scenes[0].comparisonGeometry = comparisonGeometry(payload([atom('P', 0)]))
  scenes[1].comparisonGeometry = comparisonGeometry(payload([]))
  scenes[2].comparisonGeometry = comparisonGeometry(payload([atom('P', 1)]))
  const result = mountDifferenceHighlights(scenes)
  expect(result.summary).toContain('1 ↔ 2: 0 moved, 1 one-sided')
  expect(result.summary).toContain('1 ↔ 3: 1 moved')
  expect(scenes[1].children[0].children[0].material.color.getHex()).toBe(0xffac45)
  result.dispose()
  expect(scenes.every(s => s.children.length === 0)).toBe(true)
})

it('does not rename a protein when other attachments change export chain numbering', () => {
  const a = { ...atom('CA', 1), helix_id: '__protein__a', chain_id: 'PA', seq_num: 2 }
  const b = { ...a, chain_id: 'PC' }
  expect(compareGeometry(comparisonGeometry(payload([a])), comparisonGeometry(payload([b]))).onlyReference).toEqual([])
})
it('navigation-only projections do not parse or retain atom coordinates', () => {
  const result = comparisonGeometry(payload([atom('P', NaN)]), { coordinates: false })
  expect(result.points.size).toBe(0)
})
