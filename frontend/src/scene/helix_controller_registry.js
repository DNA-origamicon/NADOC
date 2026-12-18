import * as THREE from 'three'
import { POSITION_OPERATIONS } from './display_geometry.js'

const arrays = new Set(['backboneEntries', 'slabEntries', 'coneEntries', 'domainCylData', 'overhangCylData'])
const arrayQueries = new Set(['getSlabFrames', 'getOverhangCylinderDomainData',
  'getAxisArrows', 'getFluoroEntries', 'selectionCylinderEntries',
  'getOverhangCylinderDiagnostics', 'applyUnfoldOffsets'])
const mapQueries = new Set(['getPaletteColors', 'snapshotPositions'])
const entryWriters = new Map([['setEntryColor', 0], ['setBeadScale', 0], ['setConeXZScale', 0], ['paintFalseColor', 1]])
const firstQueries = new Set(['lookupEntry', 'getNucLivePos', 'getExtParentHelixId', 'getDistLabelInfo'])
const meshQueries = ['getCylinderMesh', 'getOverhangCylinderMesh', 'getOverhangFullCylinderMesh', 'getLinkerBridgeCylinderMesh']
const domainQueries = ['getCylinderDomainAt', 'getOverhangCylinderDomainAt', 'getOverhangFullCylinderDomainAt', 'getLinkerBridgeCylinderAt']
const boundsWriters = new Set(['setBeadRadius', 'setCylinderRadius', 'setSlabThickness', 'setHiddenNucs',
  'setStapleVisibility', 'setIsolatedStrand', 'setExtensionsVisible', 'applyRepOverrides', 'setDetailLevel'])

/** One public controller for persistent, disjoint sets of helix instances.
 * Retired entries have no writer. Instance IDs remain local to their mesh;
 * consumers must pass that mesh when resolving cylinder hits.
 */
