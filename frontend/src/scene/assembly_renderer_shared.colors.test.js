// @vitest-environment node
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import * as helixRenderer from './helix_renderer.js'
import { _createSharedInstancingRenderer } from './assembly_renderer_shared.js'
import { C } from './helix_renderer/palette.js'

const extraMeshes = [
  'xoverExtraBeads', 'xoverExtraSlabs',
  'xoverExtraConnectors', 'xoverExtraSlabConnectors',
]

function fixture(representation = 'full') {
  const strands = [], nucleotides = [], crossovers = []
  for (let i = 0; i < 3; i++) {
    const domains = ['a', 'b'].map((end, domain_index) => {
      const helix_id = `h${i}${end}`
      const direction = end === 'a' ? 'FORWARD' : 'REVERSE'
      const x = domain_index * 2, y = i * 3
      const overhang = i === 2 && end === 'b' ? { overhang_id: 'tip' } : {}
      nucleotides.push({ helix_id, direction, domain_index, bp_index: 0,
        strand_id: `s${i}`, strand_type: 'scaffold',
        backbone_position: [x, y, 0], base_position: [x + .5, y, 0],
        base_normal: [1, 0, 0], axis_tangent: [0, 0, 1],
        placement_source: 'native-full-o5-v1',
        slab_position: [x + .67, y, 0], slab_quaternion: [-.5, .5, .5, .5],
        ...overhang })
      return { helix_id, direction, start_bp: 0, end_bp: 0, ...overhang }
    })
    strands.push({ id: `s${i}`, strand_type: 'scaffold', sequence: 'AT', domains })
    crossovers.push({ id: `xo${i}`, extra_bases: 'GC',
      half_a: { helix_id: `h${i}a`, index: 0, strand: 'FORWARD' },
      half_b: { helix_id: `h${i}b`, index: 0, strand: 'REVERSE' } })
  }
  const design = { id: 'assembly-crossover-color-regression', helices: [], strands, crossovers,
    cluster_transforms: [
      { id: 'from', helix_ids: ['h0a'], color: '#ff2200', auto_created: false },
      { id: 'to', helix_ids: ['h0b'], color: '#0044ff', auto_created: false },
      { id: 'fallback', helix_ids: ['h1b'], color: '#22dd44', auto_created: false },
    ] }
  const assembly = { instances: [{ id: 'part',
    source: { type: 'file', path: 'color-fixture.nadoc' },
    geometrySourceKey: 'f:/color-fixture.nadoc:1:', representation, visible: true,
    transform: { values: new THREE.Matrix4().elements } }] }
  const scene = new THREE.Scene()
  const atoms = nucleotides.slice(0, 3).map((n, i) => ({ ...n, element: i === 1 ? 'N' : 'C', x: i * .1, y: 0, z: 0 }))
  const api = { getInstanceAtomisticGeometry: vi.fn(async () => ({ atoms, bonds: [[99, 0], [0, 1], [1, 2]] })), getAssemblyGeometry: vi.fn(async () => ({
    instances: { part: { design, nucleotides, helix_axes: {} } },
  })) }
  const store = { getState: () => ({ currentAssembly: assembly, coloringMode: 'strand' }), subscribe: vi.fn() }
  const renderer = _createSharedInstancingRenderer({ scene, store, api })
  return { scene, renderer, assembly, api, atoms, design, nucleotides }
}

// Read the texture the actual patched material will upload, without a WebGL
// context or renderer-private source-map access.
function colorTexture(mesh) {
  const shader = { uniforms: {}, vertexShader: THREE.ShaderLib.phong.vertexShader,
    fragmentShader: THREE.ShaderLib.phong.fragmentShader }
  mesh.material.onBeforeCompile(shader)
  return shader.uniforms.u_bpColor.value
}

function expectRgb(values, offset, hex) {
  const color = new THREE.Color(hex)
  expect(values[offset]).toBeCloseTo(color.r, 6)
  expect(values[offset + 1]).toBeCloseTo(color.g, 6)
  expect(values[offset + 2]).toBeCloseTo(color.b, 6)
}

afterEach(() => vi.restoreAllMocks())

