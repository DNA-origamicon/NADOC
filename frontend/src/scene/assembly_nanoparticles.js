/** Part-owned particles in assembly-local display trees; no authoring mutations. */
import * as THREE from 'three'
import { createNanoparticleMaterial, createNanoparticleMesh, nanoparticleSurfaceConnector } from './nanoparticle_display.js'
import { addStreptavidinCoating, addBiotinMarkers } from './streptavidin_renderer.js'
import { createStreptavidinAtomicRenderer } from './streptavidin_atomic_renderer.js'

export function createAssemblyNanoparticles(parent, design, nucleotides, instances, matrixFromValues) {
  if (!design.nanoparticles?.some(p => p.visible !== false)) return null
  const root = new THREE.Group(); root.name = 'assembly-nanoparticles'; parent.add(root)
  const groups = new Map(), coatings = new Map(), localBox = new THREE.Box3()
  for (const instance of instances) {
    const group = new THREE.Group(); group.userData.assemblyInstance = instance.id
    group.matrixAutoUpdate = false
    group.matrix.copy(matrixFromValues(instance.transform?.values))
    group.visible = instance.visible !== false
    groups.set(instance.id, group)
    const atoms = []; coatings.set(instance.id, atoms)
    for (const particle of design.nanoparticles ?? []) {
      if (particle.visible === false) continue
      const mesh = createNanoparticleMesh(particle, createNanoparticleMaterial(particle))
      mesh.userData.assemblyInstance = instance.id
      addStreptavidinCoating(mesh, particle.coating)
      addBiotinMarkers(mesh, particle, instance.representation ?? 'full', nucleotides)
      if (particle.coating) atoms.push(createStreptavidinAtomicRenderer(mesh, particle.coating))
      group.add(mesh)
      for (const conjugation of design.nanoparticle_conjugations ?? []) {
        if (conjugation.nanoparticle_id !== particle.id) continue
        for (const record of conjugation.surface_strands ?? []) {
          const { sulfur, dna } = nanoparticleSurfaceConnector(particle, conjugation, record, nucleotides)
          const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([sulfur, dna]),
            new THREE.LineBasicMaterial({ color: 0x66c7ff }))
          line.userData = { nanoparticleId: particle.id, strandId: record.strand_id, assemblyInstance: instance.id }
          group.add(line)
        }
      }
    }
    // Compute in source coordinates, independent of the occurrence transform.
    const saved = group.matrix.clone(); group.matrix.identity(); group.updateWorldMatrix(false, true)
    localBox.union(new THREE.Box3().setFromObject(group))
    group.matrix.copy(saved); group.matrixWorldNeedsUpdate = true; root.add(group)
  }
  function setRepresentation(id, representation) {
    for (const atomic of coatings.get(id) ?? []) atomic.setMode(representation)
    groups.get(id)?.traverse(obj => {
      if (obj.name === 'biotin-pockets') obj.visible = representation === 'full'
      if (obj.name === 'streptavidin-coating') obj.visible = !['vdw', 'ballstick', 'stick'].includes(representation)
    })
  }
  for (const instance of instances) setRepresentation(instance.id, instance.representation ?? 'full')
  return {
    root, localBox,
    setTransform(id, matrix) { const group = groups.get(id); if (group) { group.matrix.copy(matrix); group.matrixWorldNeedsUpdate = true } },
    setVisible(id, visible) { const group = groups.get(id); if (group) group.visible = visible },
    setRepresentation,
    dispose() {
      for (const list of coatings.values()) for (const atomic of list) atomic.dispose()
      root.traverse(obj => { obj.geometry?.dispose(); obj.material?.dispose() })
      root.removeFromParent(); root.clear(); groups.clear(); coatings.clear()
    },
  }
}
