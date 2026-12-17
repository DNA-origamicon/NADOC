import { nanoparticleTetherModel, createNanoparticleTetherMotion } from './nanoparticle_tether_motion.js'
import { getNanoparticleMotionConstraints } from '../api/client.js'
import { placementIntegrityFailure } from '../viewer/native_placement.js'
import * as THREE from 'three'
import { createMultiColorGlowLayer } from './glow_layer.js'
import { initProteinGizmo } from './protein_gizmo.js'
import { primaryRefOfKind } from './selection_model.js'
import { deferrableContextMenu } from './right_click_menu.js'
import { patchNanoparticle, deleteNanoparticle } from '../api/client.js'
import { promptGoldNanosphereDiameter } from '../ui/nanoparticle_dialog.js'
import { addStreptavidinCoating, addBiotinMarkers, applyCoatingTransforms } from './streptavidin_renderer.js'
import { changedNanoparticleIds } from './nanoparticle_render_dependencies.js'
import { createStreptavidinAtomicRenderer } from './streptavidin_atomic_renderer.js'
import { openStreptavidinDialog } from '../ui/streptavidin_dialog.js'
import { createNanoparticleMaterial, createNanoparticleMesh, nanoparticleSurfaceConnector, nanoparticlePoseMatrix as poseMatrix } from './nanoparticle_display.js'