describe('shared assembly crossover color repaint', () => {
  it('preserves endpoint ownership, fallback, and overhang colors in every inserted-residue texture', async () => {
    const f = fixture()
    try {
      await f.renderer.rebuild(f.assembly)
      const meshes = extraMeshes.map(name => f.scene.getObjectByName(name))
      const textures = meshes.map(colorTexture)
      const line = f.scene.getObjectByName('instanceXoverArc_scaffold')
      expect(line.userData.arcConnections).toHaveLength(3)
      const naturalArcColors = line.geometry.getAttribute('color').array.slice()
      for (const mode of ['cluster', 'base', 'overhang-only', 'strand']) {
        f.renderer.updateColoringMode(mode)
        for (let arc = 0; arc < 3; arc++) {
          const override = mode === 'cluster'
            ? [0xff2200, 0x22dd44, null][arc]
            : mode === 'overhang-only' && arc !== 2 ? C.dim_gray : null
          for (let kind = 0; kind < meshes.length; kind++) {
            const count = kind === 2 ? 3 : 2
            const natural = kind === 1 || kind === 3 ? C.scaffold_slab : C.scaffold_backbone
            const colors = textures[kind].image.data
            for (let index = arc * count; index < (arc + 1) * count; index++) {
              expectRgb(colors, index * 4, override ?? natural)
              expect(colors[index * 4 + 3]).toBe(1)
            }
          }
          const colors = line.geometry.getAttribute('color').array
          const start = arc * 21 * 3
          for (let index = start; index < start + 21 * 3; index += 3) {
            if (override != null) expectRgb(colors, index, override)
            else expect(Array.from(colors.slice(index, index + 3)))
              .toEqual(Array.from(naturalArcColors.slice(index, index + 3)))
          }
        }
      }
    } finally { f.renderer.dispose() }
  })

  it('repaints the existing shared buffers without rebuilding nucleotide geometry or touching poses', async () => {
    const f = fixture()
    try {
      await f.renderer.rebuild(f.assembly)
      const build = vi.spyOn(helixRenderer, 'buildHelixObjects')
      const meshes = ['backboneSpheres', 'baseSlabs', ...extraMeshes]
        .map(name => f.scene.getObjectByName(name))
      const snapshots = meshes.map(mesh => ({ mesh, geometry: mesh.geometry,
        matrix: mesh.instanceMatrix, matrices: mesh.instanceMatrix.array.slice(),
        bpMatrices: mesh.userData.sharedBpXformData.slice(), texture: colorTexture(mesh) }))
      for (const mode of ['cluster', 'base', 'overhang-only', 'strand']) {
        f.renderer.updateColoringMode(mode)
      }
      expect(build).not.toHaveBeenCalled()
      expect(f.api.getAssemblyGeometry).toHaveBeenCalledOnce()
      for (const snapshot of snapshots) {
        const mesh = f.scene.getObjectByName(snapshot.mesh.name)
        expect(mesh).toBe(snapshot.mesh)
        expect(mesh.geometry).toBe(snapshot.geometry)
        expect(mesh.instanceMatrix).toBe(snapshot.matrix)
        expect(mesh.instanceMatrix.array).toEqual(snapshot.matrices)
        expect(mesh.userData.sharedBpXformData).toEqual(snapshot.bpMatrices)
        expect(colorTexture(mesh)).toBe(snapshot.texture)
        expect(mesh.instanceColor).toBeNull()
      }
    } finally { f.renderer.dispose() }
  })
})


