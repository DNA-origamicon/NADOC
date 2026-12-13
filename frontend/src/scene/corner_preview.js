import { expandCompactNucleotides } from '../viewer/geometry_codec.js'
import { miterCylinderGeometry } from './corner_cylinder_geometry.js'
import * as THREE from 'three'
import { buildHelixObjects } from './helix_renderer.js'
import { buildCrossoverConnections } from './crossover_connections.js'
import { buildNativeConnectionLines, writeNativeConnectionArc } from './native_connection_lines.js'
import { _resetStapleColorPins } from './helix_renderer/palette.js'

function disposeRoot(root) {
  const geometry = new Set(), materials = new Set()
  root.traverse(node => {
    if (node._instanceAlpha && node.geometry?.getAttribute('instanceAlpha') === node._instanceAlpha)
      node.geometry.userData = { ...node.geometry.userData, shared: false }
    if (node.geometry && !node.geometry.userData?.shared) geometry.add(node.geometry)
    for (const value of Array.isArray(node.material) ? node.material : [node.material]) if (value) materials.add(value)
    if (node.isInstancedMesh) node.dispose()
  })
  geometry.forEach(value => value.dispose()); materials.forEach(value => value.dispose())
  root.removeFromParent(); root.clear()
}

function addPlane(root, guide) {
  const center = new THREE.Vector3(...guide.center_nm)
  const radius = Math.max(2, ...guide.cuts.flatMap(cut => [cut.incoming_nm, cut.outgoing_nm])
    .map(point => new THREE.Vector3(...point).distanceTo(center))) + 2
  const plane = new THREE.Mesh(new THREE.PlaneGeometry(2 * radius, 2 * radius),
    new THREE.MeshBasicMaterial({ color: 0x9fc9ed, side: THREE.DoubleSide,
      transparent: true, opacity: .12, depthWrite: false }))
  plane.name = 'corner-plane'
  plane.position.copy(center)
  plane.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), new THREE.Vector3(...guide.plane_normal))
  plane.add(new THREE.LineSegments(new THREE.EdgesGeometry(plane.geometry),
    new THREE.LineBasicMaterial({ color: 0x9fc9ed, transparent: true, opacity: .65 })))
  root.add(plane)
}

/** Own only private meshes. The live Design and its geometry remain untouched. */
export function createCornerPreview({ scene, getLiveRoot, onFullBuilt, helixDisplay = false }) {
  let root = null, live = null, wasVisible = false, palette = null, lastGuide = null
  function clear() {
    if (root) disposeRoot(root)
    if (palette) _resetStapleColorPins(palette)
    root = null; palette = null; lastGuide = null
    if (live && getLiveRoot() === live) live.visible = wasVisible
    live = null
  }
  function install(next, hideLive) {
    clear(); root = next; scene.add(root)
    if (hideLive) { live = getLiveRoot(); wasVisible = live?.visible ?? false; if (live) live.visible = false }
  }
  function guide(value) {
    const started = performance.now()
    const next = new THREE.Group(); next.name = 'corner-cylinder-preview'
    try {
      for (const cut of value.cuts) {
        const incoming = cut.incoming_path_nm, outgoing = cut.outgoing_path_nm
        const points = [...incoming, ...outgoing]
        const colors = points.map((_,i) => i < incoming.length ? 0x318acb : 0xe7a346)
        let geometry = miterCylinderGeometry(points,1,colors,true)
        if (!geometry) continue
        // Duplicate vertices at the trim boundaries so the bridge colour
        // cannot interpolate along either rigid arm.
        if (value.trim) {
          const indexed = geometry
          geometry = indexed.toNonIndexed()
          indexed.dispose()
          const rgb = geometry.getAttribute('color')
          const tint = new THREE.Color()
          for (const { start, count, materialIndex } of geometry.groups) {
            tint.setHex(materialIndex === 0 ? 0x318acb : materialIndex === 4 ? 0xe7a346 : 0x43bfa9)
            for (let j = start; j < start + count; j++) rgb.setXYZ(j, tint.r, tint.g, tint.b)
          }
        }
        const mesh = new THREE.Mesh(geometry,new THREE.MeshStandardMaterial({vertexColors:true,side:THREE.DoubleSide,transparent:true,opacity:.65}))
        mesh.name = 'corner-guide-connected-cylinder'; next.add(mesh)
      }
      addPlane(next, value)
      install(next, true); lastGuide = value
      performance.clearMeasures('nadoc.corner.preview.guide')
      performance.measure('nadoc.corner.preview.guide', { start: started, end: performance.now() })
    } catch (error) { disposeRoot(next); throw error }
  }
  function full(component) {
    const started = performance.now()
    if (component?.component_kind !== 'corner-preview-dna' || component.component_version !== 1)
      throw new Error('Unsupported Corner preview display.')
    const next = new THREE.Group(); next.name = 'corner-full-preview'
    const guide = lastGuide
    const token = Symbol('corner preview palette')
    try {
      const topology = structuredClone(component.display_topology)
      const geometry = component.nucleotides_compact
        ? expandCompactNucleotides(component.nucleotides_compact) : structuredClone(component.nucleotides)
      const axes = Object.fromEntries(component.helix_axes.map(axis => [axis.helix_id,
        { start: axis.start, end: axis.end, samples: axis.samples, segments: axis.segments, ovhgAxes: axis.ovhg_axes }]))
      const native = buildHelixObjects(geometry, { ...topology, id: token }, next, {}, [], axes, 'full',
        { curvedCylinders: helixDisplay, axisMeshes: helixDisplay })
      const extras = buildCrossoverConnections(topology, geometry, native.getPaletteColors(), {})
      if (extras) next.add(extras.group)
      const inserted = new Set((component.seam_inserts ?? []).map(row => row.connection_id))
      for (const id of inserted) if (!extras?.arcData.some(arc => arc.xoId === id))
        throw new Error('Corner preview omitted an unpaired seam.')
      const site = nuc => JSON.stringify([nuc.helix_id, nuc.bp_index, nuc.direction])
      const pair = (a, b) => JSON.stringify([site(a), site(b)].sort())
      // Native strand continuations carry endpoint identities, not crossover
      // record IDs. Inserted seams already own their complete connector chain.
      const insertedPairs = new Set((extras?.arcData ?? []).map(arc => pair(arc.nucA, arc.nucB)))
      const connections = native.getCrossHelixConnections().filter(arc => !insertedPairs.has(pair(arc.fromNuc, arc.toNuc)))
      const lines = buildNativeConnectionLines(connections, 'corner')
      if (lines) {
        next.add(lines.line)
        for (const arc of connections) writeNativeConnectionArc(lines.positions, arc.vertIdx, arc.from,
          arc.from.clone().add(arc.to).multiplyScalar(.5), arc.to)
        lines.geo.attributes.position.needsUpdate = true
      }
      next.traverse(node => { if (node.userData.setupOnly) node.visible = false })
      if (guide) addPlane(next, guide)
      install(next, true); palette = token; lastGuide = guide
      onFullBuilt?.({ root: next, native, extras, connections, lines })
      performance.clearMeasures('nadoc.corner.preview.full')
      performance.measure('nadoc.corner.preview.full', { start: started, end: performance.now(),
        detail: { source: component.placement_source ?? 'native', nucleotides: geometry.length } })
    } catch (error) { disposeRoot(next); _resetStapleColorPins(token); throw error }
  }
  return { guide, full, installDisplay: next => install(next, true), clear, dispose: clear }
}