export function initNanoparticleSubsystem({ scene, store, controls, camera, canvas, selectionController, designRenderer = null, rightSidebar = null, openConjugateManager = null, attachToOverhang = null }) {
  const root = new THREE.Group()
  root.name = 'nanoparticles'
  scene.add(root)
  const connectorRoot = new THREE.Group(); connectorRoot.name = 'nanoparticle-connections'; scene.add(connectorRoot)
  const linkerAtomRoot = new THREE.Group(); linkerAtomRoot.name = 'nanoparticle-linker-atoms'; linkerAtomRoot.visible = false; scene.add(linkerAtomRoot)
  const meshes = new Map()
  const renderedParticles = new Map()
  let representation = 'full'
  let coatingTransforms = {}
  let oxdnaPoses = new Map()
  let highlighted = null
  let moveRotatePanel = null
  let liveHelixIds = []
  let livePivot = null
  let movementConstraints = new Map()
  let tetherLoad = null
  let tetherDesign = null
  let tetherParticle = null

  // The editor has no studio environment: diffuse colour and a small emissive
  // fill keep gold readable, while broad highlights retain the sphere's shape.
  // Photo mode supplies its own physically metallic material and studio lighting.
  const material = createNanoparticleMaterial({ kind: 'gold_nanosphere' })
  const selectedMaterial = material.clone()
  selectedMaterial.emissiveIntensity = 0.35
  const dotMaterials = new Map()
  const dotGlows = new Map()
  let fluorescenceOn = false
  let goldQuenching = new Map()
  function particleMaterial(particle, selected) {
    if (particle.kind !== 'quantum_dot') return selected ? selectedMaterial : material
    const color = particle.quantum_dot?.display_color ?? '#58d65d'
    const key = particle.id
    if (!dotMaterials.has(key)) dotMaterials.set(key, createNanoparticleMaterial(particle, { selected, fluorescence: fluorescenceOn }))
    const mat = dotMaterials.get(key)
    mat.color.set(color)
    mat.emissive.set(color)
    mat.emissiveIntensity = fluorescenceOn ? 1.5 * (goldQuenching.get(particle.id)?.brightness ?? 1) : selected ? 0.5 : 0.12
    if (mat.toneMapped !== !fluorescenceOn) { mat.toneMapped = !fluorescenceOn; mat.needsUpdate = true }
    return mat
  }

  function refreshAppearance() {
    const id = primaryRefOfKind(store.getState(), 'nanoparticle')?.id ?? null
    for (const particle of store.getState().currentDesign?.nanoparticles ?? []) {
      const mesh = meshes.get(particle.id)
      if (!mesh) continue
      const next = particleMaterial(particle, particle.id === id)
      // While Appearance owns gold's studio material, selection only changes the
      // editor material restored on exit (selection stays visible as an outline).
      if (particle.kind !== 'quantum_dot' && mesh.userData.setPhotoEditorMaterial) mesh.userData.setPhotoEditorMaterial(next)
      else mesh.material = next
      if (particle.kind !== 'quantum_dot') continue
      if (fluorescenceOn) {
        if (!dotGlows.has(particle.id)) dotGlows.set(particle.id, createMultiColorGlowLayer(mesh))
        dotGlows.get(particle.id).setEntries([{
          pos: new THREE.Vector3(),
          emissionColor: mesh.material.emissive.getHex(),
          scale: particle.diameter_nm * 2.5,
          brightness: goldQuenching.get(particle.id)?.brightness ?? 1,
        }])
        // Halos are attached to the particle, so live previews move them too.
        // Only the physical sphere participates in selection/raycasting.
        for (const child of mesh.children) child.raycast = () => {}
      } else {
        dotGlows.get(particle.id)?.clear()
        dotGlows.delete(particle.id)
      }
    }
  }

  // The shared Move/Rotate session owns Apply/Cancel/Reset. A second listener
  // here races its commit and can close the session before the request finishes.

  let externalView = null
  function rebuild(changedIds = null) {
    tetherLoad = null; tetherDesign = null
    const view = externalView ?? store.getState()
    const affected = id => !changedIds || changedIds.has(id)
    const particlesById = new Map((view.currentDesign?.nanoparticles ?? []).map(p => [p.id, p]))
    const equal = (a, b) => a === b || JSON.stringify(a) === JSON.stringify(b)
    for (const [id, glow] of dotGlows) if (affected(id)) { glow.clear(); dotGlows.delete(id) }
    for (const [id, mesh] of meshes) {
      if (!affected(id)) continue
      const before = renderedParticles.get(id), particle = particlesById.get(id)
      // A rigid pose update retains the sphere and its compiled coating. DNA
      // markers carry native geometry and are rebuilt when they are present.
      if (before && particle?.visible && before.kind === particle.kind &&
          before.diameter_nm === particle.diameter_nm && equal(before.coating, particle.coating) &&
          !before.biotin_dna?.length && !particle.biotin_dna?.length) {
        mesh.matrix.copy(poseMatrix(particle)); mesh.matrixAutoUpdate = false
        if (oxdnaPoses.has(id)) mesh.matrix.fromArray(oxdnaPoses.get(id)).transpose()
        mesh.updateMatrixWorld(true)
        renderedParticles.set(id, particle)
        continue
      }
      mesh.userData.strepAtoms?.dispose()
      root.remove(mesh); mesh.geometry.dispose()
      for (const child of mesh.children) if (['streptavidin-coating', 'biotin-pockets'].includes(child.name)) child.traverse(obj => { obj.geometry?.dispose(); obj.material?.dispose() })
      meshes.delete(id); renderedParticles.delete(id)
    }
    const ids = new Set((view.currentDesign?.nanoparticles ?? []).map(p => p.id))
    for (const [id, mat] of dotMaterials) {
      if (!ids.has(id)) { mat.dispose(); dotMaterials.delete(id) }
    }
    for (const layer of [connectorRoot, linkerAtomRoot]) for (const object of [...layer.children]) {
      if (!affected(object.userData.nanoparticleId)) continue
      object.removeFromParent()
      object.traverse(child => { child.geometry?.dispose(); child.material?.dispose() })
    }
    for (const particle of view.currentDesign?.nanoparticles ?? []) {
      if (!affected(particle.id) || !particle.visible || meshes.has(particle.id)) continue
      const mesh = createNanoparticleMesh(particle, particleMaterial(particle, particle.id === highlighted))
      if (oxdnaPoses.has(particle.id)) {
        mesh.matrix.copy(new THREE.Matrix4().fromArray(oxdnaPoses.get(particle.id)).transpose())
        mesh.matrixAutoUpdate = false
      }
      addStreptavidinCoating(mesh, particle.coating)
      if (particle.coating) {
        mesh.userData.strepAtoms = createStreptavidinAtomicRenderer(mesh, particle.coating)
        mesh.userData.strepAtoms.setMode(representation)
        mesh.getObjectByName('streptavidin-coating').visible = !['vdw', 'ballstick', 'stick'].includes(representation)
      }
      addBiotinMarkers(mesh, particle, representation, view.currentGeometry ?? [])
      if (particle.coating) applyCoatingTransforms(mesh, particle, coatingTransforms)
      root.add(mesh)
      meshes.set(particle.id, mesh)
      renderedParticles.set(particle.id, particle)
    }
    const design = view.currentDesign
    const geometry = view.currentGeometry ?? []
    const geometryByStrand = new Map(), geometryByOverhang = new Map()
    for (const nuc of geometry) {
      if (!geometryByStrand.has(nuc.strand_id)) geometryByStrand.set(nuc.strand_id, [])
      geometryByStrand.get(nuc.strand_id).push(nuc)
      if (nuc.overhang_id) {
        if (!geometryByOverhang.has(nuc.overhang_id)) geometryByOverhang.set(nuc.overhang_id, [])
        geometryByOverhang.get(nuc.overhang_id).push(nuc)
      }
    }
    if (!changedIds) movementConstraints = new Map()
    else for (const id of changedIds) movementConstraints.delete(id)
    for (const particle of design?.nanoparticles ?? []) {
      if (!affected(particle.id)) continue
      const applied = (design.nanoparticle_connection_versions ?? []).filter(v => v.nanoparticle_id === particle.id && v.applied)
      if (applied.length !== 1) continue
      const version = applied[0]
      const conjugation = (design.nanoparticle_conjugations ?? []).find(c => c.nanoparticle_id === particle.id)
      const record = conjugation?.surface_strands?.find(r => r.strand_id === version.strand_id)
      const ohNucs = geometryByOverhang.get(version.overhang_id) ?? []
      const tip = ohNucs.find(n => n.is_five_prime || n.is_three_prime) ?? ohNucs[0]
      const rootNuc = tip && ohNucs.reduce((best, n) =>
        Math.abs((n.bp_index ?? 0) - (tip.bp_index ?? 0)) > Math.abs((best.bp_index ?? 0) - (tip.bp_index ?? 0)) ? n : best, tip)
      if (!record || !rootNuc?.backbone_position) continue
      const rootPoint = new THREE.Vector3(...(version.constraint_root_nm ?? rootNuc.backbone_position))
      const attachment = record.backbone_attachment_local_nm
      if (!Array.isArray(attachment) || attachment.length !== 3 || !attachment.every(Number.isFinite)) {
        placementIntegrityFailure({ strand_id: record.strand_id }, 'backbone_attachment_local_nm', attachment,
          'Nanoparticle movement requires its exact saved native backbone attachment; reapply the connection')
      }
      const jointPoint = new THREE.Vector3(...attachment).applyMatrix4(poseMatrix(particle))
      const handleNucs = geometryByStrand.get(version.strand_id) ?? []
      const handleJointNuc = handleNucs.find(n => conjugation.attach_end === '3p' ? n.is_three_prime : n.is_five_prime)
      if (handleJointNuc?.backbone_position?.length !== 3 || !handleJointNuc.backbone_position.every(Number.isFinite)) {
        placementIntegrityFailure(handleJointNuc ?? { strand_id: version.strand_id }, 'backbone_position', null,
          'Nanoparticle movement requires the actual canonical handle joint')
      }
      const rigidJoint = new THREE.Vector3(...handleJointNuc.backbone_position)
      const cluster = (design.cluster_transforms ?? []).find(c => c.overhang_duplex_driver_id === version.overhang_id)
      movementConstraints.set(particle.id, {
        mode: 'two_ball_joint', root: rootPoint.toArray(), joint: jointPoint.toArray(),
        radius_nm: version.constraint_radius_nm ?? rootPoint.distanceTo(rigidJoint),
        helix_id: cluster?.helix_ids?.[0] ?? rootNuc.helix_id,
        domain_ids: cluster?.domain_ids ?? [], overhang_id: version.overhang_id,
      })
    }
    for (const conjugation of design?.nanoparticle_conjugations ?? []) {
      const particle = particlesById.get(conjugation.nanoparticle_id); if (!particle?.visible) continue
      if (!affected(particle.id)) continue
      const matrix = poseMatrix(particle), radius = particle.diameter_nm / 2
      for (const record of conjugation.surface_strands ?? []) {
        const { sulfur, dna, dir } = nanoparticleSurfaceConnector(particle, conjugation, record,
          geometryByStrand.get(record.strand_id) ?? [])
        const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([sulfur, dna]), new THREE.LineBasicMaterial({ color: 0x66c7ff }))
        line.userData = { nanoparticleId: particle.id, strandId: record.strand_id,
          sulfurPosition: sulfur.toArray(), backbonePosition: dna.toArray(),
          measuredLengthNm: sulfur.distanceTo(dna) }; connectorRoot.add(line)
        const steps = Math.max(1, Math.round(conjugation.spacer_nm / .35))
        const atomPositions = []
        for (let i = 0; i <= steps; i++) {
          const t = i / steps, isSulfur = i === 0
          const atom = new THREE.Mesh(new THREE.SphereGeometry(isSulfur ? .18 : .12, 10, 7), new THREE.MeshStandardMaterial({ color: isSulfur ? 0xffd43b : (conjugation.scheme.includes('peg') && i % 3 === 0 ? 0xff4040 : 0x777777) }))
          atom.name = isSulfur ? `np-thiol-sulfur:${record.strand_id}` : `np-linker-atom:${record.strand_id}:${i}`
          atom.position.lerpVectors(sulfur, dna, t); atom.userData = { nanoparticleId: particle.id, element: isSulfur ? 'S' : (conjugation.scheme.includes('peg') && i % 3 === 0 ? 'O' : 'C'), strandId: record.strand_id }
          atomPositions.push(atom.position.clone()); linkerAtomRoot.add(atom)
        }
        const surfaceInside = dir.clone().multiplyScalar(Math.max(0, radius - .22)).applyMatrix4(matrix)
        const bondPoints = [surfaceInside, atomPositions[0]]
        for (let i = 1; i < atomPositions.length; i++) bondPoints.push(atomPositions[i - 1], atomPositions[i])
        const bonds = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(bondPoints), new THREE.LineBasicMaterial({ color: 0xd8d8d8 }))
        bonds.name = `np-thiol-linker-bonds:${record.strand_id}`
        bonds.userData = { nanoparticleId: particle.id, strandId: record.strand_id, surfaceAttachment: true }
        linkerAtomRoot.add(bonds)
      }
    }
    syncSelection(true)
  }

  function centroid(id) {
    const mesh = meshes.get(id)
    return mesh?.getWorldPosition(new THREE.Vector3()) ?? null
  }

  const previewFrame = update => {
    const display = designRenderer?.getDisplayGeometry?.()
    return display ? display.transaction('nanoparticle-preview', update) : update()
  }
  const gizmo = initProteinGizmo(store, controls, {
    patchAttachment: patchNanoparticle,
    noun: 'Nanoparticle',
    onCommitted: () => { liveHelixIds = []; livePivot = null; rebuild() },
    onCancelled: () => {
      if (liveHelixIds.length && livePivot) {
        designRenderer?.applyClusterTransform?.(
          liveHelixIds, livePivot, livePivot, new THREE.Quaternion(),
        )
      }
      liveHelixIds = []; livePivot = null; rebuild()
    },
    onLiveStart: id => {
      meshes.get(id)?.updateMatrixWorld(true)
      liveHelixIds = (store.getState().currentDesign?.nanoparticle_conjugations ?? [])
        .filter(item => item.nanoparticle_id === id)
        .flatMap(item => item.surface_strands ?? [])
        .filter(item => !item.bound_overhang_id)
        .map(item => item.helix_id)
      livePivot = centroid(id)
      if (liveHelixIds.length) designRenderer?.captureClusterBase?.(liveHelixIds)
      const constraint = movementConstraints.get(id)
      let append = liveHelixIds.length > 0
      for (const link of constraint?.model?.links ?? []) {
        designRenderer?.getHelixCtrl?.()?.captureClusterBase(
          link.cluster.helix_ids, link.cluster.domain_ids?.length ? link.cluster.domain_ids : null, append,
        )
        append = true
      }
      if (constraint?.helix_id) designRenderer?.getHelixCtrl?.()?.captureClusterBase(
        [constraint.helix_id], constraint.domain_ids?.length ? constraint.domain_ids : null,
        liveHelixIds.length > 0,
      )
    },
    onLive: (matrix, detail) => previewFrame(() => {
      const mesh = meshes.get(gizmo.getAttachmentId())
      if (mesh) {
        mesh.matrix.copy(matrix).multiply(poseMatrix(store.getState().currentDesign?.nanoparticles?.find(p => p.id === mesh.userData.nanoparticleId)))
        mesh.matrixAutoUpdate = false
        mesh.updateMatrixWorld(true)
      }
      for (const connector of connectorRoot.children) {
        if (connector.userData.nanoparticleId !== gizmo.getAttachmentId()) continue
        connector.matrix.copy(matrix); connector.matrixAutoUpdate = false
        connector.updateMatrixWorld(true)
      }
      if (liveHelixIds.length && detail?.pivot && detail?.position && detail?.rotation) {
        designRenderer?.applyClusterTransform?.(
          liveHelixIds, detail.pivot, detail.position, detail.rotation,
        )
      }
      for (const link of detail?.links ?? []) {
        const origin = new THREE.Vector3(...link.origin), position = new THREE.Vector3(...link.pose.pos)
        const rotation = new THREE.Quaternion(...link.pose.quat)
        designRenderer?.getHelixCtrl?.()?.applyClusterTransform(
          link.cluster.helix_ids, origin, position, rotation,
          link.cluster.domain_ids?.length ? link.cluster.domain_ids : null,
        )
        const connector = connectorRoot.children.find(c => c.userData.strandId === link.strandId)
        if (connector) {
          const sulfur = new THREE.Vector3(...connector.userData.sulfurPosition).applyMatrix4(matrix)
          const dna = new THREE.Vector3(...connector.userData.backbonePosition).sub(origin).applyQuaternion(rotation).add(position)
          connector.matrix.identity(); connector.geometry.setFromPoints([sulfur, dna]); connector.updateMatrixWorld(true)
        }
      }
      const constraint = detail?.constraint
      if (constraint?.helix_id && detail.constrainedJoint) {
        const rootPoint = new THREE.Vector3(...constraint.root)
        const initial = new THREE.Vector3(...constraint.joint).sub(rootPoint)
        const current = detail.constrainedJoint.clone().sub(rootPoint)
        if (initial.lengthSq() > 1e-24 && current.lengthSq() > 1e-24) {
          const swing = new THREE.Quaternion().setFromUnitVectors(initial.normalize(), current.normalize())
          designRenderer?.getHelixCtrl?.()?.applyClusterTransform(
            [constraint.helix_id], rootPoint, rootPoint, swing,
            constraint.domain_ids?.length ? constraint.domain_ids : null,
          )
        }
      }
    }),
    onLiveEnd: () => {},
    onTransform: (translation, rotation) => {
      const euler = new THREE.Euler().setFromQuaternion(new THREE.Quaternion(...rotation), 'XYZ')
      moveRotatePanel?.setTransformValues?.(...translation,
        ...[euler.x, euler.y, euler.z].map(THREE.MathUtils.radToDeg))
    },
  })

  function syncSelection(reanchor = false) {
    const id = primaryRefOfKind(store.getState(), 'nanoparticle')?.id ?? null
    highlighted = id
    const particles = store.getState().currentDesign?.nanoparticles ?? []
    refreshAppearance()
    const moveActive = !!store.getState().translateRotateActive
    if (id && meshes.has(id) && moveActive) {
      if (gizmo.getAttachmentId() && gizmo.getAttachmentId() !== id) {
        gizmo.cancel()
        return
      }
      const state = store.getState(), design = state.currentDesign
      const versions = (design.nanoparticle_connection_versions ?? []).filter(v => v.applied && v.nanoparticle_id === id)
      if (versions.length && movementConstraints.get(id)?.mode !== 'tether_network') {
        if (tetherDesign !== design || tetherParticle !== id) {
          tetherDesign = design; tetherParticle = id; tetherLoad = null
        }
        if (!tetherLoad) {
          tetherLoad = getNanoparticleMotionConstraints(id).then(constraints => {
            if (store.getState().currentDesign !== design) {
              tetherLoad = null
              syncSelection(true)
              return
            }
            const model = nanoparticleTetherModel(design, state.currentGeometry, id, constraints)
            movementConstraints.set(id, {mode:'tether_network',model,motion:createNanoparticleTetherMotion(model)})
            syncSelection(true)
          }).catch(error => {
            const hint = document.getElementById('mr-session-hint')
            if (store.getState().currentDesign === design && hint) hint.textContent = error.message
          })
        }
        return
      }

      if (reanchor || gizmo.getAttachmentId() !== id) gizmo.attach(
        id, scene, camera, canvas, centroid(id), movementConstraints.get(id) ?? null,
      )
      moveRotatePanel?.setProteinController?.(gizmo)
      moveRotatePanel?.setSessionMode?.('protein')
      moveRotatePanel?.setTransformValues?.(0, 0, 0, 0, 0, 0)
      rightSidebar?.open?.('properties')
      const panel = document.getElementById('move-rotate-panel')
      if (panel) { panel.style.display = ''; panel.dataset.nanoparticleActive = 'true' }
      const selectionBox = document.getElementById('mr-current-selection')
      const particle = particles.find(p => p.id === id)
      if (selectionBox) selectionBox.textContent = `${particle?.kind === 'quantum_dot'
        ? `Quantum dot · ${particle.quantum_dot?.product_name ?? ''}` : 'Gold nanosphere'} · ${id}`
      const hint = document.getElementById('mr-session-hint')
      if (hint) hint.textContent = movementConstraints.has(id)
        ? 'Move the nanoparticle while preserving its existing attachments.'
        : 'Drag the nanoparticle gizmo. Press T or R to change mode.'
    } else if (gizmo.isAttached()) gizmo.cancel()
    if (!id || !meshes.has(id) || !moveActive) {
      if (moveRotatePanel?.getProteinController?.() === gizmo) {
        moveRotatePanel.setProteinController(null)
      }
      const panel = document.getElementById('move-rotate-panel')
      if (panel?.dataset.nanoparticleActive === 'true') {
        panel.style.display = 'none'
        delete panel.dataset.nanoparticleActive
      }
    }
  }

  function pickAt(event) {
    const rect = canvas.getBoundingClientRect()
    const ndc = new THREE.Vector2(
      ((event.clientX - rect.left) / rect.width) * 2 - 1,
      -((event.clientY - rect.top) / rect.height) * 2 + 1,
    )
    const raycaster = new THREE.Raycaster()
    raycaster.setFromCamera(ndc, camera)
    return raycaster.intersectObjects([...meshes.values()], false)[0]?.object ?? null
  }

  canvas.addEventListener('contextmenu', deferrableContextMenu(canvas, event => {
    const mesh = pickAt(event)
    if (!mesh) return
    event.preventDefault(); event.stopPropagation()
    const id = mesh.userData.nanoparticleId
    selectionController.replace([{ kind: 'nanoparticle', id }])
    document.querySelector('.nanoparticle-context-menu')?.remove()
    const menu = document.createElement('div')
    menu.className = 'context-menu nanoparticle-context-menu'
    menu.style.cssText = `position:fixed;left:${event.clientX}px;top:${event.clientY}px;z-index:10000`
    const particles = store.getState().currentDesign?.nanoparticles ?? []
    const index = particles.findIndex(p => p.id === id)
    const heading = document.createElement('div')
    heading.className = 'nanoparticle-context-heading'
    heading.textContent = index >= 0 ? `Nanoparticle ${index + 1}` : 'Nanoparticle'
    heading.title = `Persistent ID: ${id}`
    heading.style.cssText = 'padding:8px 16px;background:#23262b;color:#e6e6e6;font-weight:600;border-bottom:1px solid #484f58'
    menu.appendChild(heading)
    let onOutside = null
    const dismiss = () => {
      menu.remove()
      if (onOutside) document.removeEventListener('pointerdown', onOutside, true)
    }
    const add = (label, action, disabled = false) => {
      const button = document.createElement('button')
      button.className = 'context-menu-item'
      button.textContent = label
      button.disabled = disabled
      button.style.cssText = 'display:block;width:100%;padding:6px 16px;border:0;background:#23262b;color:#e6e6e6;text-align:left;white-space:nowrap;cursor:pointer'
      if (disabled) button.style.cssText += ';color:#777;cursor:not-allowed'
      button.onclick = async () => { if (disabled) return; dismiss(); await action() }
      menu.appendChild(button)
    }
    const particle = particles[index]
    const isDot = particle?.kind === 'quantum_dot'
    add(isDot ? 'Edit scene diameter…' : 'Edit diameter…', async () => {
      const current = particle?.diameter_nm
      const title = isDot
        ? `Edit ${particle.quantum_dot?.product_name ?? 'quantum dot'} scene diameter (${particle.quantum_dot?.diameter_range_nm?.join('–')} nm)`
        : 'Edit gold nanosphere diameter'
      const diameter = await promptGoldNanosphereDiameter({ current, title })
      if (diameter != null && diameter !== current) await patchNanoparticle(id, { diameter_nm: diameter })
    })
    if (isDot) add('Streptavidin coating…', () => openStreptavidinDialog(particle))
    if (!isDot) add('Attach to overhang', () => attachToOverhang?.(id), !!particle?.coating)
    if (!isDot) add('Conjugate Manager…', () => openConjugateManager?.(id))
    add('Hide', async () => {
      await patchNanoparticle(id, { visible: false })
      selectionController.clear()
    })
    add('Delete', () => deleteNanoparticle(id))
    document.body.appendChild(menu)
    onOutside = event => {
      if (menu.contains(event.target)) return
      dismiss()
    }
    // Delay registration so the contextmenu gesture that opened the menu cannot
    // immediately dismiss it. A pointerdown INSIDE must survive through click;
    // removing the button on pointerdown prevents its click handler from firing.
    setTimeout(() => document.addEventListener('pointerdown', onOutside, true), 0)
  }, { capture: true }), { capture: true })

  store.subscribe((next, prev) => {
    if (externalView) return
    // Persisted metadata and identical geometry responses must retain the PDB
    // prototype and compiled materials. Actual placement/topology edits rebuild.
    const changed = changedNanoparticleIds(next, prev)
    if (changed.size) rebuild(changed)
    else if (next.selection !== prev.selection
        || next.translateRotateActive !== prev.translateRotateActive) syncSelection()
  })
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && primaryRefOfKind(store.getState(), 'nanoparticle')) {
      selectionController.clear()
    }
  }, { capture: true })
  window.addEventListener('nadoc:representation-change', event => {
    // Atomistic representations now receive real C3-thiol/phosphodiester atoms
    // from the backend model.  Keep this legacy overlay hidden or it would draw a
    // second, non-topological linker on top of the simulation structure.
    linkerAtomRoot.visible = false
    representation = event.detail?.representation ?? representation
    for (const mesh of meshes.values()) {
      const group = mesh.getObjectByName('biotin-pockets')
      if (group) group.visible = representation === 'full'
      mesh.userData.strepAtoms?.setMode(representation)
      const trace = mesh.getObjectByName('streptavidin-coating')
      if (trace) trace.visible = !['vdw', 'ballstick', 'stick'].includes(representation)
    }
  })
  window.addEventListener('nadoc:coating-oxdna-transforms', event => {
    coatingTransforms = event.detail ?? {}
    for (const particle of store.getState().currentDesign?.nanoparticles ?? []) {
      const mesh = meshes.get(particle.id)
      if (mesh && particle.coating) applyCoatingTransforms(mesh, particle, coatingTransforms)
    }
  })
  rebuild()
  return {
    root, meshes, gizmo, rebuild, connectorRoot, linkerAtomRoot,
    async unhideAll() {
      const hidden = (store.getState().currentDesign?.nanoparticles ?? []).filter(p => !p.visible)
      // Each response replaces the design in the store; preserve request order.
      for (const particle of hidden) await patchNanoparticle(particle.id, { visible: true })
    },
    renderExternalGeometry(design, geometry) {
      externalView = { currentDesign: design, currentGeometry: geometry }
      rebuild()
    },
    clearExternalGeometry() {
      if (!externalView) return
      externalView = null
      rebuild()
    },
    getOxdnaPoses: () => Object.fromEntries(oxdnaPoses),
    applyOxdnaPoses(poses) {
      if (!poses?.length) { this.clearOxdnaPoses(); return }
      oxdnaPoses = new Map((poses || []).map(p => [p.id, p.pose]))
      for (const p of poses || []) {
        const mesh = meshes.get(p.id)
        if (!mesh || p.pose?.length !== 16) continue
        mesh.matrix.copy(new THREE.Matrix4().fromArray(p.pose).transpose())
        mesh.matrixAutoUpdate = false
      }
      if (poses?.length) { connectorRoot.visible = false; linkerAtomRoot.visible = false }
    },
    applyOxdnaCoreFrame(keys, frame) {
      const stride = keys.length ? frame.length / keys.length : 0
      if (![6, 9, 12].includes(stride)) return
      const particles = (externalView ?? store.getState()).currentDesign?.nanoparticles || []
      const poses = []
      for (let i = 0; i < keys.length; i++) {
        if (keys[i][0] !== '__gold__') continue
        const particle = particles[keys[i][1]]
        if (!particle) continue
        const j = i * stride
        // Compact frames carry centers but not a complete core orientation.
        let pose = poseMatrix(particle).clone()
        if (stride === 9) {
          const a1 = new THREE.Vector3(frame[j+3], frame[j+4], frame[j+5])
          const a3 = new THREE.Vector3(frame[j+6], frame[j+7], frame[j+8])
          pose = new THREE.Matrix4().makeBasis(a1, new THREE.Vector3().crossVectors(a3, a1), a3)
        }
        pose.setPosition(frame[j], frame[j+1], frame[j+2])
        poses.push({ id: particle.id, pose: pose.transpose().toArray() })
      }
      this.applyOxdnaPoses(poses)
    },
    clearOxdnaPoses() {
      oxdnaPoses = new Map()
      for (const p of (externalView ?? store.getState()).currentDesign?.nanoparticles || []) {
        const mesh = meshes.get(p.id)
        if (!mesh) continue
        mesh.matrix.copy(poseMatrix(p)); mesh.matrixAutoUpdate = false
      }
      connectorRoot.visible = true
      linkerAtomRoot.visible = false
    },
    setFluorescence(on) {
      fluorescenceOn = Boolean(on)
      refreshAppearance()
    },
    getQuenchingParticles() {
      return ((externalView ?? store.getState()).currentDesign?.nanoparticles ?? []).map(particle => ({
        ...particle,
        // Live gizmo transforms take precedence over the saved pose. Visibility
        // is a view setting, so hidden gold remains physically present.
        pos: meshes.has(particle.id) ? meshes.get(particle.id).getWorldPosition(new THREE.Vector3())
          : root.localToWorld(new THREE.Vector3().setFromMatrixPosition(oxdnaPoses.has(particle.id)
            ? new THREE.Matrix4().fromArray(oxdnaPoses.get(particle.id)).transpose() : poseMatrix(particle))),
      }))
    },
    setGoldQuenching(results) {
      const next = new Map(results.map(result => [result.donor.id, result]))
      let changed = next.size !== goldQuenching.size
      for (const [id, result] of next) {
        if (result.brightness !== goldQuenching.get(id)?.brightness) changed = true
        const mesh = meshes.get(id)
        if (mesh) mesh.userData.goldQuenching = { brightness: result.brightness, incomplete: result.incomplete }
      }
      for (const id of goldQuenching.keys()) if (!next.has(id)) {
        const mesh = meshes.get(id)
        if (mesh) delete mesh.userData.goldQuenching
      }
      goldQuenching = next
      if (changed) refreshAppearance()
    },
    raycastPick(raycaster) {
      const hit = raycaster.intersectObjects([...meshes.values()], false)[0]
      return hit ? { distance: hit.distance, id: hit.object.userData.nanoparticleId } : null
    },
    select: id => selectionController.replace([{ kind: 'nanoparticle', id }]),
    setMoveRotatePanel(panel) { moveRotatePanel = panel; syncSelection() },
  }
}