describe('assembly atomistic colors', () => {
  it.each(['vdw', 'ballstick', 'stick'])('%s repaints atoms and bonds in linear space without refetching', async representation => {
    const f = fixture(representation)
    const sourceBefore = JSON.stringify(f.design)
    try {
      await f.renderer.rebuild(f.assembly)
      const spheres = f.scene.getObjectByName('atomImpostor_C')
      const bonds = f.scene.getObjectByName('atomBond_shared')
      expect(!!spheres).toBe(representation !== 'stick')
      expect(!!bonds).toBe(representation !== 'vdw')
      const texture = mesh => {
        const shader = { uniforms: {}, vertexShader: THREE.ShaderLib.phong.vertexShader,
          fragmentShader: THREE.ShaderLib.phong.fragmentShader }
        mesh.material.onBeforeCompile(shader)
        return shader.uniforms.u_atomColor?.value ?? shader.uniforms.u_segColor.value
      }
      const sphereTex = spheres && texture(spheres), bondTex = bonds && texture(bonds)
      const cases = [
        ['cluster', [0xff2200, 0x0044ff]],
        ['base', [0x44dd88, 0xff5555]],
        ['strand', [0x0070bb, 0x0070bb]],
        ['cpk', [0x505050, 0x3050f8]],
      ]
      for (const [mode, expected] of cases) {
        f.renderer.updateColoringMode(mode)
        if (sphereTex) expectRgb(sphereTex.image.data, 0, expected[0])
        if (bondTex) {
          expectRgb(bondTex.image.data, 0, expected[0])
          expectRgb(bondTex.image.data, 4, expected[1])
          expect(texture(bonds)).toBe(bondTex)
        }
      }
      expect(f.api.getInstanceAtomisticGeometry).toHaveBeenCalledOnce()
      expect(JSON.stringify(f.design)).toBe(sourceBefore)
    } finally { f.renderer.dispose() }
  })
})


it('renders corner sleeves through shared instance shaders and repaints their existing vertices', async () => {
  const f=fixture('cylinders')
  const complement=d=>d==='FORWARD'?'REVERSE':'FORWARD'
  f.design.strands.push(...f.design.strands.map(s=>({...s,id:`st-${s.id}`,strand_type:'staple',color:'#885511',
    domains:s.domains.map(d=>({...d,direction:complement(d.direction)}))})))
  f.nucleotides.push(...f.nucleotides.map(n=>({...n,strand_id:`st-${n.strand_id}`,strand_type:'staple',direction:complement(n.direction)})))
  f.design.helices=f.nucleotides.filter(n=>n.strand_type==='scaffold').map(n=>({id:n.helix_id,bp_start:0,length_bp:1,
    axis_start:n.helix_id==='h0a'?{x:-1,y:0,z:0}:n.helix_id==='h0b'?{x:0,y:1,z:0}:{x:0,y:0,z:0},
    axis_end:n.helix_id==='h0a'?{x:-4,y:0,z:0}:n.helix_id==='h0b'?{x:0,y:4,z:0}:{x:0,y:0,z:1}}))
  f.design.forced_ligations=['FORWARD','REVERSE'].map((d,i)=>({id:`op:seam:${i}`,
    three_prime_helix_id:'h0a',three_prime_bp:0,three_prime_direction:d,
    five_prime_helix_id:'h0b',five_prime_bp:0,five_prime_direction:d}))
  const axes=Object.fromEntries(f.design.helices.map(h=>[h.id,{start:Object.values(h.axis_start),end:Object.values(h.axis_end)}]))
  f.api.getAssemblyGeometry.mockResolvedValue({instances:{part:{design:f.design,nucleotides:f.nucleotides,helix_axes:axes}}})
  f.assembly.instances.push({...f.assembly.instances[0],id:'part2'})
  try {
    await f.renderer.rebuild(f.assembly)
    f.renderer.updateColoringMode('strand')
    const mesh=f.scene.getObjectByName('cornerCylinder')
    const camera=new THREE.PerspectiveCamera(); camera.position.z=20
    const gpu={getContext:()=>({}),properties:{get:()=>({})},domElement:{height:800}}
    f.renderer.setSuppressLodDemotion(true)
    f.scene.getObjectByName('backboneSpheres').onBeforeRender(gpu,f.scene,camera)
    mesh.onBeforeRender()
    expect(mesh.count).toBe(2)
    expect(mesh.material.opacity).toBe(1)
    expect(mesh.geometry.attributes.position.count).toBe(72)
    expectRgb(mesh.geometry.attributes.color.array,0,0x885511)
    const geometry=mesh.geometry
    f.renderer.updateColoringMode('cluster')
    expect(mesh.geometry).toBe(geometry)
    expectRgb(mesh.geometry.attributes.color.array,0,0xff2200)
    f.renderer.updateColoringMode('strand')
    expectRgb(mesh.geometry.attributes.color.array,0,0x885511)
  } finally {f.renderer.dispose()}
})

