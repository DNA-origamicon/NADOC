import { expect, it } from 'vitest'
import * as THREE from 'three'
import { selectedElementBases, dimensionExtremes, assemblyElementBases } from './selection_dimensions.js'
const point = (x, y = 0, z = 0) => ({ pos: new THREE.Vector3(x, y, z) })
it('measures between sets, not the diameter within their union; individual pairs emit once', () => {
  const groups = [[point(0), point(100)], [point(40), point(50)]]
  expect(dimensionExtremes(groups).map(p => p.a.distanceTo(p.b))).toEqual([40, 60])
  expect(dimensionExtremes([[point(0)], [point(3, 4)]], { individual: true })).toHaveLength(1)
  expect(dimensionExtremes([[], [point(2)]])).toEqual([])
  expect(dimensionExtremes([])).toEqual([])
})
it('matches exhaustive extrema for asymmetric clouds, duplicates and overlapping elements', () => {
  const a = Array.from({length: 89}, (_, i) => point(Math.sin(i)*20, i%13, Math.cos(i*3)*7))
  const b = Array.from({length: 173}, (_, i) => point(Math.cos(i)*11, i%17, Math.sin(i*2)*17))
  b.push(a[3])
  const distances = a.flatMap(x => b.map(y => x.pos.distanceToSquared(y.pos)))
  const result = dimensionExtremes([a, b])
  expect(result.map(r => r.a.distanceToSquared(r.b))).toEqual([Math.min(...distances), Math.max(...distances)])
})
function fixture() {
  const root = new THREE.Group(); root.position.set(5, 3, 1)
  const mesh = new THREE.InstancedMesh(new THREE.SphereGeometry(.1), new THREE.MeshBasicMaterial(), 3)
  root.add(mesh)
  const candidates = [0, 1, 2].map(i => {
    mesh.setMatrixAt(i, new THREE.Matrix4().makeTranslation(i, 0, 0))
    return { key: `h:${i}:FORWARD`, instMesh: mesh, id: i, nuc: { helix_id: 'h', bp_index: i, direction: 'FORWARD', strand_id: i < 2 ? 'a' : 'b', domain_index: i, overhang_id: i === 1 ? 'oh' : null } }
  })
  return { root, mesh, candidates, dispose: () => {mesh.geometry.dispose(); mesh.material.dispose()} }
}
it('resolves each element independently through live matrices and exact domain/overhang membership', () => {
  const f = fixture()
  try {
    const groups = selectedElementBases([{ kind: 'strand', id: 'a' }, { kind: 'overhang', id: 'oh' }], f.candidates, {})
    expect(groups.map(g => g.length)).toEqual([2, 1])
    expect(groups[1][0].pos.toArray()).toEqual([6, 3, 1])
    const domains = selectedElementBases([{kind:'domain',strandId:'a',domainIndex:0}, {kind:'base',key:'h:2:FORWARD'}], f.candidates, {})
    expect(domains.map(g => g.map(x => x.key))).toEqual([['h:0:FORWARD'], ['h:2:FORWARD']])
    f.root.position.x = 20
    expect(selectedElementBases([{kind:'base',key:'h:0:FORWARD'}, {kind:'protein',id:'p'}], f.candidates, {})[0][0].pos.x).toBe(20)
  } finally {f.dispose()}
})
it('resolves assembly instance placements without treating part-local coordinates as world positions', () => {
  const f = fixture()
  try {
    const groups = assemblyElementBases({currentAssembly:{instances:[{id:'a'},{id:'b'}]},multiSelectedInstanceIds:['a','b']}, {
      getInstanceBackboneEntries: id => ({entries:f.candidates.map(c => ({...c})),matrixWorld:new THREE.Matrix4().makeTranslation(id==='a'?0:10,0,0)}),
    })
    expect(dimensionExtremes(groups).map(r => r.a.distanceTo(r.b))).toEqual([8,12])
  } finally {f.dispose()}
})

it('measures mesh-free assembly sources in their current live transforms', () => {
  const state = {currentAssembly:{instances:[{id:'a'},{id:'b'}]},multiSelectedInstanceIds:['a','b']}
  const renderer = {
    getInstanceBackboneEntries: () => ({entries:[],nucleotides:[{helix_id:'h',bp_index:0,direction:'FORWARD',backbone_position:[1,2,3]}]}),
    getLiveTransform: id => new THREE.Matrix4().makeTranslation(id==='a'?0:10,0,0),
  }
  expect(dimensionExtremes(assemblyElementBases(state,renderer)).map(r=>r.a.distanceTo(r.b))).toEqual([10,10])
})

it('includes flexible/linker candidates in their owning element using live arc poses', () => {
  const f = fixture()
  try {
    const geometry = f.candidates.map(c => c.nuc)
    const candidates = f.candidates.map(({nuc, ...c})=>c)
    const groups = selectedElementBases([{kind:'strand',id:'a'},{kind:'strand',id:'b'}],candidates,{},geometry)
    expect(groups.map(g=>g.length)).toEqual([2,1])
    expect(groups[0][1].pos.toArray()).toEqual([6,3,1])
  } finally {f.dispose()}
})

it('uses source-local assembly entry positions rather than placeholder mesh matrices', () => {
  const f = fixture()
  try {
    const entries = f.candidates.map(c => ({...c,pos:new THREE.Vector3(c.id*3,0,0)}))
    const state = {currentAssembly:{instances:[{id:'a'},{id:'b'}]},multiSelectedInstanceIds:['a','b']}
    const renderer = {getInstanceBackboneEntries:id=>({entries,matrixWorld:new THREE.Matrix4().makeTranslation(id==='a'?0:20,0,0)})}
    expect(dimensionExtremes(assemblyElementBases(state,renderer)).map(r=>r.a.distanceTo(r.b))).toEqual([14,26])
  } finally {f.dispose()}
})