export function createHelixControllerRegistry(initial) {
  const root = new THREE.Group()
  root.name = 'helixControllers'
  initial.root.parent?.add(root)
  root.add(initial.root)
  const controllers = [initial], methods = new Map()
  let boundaryConnections = []
  const instanceMatrix = new THREE.Matrix4(), instanceSphere = new THREE.Sphere(), instanceBox = new THREE.Box3()
  // Selection scaling can expand a cached raycast bound in constant time.
  // Shrinking it is unnecessary: the previous bound stays conservative.
  function expandEntryBounds(entry) {
    const mesh = entry.instMesh
    if (!mesh?.boundingSphere && !mesh?.boundingBox) return
    mesh.getMatrixAt(entry.id, instanceMatrix)
    if (mesh.boundingSphere) {
      if (!mesh.geometry.boundingSphere) mesh.geometry.computeBoundingSphere()
      mesh.boundingSphere.union(instanceSphere.copy(mesh.geometry.boundingSphere).applyMatrix4(instanceMatrix))
    }
    if (mesh.boundingBox) {
      if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox()
      mesh.boundingBox.union(instanceBox.copy(mesh.geometry.boundingBox).applyMatrix4(instanceMatrix))
    }
  }
  function invoke(c, key, args) {
    const result = c[key]?.(...args)
    if (POSITION_OPERATIONS.has(key) || boundsWriters.has(key) || (key === 'setMode' && args[0] !== 'normal')) {
      c.root.traverse(mesh => {
        if (mesh.isInstancedMesh) { mesh.boundingSphere = null; mesh.boundingBox = null }
      })
    }
    return result
  }
  let owners, entries, helixOwners
  function index() {
    owners = new WeakMap(); entries = {}; helixOwners = new Map()
    for (const field of arrays) entries[field] = controllers.flatMap(c => c[field] ?? [])
    for (const c of controllers) {
      for (const field of ['slabEntries', 'coneEntries'])
        for (const entry of c[field] ?? []) owners.set(entry, c)
      for (const group of [c.backboneEntries, c.getFluoroEntries()]) for (const entry of group) {
        owners.set(entry, c)
        helixOwners.set(entry.nuc.helix_id, c)
      }
      for (const arrow of c.getAxisArrows()) helixOwners.set(arrow.helixId, c)
    }
  }
  index()
  const api = {
    root,
    owner: entry => owners.get(entry) ?? null,
    controllerCount: () => controllers.length,
    getCylinderDomainData() {
      return controllers.flatMap(c => c.getCylinderDomainData().map(d => ({ ...d, instMesh: c.getCylinderMesh() })))
    },
    getCrossHelixConnections() {
      return [...controllers.flatMap(c => c.getCrossHelixConnections()), ...boundaryConnections.map(c => ({ ...c,
        from: new THREE.Vector3(...c.fromNuc.backbone_position), to: new THREE.Vector3(...c.toNuc.backbone_position),
      }))]
    },
    getBoundaryConnections() { return boundaryConnections },
    patchNucleotides(nucs, ...args) {
      const groups = new Map()
      for (const n of nucs) {
        const c = helixOwners.get(n.helix_id)
        if (!c) continue
        if (!groups.has(c)) groups.set(c, [])
        groups.get(c).push(n)
      }
      for (const [c, entries] of groups) invoke(c, 'patchNucleotides', [entries, ...args])
    },
    replaceHelices(ids, replacement, dispose, connections = []) {
      for (const c of [...controllers]) {
        c.retireHelices(ids)
        if (!c.backboneEntries.length && !c.getFluoroEntries().length && !c.getAxisArrows().length) {
          controllers.splice(controllers.indexOf(c), 1)
          c.root.removeFromParent(); dispose(c.root)
        }
      }
      root.add(replacement.root); controllers.push(replacement); index()
      boundaryConnections = boundaryConnections.filter(c => !ids.has(c.fromHelixId) && !ids.has(c.toHelixId))
        .concat(connections)
    },
    cylinderPickTargets() {
      return controllers.flatMap(c => meshQueries.map((query, i) => ({
        mesh: c[query](), kind: i === 3 ? 'bridge' : 'domain',
        domainAt: id => c[domainQueries[i]](id),
      })))
    },
    residueTransformInfo(target) {
      for (const c of controllers) {
        const info = c.residueTransformInfo(target)
        if (info) return info
      }
      return null
    },
    applyResidueTransformMatrix(info, matrix) {
      const c = owners.get(info?.bead)
      return c ? invoke(c, 'applyResidueTransformMatrix', [info, matrix]) : false
    },
  }
  return new Proxy(api, { get(target, key) {
    if (key in target) return target[key]
    if (arrays.has(key)) return entries[key]
    if (!methods.has(key) && !controllers.some(c => typeof c[key] === 'function')) return undefined
    if (!methods.has(key)) methods.set(key, (...args) => {
      if (entryWriters.has(key)) {
        const entry = args[entryWriters.get(key)], c = owners.get(entry)
        if (!c) return
        const result = c[key](...args)
        if (key === 'setBeadScale' || key === 'setConeXZScale') expandEntryBounds(entry)
        return result
      }
      if (arrayQueries.has(key)) return controllers.flatMap(c => invoke(c, key, args) ?? [])
      if (mapQueries.has(key)) return new Map(controllers.flatMap(c => [...c[key](...args)]))
      if (firstQueries.has(key)) {
        for (const c of controllers) { const value = c[key](...args); if (value != null) return value }
        return null
      }
      const meshIndex = meshQueries.indexOf(key)
      if (meshIndex >= 0) return controllers[0]?.[key]() ?? null // legacy single-owner callers
      const domainIndex = domainQueries.indexOf(key)
      if (domainIndex >= 0) {
        const c = args[1] ? controllers.find(c => c[meshQueries[domainIndex]]() === args[1]) : controllers[0]
        return c?.[key](args[0]) ?? null
      }
      if (key === 'columnRepAt' || key === 'cylinderColorForHelix') {
        const c = helixOwners.get(args[0])
        return c?.[key](...args) ?? (key === 'columnRepAt' ? 'full' : undefined)
      }
      if (key === 'isColumnCylinder' || key === 'isDomainCylinder') return controllers.some(c => c[key](...args))
      if (key === 'setDetailLevel') return { needsRebuild: controllers.map(c => invoke(c, key, args)).some(r => r?.needsRebuild) }
      let result
      for (const c of controllers) { const value = invoke(c, key, args); if (value !== undefined) result = value }
      return result
    })
    return methods.get(key)
  } })
}
