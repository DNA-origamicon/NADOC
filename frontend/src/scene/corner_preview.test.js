import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { createCornerPreview } from './corner_preview.js'

const guide = {
  center_nm: [0, 0, 0], plane_normal: [0, 0, 1],
  cuts: [{ incoming_nm: [0, 0, 0], outgoing_nm: [0, 0, 0],
    incoming_path_nm: [[0, 0, -5], [0, 0, 0]],
    outgoing_path_nm: [[0, 0, 0], [5, 0, 0]] }],
}

describe('Corner preview ownership', () => {
  it('replaces the provisional view and restores live visibility on cancellation', () => {
    const scene = new THREE.Scene(), live = new THREE.Group()
    scene.add(live)
    const preview = createCornerPreview({ scene, getLiveRoot: () => live })
    preview.guide(guide)
    expect(live.visible).toBe(false)
    expect(scene.getObjectByName('corner-plane')).toBeTruthy()
    const previous = scene.getObjectByName('corner-cylinder-preview')
    preview.guide({ ...guide, plane_normal: [0, 1, 0] })
    expect(previous.parent).toBeNull()
    expect(scene.children).toHaveLength(2)
    preview.clear()
    expect(scene.children).toEqual([live])
    expect(live.visible).toBe(true)
    live.visible = false
    preview.guide(guide)
    preview.dispose()
    expect(live.visible).toBe(false)
  })

  it('does not change a replacement document root when an old preview closes', () => {
    const scene = new THREE.Scene()
    let live = new THREE.Group()
    const preview = createCornerPreview({ scene, getLiveRoot: () => live })
    preview.guide(guide)
    live = new THREE.Group()
    live.visible = false
    preview.dispose()
    expect(live.visible).toBe(false)
    expect(scene.children).toHaveLength(0)
  })
})

it('keeps blue and amber arm colours distinct from the two trimmed spans', () => {
  const scene = new THREE.Scene()
  const preview = createCornerPreview({ scene, getLiveRoot: () => null })
  preview.guide({ ...guide, trim: [{}], cuts: [{
    incoming_nm: [0, 0, -1], outgoing_nm: [1, 0, 0],
    incoming_path_nm: [[0, 0, -8], [0, 0, -1], [0, 0, 0]],
    outgoing_path_nm: [[0, 0, 0], [1, 0, 0], [8, 0, 0]],
  }] })
  const geo = scene.getObjectByName('corner-guide-connected-cylinder').geometry
  const rgb = geo.getAttribute('color')
  const colours = geo.groups.map(g => new THREE.Color().fromBufferAttribute(rgb, g.start).getHex())
  expect(colours).toEqual([0x318acb, 0x43bfa9, 0x43bfa9, 0xe7a346, 0x318acb, 0xe7a346])
  preview.dispose()
})

it('keeps every face opaque and single-coloured across turns and azimuths without a trim table', () => {
  const scene = new THREE.Scene(), live = new THREE.Group(), visibility = []
  const preview = createCornerPreview({ scene, getLiveRoot: () => live, setDesignVisible: v => visibility.push(v) })
  const tint = new THREE.Color()
  for (const turn of [5, 81.375, 90, 150, 167.5]) for (let az = 0; az < 360; az += 5) {
    const tip = new THREE.Vector3(0, 0, 50).applyAxisAngle(new THREE.Vector3(1, 0, 0), turn * Math.PI / 180)
      .applyAxisAngle(new THREE.Vector3(0, 0, 1), az * Math.PI / 180)
    preview.guide({ ...guide, cuts: [{ ...guide.cuts[0],
      incoming_path_nm: [[0, 0, -50], [0, 0, 0]], outgoing_path_nm: [[0, 0, 0], tip.toArray()] }] })
    const mesh = scene.getObjectByName('corner-guide-connected-cylinder')
    expect(mesh.material.transparent).toBe(false)
    const rgb = mesh.geometry.attributes.color
    const colors = mesh.geometry.groups.map(({ start, count }) => {
      const hex = tint.fromBufferAttribute(rgb, start).getHex()
      for (let i = start; i < start + count; i++)
        if (tint.fromBufferAttribute(rgb, i).getHex() !== hex) throw Error('Blended triangle')
      return hex
    })
    expect(colors).toEqual([0x318acb, 0x43bfa9, 0x43bfa9, 0xe7a346, 0x318acb, 0xe7a346])
    preview.pending()
    expect(live.visible).toBe(false)
  }
  preview.clear()
  expect(visibility).toEqual([false, true])
})

it.each([false, true])('colors native Full beads, slabs and connectors by inclusive port bounds (moving %s)', async moving => {
  const { dnaComponent, dnaRecord } = await import('../test-helpers/part_dna_comparison.js')
  let data
  const preview = createCornerPreview({ scene: new THREE.Scene(), getLiveRoot: () => null,
    colorRegions: true, onFullBuilt: result => { data = result } })
  preview.full({ ...dnaComponent(), component_kind: 'corner-preview-dna', component_version: 1,
    nucleotides: [dnaRecord(0), dnaRecord(1)], miter_regions: { h: [moving, 1, 1] } })
  const color = new THREE.Color()
  for (const entries of [data.native.backboneEntries, data.native.slabEntries]) {
    expect(entries.length).toBe(2)
    for (const e of entries) {
      e.instMesh.getColorAt(e.id, color)
      expect(color.getHex()).toBe(e.nuc.bp_index === 1 ? 0x43bfa9 : moving ? 0xe7a346 : 0x318acb)
      if (e.connectorMesh) {
        e.connectorMesh.getColorAt(e.connectorId, color)
        expect(color.getHex()).toBe(e.nuc.bp_index === 1 ? 0x43bfa9 : moving ? 0xe7a346 : 0x318acb)
      }
    }
  }
  preview.dispose()
})