it('keeps colors and atomistic families independent for copies of the same source', async () => {
  const f = fixture('vdw')
  f.assembly.instances[0].coloring_mode = 'cpk'
  f.assembly.instances.push({ ...f.assembly.instances[0], id: 'copy', representation: 'stick', coloring_mode: 'cluster' })
  f.api.getInstanceGeometry = vi.fn(async () => ({ design: f.design, nucleotides: f.nucleotides, helix_axes: {} }))
  try {
    await f.renderer.rebuild(f.assembly)
    const sphere = f.scene.getObjectByName('atomImpostor_C')
    const bond = f.scene.getObjectByName('atomBond_shared')
    expect(sphere).toBeTruthy()
    expect(bond).toBeTruthy()
    const texture = mesh => {
      const shader = { uniforms: {}, vertexShader: THREE.ShaderLib.phong.vertexShader, fragmentShader: THREE.ShaderLib.phong.fragmentShader }
      mesh.material.onBeforeCompile(shader)
      return shader.uniforms.u_atomColor?.value ?? shader.uniforms.u_segColor.value
    }
    expectRgb(texture(sphere).image.data, 0, 0x505050)
    expectRgb(texture(bond).image.data, 0, 0xff2200)
    f.renderer.updateColoringMode('base')
    expectRgb(texture(sphere).image.data, 0, 0x505050)
    expectRgb(texture(bond).image.data, 0, 0xff2200)
    expect(f.api.getInstanceAtomisticGeometry).toHaveBeenCalledTimes(2)
  } finally { f.renderer.dispose() }
})

it('loads detailed surface for one copy while another keeps its coarse representation', async () => {
  const f = fixture('surface-detail')
  f.assembly.instances[0].coloring_mode = 'cluster'
  f.assembly.instances.push({ ...f.assembly.instances[0], id: 'copy', representation: 'beads', coloring_mode: 'base' })
  f.api.getInstanceGeometry = vi.fn(async () => ({ design: f.design, nucleotides: f.nucleotides, helix_axes: {} }))
  f.api.getInstanceSurfaceGeometry = vi.fn(async () => ({ vertices: [0, 0, 0, 1, 0, 0, 0, 1, 0], faces: [0, 1, 2], vertex_strand_index_table: ['s0'], vertex_strand_index: [0, 0, 0] }))
  try {
    await f.renderer.rebuild(f.assembly)
    expect(f.api.getInstanceSurfaceGeometry).toHaveBeenCalledWith('part', 'strand', .28, .2, 'chimerax')
    const surface = f.scene.getObjectByName('assemblySurface')
    expect(surface.count).toBe(1)
    expect(f.renderer.getInstanceBackboneEntries('copy').nucleotides.length).toBeGreaterThan(0)
    const before = surface.geometry.attributes.color.array.slice()
    f.renderer.updateColoringMode('strand')
    expect(surface.geometry.attributes.color.array).toEqual(before)
  } finally { f.renderer.dispose() }
})


it('preserves instance lookup when one copy leaves and rejoins a shared color group', async () => {
  const f = fixture()
  f.assembly.instances.push({ ...f.assembly.instances[0], id: 'copy' })
  f.api.getInstanceGeometry = vi.fn(async () => ({ design: f.design, nucleotides: f.nucleotides, helix_axes: {} }))
  try {
    await f.renderer.rebuild(f.assembly)
    for (const coloring_mode of ['cluster', 'inherit', 'base']) {
      f.assembly.instances[0].coloring_mode = coloring_mode
      await f.renderer.rebuild(f.assembly)
      for (const id of ['part', 'copy']) {
        expect(f.renderer.getInstanceDesign(id)).toBeTruthy()
        expect(f.renderer.getInstanceBackboneEntries(id).nucleotides.length).toBe(f.nucleotides.length)
      }
    }
  } finally { f.renderer.dispose() }
})