it('retains a valid guide when a trimmed port lies across the plane', () => {
  const scene = new THREE.Scene()
  const preview = createCornerPreview({ scene, getLiveRoot: () => null })
  preview.guide({ ...guide, trim: [{}], cuts: [{ ...guide.cuts[0],
    incoming_path_nm: [[0, 0, -8], [0, 0, .05], [0, 0, 0]],
    outgoing_path_nm: [[0, 0, 0], [0, 0, 0], [8, 0, 0]],
  }] })
  const mesh = scene.getObjectByName('corner-guide-connected-cylinder')
  expect(mesh.geometry.groups).toHaveLength(6)
  expect(mesh.geometry.attributes.position.array.every(Number.isFinite)).toBe(true)
  preview.dispose()
})

it('colors routed seam endpoints, insert beads and cross-helix bonds green', async () => {
  const { colorCornerRegions } = await import('./corner_preview_regions.js')
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial(), 8)
  const [left, a, b, right] = ['in', 'in', 'out', 'out'].map((helix_id, bp_index) => ({ helix_id, bp_index }))
  const arc = { nucA: a, nucB: b, beadCount: 1, beadStartIdx: 4, connStartIdx: 5 }
  const native = { backboneEntries: [left, a, b, right].map((nuc, id) => ({ instMesh: mesh, id, nuc })),
    slabEntries: [], coneEntries: [{ instMesh: mesh, id: 7, fromNuc: a, toNuc: b }] }
  const topology = { helices: [{ id: 'in', lattice_frame_id: 'op:incoming-frame:c' },
    { id: 'out', lattice_frame_id: 'op:outgoing-frame:c' }],
    forced_ligations: [{ id: 'op:seam:s', three_prime_helix_id: 'in', three_prime_bp: 1,
      five_prime_helix_id: 'out', five_prime_bp: 2 }] }
  const colorFor = colorCornerRegions(native, { arcData: [arc], beadsMesh: mesh, connMesh: mesh }, topology)
  expect(colorFor({ fromNuc: a, toNuc: b })).toBe(0x43bfa9)
  const color = new THREE.Color()
  for (let i = 0; i < mesh.count; i++) {
    mesh.getColorAt(i, color)
    expect(color.getHex()).toBe(i === 0 ? 0x318acb : i === 3 ? 0xe7a346 : 0x43bfa9)
  }
  mesh.dispose(); mesh.material.dispose(); mesh.geometry.dispose()
})

it('keeps residual insert beads, returns and through windows purple without tinting distant arm sites', async () => {
  const { residualWindows } = await import('./join_preview_regions.js')
  const { colorCornerRegions } = await import('./corner_preview_regions.js')
  const topology = {helices: [], forced_ligations: [10, 16].map((bp, i) => ({
    id: 'bridge-' + i, phase_join_steps: [[0,0,0,0,0,0]],
    three_prime_helix_id:'bar', three_prime_bp:bp, five_prime_helix_id:'tip'+i, five_prime_bp:20,
  })), crossovers: [{process_id:'phase_join_return', half_a:{helix_id:'tip0', index:16}, half_b:{helix_id:'tip1', index:16}}]}
  const windows = residualWindows(topology, [])
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial(), 9)
  const nucs = [['bar',9],['bar',10],['bar',13],['tip0',20],['tip0',16],['tip0',21]]
    .map(([helix_id,bp_index])=>({helix_id,bp_index}))
  const native = {backboneEntries:nucs.map((nuc,id)=>({instMesh:mesh,id,nuc})),slabEntries:[],coneEntries:[]}
  const arc = {nucA:nucs[1],nucB:nucs[3],beadStartIdx:6,connStartIdx:7,beadCount:1}
  colorCornerRegions(native,{arcData:[arc],beadsMesh:mesh,connMesh:mesh},topology,{bar:[false],tip0:[true]},windows)
  const color = new THREE.Color()
  for (let i=0;i<mesh.count;i++) {
    mesh.getColorAt(i,color)
    expect(color.getHex()).toBe(i===0 ? 0x318acb : i===5 ? 0xe7a346 : 0x7141ad)
  }
  mesh.dispose(); mesh.geometry.dispose(); mesh.material.dispose()
})

it('colors both Join ports without coloring the whole original crossbar', async () => {
  const { colorCornerRegions } = await import('./corner_preview_regions.js')
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial(), 6)
  const entries = [20, 21, 22, 68, 69, 70].map((bp_index, id) =>
    ({ instMesh: mesh, id, nuc: { helix_id: 'bar', bp_index } }))
  colorCornerRegions({ backboneEntries: entries, slabEntries: [], coneEntries: [] }, {},
    { helices: [{ id: 'bar' }] }, { bar: [false,21,22,68,69] })
  const color = new THREE.Color()
  expect(entries.map(({id}) => { mesh.getColorAt(id,color); return color.getHex() }))
    .toEqual([0x318acb,0x43bfa9,0x43bfa9,0x43bfa9,0x43bfa9,0x318acb])
})
