import { registerDetailMesh } from '../viewer/detail_draw.js'
import { registerCylinderGroup } from '../viewer/viewport_draw.js'
import { domainTube } from './domain_tube_cache.js'
import { crossHelixInventory } from './cross_helix_inventory.js'
import { createCornerCylinders } from './corner_cylinders.js'
import { displayHelixOffset, expandRevoluteTube } from './revolute_expansion.js'
import { clusterBaseKey } from './cluster_base_members.js'
import { segmentAxisSamples, segmentAxisEndpoints } from './native_axis_samples.js'
import { animationNativePosition } from './animation_native_position.js'
import { revealSweepTube } from './sweep_animation_reveal.js'
import { positionUpdateLookup } from '../viewer/geometry_codec.js'
import { validateNativePlacement, placementIntegrityFailure, requireMappedNativePose, replaceNativePlacement, nativeMapPosition, validateNativePoseMap } from '../viewer/native_placement.js'
import { slabInCluster } from './slab_cluster_scope.js'
import { unfoldExtensionSlabs } from './extension_slab_display.js'
import { nativeCorePaired } from '../shared/aptamer.js'
/**
 * Helix renderer — builds Three.js instanced objects from geometry API data.
 *
 * Uses THREE.InstancedMesh for all nucleotide components so the entire design
 * renders in 4 WebGL draw calls regardless of helix count or length:
 *   iSpheres  — backbone beads (all non-5′ nucleotides)
 *   iCubes    — 5′-end markers (one per strand)
 *   iCones    — strand-direction connectors
 *   iSlabs    — base-pair orientation slabs
 *   iSlabConnectors — thin instanced rods linking beads to slab N3 corners
 *
 * Entry shapes exposed in backboneEntries / coneEntries / slabEntries:
 *   backbone  { instMesh, id, nuc, pos, defaultColor }
 *   cone      { instMesh, id, fromNuc, toNuc, strandId,
 *               midPos, quat, coneHeight, coneRadius, defaultColor }
 *   slab      { instMesh, id, nuc, quat, bnDir, bbPos, defaultColor }
 *
 * Callers update instance colors/scales via the helper methods exposed on the
 * return object (setEntryColor, setBeadScale, setConeXZScale) rather than
 * accessing mesh.material directly.
 */

import * as THREE from 'three'
import { baseKey } from './base_ref.js'
import { isVisibleInstance } from './base_pick.js'
import { createPolymerizationPreview } from './polymerization_preview.js'
import { selfClosingPolymerSeam } from './polymer_seams.js'
import { LazyMap } from './lazy_map.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import {
  backboneImpostorsEnabled,
  IMPOSTOR_QUAD,
  makeImpostorPhongMaterial,
  installSphereImpostorRaycast,
  enableImpostorInstanceAlpha,
} from './impostor_material.js'

import {
  C,
  STAPLE_PALETTE,
  BASE_COLORS,
  buildNucLetterMap,
  buildClusterLookup,
  buildClusterColorLookup,
  buildStapleColorMap,
  nucColor,
  nucSlabColor,
  nucArrowColor,
} from './helix_renderer/palette.js'
import { installInstanceAlpha, installInstanceAlphaGeometry } from './instance_alpha.js'
import { clusterAlphaForNuc } from './cluster_entries.js'
import { ordinaryBackboneContinuations, isOrdinaryBackboneContinuation } from './backbone_continuations.js'

// ── Constants ─────────────────────────────────────────────────────────────────

const BDNA_RISE_PER_BP = 0.334  // nm/bp — must match backend/core/constants.py
// Re-export palette helpers consumed by external modules (main.js, etc.).
export { buildNucLetterMap, buildStapleColorMap }

// ── Shared geometries ─────────────────────────────────────────────────────────

export const BEAD_RADIUS  = 0.10
export const CONE_RADIUS  = 0.075
export const SLAB_N3_CORNER_SIGN = 1
export const SLAB_CONNECTOR_RADIUS = 0.025

// Representation name → `setDetailLevel()` argument for the CG representations.
// Lower = more detail (full=0 > beads=1 > cylinders=2). Lives here because
// `setDetailLevel` is part of the control surface buildHelixObjects returns;
// the assembly renderers pass these values straight back into it.
export const CG_LOD = { full: 0, beads: 1, cylinders: 2 }

/** Merge adjacent same-colour straight-domain records into continuous runs. */
export function coalesceCylinderRuns(domains = []) {
  const sorted = [...domains].sort((a, b) =>
    String(a.helixId).localeCompare(String(b.helixId)) || a.bp_lo - b.bp_lo || a.bp_hi - b.bp_hi)
  const runs = []
  for (const dom of sorted) {
    const previous = runs.at(-1)
    if (previous && previous.helixId === dom.helixId && previous.color === dom.defaultColor &&
        dom.bp_lo <= previous.bp_hi + 1) {
      previous.bp_hi = Math.max(previous.bp_hi, dom.bp_hi)
      previous.t0 = Math.min(previous.t0, dom.t0)
      previous.t1 = Math.max(previous.t1, dom.t1)
      previous.domains.push(dom)
    } else {
      runs.push({ helixId: dom.helixId, color: dom.defaultColor, bp_lo: dom.bp_lo,
        bp_hi: dom.bp_hi, t0: dom.t0, t1: dom.t1, arrow: dom.arrow, domains: [dom] })
    }
  }
  return runs
}

/** Maximal inclusive bp runs for which a domain resolves to cylinders. */
export function clippedCylinderRuns(bpLo, bpHi, isCylinder) {
  const runs = []
  let start = null
  for (let bp = bpLo; bp <= bpHi; bp++) {
    if (isCylinder(bp)) {
      if (start === null) start = bp
    } else if (start !== null) {
      runs.push([start, bp - 1]); start = null
    }
  }
  if (start !== null) runs.push([start, bpHi])
  return runs
}

/** Half-base-aligned fractions of a domain cylinder occupied by one bp run. */
export function clippedCylinderFractions(domainLo, domainHi, runLo, runHi) {
  const count = domainHi - domainLo + 1
  return [(runLo - domainLo) / count, (runHi - domainLo + 1) / count]
}

const Y_HAT       = new THREE.Vector3(0, 1, 0)
const ID_QUAT     = new THREE.Quaternion()

// Module-level geometry templates. These are SHARED across every helix /
// instance the renderer builds — if any single disposeGroup traversal
// called `.dispose()` on them, it would invalidate the buffer for everyone
// else (BufferGeometry.dispose frees GPU memory + emits a "dispose" event
// that Three.js material wrappers listen to). We tag every template with
// `userData.shared = true` so traverse-and-dispose call sites can skip
// them. assembly_renderer's _disposeGroup honours this flag.
function _markShared(g) { g.userData.shared = true; return g }
const GEO_SPHERE    = _markShared(new THREE.SphereGeometry(BEAD_RADIUS, 10, 8))
const GEO_CUBE_5P   = _markShared(new THREE.BoxGeometry(0.18, 0.18, 0.18))
const GEO_UNIT_BOX  = _markShared(new THREE.BoxGeometry(1, 1, 1))
const GEO_UNIT_CONE = _markShared(new THREE.ConeGeometry(1, 1, 8))
const GEO_UNIT_CYL  = _markShared(new THREE.CylinderGeometry(1.125, 1.125, 1, 8))  // LOD level-2 domain cylinder (r=2.25nm/2)
// LOD overhang half-cylinder: 180° wall + half-disc caps + a flat rectangular
// face capping the open diametral side, so the shape reads as a closed
// half-cylinder instead of an open trough.  Wall sweeps from theta=0 (+Z) to
// theta=π (-Z) on the +X half; the flat cap sits in the YZ plane at x=0,
// normal -X (outward from the closed interior).  DoubleSide material in the
// InstancedMesh keeps lighting correct from either viewing angle.
const GEO_HALF_CYL  = _markShared((() => {
  const wall = new THREE.CylinderGeometry(1.125, 1.125, 1, 8, 1, false, 0, Math.PI)
  const face = new THREE.PlaneGeometry(2.25, 1).rotateY(-Math.PI / 2)
  const merged = mergeGeometries([wall, face])
  wall.dispose()
  face.dispose()
  return merged
})())
const GEO_FLUORO_SPHERE = _markShared(new THREE.SphereGeometry(0.25, 12, 10))       // fluorophore modification bead

const DIRECT_CONNECTION_TYPES = new Set(['root-to-root', 'end-to-root'])

export function directConnectedOverhangIds(design) {
  const ids = new Set()
  for (const b of design?.overhang_bindings ?? []) {
    if (b?.bound === false || !DIRECT_CONNECTION_TYPES.has(b?.connection_type)) continue
    if (b.driver_oh_id) ids.add(b.driver_oh_id)
    if (b.driven_oh_id) ids.add(b.driven_oh_id)
    if (!b.driver_oh_id && !b.driven_oh_id) {
      if (b.overhang_a_id) ids.add(b.overhang_a_id)
      if (b.overhang_b_id) ids.add(b.overhang_b_id)
    }
  }
  for (const d of design?.duplexes ?? []) {
    if (d?.bound === false || !DIRECT_CONNECTION_TYPES.has(d?.connection_type)) continue
    if (d.left?.overhang_id) ids.add(d.left.overhang_id)
    if (d.right?.overhang_id) ids.add(d.right.overhang_id)
  }
  return ids
}

/** Copy an authoritative partial-geometry bead coordinate into a live entry. */
export function syncPatchedBeadPosition(entry, backbonePosition) {
  entry.pos.set(backbonePosition[0], backbonePosition[1], backbonePosition[2])
  return entry.pos
}

const _hiddenInstanceRotations = new WeakMap()

/**
 * Change only an instance's scale, preserving its currently rendered position
 * and orientation.  Appearance controls must use the live matrix as their
 * authority: entry.pos / build-time slab fields can legitimately lag while a
 * simulation, unfold, deformation, or animation owns the display pose.
 */
export function rescaleInstanceInPlace(
  mesh, id, scale, matrix = new THREE.Matrix4(), position = new THREE.Vector3(),
  quaternion = new THREE.Quaternion(), currentScale = new THREE.Vector3(),
) {
  mesh.getMatrixAt(id, matrix)
  position.setFromMatrixPosition(matrix)
  currentScale.setFromMatrixScale(matrix)
  let hiddenRotations = _hiddenInstanceRotations.get(mesh)
  if (currentScale.lengthSq() > 1e-12) {
    matrix.decompose(position, quaternion, currentScale)
    if (scale.lengthSq() < 1e-12) {
      if (!hiddenRotations) _hiddenInstanceRotations.set(mesh, hiddenRotations = new Map())
      hiddenRotations.set(id, quaternion.clone())
    } else {
      hiddenRotations?.delete(id)
    }
  } else {
    // A zero-scale matrix has no recoverable rotation; decomposing it produces NaNs.
    quaternion.copy(hiddenRotations?.get(id) ?? ID_QUAT)
    if (scale.lengthSq() > 1e-12) hiddenRotations?.delete(id)
  }
  matrix.compose(position, quaternion, scale)
  mesh.setMatrixAt(id, matrix)
  return position
}

// Modification type → Three.js hex color (display color in the 3D scene)
const MODIFICATION_COLORS = {
  cy3:     0xff8c00,
  cy5:     0xcc0000,
  fam:     0x00cc00,
  tamra:   0xcc00cc,
  bhq1:    0x444444,
  bhq2:    0x666666,
  atto488: 0x00ffcc,
  atto550: 0xffaa00,
  biotin:  0xeeeeee,
}

/**
 * Fluorescence-mode emission colors — approximate actual fluorophore emission
 * wavelengths for use in the Fluorescence View toggle.
 * BHQ-1, BHQ-2 (quenchers) and Biotin (non-fluorescent) are omitted; the
 * absence of an entry signals "no glow for this modification".
 */
export const FLUORO_EMISSION_COLORS = new Map([
  ['cy3',     0xddff00],   // ~570 nm  yellow-green
  ['cy5',     0xff1a1a],   // ~670 nm  deep red
  ['fam',     0x00ff66],   // ~520 nm  bright green
  ['tamra',   0xff6600],   // ~580 nm  orange
  ['atto488', 0x11ff55],   // ~520 nm  green
  ['atto550', 0xbbff00],   // ~576 nm  yellow-green
])

// ── Reusable temporaries (never held across async boundaries) ─────────────────

const _tColor  = new THREE.Color()
const _tMatrix = new THREE.Matrix4()
const _tScale  = new THREE.Vector3()
const _tPos    = new THREE.Vector3()
const _physDir  = new THREE.Vector3()   // shared direction scratch (cylinder/cone/segment orientation)
const _tmpP1    = new THREE.Vector3()   // merged-cylinder endpoint scratch
const _physDir2 = new THREE.Vector3()   // second scratch for applyPositionLerp
const _saDir   = new THREE.Vector3()   // straight-axis direction scratch (applyUnfoldOffsets)
// Axis-segment per-bp-range scratch (reused inside applyPositionLerp's
// straight-helix segment recomputation loop).
const _segS_from = new THREE.Vector3()
const _segE_from = new THREE.Vector3()
const _segS_to   = new THREE.Vector3()
const _segE_to   = new THREE.Vector3()
const _segS      = new THREE.Vector3()
const _segE      = new THREE.Vector3()

// ── Cluster-transform scratch (reused per-frame) ──────────────────────────────
const _clusterV = new THREE.Vector3()
const _clusterQ = new THREE.Quaternion()


// ── Deform-lerp slab scratch (reused per-frame, never held across awaits) ─────
const _slabAxisDir = new THREE.Vector3()
const _slabBnS     = new THREE.Vector3()   // straight base-normal
const _slabTanS    = new THREE.Vector3()   // straight tangential (for basis)
const _slabCenterS = new THREE.Vector3()   // straight slab center
const _slabCenterD = new THREE.Vector3()   // deformed slab center
const _slabCenterL = new THREE.Vector3()   // lerped slab center
const _slabRescaleQ   = new THREE.Quaternion()  // scratch for the in-place slab rescale
const _slabQuatS      = new THREE.Quaternion()
const _slabQuatL      = new THREE.Quaternion()
const _slabBasis      = new THREE.Matrix4()
const _straightHeadQ  = new THREE.Quaternion()  // scratch for arrowhead lerp
const _cylQ           = new THREE.Quaternion()  // scratch for helix cylinder LOD
// 180° roll about the cylinder axis (Y).  GEO_HALF_CYL covers the +X half;
// rolling a copy of an overhang's orientation by π puts the linker's binding
// (complement) half on the −X half so the two together read as one full,
// two-toned duplex cylinder.
const _QUAT_ROLL_PI   = new THREE.Quaternion().setFromAxisAngle(Y_HAT, Math.PI)
const _cylQRolled     = new THREE.Quaternion()  // scratch for the rolled binding-half orientation

// ── Instance update helpers ───────────────────────────────────────────────────

function _setInstColor(entry, hexColor) {
  entry.instMesh.setColorAt(entry.id, _tColor.setHex(hexColor))
  if (entry.instMesh.instanceColor) entry.instMesh.instanceColor.needsUpdate = true
  // A slab's bead-to-slab rod is part of that slab, not an independently-coloured
  // overlay. Keep it on the exact same instance colour for sidebar colouring modes,
  // strand edits, highlights and every other caller of the shared recolour helper.
  if (entry.connectorMesh && entry.connectorId != null) {
    entry.connectorMesh.setColorAt(entry.connectorId, _tColor.setHex(hexColor))
    if (entry.connectorMesh.instanceColor) {
      entry.connectorMesh.instanceColor.needsUpdate = true
    }
  }
}

/**
 * Set backbone bead scale (uniform).  Beads have no rotation so the matrix is
 * compose(pos, identity, (s,s,s)).
 */
function _setBeadScale(entry, s) {
  // Scaling is presentation-only. Re-composing from entry.pos used to teleport
  // a bead when another visualization had updated its matrix but not that cache.
  // Read the live instance and synchronize the cache to the pose we preserved.
  entry.pos.copy(rescaleInstanceInPlace(
    entry.instMesh, entry.id, _tScale.set(s, s, s), _tMatrix, _tPos,
    _slabRescaleQ, _physDir,
  ))
  entry.instMesh.instanceMatrix.needsUpdate = true
}

/**
 * Set cone XZ radius while preserving its stored midPos, quat, and coneHeight.
 */
function _setConeXZScale(entry, r) {
  _tMatrix.compose(entry.midPos, entry.quat, _tScale.set(r, entry.coneHeight, r))
  entry.instMesh.setMatrixAt(entry.id, _tMatrix)
  entry.instMesh.instanceMatrix.needsUpdate = true
}

// ── Reference-geometry transparency ────────────────────────────────────────────
//
// Reference strands render translucent (true per-instance alpha) and the View
// toggle hides them. Per-instance alpha needs an InstancedBufferAttribute, which
// must live on a (cloned) per-mesh geometry — the GEO_* templates are shared.
// Only installed for designs that actually contain reference strands, so normal
// designs keep their opaque, non-transparent bead materials (zero regression).
const REF_ALPHA = 0.4   // reference geometry opacity in the 3D scene

function _setEntryAlpha(entry, a) {
  const attr = entry.instMesh._instanceAlpha
  if (attr) {
    attr.setX(entry.id, a)
    attr.needsUpdate = true
  }
  const connectorAttr = entry.connectorMesh?._instanceAlpha
  if (connectorAttr) {
    connectorAttr.setX(entry.connectorId, a)
    connectorAttr.needsUpdate = true
  }
}

/**
 * Install per-instance alpha, routing impostor materials through their own
 * composed patch. `applyInstanceAlphaMaterial` ASSIGNS onBeforeCompile, which on an
 * impostor would wipe the billboard + gl_FragDepth patch and leave flat quads — so
 * impostors get the geometry half plus an opt-in flag their own factory reads.
 * This is why `iSpheres`/`iFluoros` used to be skipped entirely under impostors.
 */
function _installInstanceAlpha(mesh) {
  if (!mesh) return
  if (mesh.material?.userData?.isImpostor) {
    if (installInstanceAlphaGeometry(mesh)) enableImpostorInstanceAlpha(mesh.material)
    return
  }
  installInstanceAlpha(mesh)
}

// ── Slab helpers ──────────────────────────────────────────────────────────────

export function slabQuaternion(bnDir, tanDir) {
  // base_normal is the measured cross-strand vector and may contain an axial
  // component (the two base centroids can be axially staggered).  makeBasis
  // requires an ORTHONORMAL frame; feeding it the raw non-perpendicular pair
  // creates a sheared matrix which setFromRotationMatrix misreads as a rotation.
  // The slab's largest face must be normal to the helix axis, so Gram-Schmidt
  // the long direction into that plane before constructing the rotation.
  if (![bnDir.x, bnDir.y, bnDir.z, tanDir.x, tanDir.y, tanDir.z].every(Number.isFinite)
      || tanDir.lengthSq() < 1e-12 || new THREE.Vector3().crossVectors(tanDir, bnDir).lengthSq() < 1e-12) {
    placementIntegrityFailure(null, 'display_pose_frame', { normal: bnDir.toArray(), tangent: tanDir.toArray() }, 'A display pose requires finite nonparallel frame axes')
  }
  const axial = new THREE.Vector3().copy(tanDir).normalize()
  const inPlaneNormal = new THREE.Vector3().copy(bnDir)
    .addScaledVector(axial, -bnDir.dot(axial))
    .normalize()
  const tangential = new THREE.Vector3().crossVectors(axial, inPlaneNormal).normalize()
  const m = new THREE.Matrix4().makeBasis(tangential, axial, inPlaneNormal)
  return new THREE.Quaternion().setFromRotationMatrix(m)
}

/**
 * N3-side attachment corner for a rendered slab.
 *
 * In the canonical slab basis local +X is the chemically stable N3 side,
 * while local Z runs across the base pair.  Pick the +/-Z edge facing the
 * nucleotide's own backbone bead, yielding one corner rather than the old,
 * visually ambiguous edge midpoint.
 */
export function slabConnectionCorner(
  slabCenter,
  slabQuat,
  beadPos,
  halfLength = 0.15,
  halfThickness = 0.35,
  out = new THREE.Vector3(),
) {
  _physDir.copy(beadPos).sub(slabCenter).applyQuaternion(_slabRescaleQ.copy(slabQuat).invert())
  const zSign = _physDir.z < 0 ? -1 : 1
  return out.set(SLAB_N3_CORNER_SIGN * halfLength, 0, zSign * halfThickness)
    .applyQuaternion(slabQuat)
    .add(slabCenter)
}

/** Carry the one canonical native bead↔slab registration through any pose.
 * Translation order is irrelevant because the offset lives in slab-local space. */
export function slabCenterFromLocalOffset(
  beadCenter, localCenterOffset, slabQuat, out = new THREE.Vector3(),
) {
  return out.copy(localCenterOffset).applyQuaternion(slabQuat).add(beadCenter)
}

/** Interpolate poses while preserving the authority's local bead↔slab registration.
 * Independently interpolating world bead/slab centers contracts that registration
 * during a rotation, even when both endpoint geometries are perfectly canonical. */
export function interpolateNativeSlabPose(from, to, bead, t, center, quaternion) {
  const fromQ = new THREE.Quaternion(...from.slab_quaternion)
  const toQ = new THREE.Quaternion(...to.slab_quaternion)
  const fromOffset = new THREE.Vector3(...from.slab_position)
    .sub(new THREE.Vector3(...from.backbone_position)).applyQuaternion(fromQ.clone().invert())
  const toOffset = new THREE.Vector3(...to.slab_position)
    .sub(new THREE.Vector3(...to.backbone_position)).applyQuaternion(toQ.clone().invert())
  quaternion.copy(fromQ).slerp(toQ, t)
  center.copy(fromOffset).lerp(toOffset, t).applyQuaternion(quaternion).add(bead)
  return center
}

/** Native connection metadata for strands touched by a structural patch.
 * This allocates no molecular meshes and never changes the authoring graph.
 * Complete ordering prevents a filtered helix inventory from joining across
 * omitted domains. Boundary arcs remain shared between controller instances.
 */
export function buildPartialConnectionInventory(geometry, design, helixIds, customColors = {}, loopIds = []) {
  const touched = new Set(geometry.filter(n => helixIds.has(n.helix_id)).map(n => n.strand_id))
  const byStrand = new Map(), keyToEntry = new Map(), pairs = new Set(), cones = []
  const colors = buildStapleColorMap(geometry, design), loops = new Set(loopIds)
  const ordinary = ordinaryBackboneContinuations(design)
  const seams = new Map()
  for (const fl of design.forced_ligations ?? []) {
    if (!fl.is_periodic_seam || selfClosingPolymerSeam(design, fl)) continue
    seams.set(`${fl.three_prime_helix_id}:${fl.three_prime_bp}:${fl.three_prime_direction}`, fl.id)
    seams.set(`${fl.five_prime_helix_id}:${fl.five_prime_bp}:${fl.five_prime_direction}`, fl.id)
  }
  const key = n => `${n.helix_id}:${n.bp_index}:${n.direction}`
  for (const nuc of geometry) {
    if (!nuc.strand_id || nuc.is_flexible_segment ||
        (nuc.strand_id.startsWith('__lnk__') && nuc.strand_id.endsWith('__s') && nuc.helix_id.startsWith('__lnk__'))) continue
    keyToEntry.set(key(nuc), { nuc })
    if (!touched.has(nuc.strand_id)) continue
    if (!byStrand.has(nuc.strand_id)) byStrand.set(nuc.strand_id, [])
    byStrand.get(nuc.strand_id).push(nuc)
  }
  let ordinaryBoundary = false
  for (const nucs of byStrand.values()) {
    orderStrandNucleotides(nucs)
    for (let i = 1; i < nucs.length; i++) {
      const a = nucs[i - 1], b = nucs[i], ak = key(a), bk = key(b)
      pairs.add(JSON.stringify([ak, bk].sort()))
      const isPeriodicSeam = seams.has(ak) && seams.get(ak) === seams.get(bk)
      const isCrossHelix = isPeriodicSeam || (a.helix_id !== b.helix_id && !isOrdinaryBackboneContinuation(ordinary, a, b))
      if (!isCrossHelix && helixIds.has(a.helix_id) !== helixIds.has(b.helix_id)) ordinaryBoundary = true
      cones.push({ fromNuc: a, toNuc: b, strandId: a.strand_id, isCrossHelix, isPeriodicSeam,
        defaultColor: nucArrowColor(nucs[0], colors, customColors, loops) })
    }
  }
  const scopedDesign = { ...design, crossovers: (design.crossovers ?? []).filter(x =>
    helixIds.has(x.half_a?.helix_id) || helixIds.has(x.half_b?.helix_id)) }
  return { pairs, ordinaryBoundary,
    connections: crossHelixInventory(scopedDesign, cones, keyToEntry, colors).filter(c =>
      helixIds.has(c.fromHelixId) !== helixIds.has(c.toHelixId)) }
}

// ── Main builder ──────────────────────────────────────────────────────────────

/**
 * @param {string} [lod='full']  LOD level — 'full' (default), 'beads', or
 *   'cylinders'. Skips allocating heavy per-bp InstancedMesh buffers when
 *   the LOD doesn't need them. Without this skip, a 61k-bp design at
 *   'cylinders' rep would still allocate ~250 MB of hidden bead/cone/slab
 *   instance buffers per copy — devastating for polymerized assemblies.
 *
 *   The downstream control surface (setDetailLevel, applyFemPositions, etc.)
 *   iterates the per-entry arrays returned by this function. When the
 *   corresponding mesh was skipped those arrays are empty, so the loops
 *   are no-ops — no special-casing needed at the call sites.
 *
 *   Switching back to a heavier LOD requires a rebuild of the instance —
 *   setDetailLevel(...) returns `{ needsRebuild: true }` so the assembly
 *   renderer can invalidate and rebuild.
 */

/**
 * Set a cross-fade material's opacity and the depthWrite/transparent flags that
 * MUST track it.  An opacity-0 transparent mesh that still has depthWrite=true is
 * an INVISIBLE OCCLUDER: it writes the depth buffer and punches voids into
 * whatever is behind it — e.g. the faded straight-proxy cylinders (opacity 0 in
 * the deformed view) were occluding the bent tubes behind them at certain camera
 * angles. And a transparent mesh at full opacity causes depth-sort artifacts
 * among the 100s of overlapping curved tubes.  So: write depth only when
 * (near-)opaque, be transparent only while actually blending.
 */
function _fadeMat(mat, opacity) {
  mat.opacity = opacity
  const opaque = opacity >= 0.996
  mat.transparent = !opaque
  mat.depthWrite  = opaque
}

/**
 * Sort one strand's nucleotides into 5′→3′ backbone order (in place, also returned).
 *
 * Ordering: by domain, then bp_index (ascending for FORWARD, descending for REVERSE),
 * then LOOP-COPY index. A loop insertion emits several nucleotides at ONE bp_index,
 * stacked up the helix axis in emission order (copy 0 lowest). They must be threaded
 * in the direction the strand travels the axis — a FORWARD strand climbs (0→n-1), a
 * REVERSE strand descends (n-1→0) — otherwise the backbone connector zig-zags down
 * into the bulge and back out (an out-of-order over-stretched bond). Copy index is the
 * per-(helix,bp,dir) appearance order in `nucs`, which the geometry list emits ascending.
 */
export function orderStrandNucleotides(nucs) {
  const copyIdx = new Map()   // nuc → copy index
  const seen    = new Map()   // "helix:bp:dir" → running count
  for (const n of nucs) {
    const k = `${n.helix_id}:${n.bp_index}:${n.direction}`
    const c = seen.get(k) ?? 0
    copyIdx.set(n, c)
    seen.set(k, c + 1)
  }
  nucs.sort((a, b) => {
    const di = (a.domain_index ?? 0) - (b.domain_index ?? 0)
    if (di !== 0) return di
    // Extension indices count outward from the attachment, independently of
    // the parent helix direction. Geometry places 5′ tails in domain -1 and
    // 3′ tails after the last domain; thread each from 5′ to 3′ accordingly.
    if (a.extension_id && a.extension_id === b.extension_id) {
      return a.domain_index < 0 ? b.bp_index - a.bp_index : a.bp_index - b.bp_index
    }
    const bpDiff = a.direction === 'FORWARD' ? a.bp_index - b.bp_index : b.bp_index - a.bp_index
    if (bpDiff !== 0) return bpDiff
    if (a.loop_order != null || b.loop_order != null) return (a.loop_order ?? 0) - (b.loop_order ?? 0)
    const ca = copyIdx.get(a) ?? 0
    const cb = copyIdx.get(b) ?? 0
    return a.direction === 'FORWARD' ? ca - cb : cb - ca
  })
  return nucs
}

/**
 * ``curvedCylinders: false`` skips the per-domain curved cylinder tubes, which
 * are only visible at the cylinders LOD. Only for owners that keep the Full LOD
 * for their whole lifetime and never expose LOD switching (private preview
 * layers); the default view builds them so a later LOD switch can show them.
 */
export function buildHelixObjects(geometry, design, scene, customColors = {}, loopStrandIds = [], helixAxes = null, lod = 'full', { curvedCylinders = true, axisTubeSubdivisions = 4, axisMeshes = true, isolatedBases = false, backbonePairs = null, helixIds = null } = {}) {
  // Validate before adding any scene objects. An incomplete response must not
  // leave a half-updated scientific representation on screen.
  for (const nuc of geometry ?? []) {
    validateNativePlacement(nuc)
  }
  // Scope only the rendered inventory. Keep original domain ordinals and the
  // complete strand/cluster metadata for colors, visibility and ownership.
  if (helixIds) design = { ...design, helices: design.helices.filter(h => helixIds.has(h.id)) }
  const loopSet = new Set(loopStrandIds)
  // LOD skip flags. Order matters: 'cylinders' implies 'beads' skips too.
  const _initialLodKey = lod === 'cylinders' ? 'cylinders' : (lod === 'beads' ? 'beads' : 'full')
  const _skipBeads   = _initialLodKey === 'cylinders'
  const _skipCones   = _initialLodKey === 'cylinders'
  const _skipFluoros = _initialLodKey === 'cylinders'
  const _skipSlabs   = _initialLodKey !== 'full'   // slabs only at full LOD
  // Track what was built so setDetailLevel can detect when an upgrade
  // requires a rebuild (because the heavier meshes were never allocated).
  const _builtFlags = {
    beads:   !_skipBeads,
    cones:   !_skipCones,
    fluoros: !_skipFluoros,
    slabs:   !_skipSlabs,
  }

  // ── Index geometry ─────────────────────────────────────────────────────────

  // ss-linker bridge nucs live on the virtual `__lnk__{conn}` helix and on the
  // single-strand bridge `__lnk__{conn}__s`. The ss linker is drawn by
  // overhang_link_arcs.js as a Bezier bead/slab chain following the curved
  // arc between the two anchors — rendering the bridge nucs here as a regular
  // strand puts a straight chain of cones + beads + slabs along the virtual
  // helix axis (a chord between the anchors), which clashes with the curved
  // arc. ds-linker bridges (`__lnk__{conn}__a` / `__b`) are explicitly drawn
  // by helix_renderer as the dsDNA bridge segment, so they're NOT filtered.
  // An exact base-selection layer owns these residues itself; no arc renderer
  // is present there to provide their beads. Source display coordinates are retained.
  const _isSsLinkerBridgeNuc = (nuc) =>
    !isolatedBases && typeof nuc.strand_id === 'string'
    && nuc.strand_id.startsWith('__lnk__')
    && nuc.strand_id.endsWith('__s')
    && typeof nuc.helix_id === 'string'
    && nuc.helix_id.startsWith('__lnk__')

  // Beads marked as a flexible ssDNA segment are excluded from the rigid bead
  // meshes (they don't follow their helix's cluster); overhang_link_arcs.js
  // draws them on a fixed-length arc between the live cluster anchors instead.
  const _isFlexibleSegmentNuc = (nuc) => !isolatedBases && nuc.is_flexible_segment === true

  const byStrand = new Map()
  const byBp     = new Map()

  for (const nuc of geometry) {
    if (_isSsLinkerBridgeNuc(nuc) || _isFlexibleSegmentNuc(nuc)) continue
    if (nuc.strand_id) {
      if (!byStrand.has(nuc.strand_id)) byStrand.set(nuc.strand_id, [])
      byStrand.get(nuc.strand_id).push(nuc)
    }

    if (!byBp.has(nuc.bp_index)) byBp.set(nuc.bp_index, {})
    byBp.get(nuc.bp_index)[nuc.direction] = nuc
  }

  for (const [, nucs] of byStrand) orderStrandNucleotides(nucs)
  // Only the backbone walk repeats the origin. Never add a second bead,
  // or bridge a clipped view whose actual closure sites are absent.
  for (const strand of design.strands ?? []) {
    if (!strand.circular || isolatedBases) continue
    const chain = byStrand.get(strand.id)
    const first = strand.domains[0], last = strand.domains.at(-1)
    const a = chain?.at(-1), b = chain?.[0]
    if (a && b && a.helix_id === last.helix_id && a.bp_index === last.end_bp &&
        b.helix_id === first.helix_id && b.bp_index === first.start_bp) chain.push(b)
  }
  const _ordinaryContinuations = ordinaryBackboneContinuations(design)

  // ── Periodic-seam connectors ───────────────────────────────────────────────
  // A forced ligation with is_periodic_seam merges a far 3' end into a near 5'
  // end, so the merged strand has those two termini as CONSECUTIVE nucleotides —
  // on the SAME helix but ~a-whole-part apart. That renders as one giant
  // full-radius cone spanning the structure (getCrossHelixConnections skips it
  // since it isn't cross-helix). We treat such a pair AS cross-helix so the fat
  // cone is suppressed (radius 0 at every site that keys off isCrossHelix) and
  // the connector flows into the arc pipeline tagged isPeriodicSeam, where the
  // View-menu toggle hides it by default. Empty map ⇒ zero behaviour change for
  // designs without periodic seams. A self-closing circle's seam is an ordinary
  // backbone bond, so it must remain visible and selectable in the cone mesh.
  const _periodicSeamSiteToFl = new Map()
  for (const fl of (design?.forced_ligations ?? [])) {
    if (!fl.is_periodic_seam || selfClosingPolymerSeam(design, fl)) continue
    _periodicSeamSiteToFl.set(`${fl.three_prime_helix_id}:${fl.three_prime_bp}:${fl.three_prime_direction}`, fl.id)
    _periodicSeamSiteToFl.set(`${fl.five_prime_helix_id}:${fl.five_prime_bp}:${fl.five_prime_direction}`, fl.id)
  }
  const _isPeriodicSeamPair = (a, b) => {
    if (!_periodicSeamSiteToFl.size) return false
    const ia = _periodicSeamSiteToFl.get(`${a.helix_id}:${a.bp_index}:${a.direction}`)
    const ib = _periodicSeamSiteToFl.get(`${b.helix_id}:${b.bp_index}:${b.direction}`)
    return ia != null && ia === ib
  }

  // ── Root group ─────────────────────────────────────────────────────────────

  const root = new THREE.Group()
  scene.add(root)

  // ── Helix axis sticks ──────────────────────────────────────────────────────
  // Each scaffold domain (or fallback domain) on a helix becomes one world-space
  // cylinder mesh. This lets cluster transforms with domain_ids move only the
  // segments that belong to the cluster, while leaving other segments in place.
  // Curved (deformed) helices keep a single TubeGeometry + a straight-cylinder
  // placeholder used by the deform-lerp transition.

  const AXIS_SHAFT_R  = 0.05   // shaft radius (nm)
  const _AY = new THREE.Vector3(0, 1, 0)

  const axisArrows = []   // each: see push() below
  let _axisArrowsVisible = true  // global axis visibility; respected by setDetailLevel
  // Cached value of the last `setAxisShaftMode()` call. Used by
  // setAxisArrowsVisible(true) to restore the correct
  // mutually-exclusive shaft visibility rather than turning every shaft on
  // (which would render both the deformed curve and the straight chord
  // simultaneously for single-segment curved helices). Matches the deform
  // store default `deformVisuActive: true`.
  let _currentShaftMode = 'deformed'

  // Axis lines belong to the full/beads representation. These gate ALL axis-mesh
  // visibility (here AND in applyDeformLerp/_lerpPerSegment, which set .visible
  // directly during the deform lerp) so axis lines only show where the helix
  // renders as beads — hidden for cylinder/surface/atomistic columns (and globally
  // in cylinder LOD). Called every lerp frame → keep it to a couple of lookups.
  const _axisColRep = (helixId, bp) =>
    _repColumnRep.get(`${helixId}:${bp}`) ?? (_detailLevel === 2 ? 'cylinders' : 'full')
  const _hiddenAxisColumns = new Set()
  const _hiddenAxisRanges = new Set()
  const _axisSegOn = (helixId, lo, hi) =>
    _axisArrowsVisible && !_hiddenNucKeys.has(`h:${helixId}`) &&
    !(_refHidden && _refOnlyHelixIds.has(helixId)) &&
    !_hiddenAxisRanges.has(`${helixId}:${lo}:${hi}`) &&
    _axisColRep(helixId, lo) === 'full' && _axisColRep(helixId, hi) === 'full'

  // Apply mode-based visibility to every axis arrow.  Extracted so
  // setAxisShaftMode and setAxisArrowsVisible(true) share one implementation
  // and stay consistent — never set `arrow.shaft.visible = true` directly,
  // always route through here so mutual exclusion is preserved.
  function _applyShaftModeVisibility(mode) {
    const segsVisible = (mode !== 'hidden')
    const _segAxisOn = _axisSegOn
    for (const arrow of axisArrows) {
      if (arrow.useSegments) {
        // Curved multi-segment helices carry both a straight cylinder (drives
        // the lerp animation; correct shape at t=0) and a curved tube (true
        // bent center-line; shown at deformed steady state). They swap as a
        // mutually-exclusive pair just like the single-shaft case below.
        for (const seg of arrow.segments ?? []) {
          const on = _segAxisOn(arrow.helixId, seg.bp_lo, seg.bp_hi)
          if (seg.tubeMesh) {
            seg.mesh.visible      = on && (mode === 'straight')
            seg.tubeMesh.visible  = on && (mode === 'deformed')
          } else if (seg.mesh) {
            seg.mesh.visible = on && segsVisible
          }
        }
      } else if (arrow.isCurved) {
        const on = _segAxisOn(arrow.helixId, arrow.bp_lo ?? 0, arrow.bp_hi ?? 0)
        if (arrow.shaft)         arrow.shaft.visible         = on && (mode === 'deformed')
        if (arrow.straightShaft) arrow.straightShaft.visible = on && (mode === 'straight')
      }
    }
  }

  // Returns per-domain axis segments for a helix, sorted ascending by bp_lo.
  // Each segment carries its owning strand+domain identity for cluster filtering.
  // Prefers scaffold strand domains; falls back to all strand domains (for stub
  // helices); falls back further to a single full-helix segment with no identity.
  function _axisDomainSegments(helix) {
    const cands = []
    for (const strand of design.strands ?? []) {
      if (strand.strand_type !== 'scaffold') continue
      for (let di = 0; di < (strand.domains ?? []).length; di++) {
        const dom = strand.domains[di]
        if (dom.helix_id !== helix.id) continue
        cands.push({ strand, di, dom })
      }
    }
    if (!cands.length) {
      for (const strand of design.strands ?? []) {
        for (let di = 0; di < (strand.domains ?? []).length; di++) {
          const dom = strand.domains[di]
          if (dom.helix_id !== helix.id) continue
          cands.push({ strand, di, dom })
        }
      }
    }
    if (!cands.length) {
      return [{
        strandId:    null,
        domainIndex: -1,
        ovhgId:      null,
        bp_lo:       helix.bp_start,
        bp_hi:       helix.bp_start + helix.length_bp - 1,
      }]
    }
    cands.sort((a, b) => Math.min(a.dom.start_bp, a.dom.end_bp) - Math.min(b.dom.start_bp, b.dom.end_bp))
    const seen = new Set()
    const out = []
    for (const { strand, di, dom } of cands) {
      const lo = Math.min(dom.start_bp, dom.end_bp)
      const hi = Math.max(dom.start_bp, dom.end_bp)
      const key = `${lo}:${hi}`
      if (seen.has(key)) continue
      seen.add(key)
      out.push({
        strandId:    strand.id,
        domainIndex: di,
        ovhgId:      dom.overhang_id ?? null,
        bp_lo:       lo,
        bp_hi:       hi,
      })
    }
    return out
  }

  function axisTube(points) {
    const curve = new THREE.CatmullRomCurve3(points.map(p => new THREE.Vector3(...p)))
    return new THREE.TubeGeometry(curve, Math.max(points.length, 4) * axisTubeSubdivisions, AXIS_SHAFT_R, 6, false)
  }

  function refreshAxisTube(mesh, points) {
    // A position-only response supplies absolute samples, even after a live
    // cluster drag. Do not apply that drag a second time to the new path.
    const previous = mesh.geometry.parameters.path.points
    if (previous.length !== points.length || previous.some((p, i) =>
      p.x !== points[i][0] || p.y !== points[i][1] || p.z !== points[i][2])) {
      const old = mesh.geometry
      mesh.geometry = axisTube(points)
      old.dispose()
    }
    mesh.position.set(0, 0, 0)
    mesh.quaternion.identity()
  }

  function buildAxes(helixAxes, axisScene = root, arrows = axisArrows) {
    if (!axisMeshes) return arrows
    for (const helix of design.helices) {
      // Skip linker virtual helices (`__lnk__<conn>`). Their bridge half is
      // rendered by overhang_link_arcs as a synthesized duplex / bead-string,
      // not as a regular helix axis stick — drawing one here produces stray
      // black lines floating between the two clusters at the linker midpoint.
      if (helix.id?.startsWith('__lnk__')) continue
      const isNativeFold = Boolean(helix.native_residues?.length) && !nativeCorePaired(helix, design)
      const axDef     = helixAxes?.[helix.id]
      const tubeSamp  = axDef?.samples
      const isCurved  = tubeSamp != null && tubeSamp.length > 2

      // Fallback: if no per-helix axes were supplied, use the topology axes
      // stored on the Helix model. These are the "straight" axes — equal to
      // straightHelixAxes since the backend strips cluster_transforms when
      // computing straight geometry. So at t=0 (deformed view off) this is
      // correct; at t=1 (deformed view on) the lerp will move arrows to the
      // deformed positions on the next reapplyLerp.
      //
      // This branch should not fire in normal flow: every API response that
      // updates currentGeometry also updates currentHelixAxes. If we see the
      // warning, currentHelixAxes was null or missing a specific helix at
      // render time — a state-sync regression worth investigating.
      if (helixAxes != null && axDef == null) {
        console.warn(`[helix_renderer] no axis entry for helix ${helix.id}; ` +
                     `falling back to topology axes (helix.axis_start/end). ` +
                     `currentHelixAxes is missing this helix.`)
      }
      const aStart = axDef
        ? new THREE.Vector3(...axDef.start)
        : new THREE.Vector3(helix.axis_start.x, helix.axis_start.y, helix.axis_start.z)
      const aEnd   = axDef
        ? new THREE.Vector3(...axDef.end)
        : new THREE.Vector3(helix.axis_end.x,   helix.axis_end.y,   helix.axis_end.z)

      let shaft         = null   // TubeGeometry mesh (curved helices only)
      let straightShaft = null   // unit cylinder placeholder, only for curved helices' deform lerp
      const segments    = []     // per-domain world-space cylinder meshes (straight helices)

      // Helices with axis segments (including one cropped Corner domain)
      // need per-segment axis lines
      // so the gap regions stay empty. The single TubeGeometry shaft built from
      // a continuous CatmullRomCurve3 ignores domain boundaries; it would draw
      // a line straight through the gap. For these helices we build the same
      // per-segment cylinder array used by non-curved helices below and skip
      // the single shaft entirely.
      const useSegments = Boolean(axDef?.residue_transformed) || !isCurved || (axDef?.segments?.length ?? 0) > 0
      // Native oligos have a backbone, not a duplex axis. Full uses the same
      // strand-colored direction cones as every ordinary strand. Keep the
      // axis metadata for cylinder LOD, but never overlay an axis tube.
      if (isCurved && !useSegments && !isNativeFold) {
        const geo = axisTube(tubeSamp)
        shaft = new THREE.Mesh(geo, new THREE.MeshPhongMaterial({ color: C.axis }))
        shaft.name = 'axisLine'
        // Shaft + straightShaft opacities are the curved/straight cross-fade
        // driven by deform_view's lerp. _traverseSetOpacity (deform tool dim/
        // restore + ghost preview) must NOT clobber them, otherwise the
        // cross-fade snaps until the next reapplyLerp call.
        shaft.material.userData.skipOpacityRestore = true
        axisScene.add(shaft)

        straightShaft = new THREE.Mesh(
          new THREE.CylinderGeometry(AXIS_SHAFT_R, AXIS_SHAFT_R, 1, 8),
          new THREE.MeshPhongMaterial({ color: C.axis }),
        )
        straightShaft.name = 'axisLine'
        // Hidden by default — the curved shaft starts visible (deformVisuActive
        // is true by default). deform_view.setAxisShaftMode() flips these two
        // meshes as a mutually-exclusive pair on every toggle.
        straightShaft.visible = false
        straightShaft.userData.skipBounds = true
        straightShaft.material.userData.skipOpacityRestore = true
        axisScene.add(straightShaft)
      }
      if (useSegments && !isNativeFold) {
        // Straight helix: one world-space cylinder per scaffold domain (no merging).
        // Backend supplies pre-transformed per-segment endpoints when present
        // (axDef.segments); otherwise compute from the helix's straight axis. The
        // backend path covers cluster transforms and partial-coverage clusters
        // correctly; the local fallback only applies to designs without a backend
        // axes payload.
        //
        // Curved + multi-segment: also build a TubeGeometry per segment that
        // follows the bent helix center-line within the segment's bp range
        // (sub-sampled from tubeSamp). Visible at the deformed steady state
        // (mode='deformed'); the straight cylinder takes over during the lerp
        // and when un-deformed (mode='straight'). Mirrors the single-shaft
        // cross-fade so multi-domain bent helices don't show straight chords.
        const aVec = aEnd.clone().sub(aStart)
        const aLen = aVec.length()
        const aDir = aLen > 0.001 ? aVec.clone().normalize() : _AY.clone()

        const backendSegs = axDef?.segments
        const domSegs = backendSegs?.length ? null : _axisDomainSegments(helix)
        const segCount = backendSegs?.length ?? domSegs.length
        for (let i = 0; i < segCount; i++) {
          const bs = backendSegs?.[i]
          const ds = bs ?? domSegs[i]
          const ovhgEntry = ds.ovhgId && axDef?.ovhgAxes ? axDef.ovhgAxes[ds.ovhgId] : null
          let ws, we
          if (bs && bs.start && bs.end) {
            ws = new THREE.Vector3(...bs.start)
            we = new THREE.Vector3(...bs.end)
          } else if (ovhgEntry) {
            ws = new THREE.Vector3(...ovhgEntry.start)
            we = new THREE.Vector3(...ovhgEntry.end)
          } else {
            const tStart = (ds.bp_lo - helix.bp_start) * BDNA_RISE_PER_BP
            const tEnd   = (ds.bp_hi - helix.bp_start + 1) * BDNA_RISE_PER_BP
            ws = aStart.clone().addScaledVector(aDir, tStart)
            we = aStart.clone().addScaledVector(aDir, tEnd)
          }
          const wsDir = we.clone().sub(ws)
          const wsLen = wsDir.length()
          const adjLen = Math.max(0.01, wsLen)
          const wsUnit = wsLen > 0.001 ? wsDir.clone().normalize() : aDir.clone()
          const mesh = new THREE.Mesh(
            new THREE.CylinderGeometry(AXIS_SHAFT_R, AXIS_SHAFT_R, adjLen, 8),
            new THREE.MeshPhongMaterial({ color: C.axis }),
          )
          mesh.name = 'axisLine'
          mesh.position.copy(ws.clone().addScaledVector(wsUnit, adjLen * 0.5))
          mesh.quaternion.setFromUnitVectors(_AY, wsUnit)
          axisScene.add(mesh)

          // Curved tube companion for bent helices. tubeSamp is the helix-wide
          // post-cluster-transformed center-line; we pluck the interior samples
          // whose local bp index falls strictly inside (bp_lo, bp_hi] and anchor
          // the curve at the segment's own ws/we (which may carry a per-segment
          // cluster transform). For helices with diverging per-segment transforms
          // the interior samples may not match the endpoint frame exactly — the
          // tube still looks far closer to the truth than a straight chord.
          let tubeMesh = null
          const segmentSamples = bs?.samples ?? tubeSamp
          if (segmentSamples && segmentSamples.length > 2) {
            const pts = segmentAxisSamples(helix, ds, segmentSamples,
              ws.toArray(), we.toArray(), isNativeFold ? 1 : 7)
            // Skip tube construction when the segment spans no interior samples
            // (pts is just [ws, we] → would render as a straight line, no win
            // over the cylinder companion we already built).
            if (pts.length >= 3) {
              const tubeGeo = axisTube(pts)
              tubeMesh = new THREE.Mesh(tubeGeo, new THREE.MeshPhongMaterial({ color: C.axis }))
              tubeMesh.name = 'axisLine'
              tubeMesh.material.userData.skipOpacityRestore = true
              mesh.visible = false  // Full previews can draw before any shaft-mode callback.
              axisScene.add(tubeMesh)
            }
          }

          // Normalise key names since backend uses snake_case while our local
          // helper emits camelCase.
          segments.push({
            mesh,
            tubeMesh,
            strandId:    bs ? bs.strand_id    : ds.strandId,
            domainIndex: bs ? bs.domain_index : ds.domainIndex,
            domainIds:    bs?.domain_ids ?? [{
              strand_id: bs ? bs.strand_id : ds.strandId,
              domain_index: bs ? bs.domain_index : ds.domainIndex,
            }],
            ovhgId:      bs ? bs.ovhg_id      : ds.ovhgId,
            bp_lo:       ds.bp_lo,
            bp_hi:       ds.bp_hi,
            adjLen,
            wsStart:     ws.clone(),
            wsEnd:       we.clone(),
          })
        }
      }

      arrows.push({
        helixId: helix.id,
        bp_lo:   helix.bp_start,
        bp_hi:   helix.bp_start + helix.length_bp - 1,
        isCurved,
        isNative: isNativeFold,
        residueTransformed: Boolean(axDef?.residue_transformed),
        // True when this helix renders its axis via per-segment cylinders
        // rather than a single shaft. Set for every non-curved helix and for
        // curved helices with bp-range gaps between segments (so the gap
        // stays empty). When true: shaft + straightShaft are null and
        // segments[] is populated; downstream code paths (visibility, lerp,
        // revert) dispatch on this flag.
        useSegments,
        shaft,                              // tube mesh for single-segment curved helices, null otherwise
        straightShaft,                      // straight-cylinder placeholder for single-segment curved deform lerp
        segments,                           // per-domain world-space meshes (non-curved + multi-segment curved)
        aStart: aStart.clone(),
        aEnd:   aEnd.clone(),
        samples: isCurved ? tubeSamp : null,
        bpStart: helix.bp_start,
        bpLen:   helix.length_bp,
      })
    }
    return arrows
  }
  buildAxes(helixAxes)

  // Per-segment lerp for independently moving domains, straight or curved.
  // For each segment we have:
  //   wsStart/wsEnd     — stored deformed endpoints (from currentHelixAxes
  //                        segments at build time)
  //   straightSegs[i]   — straight endpoints passed in at lerp time (from
  //                        straightAxesMap.get(helixId).segments)
  // A bent segment's chord can be much shorter than its straight length.
  function _lerpPerSegment(arrow, straightSegs, t) {
    if (!arrow.segments?.length) return
    for (let i = 0; i < arrow.segments.length; i++) {
      const seg = arrow.segments[i]
      const ss  = straightSegs?.[i]
      let sx0, sy0, sz0, sx1, sy1, sz1
      if (ss) {
        sx0 = ss.start[0] + (seg.wsStart.x - ss.start[0]) * t
        sy0 = ss.start[1] + (seg.wsStart.y - ss.start[1]) * t
        sz0 = ss.start[2] + (seg.wsStart.z - ss.start[2]) * t
        sx1 = ss.end[0]   + (seg.wsEnd.x   - ss.end[0])   * t
        sy1 = ss.end[1]   + (seg.wsEnd.y   - ss.end[1])   * t
        sz1 = ss.end[2]   + (seg.wsEnd.z   - ss.end[2])   * t
      } else {
        sx0 = seg.wsStart.x; sy0 = seg.wsStart.y; sz0 = seg.wsStart.z
        sx1 = seg.wsEnd.x;   sy1 = seg.wsEnd.y;   sz1 = seg.wsEnd.z
      }
      const dx = sx1 - sx0, dy = sy1 - sy0, dz = sz1 - sz0
      const len = Math.sqrt(dx * dx + dy * dy + dz * dz)
      if (seg.tubeMesh) seg.mesh.scale.y = len / seg.adjLen
      if (len < 0.001) continue
      _segDir.set(dx / len, dy / len, dz / len)
      seg.mesh.position.set((sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5, (sz0 + sz1) * 0.5)
      seg.mesh.quaternion.setFromUnitVectors(_AY, _segDir)
    }
  }

  // Reposition every per-domain segment of a straight helix along the axis line
  // (baseStart → baseEnd). Used by revertToGeometry, applyUnfoldOffsets, and
  // applyDeformLerp; all three need to keep segments aligned to a recomputed axis.
  // Mesh geometry length is fixed at build time, so this only translates+rotates;
  // bp ranges are static so segLen ≈ build-time length under any rigid axis change.
  const _segDir = new THREE.Vector3()
  const _segQ   = new THREE.Quaternion()
  function _layStraightSegments(arrow, baseStart, baseEnd) {
    if (arrow.residueTransformed || arrow.isCurved || !arrow.segments?.length) return
    _segDir.set(baseEnd.x - baseStart.x, baseEnd.y - baseStart.y, baseEnd.z - baseStart.z)
    const dlen = _segDir.length()
    if (dlen < 0.001) return
    _segDir.divideScalar(dlen)
    _segQ.setFromUnitVectors(_AY, _segDir)
    for (const seg of arrow.segments) {
      const tS = (seg.bp_lo - arrow.bpStart) * BDNA_RISE_PER_BP
      const tE = (seg.bp_hi - arrow.bpStart + 1) * BDNA_RISE_PER_BP
      const wsX = baseStart.x + _segDir.x * tS
      const wsY = baseStart.y + _segDir.y * tS
      const wsZ = baseStart.z + _segDir.z * tS
      const weX = baseStart.x + _segDir.x * tE
      const weY = baseStart.y + _segDir.y * tE
      const weZ = baseStart.z + _segDir.z * tE
      seg.wsStart.set(wsX, wsY, wsZ)
      seg.wsEnd.set(weX, weY, weZ)
      seg.mesh.position.set(
        (wsX + weX) * 0.5,
        (wsY + weY) * 0.5,
        (wsZ + weZ) * 0.5,
      )
      seg.mesh.quaternion.copy(_segQ)
    }
  }

  // ── Staple colour map ──────────────────────────────────────────────────────

  const stapleColorMap = buildStapleColorMap(geometry, design)

  // ── Backbone beads (InstancedMesh) ────────────────────────────────────────

  // Exclude fluorophore beads from the regular bead meshes — they go in iFluoros.
  // Also exclude ss-linker bridge nucs (see _isSsLinkerBridgeNuc above) so their
  // chord-aligned bead/cone/slab chain doesn't compete with the curved arc that
  // overhang_link_arcs.js renders for ss linkers.
  const assignedGeometry = geometry.filter(n => n.strand_id && !n.is_modification && !_isSsLinkerBridgeNuc(n) && !_isFlexibleSegmentNuc(n))
  const fluoroGeometry   = geometry.filter(n => n.is_modification)
  const sphereNucs  = assignedGeometry.filter(n => !n.is_five_prime)
  const cubeNucs    = assignedGeometry.filter(n =>  n.is_five_prime)

  // At cheap LOD we allocate dummy count=1 meshes so downstream code that
  // references `iSpheres` / `iCubes` continues to type-check; we just don't
  // populate them per-bp, and we hide them. backboneEntries stays empty so
  // color/lerp loops are no-ops.
  // Phantom-instance guard (see big comment near _domainCylCount setup below).
  // Capacity stays Math.max(1, …) for Three.js; we set `.count` to the real
  // count so zero-instance meshes render nothing.
  const _sphereCount = _skipBeads ? 1 : Math.max(1, sphereNucs.length)
  const _cubeCount   = _skipBeads ? 1 : Math.max(1, cubeNucs.length)
  // Sphere impostors (flag-gated): backbone beads become 2-tri camera-facing
  // quads that ray-paint a lit sphere — ~70x fewer triangles at full rep. The
  // center still rides the instance matrix, so setMatrixAt-based moves (mrDNA
  // relax / deform / unfold / fade) and setColorAt are unchanged. 5' cubes stay real
  // geometry (oriented markers, not spheres). See project_sphere_impostors.md.
  const _useImpostors = backboneImpostorsEnabled()
  const iSpheres = new THREE.InstancedMesh(
    _useImpostors ? IMPOSTOR_QUAD : GEO_SPHERE,
    _useImpostors ? makeImpostorPhongMaterial({ radius: BEAD_RADIUS })
                  : new THREE.MeshPhongMaterial({ color: 0xffffff }),
    _sphereCount)
  if (_useImpostors) installSphereImpostorRaycast(iSpheres, BEAD_RADIUS)
  const iCubes   = new THREE.InstancedMesh(
    GEO_CUBE_5P, new THREE.MeshPhongMaterial({ color: 0xffffff }), _cubeCount)
  iSpheres.count = _skipBeads ? 0 : sphereNucs.length
  iCubes.count   = _skipBeads ? 0 : cubeNucs.length
  iSpheres.frustumCulled = false
  iCubes.frustumCulled   = false
  iSpheres.name = 'backboneSpheres'
  iCubes.name   = 'backboneCubes'
  if (_skipBeads) { iSpheres.visible = false; iCubes.visible = false }
  root.add(iSpheres)
  root.add(iCubes)

  const backboneEntries = []
  const strandTypeById = new Map()
  let sphereId = 0, cubeId = 0

  if (!_skipBeads) {
    for (const nuc of assignedGeometry) {
      const color = nucColor(nuc, stapleColorMap, customColors, loopSet)
      const pos   = new THREE.Vector3(...nuc.backbone_position)
      _tMatrix.compose(pos, ID_QUAT, _tScale.set(1, 1, 1))

      if (nuc.is_five_prime) {
        iCubes.setMatrixAt(cubeId, _tMatrix)
        iCubes.setColorAt(cubeId, _tColor.setHex(color))
        backboneEntries.push({ instMesh: iCubes, id: cubeId, nuc, pos, defaultColor: color })
        if (nuc.strand_id && !strandTypeById.has(nuc.strand_id)) strandTypeById.set(nuc.strand_id, nuc.strand_type)
        cubeId++
      } else {
        iSpheres.setMatrixAt(sphereId, _tMatrix)
        iSpheres.setColorAt(sphereId, _tColor.setHex(color))
        backboneEntries.push({ instMesh: iSpheres, id: sphereId, nuc, pos, defaultColor: color })
        if (nuc.strand_id && !strandTypeById.has(nuc.strand_id)) strandTypeById.set(nuc.strand_id, nuc.strand_type)
        sphereId++
      }
    }
    iSpheres.instanceMatrix.needsUpdate = true
    if (iSpheres.instanceColor) iSpheres.instanceColor.needsUpdate = true
    iCubes.instanceMatrix.needsUpdate   = true
    if (iCubes.instanceColor)   iCubes.instanceColor.needsUpdate   = true
  }

  // ── Fluorophore beads (InstancedMesh) — modification markers at extension tips ─

  const _fluoroCount = _skipFluoros ? 1 : Math.max(1, fluoroGeometry.length)
  const iFluoros = new THREE.InstancedMesh(
    _useImpostors ? IMPOSTOR_QUAD : GEO_FLUORO_SPHERE,
    _useImpostors ? makeImpostorPhongMaterial({ radius: 0.25 })  // matches GEO_FLUORO_SPHERE
                  : new THREE.MeshPhongMaterial({ color: 0xffffff }),
    _fluoroCount,
  )
  if (_useImpostors) installSphereImpostorRaycast(iFluoros, 0.25)
  iFluoros.count = _skipFluoros ? 0 : fluoroGeometry.length
  iFluoros.frustumCulled = false
  iFluoros.name = 'extensionFluorophores'
  if (_skipFluoros) iFluoros.visible = false
  root.add(iFluoros)

  const fluoroEntries = []
  let fluoroId = 0

  if (!_skipFluoros) {
    for (const nuc of fluoroGeometry) {
      const color = MODIFICATION_COLORS[nuc.modification] ?? 0xffffff
      const pos   = new THREE.Vector3(...nuc.backbone_position)
      _tMatrix.compose(pos, ID_QUAT, _tScale.set(1, 1, 1))
      iFluoros.setMatrixAt(fluoroId, _tMatrix)
      iFluoros.setColorAt(fluoroId, _tColor.setHex(color))
      fluoroEntries.push({ instMesh: iFluoros, id: fluoroId, nuc, pos, defaultColor: color })
      fluoroId++
    }
    iFluoros.instanceMatrix.needsUpdate = true
    if (iFluoros.instanceColor) iFluoros.instanceColor.needsUpdate = true
  }

  // ── Strand direction cones (InstancedMesh) ────────────────────────────────

  const includesBackbonePair = (a, b) => !backbonePairs || backbonePairs.has(JSON.stringify([
    baseKey(a, a.copy_k ?? 0), baseKey(b, b.copy_k ?? 0),
  ].sort()))
  let totalCones = 0
  for (const nucs of byStrand.values()) for (let i = 1; i < nucs.length; i++) {
    if (includesBackbonePair(nucs[i - 1], nucs[i])) totalCones++
  }

  const _coneCount = _skipCones ? 1 : Math.max(1, totalCones)
  const iCones = new THREE.InstancedMesh(
    GEO_UNIT_CONE, new THREE.MeshPhongMaterial({ color: 0xffffff }), _coneCount)
  iCones.count = _skipCones ? 0 : totalCones
  iCones.frustumCulled = false
  iCones.name = 'strandCones'
  if (_skipCones) iCones.visible = false
  root.add(iCones)

  const coneEntries = []
  let coneId = 0

  if (!_skipCones) {
    for (const [, nucs] of byStrand) {
      const color = nucArrowColor(nucs[0], stapleColorMap, customColors, loopSet)
      for (let i = 0; i < nucs.length - 1; i++) {
        if (!includesBackbonePair(nucs[i], nucs[i + 1])) continue
        const from   = new THREE.Vector3(...nucs[i].backbone_position)
        const to     = new THREE.Vector3(...nucs[i + 1].backbone_position)
        const dir    = to.clone().sub(from)
        const dist   = dir.length()
        const coneHeight = Math.max(0.001, dist)
        const midPos = from.clone().addScaledVector(dir.clone().normalize(), dist / 2)
        const quat   = new THREE.Quaternion().setFromUnitVectors(Y_HAT, dir.clone().normalize())

        // Sweep continuations are ordinary backbone bonds across helix records.
        // Other cross-helix junctions and periodic seams remain arc connections.
        const isPeriodicSeam = _isPeriodicSeamPair(nucs[i], nucs[i + 1])
        const isCrossHelix = isPeriodicSeam || (nucs[i].helix_id !== nucs[i + 1].helix_id &&
          !isOrdinaryBackboneContinuation(_ordinaryContinuations, nucs[i], nucs[i + 1]))
        const r = isCrossHelix ? 0 : CONE_RADIUS
        _tMatrix.compose(midPos, quat, _tScale.set(r, coneHeight, r))
        iCones.setMatrixAt(coneId, _tMatrix)
        iCones.setColorAt(coneId, _tColor.setHex(color))

        coneEntries.push({
          instMesh: iCones, id: coneId,
          fromNuc: nucs[i], toNuc: nucs[i + 1],
          strandId: nucs[i].strand_id,
          midPos, quat, coneHeight,
          coneRadius: isCrossHelix ? 0 : CONE_RADIUS,
          isCrossHelix,
          isPeriodicSeam,
          defaultColor: color,
        })
        coneId++
      }
    }
    iCones.instanceMatrix.needsUpdate = true
    if (iCones.instanceColor) iCones.instanceColor.needsUpdate = true
  }

  // ── Base slabs (InstancedMesh) ────────────────────────────────────────────

  // Nominal slab dimensions (nm). NOTE the historical naming: `width` is the
  // PLATE THICKNESS — the smallest dimension, normal to the base-plate face —
  // while `thickness` is the long in-plane extent. The sidebar slider drives
  // `width` (see setSlabThickness). `slabParams` is the LIVE copy every slab
  // matrix-compose in this file reads, so the deform / MD / cluster paths that
  // compose slab matrices inline stay consistent with the user's chosen value.
  const SLAB_WIDTH_DEFAULT = 0.06
  const slabParams = { length: 0.30, width: SLAB_WIDTH_DEFAULT, thickness: 0.70 }

  const _slabCount = _skipSlabs ? 1 : Math.max(1, assignedGeometry.length)
  // OPAQUE. The slabs shipped at opacity 0.90 with a sidebar slider on top; the
  // slider was removed 2026-08-02 for colliding with the other opacity controls,
  // and the leftover 0.90 baseline kept them faintly see-through. Per-cluster /
  // reference fades still work — they ride the `instanceAlpha` attribute, and
  // `applyInstanceAlphaMaterial` flips `transparent` on when one is installed.
  const iSlabs = new THREE.InstancedMesh(
    GEO_UNIT_BOX,
    new THREE.MeshPhongMaterial({ color: 0xffffff }),
    _slabCount,
  )
  // Slabs are STRUCTURE, not overlay: once a per-instance fade makes the material
  // transparent, photo mode must still treat them as solid shadow casters. See
  // photo_mode.js `swapToFlatMaterials` / shadow_bounds.js `isShadowExcluded`,
  // which otherwise read depthWrite:false as "cannot occlude" and drop the slabs
  // out of the shadow pass entirely.
  iSlabs.material.userData.photoForceDepthWrite = true
  iSlabs.count = _skipSlabs ? 0 : assignedGeometry.length
  iSlabs.frustumCulled = false
  iSlabs.name = 'baseSlabs'
  if (_skipSlabs) iSlabs.visible = false
  root.add(iSlabs)

  // One thin, instanced 8-sided rod per nucleotide: still one draw call for the
  // whole design, but unlike a one-pixel WebGL line it remains legible on HiDPI
  // displays and against both light and dark backgrounds.
  const iSlabConnectors = new THREE.InstancedMesh(
    GEO_UNIT_CYL,
    new THREE.MeshPhongMaterial({ color: 0xffffff }),
    _slabCount,
  )
  iSlabConnectors.count = 0
  iSlabConnectors.name = 'slabBackboneConnectors'
  iSlabConnectors.frustumCulled = false
  for (const mesh of [iSpheres, iCubes, iCones, iSlabs, iSlabConnectors, iFluoros]) registerDetailMesh(mesh)
  iSlabConnectors.visible = !_skipSlabs
  root.add(iSlabConnectors)

  const slabEntries = []
  let _slabConnectorsReady = false
  let slabId = 0

  if (!_skipSlabs) {
    for (const nuc of assignedGeometry) {
      // Chemical labels have no DNA ring; extension bases have measured slabs.
      if (nuc.slab_position == null) continue
      // The complete input was validated before any scene objects were added.
      const bnDir = new THREE.Vector3(...nuc.base_normal)
      const color = nucSlabColor(nuc, stapleColorMap, customColors, loopSet)
      const bbPos = new THREE.Vector3(...nuc.backbone_position)
      const quat = new THREE.Quaternion(...nuc.slab_quaternion)
      const center = new THREE.Vector3(...nuc.slab_position)

      _tMatrix.compose(center, quat,
        _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
      iSlabs.setMatrixAt(slabId, _tMatrix)
      iSlabs.setColorAt(slabId, _tColor.setHex(color))

      slabEntries.push({
        instMesh: iSlabs, id: slabId,
        connectorMesh: iSlabConnectors, connectorId: slabId,
        nuc, quat, bnDir, bbPos, center,
        // Pose transport only: this offset comes directly from the backend's
        // authoritative slab pose and is refreshed on every geometry update.
        localCenterOffset: center.clone().sub(bbPos)
          .applyQuaternion(quat.clone().invert()),
        defaultColor: color,
      })
      slabId++
    }
    iSlabs.instanceMatrix.needsUpdate = true
    _refreshSlabConnectors()
    if (iSlabs.instanceColor) iSlabs.instanceColor.needsUpdate = true
  }
  iSlabConnectors.count = slabEntries.length

  function _refreshAuthoritativeSlab(slab) {
    const n = validateNativePlacement(slab.nuc)
    slab.bbPos.fromArray(n.backbone_position)
    slab.bnDir.fromArray(n.base_normal)
    slab.quat.fromArray(n.slab_quaternion)
    slab.center.fromArray(n.slab_position)
    slab.localCenterOffset.copy(slab.center).sub(slab.bbPos)
      .applyQuaternion(_slabRescaleQ.copy(slab.quat).invert())
    return slab.center
  }

  /** Transport the backend-authorized local registration through a display pose. */
  function _slabCenterAt(
    slab, tangent, baseMap = null, beadMap = null, out = new THREE.Vector3(),
    baseNormal = null, poseQuat = null,
  ) {
    const n = slab.nuc
    const key = `${n.helix_id}:${n.bp_index}:${n.direction}`
    const liveEntry = _nucToEntry.get(n)
    _slabCenterL.copy(beadMap?.get(key) ?? liveEntry?.pos ?? _tPos.set(...n.backbone_position))
    if (!poseQuat) placementIntegrityFailure(n, 'slab_quaternion', null, 'A transported native slab requires its authoritative orientation')
    const q = poseQuat
    return slabCenterFromLocalOffset(_slabCenterL, slab.localCenterOffset, q, out)
  }

  // ── Domain cylinders (LOD level 2 — one per domain, strand-colored) ─────────
  // One cylinder per non-overhang domain, positioned along the helix axis at
  // the domain's bp extent and colored by the owning strand.
  // Invisible by default; activated by setDetailLevel(2) when far out.
  //
  // Straight helices: InstancedMesh (iHelixCylinders / iOverhangCylinders)
  // Curved  helices:  TubeGeometry per-domain (iCurvedHelixCylinders proxy for
  //                   lerp + individual tube meshes in _curvedCylGroup).

  // Build arrow map once so counting can check isCurved.
  const _arrowByHelixId = new Map(axisArrows.map(a => [a.helixId, a]))
  const _directConnectedOverhangIds = directConnectedOverhangIds(design)

  // Count per-category.  Scaffold domains skipped to avoid z-fighting.
  //
  // Linker strands get special handling so their two pieces read correctly in
  // cylinder rep (see the build pass below):
  //   - binding (complement) domains — on a real overhang helix — become a
  //     half-cylinder opposite the overhang half (iLinkerBindingCylinders).
  //   - the ds bridge — on a virtual `__lnk__` helix — becomes ONE simple full
  //     cylinder per bridge helix (iLinkerBridgeCylinders), built from the
  //     emitted bridge nucs (the `__lnk__` helix has no axis arrow).
  // ss bridges are left to overhang_link_arcs.js (FJC bead chain), so only ds
  // bridge helices (`__a` / `__b` side strands) are counted here.
  let _domainCylCount        = 0
  let _curvedDomainCylCount  = 0
  let _overhangCylCount      = 0
  let _overhangFullCylCount  = 0
  let _curvedOvhgCylCount    = 0
  let _curvedOvhgFullCylCount = 0
  let _bindingCylCount       = 0
  const _dsBridgeHelixIds    = new Set()
  for (const strand of design.strands) {
    if (strand.strand_type === 'scaffold') continue
    const isLinker = strand.strand_type === 'linker'
    for (const dom of strand.domains) {
      if (helixIds && !helixIds.has(dom.helix_id)) continue
      const onBridge = dom.helix_id?.startsWith('__lnk__')
      if (isLinker && onBridge) {
        if (/__(a|b)$/.test(strand.id)) _dsBridgeHelixIds.add(dom.helix_id)
        continue   // bridge: ds → one cyl per helix (counted below); ss → no cyl
      }
      const isBinding = isLinker || strand.strand_type === 'oh_binder' || dom.binds_overhang_id != null
      if (isBinding && !onBridge) { _bindingCylCount++; continue }   // binding half-cyl
      const arrowC = _arrowByHelixId.get(dom.helix_id)
      const curved = arrowC?.isCurved ?? false
      if (dom.overhang_id != null) {
        const directFull = _directConnectedOverhangIds.has(dom.overhang_id)
        if (curved) {
          if (directFull) _curvedOvhgFullCylCount++
          else _curvedOvhgCylCount++
        } else {
          if (directFull) _overhangFullCylCount++
          else _overhangCylCount++
        }
      } else {
        if (curved) _curvedDomainCylCount++; else _domainCylCount++
      }
    }
  }
  const _bridgeCylCount = _dsBridgeHelixIds.size

  // ── Phantom-instance guard ────────────────────────────────────────────────
  // Each of the four cylinder InstancedMeshes below uses `Math.max(1, count)`
  // for its CAPACITY because Three.js refuses size-0 InstancedMesh. But the
  // default Float32Array for an InstancedMesh's `instanceMatrix` is all
  // zeros — and a zero matrix produces NaN/degenerate vertex positions when
  // applied to geometry. With visibility flipped on in coarse-LOD ("cylinders"
  // rep, the assembly default for clones), that phantom instance renders as
  // a garbage-shape at world origin — looking like a mystery "part origin
  // gizmo" sitting where the part's local (0,0,0) lands in world space.
  //
  // Fix: set `mesh.count = realCount` immediately after construction. Three.js
  // honours `.count` for rendering regardless of capacity, so zero-count
  // meshes render nothing while capacity stays ≥ 1 to satisfy the InstancedMesh
  // constructor. setMatrixAt later raises `.count` as instances are populated.

  // Straight-helix instanced meshes (existing approach).
  const iHelixCylinders = new THREE.InstancedMesh(
    GEO_UNIT_CYL,
    new THREE.MeshLambertMaterial({ color: 0xffffff }),
    Math.max(1, _domainCylCount),
  )
  iHelixCylinders.count = _domainCylCount
  iHelixCylinders.frustumCulled = false
  iHelixCylinders.visible = false
  iHelixCylinders.name = 'helixCylinders'
  root.add(iHelixCylinders)

  // Override-only cylinders clipped to contiguous bp runs. The regular mesh is
  // retained as the whole-domain fast path.
  let _clusterSelectionActive = false
  let _clippedCylinderDomains = []
  let _clippedCylCapacity = 1
  let iClippedHelixCylinders = new THREE.InstancedMesh(
    GEO_UNIT_CYL, new THREE.MeshLambertMaterial({ color: 0xffffff }), _clippedCylCapacity,
  )
  iClippedHelixCylinders.count = 0
  iClippedHelixCylinders.frustumCulled = false
  iClippedHelixCylinders.visible = false
  iClippedHelixCylinders.name = 'clippedHelixCylinders'
  root.add(iClippedHelixCylinders)

  // Same geometry, but regrouped into maximal adjacent same-colour runs. The
  // per-domain mesh remains visible to raycasting through material.visible=false.
  const iMergedHelixCylinders = new THREE.InstancedMesh(
    GEO_UNIT_CYL, new THREE.MeshLambertMaterial({ color: 0xffffff }), Math.max(1, _domainCylCount),
  )
  iMergedHelixCylinders.count = 0
  iMergedHelixCylinders.frustumCulled = false
  iMergedHelixCylinders.visible = false
  iMergedHelixCylinders.name = 'mergedHelixCylinders'
  root.add(iMergedHelixCylinders)

  // Curved-helix straight-proxy instanced mesh — used only for lerp cross-fade.
  // Opacity 1 at t=0 (straight), 0 at t=1 (fully deformed, curved tubes take over).
  const iCurvedHelixCylinders = new THREE.InstancedMesh(
    GEO_UNIT_CYL,
    // depthWrite:false at opacity 0 so the faded-out proxy is not an invisible
    // occluder of the bent tubes behind it (see _fadeMat). The lerp re-enables it
    // when the proxy fades in (straight view).
    new THREE.MeshLambertMaterial({ color: 0xffffff, transparent: true, opacity: 0, depthWrite: false }),
    Math.max(1, _curvedDomainCylCount),
  )
  iCurvedHelixCylinders.count = _curvedDomainCylCount
  iCurvedHelixCylinders.material.visible = false
  iCurvedHelixCylinders.frustumCulled = false
  iCurvedHelixCylinders.visible = false
  iCurvedHelixCylinders.name = 'curvedHelixCylindersProxy'
  root.add(iCurvedHelixCylinders)

  // Group of per-domain TubeGeometry meshes for curved helices.
  const _curvedCylGroup = new THREE.Group()
  _curvedCylGroup.name = 'curvedCylGroup'
  registerCylinderGroup(_curvedCylGroup)
  _curvedCylGroup.visible = false
  root.add(_curvedCylGroup)
  const _clippedCurvedCylGroup = new THREE.Group()
  _clippedCurvedCylGroup.name = 'clippedCurvedCylGroup'
  _clippedCurvedCylGroup.visible = false
  root.add(_clippedCurvedCylGroup)

  // Half-cylinder mesh for single-stranded overhang domains (amber, DoubleSide so
  // the inside of the curved surface is visible when viewed at oblique angles).
  const iOverhangCylinders = new THREE.InstancedMesh(
    GEO_HALF_CYL,
    new THREE.MeshLambertMaterial({ color: 0xffffff, side: THREE.DoubleSide }),
    Math.max(1, _overhangCylCount),
  )
  iOverhangCylinders.count = _overhangCylCount
  iOverhangCylinders.frustumCulled = false
  iOverhangCylinders.visible = false
  iOverhangCylinders.name = 'overhangCylinders'
  root.add(iOverhangCylinders)

  // Full-cylinder mesh for overhang domains that are part of a direct
  // connection. These are duplexed, but do not have a linker complement mesh to
  // fill the other half, so rendering them as half-cylinders makes them look ss.
  const iOverhangFullCylinders = new THREE.InstancedMesh(
    GEO_UNIT_CYL,
    new THREE.MeshLambertMaterial({ color: 0xffffff }),
    Math.max(1, _overhangFullCylCount),
  )
  iOverhangFullCylinders.count = _overhangFullCylCount
  iOverhangFullCylinders.frustumCulled = false
  iOverhangFullCylinders.visible = false
  iOverhangFullCylinders.name = 'overhangFullCylinders'
  root.add(iOverhangFullCylinders)

  // ── Per-domain cylinder selection glow (additive outline) ──────────────────
  // A halo InstancedMesh that mirrors selected domains' solid-cylinder poses,
  // inflated slightly so it rims the solid additively. Driven by the selection
  // drill (see glowCylinderDomains); tracks the live solid matrices via
  // _refreshCylGlow at every cylinder-matrix recompute (deform / radius).
  const GLOW_CYL_FACTOR = 1.28
  const _cylGlowMat = new THREE.MeshBasicMaterial({
    color: 0x3fb950, transparent: true, opacity: 0.45,
    blending: THREE.AdditiveBlending, depthWrite: false,
  })
  const iHelixCylGlow = new THREE.InstancedMesh(GEO_UNIT_CYL, _cylGlowMat, Math.max(1, _domainCylCount))
  iHelixCylGlow.count = 0
  iHelixCylGlow.frustumCulled = false
  iHelixCylGlow.renderOrder = 1
  iHelixCylGlow.name = 'helixCylGlow'
  root.add(iHelixCylGlow)
  const iOverhangCylGlow = new THREE.InstancedMesh(GEO_HALF_CYL, _cylGlowMat, Math.max(1, _overhangCylCount))
  iOverhangCylGlow.count = 0
  iOverhangCylGlow.frustumCulled = false
  iOverhangCylGlow.renderOrder = 1
  iOverhangCylGlow.name = 'overhangCylGlow'
  root.add(iOverhangCylGlow)
  const iOverhangFullCylGlow = new THREE.InstancedMesh(GEO_UNIT_CYL, _cylGlowMat, Math.max(1, _overhangFullCylCount))
  iOverhangFullCylGlow.count = 0
  iOverhangFullCylGlow.frustumCulled = false
  iOverhangFullCylGlow.renderOrder = 1
  iOverhangFullCylGlow.name = 'overhangFullCylGlow'
  root.add(iOverhangFullCylGlow)
  let _cylGlowRefs = []   // [{strandId, domainIndex}] currently glowing
  let _cylEntriesByDomainRef = null
  let _overhangHalfByInstance = null
  let _overhangFullByInstance = null

  function _ensureCylinderDomainIndex() {
    if (_cylEntriesByDomainRef) return
    _cylEntriesByDomainRef = new Map()
    _overhangHalfByInstance = new Map()
    _overhangFullByInstance = new Map()
    for (const [kind, entries] of [['straight', _domainCylData], ['overhang', _overhangCylData]]) {
      for (const entry of entries) {
        const key = `${entry.strandId}:${entry.domainIndex}`
        let indexed = _cylEntriesByDomainRef.get(key)
        if (!indexed) _cylEntriesByDomainRef.set(key, indexed = [])
        indexed.push({ kind, entry })
        if (kind === 'overhang') {
          ;(entry.fullCylinder ? _overhangFullByInstance : _overhangHalfByInstance)
            .set(entry.cylIdx, entry)
        }
      }
    }
  }

  // Resolve domain refs directly to the few cylinder entries that need glow.
  function _refsToCylinderEntries(domainRefs) {
    _ensureCylinderDomainIndex()
    const straight = [], overhang = [], overhangFull = []
    const seenStraight = new Set(), seenOverhang = new Set(), seenOverhangFull = new Set()
    for (const ref of domainRefs ?? []) {
      for (const { kind, entry } of _cylEntriesByDomainRef.get(`${ref.strandId}:${ref.domainIndex}`) ?? []) {
        const target = kind === 'straight' ? straight : entry.fullCylinder ? overhangFull : overhang
        const seen = kind === 'straight' ? seenStraight : entry.fullCylinder ? seenOverhangFull : seenOverhang
        if (!seen.has(entry.cylIdx)) { seen.add(entry.cylIdx); target.push(entry) }
      }
    }
    return { straight, overhang, overhangFull }
  }
  // Re-pose glow instances from the live solid-cylinder matrices, inflated.
  function _writeCylGlow(glowMesh, srcMesh, domEntries) {
    let n = 0
    for (const dom of domEntries) {
      if (!isVisibleInstance(srcMesh, dom.cylIdx)) continue
      srcMesh.getMatrixAt(dom.cylIdx, _tMatrix)
      _tMatrix.decompose(_tPos, _cylQ, _tScale)
      _tScale.x *= GLOW_CYL_FACTOR; _tScale.z *= GLOW_CYL_FACTOR
      _tMatrix.compose(_tPos, _cylQ, _tScale)
      glowMesh.setMatrixAt(n++, _tMatrix)
    }
    glowMesh.count = n
    glowMesh.instanceMatrix.needsUpdate = true
  }
  function _refreshCylGlow() {
    if (!_cylGlowRefs.length) return
    const { straight, overhang, overhangFull } = _refsToCylinderEntries(_cylGlowRefs)
    _writeCylGlow(iHelixCylGlow, iHelixCylinders, straight)
    _writeCylGlow(iOverhangCylGlow, iOverhangCylinders, overhang)
    _writeCylGlow(iOverhangFullCylGlow, iOverhangFullCylinders, overhangFull)
  }
  // Is this domain FULLY cylinder-rendered right now? (every column → 'cylinders')
  function _isDomainCyl(strandId, domainIndex) {
    _ensureCylinderDomainIndex()
    const dom = _cylEntriesByDomainRef.get(`${strandId}:${domainIndex}`)?.[0]?.entry
    if (!dom) return false
    const baseCyl = _detailLevel === 2
    for (let bp = dom.bp_lo; bp <= dom.bp_hi; bp++) {
      if ((_repColumnRep.get(`${dom.helixId}:${bp}`) ?? (baseCyl ? 'cylinders' : 'full')) !== 'cylinders') return false
    }
    return true
  }

  // Curved-helix straight-proxy for overhang half-cylinders.
  const iCurvedOverhangCylinders = new THREE.InstancedMesh(
    GEO_HALF_CYL,
    new THREE.MeshLambertMaterial({ color: 0xffffff, side: THREE.DoubleSide, transparent: true, opacity: 0, depthWrite: false }),
    Math.max(1, _curvedOvhgCylCount),
  )
  iCurvedOverhangCylinders.count = _curvedOvhgCylCount
  iCurvedOverhangCylinders.frustumCulled = false
  iCurvedOverhangCylinders.visible = false
  iCurvedOverhangCylinders.name = 'curvedOverhangCylindersProxy'
  root.add(iCurvedOverhangCylinders)

  const iCurvedOverhangFullCylinders = new THREE.InstancedMesh(
    GEO_UNIT_CYL,
    new THREE.MeshLambertMaterial({ color: 0xffffff, transparent: true, opacity: 0, depthWrite: false }),
    Math.max(1, _curvedOvhgFullCylCount),
  )
  iCurvedOverhangFullCylinders.count = _curvedOvhgFullCylCount
  iCurvedOverhangFullCylinders.frustumCulled = false
  iCurvedOverhangFullCylinders.visible = false
  iCurvedOverhangFullCylinders.name = 'curvedOverhangFullCylindersProxy'
  root.add(iCurvedOverhangFullCylinders)

  // Group of per-domain curved half-tube meshes for overhang domains on curved helices.
  const _curvedOvhgGroup = new THREE.Group()
  _curvedOvhgGroup.name = 'curvedOvhgGroup'
  _curvedOvhgGroup.visible = false
  root.add(_curvedOvhgGroup)

  // Linker binding (complement) half-cylinders — the half opposite the overhang
  // half, in the linker strand's colour, so the duplexed overhang reads as one
  // two-toned full cylinder.  Built once in the deferred pass below; not woven
  // into the per-frame recompute passes (they track a full rebuild instead).
  const iLinkerBindingCylinders = new THREE.InstancedMesh(
    GEO_HALF_CYL,
    new THREE.MeshLambertMaterial({ color: 0xffffff, side: THREE.DoubleSide }),
    Math.max(1, _bindingCylCount),
  )
  iLinkerBindingCylinders.count = _bindingCylCount
  iLinkerBindingCylinders.frustumCulled = false
  iLinkerBindingCylinders.visible = false
  iLinkerBindingCylinders.name = 'linkerBindingCylinders'
  root.add(iLinkerBindingCylinders)

  // Linker ds bridge — one simple full cylinder per `__lnk__` bridge helix,
  // spanning the emitted bridge nucs' axis (the `__lnk__` helix is skipped in
  // the axis-arrow loop, so it never gets a normal domain cylinder).
  const iLinkerBridgeCylinders = new THREE.InstancedMesh(
    GEO_UNIT_CYL,
    new THREE.MeshLambertMaterial({ color: 0xffffff }),
    Math.max(1, _bridgeCylCount),
  )
  iLinkerBridgeCylinders.count = _bridgeCylCount
  iLinkerBridgeCylinders.frustumCulled = false
  iLinkerBridgeCylinders.visible = false
  iLinkerBridgeCylinders.name = 'linkerBridgeCylinders'
  root.add(iLinkerBridgeCylinders)

  // Per-domain metadata used by applyUnfoldOffsets / revertToGeometry / setStrandColor.
  // _domainCylData: straight-helix domains.  _curvedDomainCylData: curved-helix domains.
  // Each entry: { helixId, strandId, t0, t1, cylIdx, arrow, defaultColor [, mesh] }
  const _domainCylData        = []
  const _curvedDomainCylData  = []
  const _overhangCylData      = []
  const _curvedOvhgCylData    = []
  // Linker cylinder bookkeeping (populated in the cylinder build pass).
  const _deferredBindings     = []   // {helixId, strandId, domainIndex, lo, hi, color, arrow} — emitted opposite their overhang
  // Instance→domain map for iLinkerBindingCylinders. Did not exist until 2026-08-01,
  // which is why binding cylinders were the one cylinder family with no per-instance
  // alpha: nothing could say which domain an instance belonged to.
  const _bindingCylData       = []   // {helixId, strandId, domainIndex, bp_lo, bp_hi, cylIdx}
  const _ovhgBuildXform       = new Map()  // `${helixId}|${lo}|${hi}` → {pos, quat, lenY} of the overhang half
  const _bridgeCylData        = []   // per ds-bridge cylinder instance: {bridgeHelixId, strandId}
  let _structuralCylSaved = []

  const _ovhgCylMesh = (dom) => dom.fullCylinder ? iOverhangFullCylinders : iOverhangCylinders
  const _curvedOvhgCylMesh = (dom) => dom.fullCylinder ? iCurvedOverhangFullCylinders : iCurvedOverhangCylinders
  const _markOvhgCylMatricesDirty = () => {
    iOverhangCylinders.instanceMatrix.needsUpdate = true
    iOverhangFullCylinders.instanceMatrix.needsUpdate = true
  }
  const _markCurvedOvhgCylMatricesDirty = () => {
    iCurvedOverhangCylinders.instanceMatrix.needsUpdate = true
    iCurvedOverhangFullCylinders.instanceMatrix.needsUpdate = true
  }
  const _markOvhgCylColorsDirty = () => {
    if (iOverhangCylinders.instanceColor) iOverhangCylinders.instanceColor.needsUpdate = true
    if (iOverhangFullCylinders.instanceColor) iOverhangFullCylinders.instanceColor.needsUpdate = true
  }
  const _markCurvedOvhgCylColorsDirty = () => {
    if (iCurvedOverhangCylinders.instanceColor) iCurvedOverhangCylinders.instanceColor.needsUpdate = true
    if (iCurvedOverhangFullCylinders.instanceColor) iCurvedOverhangFullCylinders.instanceColor.needsUpdate = true
  }

  let _detailLevel    = 0    // 0=full, 1=beads-only, 2=cylinders
  let _beadScale      = 1.0  // global scale factor applied to all backbone beads
  // Keys for cluster visibility toggle.  Two formats:
  //   'h:<helix_id>'                   — hide the whole helix (helix-level cluster)
  //   'd:<strand_id>:<domain_index>'   — hide specific domain (domain-level cluster)
  let _hiddenNucKeys = new Set()
  let _staplesHidden = false
  const _isNucHidden = (nuc, copy = nuc?.copy_k ?? 0) =>
    (_staplesHidden && nuc.strand_type !== 'scaffold') ||
    _hiddenNucKeys.has('h:' + nuc.helix_id) ||
    (nuc.domain_index != null && _hiddenNucKeys.has('d:' + nuc.strand_id + ':' + nuc.domain_index)) ||
    _hiddenNucKeys.has(baseKey(nuc, copy))
  let _cylRadiusScale = 1.0  // XZ scale applied to domain cylinders (1 = geometry default 1.125 nm)

  // ── Curved-tube builder ────────────────────────────────────────────────────
  // Builds a TubeGeometry for a domain spanning bp [lo, hi] on a curved helix.
  // Returns { geo, t0Curve, t1Curve } where t0/t1Curve are the curve parameters
  // used (so they can be re-used when rebuilding after a radius change).
  function _buildDomainTubeGeo(arrow, lo, hi, tubRadius, openAngle = 2 * Math.PI) {
    if (arrow.isNative) tubRadius *= 0.18 / 1.125
    const nSamples  = arrow.samples.length
    const bpSpan    = Math.max(1, arrow.bpLen - 1)
    const halfBpT   = 0.5 / bpSpan
    const t0c = Math.max(0, Math.min(1, (lo - arrow.bpStart) / bpSpan - halfBpT))
    const t1c = Math.max(0, Math.min(1, (hi - arrow.bpStart) / bpSpan + halfBpT))
    if (t1c <= t0c) return null

    const fullCurve = new THREE.CatmullRomCurve3(arrow.samples.map(s => new THREE.Vector3(s[0], s[1], s[2])))
    const nPts = Math.max(4, Math.ceil(nSamples * (t1c - t0c)) + 2)
    const pts  = []
    for (let i = 0; i <= nPts; i++) pts.push(fullCurve.getPoint(t0c + (i / nPts) * (t1c - t0c)))
    const fullTube = openAngle >= 2 * Math.PI - 1e-6
    const build = () => buildDomainSurface(pts, tubRadius, fullTube)
    const geo = fullTube ? domainTube(pts, tubRadius, build) : build()
    return { geo, t0Curve: t0c, t1Curve: t1c }
  }

  function buildDomainSurface(pts, tubRadius, fullTube) {
    const segCurve = new THREE.CatmullRomCurve3(pts)
    const segs = Math.max(2, pts.length - 1)
    const radialSeg = fullTube ? 8 : 4
    const tube = new THREE.TubeGeometry(segCurve, segs, tubRadius, radialSeg, false)
    // TubeGeometry is OPEN at both ends. Uncapped, the open ends read as dark
    // see-through holes at helix tips and FrontSide back-face culls into them —
    // "portions of the cylinder disappear at certain angles". Cap full tubes with
    // two oriented discs so they look solid like the capped straight GEO_UNIT_CYL
    // cylinders. (Half-tube overhangs, openAngle<2π, stay uncapped + DoubleSide.)
    if (!fullTube) return tube
    const _Z = new THREE.Vector3(0, 0, 1)
    const _one = new THREE.Vector3(1, 1, 1)
    const _q = new THREE.Quaternion()
    const mkCap = (point, outwardNormal) => {
      const cap = new THREE.CircleGeometry(tubRadius, radialSeg)  // XY plane, +Z normal
      cap.applyMatrix4(new THREE.Matrix4().compose(point, _q.setFromUnitVectors(_Z, outwardNormal), _one))
      return cap
    }
    const tStart = segCurve.getTangent(0).normalize()
    const tEnd   = segCurve.getTangent(1).normalize()
    const capA   = mkCap(pts[0],                tStart.clone().negate())  // start cap faces away from tube
    const capB   = mkCap(pts[pts.length - 1],   tEnd)                     // end cap faces forward
    const geo = mergeGeometries([tube, capA, capB], false) ?? tube
    geo.userData.sweepBodyIndexCount = tube.index.count
    return geo
  }

  {
    const helixMap = new Map(design.helices.map(h => [h.id, h]))
    let cylIdx       = 0   // straight domain instanced-mesh counter
    let curvedIdx    = 0   // curved domain proxy instanced-mesh counter
    let ovhgIdx      = 0   // straight overhang instanced-mesh counter
    let ovhgFullIdx  = 0   // straight full-overhang instanced-mesh counter
    let curvedOvhgIdx = 0  // curved overhang proxy instanced-mesh counter
    let curvedOvhgFullIdx = 0

    const CYL_TUBE_R = 1.125 * _cylRadiusScale  // tube radius matching GEO_UNIT_CYL

    for (const strand of design.strands) {
      // Scaffold domains skipped to avoid z-fighting.
      if (strand.strand_type === 'scaffold') continue
      const isLinker = strand.strand_type === 'linker'

      const strandColor = loopSet.has(strand.id) ? C.highlight_red
        : (customColors[strand.id] ?? stapleColorMap.get(strand.id) ?? C.unassigned)

      for (let domIdx = 0; domIdx < strand.domains.length; domIdx++) {
        const dom    = strand.domains[domIdx]
        const isOvhg = dom.overhang_id != null
        const helix  = helixMap.get(dom.helix_id)
        const arrow  = _arrowByHelixId.get(dom.helix_id)
        // Bridge domains live on `__lnk__` helices, which have no axis arrow
        // (skipped above) — the deferred pass draws their cylinder from nucs.
        if (!helix || !arrow) continue

        const lo = Math.min(dom.start_bp, dom.end_bp)
        const hi = Math.max(dom.start_bp, dom.end_bp)
        const isDirectFullOvhg = isOvhg && _directConnectedOverhangIds.has(dom.overhang_id)

        // Linker binding (complement) domain: defer — drawn as a half-cylinder
        // opposite its overhang half, in the linker colour, after this loop.
        const isBinding = isLinker || strand.strand_type === 'oh_binder' || dom.binds_overhang_id != null
        if (isBinding) {
          _deferredBindings.push({ helixId: dom.helix_id, strandId: strand.id, domainIndex: domIdx, lo, hi, color: strandColor, arrow })
          continue
        }

        if (arrow.isCurved) {
          // ── Curved helix: TubeGeometry + straight proxy ─────────────────────
          const openAngle = (isOvhg && !isDirectFullOvhg) ? Math.PI : 2 * Math.PI
          const built = curvedCylinders ? _buildDomainTubeGeo(arrow, lo, hi, CYL_TUBE_R, openAngle) : null
          if (built) {
            const tubeMesh = new THREE.Mesh(
              built.geo,
              new THREE.MeshLambertMaterial({
                // Resting (deformed) state is opacity 1 → opaque + depthWrite so it
                // sorts correctly and does not sit in the transparent queue (see
                // _fadeMat). The lerp flips these when fading toward the straight proxy.
                color: strandColor, transparent: false, opacity: 1, depthWrite: true,
                side: (isOvhg && !isDirectFullOvhg) ? THREE.DoubleSide : THREE.FrontSide,
              }),
            )
            tubeMesh.userData = { helixId: dom.helix_id, strandId: strand.id, domainIndex: domIdx, bp_lo: lo, bp_hi: hi, t0: built.t0Curve, t1: built.t1Curve, isOvhg, fullCylinder: isDirectFullOvhg, defaultColor: strandColor }
            if (isOvhg) _curvedOvhgGroup.add(tubeMesh)
            else        _curvedCylGroup.add(tubeMesh)
          }

          // Straight proxy (straight line between aStart/aEnd, used during lerp t→0).
          const s = arrow.aStart, e = arrow.aEnd
          const axLen = s.distanceTo(e)
          if (axLen >= 0.001) {
            const tRaw0 = (lo - helix.bp_start) * BDNA_RISE_PER_BP / axLen
            const tRaw1 = (hi - helix.bp_start) * BDNA_RISE_PER_BP / axLen
            const hBp   = 0.5 * BDNA_RISE_PER_BP / axLen
            const t0p   = Math.max(0, tRaw0 - hBp)
            const t1p   = Math.min(1, tRaw1 + hBp)
            const p0x = s.x + (e.x - s.x) * t0p, p0y = s.y + (e.y - s.y) * t0p, p0z = s.z + (e.z - s.z) * t0p
            const p1x = s.x + (e.x - s.x) * t1p, p1y = s.y + (e.y - s.y) * t1p, p1z = s.z + (e.z - s.z) * t1p
            _tPos.set((p0x + p1x) * 0.5, (p0y + p1y) * 0.5, (p0z + p1z) * 0.5)
            _physDir.set(p1x - p0x, p1y - p0y, p1z - p0z)
            const pLen = _physDir.length()
            if (pLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(pLen))
            else _cylQ.identity()
            _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, pLen, _cylRadiusScale))
            const iProxy = isOvhg
              ? (isDirectFullOvhg ? iCurvedOverhangFullCylinders : iCurvedOverhangCylinders)
              : iCurvedHelixCylinders
            const idxProxy = isOvhg
              ? (isDirectFullOvhg ? curvedOvhgFullIdx : curvedOvhgIdx)
              : curvedIdx
            iProxy.setMatrixAt(idxProxy, _tMatrix)
            iProxy.setColorAt(idxProxy, _tColor.setHex(strandColor))
            if (isOvhg) {
              const cylIdx = isDirectFullOvhg ? curvedOvhgFullIdx++ : curvedOvhgIdx++
              _curvedOvhgCylData.push({ helixId: dom.helix_id, strandId: strand.id, domainIndex: domIdx, bp_lo: lo, bp_hi: hi, t0: t0p, t1: t1p, cylIdx, arrow, fullCylinder: isDirectFullOvhg, defaultColor: strandColor })
            } else {
              _curvedDomainCylData.push({ helixId: dom.helix_id, strandId: strand.id, domainIndex: domIdx, bp_lo: lo, bp_hi: hi, t0: t0p, t1: t1p, cylIdx: curvedIdx, arrow, defaultColor: strandColor })
              curvedIdx++
            }
          }
        } else {
          // ── Straight helix: existing instanced-mesh approach ─────────────────
          const s = arrow.aStart, e = arrow.aEnd
          const axLen = s.distanceTo(e)
          if (axLen < 0.001) continue
          const tRaw0 = (lo - helix.bp_start) * BDNA_RISE_PER_BP / axLen
          const tRaw1 = (hi - helix.bp_start) * BDNA_RISE_PER_BP / axLen
          const hBp   = 0.5 * BDNA_RISE_PER_BP / axLen
          const t0     = Math.max(0, tRaw0 - hBp)
          const t1     = Math.min(1, tRaw1 + hBp)
          const d0x = s.x + (e.x - s.x) * t0, d0y = s.y + (e.y - s.y) * t0, d0z = s.z + (e.z - s.z) * t0
          const d1x = s.x + (e.x - s.x) * t1, d1y = s.y + (e.y - s.y) * t1, d1z = s.z + (e.z - s.z) * t1
          _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
          _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
          const cylLen = _physDir.length()
          if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
          else _cylQ.identity()
          _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
          if (isOvhg) {
            // If per-domain ovhg_axes are available, use them directly for the initial
            // cylinder matrix and store world-space endpoints for cluster transforms.
            const ovhgAx = helixAxes?.[dom.helix_id]?.ovhgAxes?.[dom.overhang_id] ?? null
            let wsStart = null, wsEnd = null
            if (ovhgAx) {
              const ws = new THREE.Vector3(...ovhgAx.start)
              const we = new THREE.Vector3(...ovhgAx.end)
              const bpSpan = ovhgAx.bp_max - ovhgAx.bp_min + 1
              const hf = 0.5 / bpSpan
              const t0ov = Math.max(0, (lo - ovhgAx.bp_min) / bpSpan - hf)
              const t1ov = Math.min(1, (hi - ovhgAx.bp_min) / bpSpan + hf)
              const dir = we.clone().sub(ws)
              wsStart = ws.clone().addScaledVector(dir, t0ov)
              wsEnd   = ws.clone().addScaledVector(dir, t1ov)
              _tPos.set((wsStart.x + wsEnd.x) * 0.5, (wsStart.y + wsEnd.y) * 0.5, (wsStart.z + wsEnd.z) * 0.5)
              _physDir.set(wsEnd.x - wsStart.x, wsEnd.y - wsStart.y, wsEnd.z - wsStart.z)
              const cl2 = _physDir.length()
              if (cl2 > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cl2))
              else _cylQ.identity()
              _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cl2, _cylRadiusScale))
            }
            // Record this overhang half's final orientation so a linker binding
            // domain on the same helix + bp range can be placed on the opposite
            // half (same pose, rolled π about the axis).
            _ovhgBuildXform.set(`${dom.helix_id}|${lo}|${hi}`, {
              pos: _tPos.clone(), quat: _cylQ.clone(), lenY: _tScale.y,
            })
            const cylMesh = isDirectFullOvhg ? iOverhangFullCylinders : iOverhangCylinders
            const cylIdx = isDirectFullOvhg ? ovhgFullIdx++ : ovhgIdx++
            cylMesh.setMatrixAt(cylIdx, _tMatrix)
            cylMesh.setColorAt(cylIdx, _tColor.setHex(strandColor))
            _overhangCylData.push({ helixId: dom.helix_id, strandId: strand.id, domainIndex: domIdx, overhangId: dom.overhang_id, bp_lo: lo, bp_hi: hi, t0, t1, cylIdx, arrow, fullCylinder: isDirectFullOvhg, defaultColor: strandColor, wsStart, wsEnd })
          } else {
            iHelixCylinders.setMatrixAt(cylIdx, _tMatrix)
            iHelixCylinders.setColorAt(cylIdx, _tColor.setHex(strandColor))
            _domainCylData.push({ helixId: dom.helix_id, strandId: strand.id, domainIndex: domIdx, bp_lo: lo, bp_hi: hi, t0, t1, cylIdx, arrow, defaultColor: strandColor })
            cylIdx++
          }
        }
      }
    }

    // ── Deferred pass: linker binding halves + ds bridge cylinders ───────────
    // Binding (complement) half-cylinders: same pose as their overhang half,
    // rolled π so they sit on the opposite face → one two-toned full duplex.
    let bindIdx = 0
    for (const b of _deferredBindings) {
      const xf = _ovhgBuildXform.get(`${b.helixId}|${b.lo}|${b.hi}`)
      if (xf) {
        _cylQRolled.copy(xf.quat).multiply(_QUAT_ROLL_PI)
        _tMatrix.compose(xf.pos, _cylQRolled, _tScale.set(_cylRadiusScale, xf.lenY, _cylRadiusScale))
      } else {
        // Fallback (no overhang half in this build — e.g. assembly linker group,
        // or a curved overhang helix): place from the binding domain's own axis.
        const s = b.arrow.aStart, e = b.arrow.aEnd
        const axLen = s.distanceTo(e)
        if (axLen < 0.001) continue
        const helix = helixMap.get(b.helixId)
        const tRaw0 = (b.lo - (helix?.bp_start ?? 0)) * BDNA_RISE_PER_BP / axLen
        const tRaw1 = (b.hi - (helix?.bp_start ?? 0)) * BDNA_RISE_PER_BP / axLen
        const hBp   = 0.5 * BDNA_RISE_PER_BP / axLen
        const t0 = Math.max(0, tRaw0 - hBp), t1 = Math.min(1, tRaw1 + hBp)
        const d0x = s.x + (e.x - s.x) * t0, d0y = s.y + (e.y - s.y) * t0, d0z = s.z + (e.z - s.z) * t0
        const d1x = s.x + (e.x - s.x) * t1, d1y = s.y + (e.y - s.y) * t1, d1z = s.z + (e.z - s.z) * t1
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cl = _physDir.length()
        if (cl > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cl)); else _cylQ.identity()
        _cylQRolled.copy(_cylQ).multiply(_QUAT_ROLL_PI)
        _tMatrix.compose(_tPos, _cylQRolled, _tScale.set(_cylRadiusScale, cl, _cylRadiusScale))
      }
      iLinkerBindingCylinders.setMatrixAt(bindIdx, _tMatrix)
      iLinkerBindingCylinders.setColorAt(bindIdx, _tColor.setHex(b.color))
      // Record the instance→domain mapping. It must be written INSIDE the loop:
      // the fallback branch above can `continue` without incrementing bindIdx, so
      // an instance's index is not its position in _deferredBindings.
      _bindingCylData.push({
        helixId: b.helixId, strandId: b.strandId, domainIndex: b.domainIndex,
        bp_lo: b.lo, bp_hi: b.hi, cylIdx: bindIdx,
      })
      bindIdx++
    }
    iLinkerBindingCylinders.count = bindIdx

    // ds bridge: one full cylinder per `__lnk__` helix, spanning the bridge
    // duplex axis recovered by averaging the paired beads at each end bp.
    let bridgeIdx = 0
    for (const bridgeHelixId of _dsBridgeHelixIds) {
      const bnucs = geometry.filter(n => n.helix_id === bridgeHelixId)
      if (bnucs.length < 2) continue
      let loBp = Infinity, hiBp = -Infinity
      for (const n of bnucs) { if (n.bp_index < loBp) loBp = n.bp_index; if (n.bp_index > hiBp) hiBp = n.bp_index }
      const axisAtBp = (bp) => {
        const pts = bnucs.filter(n => n.bp_index === bp)
        if (!pts.length) return null
        const v = new THREE.Vector3()
        for (const n of pts) { const p = n.base_position ?? n.backbone_position; v.x += p[0]; v.y += p[1]; v.z += p[2] }
        return v.multiplyScalar(1 / pts.length)
      }
      const a = axisAtBp(loBp), z = axisAtBp(hiBp)
      if (!a || !z) continue
      const _linkColor = (sid) => loopSet.has(sid) ? C.highlight_red
        : (customColors[sid] ?? stapleColorMap.get(sid) ?? C.unassigned)
      const color = _linkColor(`${bridgeHelixId}__a`)
      _tPos.copy(a).add(z).multiplyScalar(0.5)
      _physDir.copy(z).sub(a)
      const len = _physDir.length()
      if (len > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(len)); else _cylQ.identity()
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, Math.max(len, 0.001), _cylRadiusScale))
      iLinkerBridgeCylinders.setMatrixAt(bridgeIdx, _tMatrix)
      iLinkerBridgeCylinders.setColorAt(bridgeIdx, _tColor.setHex(color))
      // Map this cylinder instance → the ds-linker strand (so it's clickable) and
      // its bridge-helix bp span (so per-region reps can drive its visibility).
      _bridgeCylData[bridgeIdx] = { bridgeHelixId, strandId: `${bridgeHelixId}__a`, bp_lo: loBp, bp_hi: hiBp, cylIdx: bridgeIdx }
      bridgeIdx++
    }
    iLinkerBridgeCylinders.count = bridgeIdx
    iLinkerBindingCylinders.instanceMatrix.needsUpdate = true
    if (iLinkerBindingCylinders.instanceColor) iLinkerBindingCylinders.instanceColor.needsUpdate = true
    iLinkerBridgeCylinders.instanceMatrix.needsUpdate = true
    if (iLinkerBridgeCylinders.instanceColor) iLinkerBridgeCylinders.instanceColor.needsUpdate = true
  }

  iHelixCylinders.instanceMatrix.needsUpdate        = true
  if (iHelixCylinders.instanceColor)         iHelixCylinders.instanceColor.needsUpdate         = true
  iCurvedHelixCylinders.instanceMatrix.needsUpdate  = true
  if (iCurvedHelixCylinders.instanceColor)   iCurvedHelixCylinders.instanceColor.needsUpdate   = true
  iOverhangCylinders.instanceMatrix.needsUpdate     = true
  if (iOverhangCylinders.instanceColor)      iOverhangCylinders.instanceColor.needsUpdate      = true
  iOverhangFullCylinders.instanceMatrix.needsUpdate = true
  if (iOverhangFullCylinders.instanceColor)  iOverhangFullCylinders.instanceColor.needsUpdate  = true
  iCurvedOverhangCylinders.instanceMatrix.needsUpdate = true
  if (iCurvedOverhangCylinders.instanceColor) iCurvedOverhangCylinders.instanceColor.needsUpdate = true
  iCurvedOverhangFullCylinders.instanceMatrix.needsUpdate = true
  if (iCurvedOverhangFullCylinders.instanceColor) iCurvedOverhangFullCylinders.instanceColor.needsUpdate = true

  // ── Slab param update ──────────────────────────────────────────────────────

  function applySlabParams() {
    for (const entry of slabEntries) {
      rescaleInstanceInPlace(
        iSlabs, entry.id,
        _tScale.set(slabParams.length, slabParams.width, slabParams.thickness),
        _tMatrix, _tPos, _slabRescaleQ, _physDir,
      )
    }
    iSlabs.instanceMatrix.needsUpdate = true
    _refreshSlabConnectors()
  }

  // ── Validation overlay ─────────────────────────────────────────────────────

  let overlayObjects = []
  let distLabelInfo  = null

  function clearOverlay() {
    for (const obj of overlayObjects) {
      root.remove(obj)
      if (obj.geometry) obj.geometry.dispose()
      if (obj.material) obj.material.dispose()
    }
    overlayObjects = []
    document.querySelector('.dist-label')?.remove()
    distLabelInfo = null
  }

  // ── Reset helpers ──────────────────────────────────────────────────────────

  /**
   * Reset all instance colours and bead scales.
   *
   * dimmed=true  →  colour all instances with C.dim (dark slate) to indicate
   *                 they are "background".  A validation mode then selectively
   *                 re-colours its highlighted subset.
   * dimmed=false →  restore each instance to its defaultColor.
   */
  function resetAllToDefault(dimmed = false) {
    const dimHex = C.dim
    for (const entry of backboneEntries) {
      _writeEntryColor(entry, dimmed ? dimHex : entry.defaultColor)
      _setBeadScale(entry, _isNucHidden(entry.nuc) ? 0 : _beadScale)
    }
    for (const entry of coneEntries) {
      _writeEntryColor(entry, dimmed ? dimHex : entry.defaultColor)
      // Cross-helix cones stay hidden (rendered as arc lines instead).
      if (!entry.isCrossHelix) _setConeXZScale(entry, _isNucHidden(entry.fromNuc) ? 0 : CONE_RADIUS)
    }
    for (const entry of slabEntries) {
      _writeEntryColor(entry, dimmed ? dimHex : entry.defaultColor)
    }
    const axisOpacity = dimmed ? 0.15 : 1.0
    for (const arrow of axisArrows) {
      for (const m of _arrowMaterials(arrow)) {
        m.opacity     = axisOpacity
        m.transparent = dimmed
      }
    }
  }

  // Iterate every material on an axis arrow (shaft + per-domain segments) so
  // dim/highlight passes can flip opacity/colour without touching node count.
  // Yields every mesh on the arrow including the straight-shaft companion
  // and per-segment curved tubes — callers need all of them to stay in sync.
  function* _arrowMaterials(arrow) {
    if (arrow.shaft?.material)         yield arrow.shaft.material
    if (arrow.straightShaft?.material) yield arrow.straightShaft.material
    for (const seg of arrow.segments ?? []) {
      if (seg.mesh?.material)     yield seg.mesh.material
      if (seg.tubeMesh?.material) yield seg.tubeMesh.material
    }
  }

  function highlightBackbone(nuc, color, scale = 1) {
    const entry = _nucToEntry.get(nuc)
    if (!entry) return
    _writeEntryColor(entry, color)
    _setBeadScale(entry, scale)
  }

  function setDistLabel(midpoint, text) {
    distLabelInfo = { midpoint, text }
  }

  // ── Validation modes ───────────────────────────────────────────────────────

  function modeNormal() { clearOverlay(); resetAllToDefault(false) }
  function modeV21()    { clearOverlay(); resetAllToDefault(false) }

  function modeV11() {
    clearOverlay()
    resetAllToDefault(false)
    for (const entry of backboneEntries) {
      if (entry.nuc.direction === 'REVERSE') _writeEntryColor(entry, C.dim)
    }
    for (const entry of slabEntries) {
      if (entry.nuc.direction === 'REVERSE') _writeEntryColor(entry, C.dim)
    }
  }

  function modeV12() {
    clearOverlay()
    resetAllToDefault(true)
    const bp0 = byBp.get(0)?.['FORWARD']
    const bp1 = byBp.get(1)?.['FORWARD']
    if (!bp0 || !bp1) return
    highlightBackbone(bp0, C.highlight_red, 3.0)
    highlightBackbone(bp1, C.highlight_red, 3.0)
    const lineGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(...bp0.backbone_position),
      new THREE.Vector3(...bp1.backbone_position),
    ])
    const line = new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: C.white }))
    root.add(line)
    overlayObjects.push(line)
    const v   = new THREE.Vector3(...bp1.backbone_position).sub(new THREE.Vector3(...bp0.backbone_position))
    const tan = new THREE.Vector3(...bp0.axis_tangent)
    const mid = [
      (bp0.backbone_position[0] + bp1.backbone_position[0]) / 2,
      (bp0.backbone_position[1] + bp1.backbone_position[1]) / 2,
      (bp0.backbone_position[2] + bp1.backbone_position[2]) / 2,
    ]
    setDistLabel(mid, `axial rise: ${Math.abs(v.dot(tan)).toFixed(4)} nm`)
  }

  function modeV13() {
    clearOverlay()
    resetAllToDefault(true)
    const bp0 = byBp.get(0)?.['FORWARD']
    if (!bp0) return
    highlightBackbone(bp0, C.highlight_red, 2.0)
    const se = _slabByNuc.get(bp0)
    if (se) _writeEntryColor(se, C.highlight_yellow)
    const spike = new THREE.ArrowHelper(
      new THREE.Vector3(...bp0.base_normal),
      new THREE.Vector3(...bp0.backbone_position),
      1.5, C.highlight_yellow, 0.25, 0.10,
    )
    root.add(spike)
    overlayObjects.push(spike)
  }

  function modeV14() {
    clearOverlay()
    resetAllToDefault(true)
    const bp10f = byBp.get(10)?.['FORWARD']
    const bp10r = byBp.get(10)?.['REVERSE']
    if (!bp10f || !bp10r) return
    highlightBackbone(bp10f, C.highlight_red,  3.0)
    highlightBackbone(bp10r, C.highlight_blue, 3.0)
    const lineGeo = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(...bp10f.backbone_position),
      new THREE.Vector3(...bp10r.backbone_position),
    ])
    const line = new THREE.Line(lineGeo, new THREE.LineBasicMaterial({ color: C.white }))
    root.add(line)
    overlayObjects.push(line)
    for (const arrow of axisArrows) {
      for (const m of _arrowMaterials(arrow)) {
        m.color.setHex(C.white)
        m.opacity     = 1.0
        m.transparent = false
      }
    }
  }

  function modeV22() {
    clearOverlay()
    resetAllToDefault(true)
    for (const entry of backboneEntries) {
      if (entry.nuc.is_five_prime || entry.nuc.is_three_prime) highlightBackbone(entry.nuc, C.white, 3.0)
    }
  }

  function modeV23() {
    clearOverlay()
    resetAllToDefault(true)
    for (const entry of backboneEntries) {
      if (entry.nuc.is_five_prime)  highlightBackbone(entry.nuc, C.scaffold_backbone, 3.0)
      if (entry.nuc.is_three_prime) highlightBackbone(entry.nuc, C.highlight_red,     3.0)
    }
  }

  function modeV24() {
    clearOverlay()
    resetAllToDefault(true)
    for (const entry of backboneEntries) {
      if (entry.nuc.strand_type === 'scaffold') _writeEntryColor(entry, entry.defaultColor)
    }
    for (const entry of slabEntries) {
      if (entry.nuc.strand_type === 'scaffold') _writeEntryColor(entry, entry.defaultColor)
    }
    for (const entry of backboneEntries) {
      if (entry.nuc.strand_type === 'scaffold' && (entry.nuc.is_five_prime || entry.nuc.is_three_prime)) {
        highlightBackbone(entry.nuc, C.highlight_magenta, 3.5)
      }
    }
  }

  // ── Live position-update support (lookup maps + per-frame mesh updaters) ──

  // Fast lookup: nuc object → backboneEntry, and key string → backboneEntry.
  const _nucToEntry = new Map()
  const _keyToEntry = new LazyMap(map => {
    for (const entry of backboneEntries) map.set(`${entry.nuc.helix_id}:${entry.nuc.bp_index}:${entry.nuc.direction}`, entry)
  })
  // Loop insertions put several nucleotides at one (helix,bp,dir); they collapse in
  // _keyToEntry (last wins). _copyKeyToEntry keys each one by its loop-copy index
  // ("helix:bp:dir:copy", copy = appearance order = geometry emission order) so a
  // sim/scalar update carrying a copy index can address the RIGHT bead instead of
  // only the last copy. Non-loop beads are copy 0. See applyFemPositions/applyScalarColors.
  const _copyKeyToEntry = new LazyMap(map => {
    for (const entry of backboneEntries) map.set(`${entry.nuc.helix_id}:${entry.nuc.bp_index}:${entry.nuc.direction}:${entry._copy}`, entry)
  })
  // Simulation overlays address the active design only. Reference geometry can
  // coexist in the editor but is never part of an MD job and must remain fixed.
  const _simKeyToEntry = new LazyMap(map => {
    for (const entry of backboneEntries) if (!entry.nuc.is_reference) map.set(`${entry.nuc.helix_id}:${entry.nuc.bp_index}:${entry.nuc.direction}`, entry)
  })
  const _simCopyKeyToEntry = new LazyMap(map => {
    for (const entry of backboneEntries) if (!entry.nuc.is_reference) map.set(`${entry.nuc.helix_id}:${entry.nuc.bp_index}:${entry.nuc.direction}:${entry._simCopy}`, entry)
  })
  const _copySeenBB = new Map()
  const _simCopySeenBB = new Map()
  for (const entry of backboneEntries) {
    _nucToEntry.set(entry.nuc, entry)
    const n = entry.nuc
    const bk = `${n.helix_id}:${n.bp_index}:${n.direction}`
    const ci = n.copy_k ?? _copySeenBB.get(bk) ?? 0
    _copySeenBB.set(bk, ci + 1)
    entry._copy = ci
    if (!n.is_reference) {
      const sci = _simCopySeenBB.get(bk) ?? 0
      _simCopySeenBB.set(bk, sci + 1)
      entry._simCopy = sci
    }
  }

  const _connectorCenter = new THREE.Vector3()
  const _connectorQuat = new THREE.Quaternion()
  const _connectorScale = new THREE.Vector3()
  const _connectorCorner = new THREE.Vector3()
  const _connectorMid = new THREE.Vector3()
  const _connectorDirection = new THREE.Vector3()
  const _connectorRodQuat = new THREE.Quaternion()
  const _connectorColor = new THREE.Color()
  function _refreshSlabConnectors(entries = slabEntries) {
    if (!_slabConnectorsReady) return
    for (const slab of entries) {
      const i = slab.connectorId
      const bead = _nucToEntry.get(slab.nuc)?.pos ?? slab.bbPos
      iSlabs.getMatrixAt(slab.id, _tMatrix)
      _connectorScale.setFromMatrixScale(_tMatrix)
      // Animation hides a slab with zero scale. Its rotation is undefined, and
      // decomposition would poison the connector matrix with NaNs.
      if (Math.min(_connectorScale.x, _connectorScale.y, _connectorScale.z) <= 1e-12) {
        iSlabConnectors.setMatrixAt(i, _tMatrix.makeScale(0, 0, 0).setPosition(bead))
        continue
      }
      _tMatrix.decompose(_connectorCenter, _connectorQuat, _connectorScale)
      slabConnectionCorner(
        _connectorCenter, _connectorQuat, bead,
        _connectorScale.x * 0.5, _connectorScale.z * 0.5, _connectorCorner,
      )
      _connectorDirection.copy(_connectorCorner).sub(bead)
      const length = Math.max(0.001, _connectorDirection.length())
      _connectorMid.copy(bead).add(_connectorCorner).multiplyScalar(0.5)
      _connectorRodQuat.setFromUnitVectors(Y_HAT, _connectorDirection.divideScalar(length))
      _tMatrix.compose(
        _connectorMid,
        _connectorRodQuat,
        _tScale.set(SLAB_CONNECTOR_RADIUS, length, SLAB_CONNECTOR_RADIUS),
      )
      iSlabConnectors.setMatrixAt(i, _tMatrix)
      // Geometry refreshes happen during trajectory/FEM/flexible displays. Never reset
      // the rod to the design default: mirror the slab's CURRENT colour so an active
      // flex map or right-sidebar colouring mode survives the position update.
      iSlabs.getColorAt(slab.id, _connectorColor)
      iSlabConnectors.setColorAt(i, _connectorColor)
    }
    iSlabConnectors.instanceMatrix.needsUpdate = true
    if (iSlabConnectors.instanceColor) iSlabConnectors.instanceColor.needsUpdate = true
  }
  _slabConnectorsReady = true
  _refreshSlabConnectors()
  // ── False-colour overlay layers (flex/RMSF/deviation maps, staple Tm, length) ──
  // Keyed per instance ("mesh-uuid:instance-id"): `base` is the colour the instance
  // would show without any overlay (its strand/group/mode colour, or a selection
  // highlight), `layers` the overlay colours in paint order — the last one is
  // visible.  Every non-overlay colour write (selection highlight + restore,
  // setStrandColor, applyColoring) goes through _writeEntryColor, which updates
  // `base` instead of the visible colour while an overlay owns the instance, so
  // selecting a strand under a flexibility map neither drops the map during the
  // selection nor reverts to native colour after it.
  const _falseColors = new Map()
  const _scalarColorScratch = new THREE.Color()
  function _paintFalse(layer, mesh, id, hex) {
    if (!mesh || id == null) return
    const tok = `${mesh.uuid}:${id}`
    let rec = _falseColors.get(tok)
    if (!rec) {
      let base = null
      if (mesh.instanceColor) {
        mesh.getColorAt(id, _scalarColorScratch)
        base = _scalarColorScratch.getHex()
      }
      rec = { mesh, id, base, layers: new Map() }
      _falseColors.set(tok, rec)
    }
    rec.layers.delete(layer)
    rec.layers.set(layer, hex)
    mesh.setColorAt(id, _tColor.setHex(hex))
  }
  function _clearFalseLayer(layer) {
    let touched = false
    for (const [tok, rec] of _falseColors) {
      if (!rec.layers.delete(layer)) continue
      touched = true
      let top = rec.base
      for (const hex of rec.layers.values()) top = hex
      if (top != null) rec.mesh.setColorAt(rec.id, _tColor.setHex(top))
      if (!rec.layers.size) _falseColors.delete(tok)
    }
    return touched
  }
  function _writeEntryColor(entry, hex) {
    const rec = _falseColors.get(`${entry.instMesh.uuid}:${entry.id}`)
    if (!rec) { _setInstColor(entry, hex); return }
    rec.base = hex
    if (entry.connectorMesh && entry.connectorId != null) {
      const crec = _falseColors.get(`${entry.connectorMesh.uuid}:${entry.connectorId}`)
      if (crec) crec.base = hex
    }
  }
  function _flagScalarColorMeshes() {
    for (const m of [iSpheres, iCubes, iCones, iSlabs, iSlabConnectors]) {
      if (m && m.instanceColor) m.instanceColor.needsUpdate = true
    }
  }
  // key string → slab entry (for surgical per-bead overrides, e.g. overhang
  // unzip animation that moves only a handful of beads each frame).
  const _keyToSlab = new LazyMap(map => {
    for (const slab of slabEntries) map.set(`${slab.nuc.helix_id}:${slab.nuc.bp_index}:${slab.nuc.direction}`, slab)
  })
  const _copyKeyToSlab = new LazyMap(map => {
    for (const slab of slabEntries) map.set(`${slab.nuc.helix_id}:${slab.nuc.bp_index}:${slab.nuc.direction}:${slab._copy}`, slab)
  })
  const _slabByNuc = new LazyMap(map => {
    for (const slab of slabEntries) map.set(slab.nuc, slab)
  })
  const _copySeenSlab = new Map()
  for (const slab of slabEntries) {
    const n = slab.nuc
    const sk = `${n.helix_id}:${n.bp_index}:${n.direction}`
    // Loop-copy index (geometry emission order) so a per-copy sim normal reaches the
    // right slab — see the normalMap lookup in applyFemPositions.
    const ci = n.copy_k ?? _copySeenSlab.get(sk) ?? 0
    _copySeenSlab.set(sk, ci + 1)
    slab._copy = ci
  }
  // key string → connector cones touching that bead (from OR to), so a surgical
  // per-bead move (setBeadOverrides) can recompose only the affected cones.
  const _keyToCones = new LazyMap(map => {
    for (const cone of coneEntries) {
      for (const n of [cone.fromNuc, cone.toNuc]) {
        const k = `${n.helix_id}:${n.bp_index}:${n.direction}`
        let arr = map.get(k); if (!arr) { arr = []; map.set(k, arr) }
        arr.push(cone)
      }
    }
  })
  /** Recompose one connector cone from its endpoints' CURRENT bead positions. */
  function _recomposeCone(cone) {
    const fe = _nucToEntry.get(cone.fromNuc)
    const te = _nucToEntry.get(cone.toNuc)
    if (fe && te) {
      _physDir.copy(te.pos).sub(fe.pos)
      const dist = _physDir.length()
      cone.coneHeight = Math.max(0.001, dist)
      _physDir.divideScalar(dist || 1)
      cone.midPos.copy(fe.pos).addScaledVector(_physDir, dist * 0.5)
      cone.quat.setFromUnitVectors(Y_HAT, _physDir)
    }
    const r = cone.isCrossHelix ? 0 : cone.coneRadius
    _tMatrix.compose(cone.midPos, cone.quat, _tScale.set(r, cone.coneHeight, r))
    iCones.setMatrixAt(cone.id, _tMatrix)
  }
  // Fluorophore beads live in fluoroEntries (separate from backboneEntries) and
  // are intentionally NOT added to _nucToEntry — the cone-update path doesn't
  // gate cross-helix cones to radius 0, so including fluoros there would draw
  // visible cones from the strand-end bead to the fluorophore. getNucLivePos
  // falls back to this map so arc endpoints landing on a fluorophore (e.g. the
  // cross-helix arc rendered by unfold_view._arcGroup) update correctly under
  // cluster transforms.
  const _fluoroNucToEntry = new Map()
  for (const entry of fluoroEntries) _fluoroNucToEntry.set(entry.nuc, entry)

  // ── Extension → parent helix map (for cluster rigid transforms) ─────────────
  // Maps extension_id → helix_id of the real terminal helix.
  const _extToRealHelix = new Map()
  for (const cone of coneEntries) {
    const fn = cone.fromNuc, tn = cone.toNuc
    if (!fn.helix_id.startsWith('__ext_') && tn.helix_id.startsWith('__ext_')) {
      const extId = tn.extension_id
      if (extId && !_extToRealHelix.has(extId)) _extToRealHelix.set(extId, fn.helix_id)
    } else if (fn.helix_id.startsWith('__ext_') && !tn.helix_id.startsWith('__ext_')) {
      const extId = fn.extension_id
      if (extId && !_extToRealHelix.has(extId)) _extToRealHelix.set(extId, tn.helix_id)
    }
  }

  // ── Extension → terminal-domain key (for sub-cluster cluster transforms) ────
  // Each extension dangles off one end of a parent strand. When the cluster
  // we're moving has `domain_ids` set (split-domain cluster), we need to know
  // whether the strand's terminal domain is in the moved domain set so we can
  // decide whether to move the extension with it. Without this map, sub-cluster
  // moves silently skip extensions on the moved cluster (the bug surfaced on
  // scadnano-imported designs where every cluster carries domain_ids).
  const _extToTerminalDomainKey = new Map()
  if (Array.isArray(design.extensions) && Array.isArray(design.strands)) {
    const strandById = new Map(design.strands.map(s => [s.id, s]))
    for (const ext of design.extensions) {
      const strand = strandById.get(ext.strand_id)
      if (!strand?.domains?.length) continue
      const idx = ext.end === 'five_prime' ? 0 : strand.domains.length - 1
      _extToTerminalDomainKey.set(ext.id, `${strand.id}:${idx}`)
    }
  }

  /**
   * Restore all geometry to its canonical 3D positions.
   *
   * When straightPosMap / straightAxesMap are supplied (deform view is OFF),
   * straight positions are used as the base so the scene stays in the
   * non-deformed state.  Without those maps the raw (possibly deformed)
   * backbone_position values are used instead.
   *
   * @param {Map<string,THREE.Vector3>|null} straightPosMap
   * @param {Map<string,{start,end}>|null}  straightAxesMap
   */
  function revertToGeometry(straightPosMap = null, straightAxesMap = null) {
    const useStraight = !!(straightPosMap && straightAxesMap)
    if (useStraight) validateNativePoseMap(straightPosMap)

    // 1. Backbone beads.
    for (const entry of backboneEntries) {
      const nuc = entry.nuc
      let bx, by, bz
      if (useStraight) {
        const sp = nativeMapPosition(straightPosMap, nuc, entry._copy ?? 0)
        bx = sp ? sp.x : nuc.backbone_position[0]
        by = sp ? sp.y : nuc.backbone_position[1]
        bz = sp ? sp.z : nuc.backbone_position[2]
      } else {
        const bp = nuc.backbone_position
        bx = bp[0]; by = bp[1]; bz = bp[2]
      }
      entry.pos.set(bx, by, bz)
      _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
      entry.instMesh.setMatrixAt(entry.id, _tMatrix)
    }
    iSpheres.instanceMatrix.needsUpdate = true
    iCubes.instanceMatrix.needsUpdate   = true

    // 2. Cones — derived from bead positions so no separate map lookup needed.
    for (const cone of coneEntries) {
      const fe = _nucToEntry.get(cone.fromNuc)
      const te = _nucToEntry.get(cone.toNuc)
      let h
      if (fe && te) {
        _physDir.copy(te.pos).sub(fe.pos)
        const dist = _physDir.length()
        h = Math.max(0.001, dist)
        _physDir.divideScalar(dist || 1)
        cone.midPos.copy(fe.pos).addScaledVector(_physDir, dist * 0.5)
        cone.quat.setFromUnitVectors(Y_HAT, _physDir)
        cone.coneHeight = h
      } else {
        // Fallback to raw positions if entry lookup fails.
        const bp1 = cone.fromNuc.backbone_position
        const bp2 = cone.toNuc.backbone_position
        _physDir.set(bp2[0] - bp1[0], bp2[1] - bp1[1], bp2[2] - bp1[2])
        const dist = _physDir.length()
        h = Math.max(0.001, dist)
        _physDir.divideScalar(dist || 1)
        cone.midPos.set(
          (bp1[0] + bp2[0]) * 0.5,
          (bp1[1] + bp2[1]) * 0.5,
          (bp1[2] + bp2[2]) * 0.5,
        )
        cone.quat.setFromUnitVectors(Y_HAT, _physDir)
        cone.coneHeight = h
      }
      // Keep cross-helix cones hidden; they are rendered as arc lines.
      const r = cone.isCrossHelix ? 0 : cone.coneRadius
      _tMatrix.compose(cone.midPos, cone.quat, _tScale.set(r, h, r))
      iCones.setMatrixAt(cone.id, _tMatrix)
    }
    iCones.instanceMatrix.needsUpdate = true

    // 3. Slabs.
    for (const slab of slabEntries) {
      const nuc = slab.nuc
      let center_, quat_
      if (useStraight) {
        const key = `${nuc.helix_id}:${nuc.bp_index}:${nuc.direction}`
        const sp  = nativeMapPosition(straightPosMap, nuc, slab._copy ?? 0)
        const sa  = straightAxesMap.get(nuc.helix_id)
        if (sp) {
          const pose = requireMappedNativePose(sp, nuc)
          _slabQuatS.fromArray(pose.slab_quaternion)
          slab.bbPos.copy(sp)
          center_ = _slabCenterS.fromArray(pose.slab_position)
          quat_   = _slabQuatS
        } else {
          slab.bbPos.set(nuc.backbone_position[0], nuc.backbone_position[1], nuc.backbone_position[2])
          _slabAxisDir.set(...nuc.axis_tangent).normalize()
          center_ = _slabCenterAt(
            slab, _slabAxisDir, null, null, _slabCenterD, slab.bnDir, slab.quat,
          )
          quat_   = slab.quat
        }
      } else {
        const bp = nuc.backbone_position
        slab.bbPos.set(bp[0], bp[1], bp[2])
        _slabAxisDir.set(...nuc.axis_tangent).normalize()
        center_ = _slabCenterAt(
          slab, _slabAxisDir, null, null, _slabCenterD, slab.bnDir, slab.quat,
        )
        quat_   = slab.quat
      }
      _tMatrix.compose(center_, quat_,
        _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
      iSlabs.setMatrixAt(slab.id, _tMatrix)
    }
    iSlabs.instanceMatrix.needsUpdate = true
    _refreshSlabConnectors()

    // 4. Axis sticks.
    for (const arrow of axisArrows) {
      const sa = useStraight ? straightAxesMap.get(arrow.helixId) : null
      const baseStart = sa ? sa.start : arrow.aStart
      const baseEnd   = sa ? sa.end   : arrow.aEnd

      if (arrow.useSegments) {
        // Multi-segment curved helix: per-segment positioning. Pass t=0
        // when reverting to straight (sa.segments are the destination), t=1
        // when reverting to deformed (stored wsStart/wsEnd are deformed).
        _lerpPerSegment(arrow, sa?.segments, useStraight ? 0 : 1)
      } else if (arrow.isCurved) {
        arrow.shaft.position.set(0, 0, 0)
        // Mutually-exclusive visibility (same rule as setAxisShaftMode), but
        // also gated by per-region rep so cylinder/surface columns stay axis-free.
        const axOn = _axisSegOn(arrow.helixId, arrow.bp_lo ?? 0, arrow.bp_hi ?? 0)
        if (arrow.shaft)         arrow.shaft.visible         = axOn && !useStraight
        if (arrow.straightShaft) arrow.straightShaft.visible = axOn &&  useStraight
        if (arrow.straightShaft && sa) {
          arrow.straightShaft.position.set(
            (sa.start.x + sa.end.x) * 0.5,
            (sa.start.y + sa.end.y) * 0.5,
            (sa.start.z + sa.end.z) * 0.5,
          )
        }
      } else {
        // Non-curved helix: lay each per-domain segment along baseStart→baseEnd.
        _layStraightSegments(arrow, baseStart, baseEnd)
      }
    }

    // 5. Helix cylinders (LOD) — reset to per-domain axis positions.
    for (const dom of _domainCylData) {
      const sa = useStraight ? straightAxesMap?.get(dom.helixId) : null
      const s  = sa ? sa.start : dom.arrow.aStart
      const e  = sa ? sa.end   : dom.arrow.aEnd
      const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
      const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
      _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
      _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
      const cylLen = _physDir.length()
      if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
      else _cylQ.identity()
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
      iHelixCylinders.setMatrixAt(dom.cylIdx, _tMatrix)
    }
    iHelixCylinders.instanceMatrix.needsUpdate = true
    _refreshCylGlow()

    // 5b. Overhang half-cylinders.
    for (const dom of _overhangCylData) {
      if (dom.wsStart) continue  // shared-stub: stays at current rotated position; stubs don't bend
      const sa = useStraight ? straightAxesMap?.get(dom.helixId) : null
      const s  = sa ? sa.start : dom.arrow.aStart
      const e  = sa ? sa.end   : dom.arrow.aEnd
      const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
      const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
      _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
      _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
      const cylLen = _physDir.length()
      if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
      else _cylQ.identity()
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
      _ovhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
    }
    _markOvhgCylMatricesDirty()

    // 5c. Curved-helix proxy cylinders — snap to straight or deformed axis positions.
    for (const dom of _curvedDomainCylData) {
      const sa = useStraight ? straightAxesMap?.get(dom.helixId) : null
      const s  = sa ? sa.start : dom.arrow.aStart
      const e  = sa ? sa.end   : dom.arrow.aEnd
      const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
      const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
      _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
      _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
      const cLen0 = _physDir.length()
      if (cLen0 > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cLen0))
      else _cylQ.identity()
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cLen0, _cylRadiusScale))
      iCurvedHelixCylinders.setMatrixAt(dom.cylIdx, _tMatrix)
    }
    iCurvedHelixCylinders.instanceMatrix.needsUpdate = true
    const _cvProxyOp = useStraight ? 1 : 0
    _fadeCurvedProxy(iCurvedHelixCylinders.material, _cvProxyOp)
    for (const mesh of _curvedCylGroup.children)   _fadeCurvedTube(mesh, 1 - _cvProxyOp)
    for (const dom of _curvedOvhgCylData) {
      const sa = useStraight ? straightAxesMap?.get(dom.helixId) : null
      const s  = sa ? sa.start : dom.arrow.aStart
      const e  = sa ? sa.end   : dom.arrow.aEnd
      const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
      const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
      _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
      _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
      const cLen1 = _physDir.length()
      if (cLen1 > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cLen1))
      else _cylQ.identity()
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cLen1, _cylRadiusScale))
      _curvedOvhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
    }
    _markCurvedOvhgCylMatricesDirty()
    _fadeCurvedProxy(iCurvedOverhangCylinders.material, _cvProxyOp)
    _fadeCurvedProxy(iCurvedOverhangFullCylinders.material, _cvProxyOp)
    for (const mesh of _curvedOvhgGroup.children) _fadeCurvedTube(mesh, 1 - _cvProxyOp)

    // 6. Fluorophore beads — always revert to backbone_position (no straight map).
    for (const entry of fluoroEntries) {
      const bp = entry.nuc.backbone_position
      entry.pos.set(bp[0], bp[1], bp[2])
      _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(1, 1, 1))
      entry.instMesh.setMatrixAt(entry.id, _tMatrix)
    }
    iFluoros.instanceMatrix.needsUpdate = true
  }

  /**
   * Translate all geometry to the 2D unfolded layout at lerp factor t (0=3D, 1=unfolded).
   * Called every animation frame during the unfold/refold transition.
   *
   * @param {Map<string, THREE.Vector3>} helixOffsets  helix_id → translation vector
   * @param {number} t  lerp factor in [0, 1]
   * @returns {Array<{from: THREE.Vector3, to: THREE.Vector3}>}  cross-helix connections
   *          (unfolded positions at the current t, for drawing arc overlays)
   */
  function applyUnfoldOffsets(helixOffsets, t, straightPosMap, straightAxesMap) {
    if (straightPosMap) validateNativePoseMap(straightPosMap)
    // 1. Backbone beads.
    for (const entry of backboneEntries) {
      // Extension beads (__ext_) are handled by their own method.
      if (entry.nuc.helix_id.startsWith('__ext_')) continue
      const off = displayHelixOffset(helixOffsets, entry.nuc.helix_id, entry.nuc.backbone_position, entry.nuc.bp_index)
      const nuc = entry.nuc
      let bx, by, bz
      if (straightPosMap) {
        const sp = nativeMapPosition(straightPosMap, nuc, entry._copy ?? 0)
        bx = sp ? sp.x : nuc.backbone_position[0]
        by = sp ? sp.y : nuc.backbone_position[1]
        bz = sp ? sp.z : nuc.backbone_position[2]
      } else {
        bx = nuc.backbone_position[0]
        by = nuc.backbone_position[1]
        bz = nuc.backbone_position[2]
      }
      entry.pos.set(
        bx + (off ? off.x * t : 0),
        by + (off ? off.y * t : 0),
        bz + (off ? off.z * t : 0),
      )
      _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
      entry.instMesh.setMatrixAt(entry.id, _tMatrix)
    }
    iSpheres.instanceMatrix.needsUpdate = true
    iCubes.instanceMatrix.needsUpdate   = true

    // 2. Cones — hide cross-helix cones (they become arcs in unfold view).
    const crossHelixConns = []
    for (const cone of coneEntries) {
      const fe = _nucToEntry.get(cone.fromNuc)
      const te = _nucToEntry.get(cone.toNuc)
      if (!fe || !te) continue

      const isCrossHelix = cone.isCrossHelix

      _physDir.copy(te.pos).sub(fe.pos)
      const dist = _physDir.length()
      const h    = Math.max(0.001, dist)
      _physDir.divideScalar(dist || 1)
      cone.midPos.copy(fe.pos).addScaledVector(_physDir, dist * 0.5)
      cone.quat.setFromUnitVectors(Y_HAT, _physDir)
      cone.coneHeight = h

      const r = isCrossHelix ? 0 : cone.coneRadius   // hide cross-helix cones
      _tMatrix.compose(cone.midPos, cone.quat, _tScale.set(r, h, r))
      iCones.setMatrixAt(cone.id, _tMatrix)

      if (isCrossHelix) crossHelixConns.push({
        from: fe.pos.clone(), to: te.pos.clone(), color: cone.defaultColor,
        fromHelixId: cone.fromNuc.helix_id, toHelixId: cone.toNuc.helix_id,
      })
    }
    iCones.instanceMatrix.needsUpdate = true

    // 3. Slabs — use straight bnDir/quaternion when straight maps are available.
    for (const slab of slabEntries) {
      const entry = _nucToEntry.get(slab.nuc)
      if (!entry) continue

      const nuc = slab.nuc
      const key = `${nuc.helix_id}:${nuc.bp_index}:${nuc.direction}`
      const sp  = nativeMapPosition(straightPosMap, nuc, slab._copy ?? 0)
      const sa  = straightAxesMap?.get(nuc.helix_id)

      let center_, quat_
      if (sp) {
        const pose = requireMappedNativePose(sp, nuc)
        _slabQuatS.fromArray(pose.slab_quaternion)
        center_ = _slabCenterS.fromArray(pose.slab_position).sub(sp).add(entry.pos)
        quat_   = _slabQuatS
      } else {
        slab.bbPos.copy(entry.pos)
        _slabAxisDir.set(...nuc.axis_tangent).normalize()
        center_ = _slabCenterAt(
          slab, _slabAxisDir, null, null, _slabCenterD, slab.bnDir, slab.quat,
        )
        quat_   = slab.quat
      }

      slab.bbPos.copy(entry.pos)
      _tMatrix.compose(center_, quat_,
        _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
      iSlabs.setMatrixAt(slab.id, _tMatrix)
    }
    iSlabs.instanceMatrix.needsUpdate = true
    _refreshSlabConnectors()

    // 4. Axis sticks.
    for (const arrow of axisArrows) {
      const off = helixOffsets.get(arrow.helixId)
      const ox  = off ? off.x * t : 0
      const oy  = off ? off.y * t : 0
      const oz  = off ? off.z * t : 0

      const sa         = straightAxesMap?.get(arrow.helixId)
      const baseStart  = sa ? sa.start : arrow.aStart
      const baseEnd    = sa ? sa.end   : arrow.aEnd

      if (arrow.useSegments) {
        // Multi-segment curved helix: position each segment at its per-segment
        // straight endpoint + the unfold offset. Same rule as _lerpPerSegment
        // but with a uniform per-helix offset instead of an interpolation.
        const segs = sa?.segments
        for (let i = 0; i < arrow.segments.length; i++) {
          const seg = arrow.segments[i]
          const ss  = segs?.[i]
          const sx0 = (ss ? ss.start[0] : seg.wsStart.x) + ox
          const sy0 = (ss ? ss.start[1] : seg.wsStart.y) + oy
          const sz0 = (ss ? ss.start[2] : seg.wsStart.z) + oz
          const sx1 = (ss ? ss.end[0]   : seg.wsEnd.x)   + ox
          const sy1 = (ss ? ss.end[1]   : seg.wsEnd.y)   + oy
          const sz1 = (ss ? ss.end[2]   : seg.wsEnd.z)   + oz
          const dx = sx1 - sx0, dy = sy1 - sy0, dz = sz1 - sz0
          const len = Math.sqrt(dx * dx + dy * dy + dz * dz)
          if (len < 0.001) continue
          _segDir.set(dx / len, dy / len, dz / len)
          seg.mesh.position.set((sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5, (sz0 + sz1) * 0.5)
          seg.mesh.quaternion.setFromUnitVectors(_AY, _segDir)
        }
      } else if (arrow.isCurved) {
        arrow.shaft.position.set(ox, oy, oz)
        if (arrow.straightShaft && sa) {
          arrow.straightShaft.position.set(
            (sa.start.x + sa.end.x) * 0.5 + ox,
            (sa.start.y + sa.end.y) * 0.5 + oy,
            (sa.start.z + sa.end.z) * 0.5 + oz,
          )
        }
      } else {
        // Non-curved (single straight axis): lay segments along
        // (baseStart+offset) → (baseEnd+offset).
        _physDir.set(baseStart.x + ox, baseStart.y + oy, baseStart.z + oz)
        _physDir2.set(baseEnd.x + ox, baseEnd.y + oy, baseEnd.z + oz)
        _layStraightSegments(arrow, _physDir, _physDir2)
      }
    }

    // Radial display expansion owns curved tube vertices; native buffers are
    // restored exactly at t=0. All connection endpoints already follow beads.
    for (const arrow of axisArrows) {
      expandRevoluteTube(arrow.shaft, arrow.helixId, helixOffsets, t)
      for (const segment of arrow.segments ?? []) expandRevoluteTube(segment.tubeMesh, arrow.helixId, helixOffsets, t)
    }
    for (const group of [_curvedCylGroup, _curvedOvhgGroup, _clippedCurvedCylGroup])
      for (const mesh of group.children) expandRevoluteTube(mesh, mesh.userData.helixId, helixOffsets, t)

    // 5. Helix cylinders (LOD) — translate with unfold offset per domain.
    for (const dom of _domainCylData) {
      const off = helixOffsets.get(dom.helixId)
      const ox2 = off ? off.x * t : 0
      const oy2 = off ? off.y * t : 0
      const oz2 = off ? off.z * t : 0
      const sa2 = straightAxesMap?.get(dom.helixId)
      const s   = sa2 ? sa2.start : dom.arrow.aStart
      const e   = sa2 ? sa2.end   : dom.arrow.aEnd
      const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
      const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
      _tPos.set((d0x + d1x) * 0.5 + ox2, (d0y + d1y) * 0.5 + oy2, (d0z + d1z) * 0.5 + oz2)
      _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
      const cylLen = _physDir.length()
      if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
      else _cylQ.identity()
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
      iHelixCylinders.setMatrixAt(dom.cylIdx, _tMatrix)
    }
    iHelixCylinders.instanceMatrix.needsUpdate = true
    _refreshCylGlow()

    // 5b. Overhang half-cylinders — translate with unfold offset.
    for (const dom of _overhangCylData) {
      const off = helixOffsets.get(dom.helixId)
      const ox2 = off ? off.x * t : 0
      const oy2 = off ? off.y * t : 0
      const oz2 = off ? off.z * t : 0
      const sa2 = straightAxesMap?.get(dom.helixId)
      const s   = sa2 ? sa2.start : dom.arrow.aStart
      const e   = sa2 ? sa2.end   : dom.arrow.aEnd
      const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
      const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
      _tPos.set((d0x + d1x) * 0.5 + ox2, (d0y + d1y) * 0.5 + oy2, (d0z + d1z) * 0.5 + oz2)
      _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
      const cylLen = _physDir.length()
      if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
      else _cylQ.identity()
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
      _ovhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
    }
    _markOvhgCylMatricesDirty()

    // 5c. Curved-helix proxy cylinders — translate with unfold offset (tubes are invisible at t=0 deform).
    for (const dom of _curvedDomainCylData) {
      const off = helixOffsets.get(dom.helixId)
      const ox2 = off ? off.x * t : 0, oy2 = off ? off.y * t : 0, oz2 = off ? off.z * t : 0
      const sa2 = straightAxesMap?.get(dom.helixId)
      const s   = sa2 ? sa2.start : dom.arrow.aStart
      const e   = sa2 ? sa2.end   : dom.arrow.aEnd
      const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
      const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
      _tPos.set((d0x + d1x) * 0.5 + ox2, (d0y + d1y) * 0.5 + oy2, (d0z + d1z) * 0.5 + oz2)
      _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
      const cLenA = _physDir.length()
      if (cLenA > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cLenA))
      else _cylQ.identity()
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cLenA, _cylRadiusScale))
      iCurvedHelixCylinders.setMatrixAt(dom.cylIdx, _tMatrix)
    }
    iCurvedHelixCylinders.instanceMatrix.needsUpdate = true
    for (const dom of _curvedOvhgCylData) {
      const off = helixOffsets.get(dom.helixId)
      const ox2 = off ? off.x * t : 0, oy2 = off ? off.y * t : 0, oz2 = off ? off.z * t : 0
      const sa2 = straightAxesMap?.get(dom.helixId)
      const s   = sa2 ? sa2.start : dom.arrow.aStart
      const e   = sa2 ? sa2.end   : dom.arrow.aEnd
      const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
      const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
      _tPos.set((d0x + d1x) * 0.5 + ox2, (d0y + d1y) * 0.5 + oy2, (d0z + d1z) * 0.5 + oz2)
      _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
      const cLenB = _physDir.length()
      if (cLenB > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cLenB))
      else _cylQ.identity()
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cLenB, _cylRadiusScale))
      _curvedOvhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
    }
    _markCurvedOvhgCylMatricesDirty()

    return crossHelixConns
  }

  // ── Cluster base-position snapshot (captured at gizmo attach time) ───────────
  // Keyed so applyClusterTransform applies an incremental transform from these
  // positions rather than re-applying the full formula to already-transformed
  // backbone_position values (which would double the movement).

  let _cbEntries      = new Map()   // nucleotide object → THREE.Vector3 (preserves inserted copies)
  let _cbSlabs        = new Map()   // slab.nuc ref → {bnDir: Vector3, quat: Quaternion}
  let _cbArrows       = new Map()   // helixId → {aStart, aEnd, shaftPos, shaftQuat, ssPos, ssQuat}
  let _cbExtEntries   = new Map()   // `helix_id:bp_index` → THREE.Vector3 for __ext_ beads
  let _cbFluoEntries  = new Map()   // `helix_id:bp_index` → THREE.Vector3 for fluorophore beads
  let _cbOvhgCyls     = new Map()   // _overhangCylData entry → {wsStart, wsEnd}
  let _cbSegments     = new Map()   // arrow.segments entry → {wsStart, wsEnd}

  // ── Reference geometry: per-instance alpha + hide ──────────────────────────
  // Installed only when the design has reference strands, so plain designs keep
  // their opaque bead materials. setReferenceStrands / setReferenceHidden are
  // (re)applied by design_renderer after each rebuild and on the View toggle.
  let _refIdSet  = new Set()
  let _refHidden = false
  let _hasReference = (design?.strands ?? []).some(s => s.is_reference)
  // Helices carrying ONLY reference strands — their helical-axis arrows hide with
  // the rest of the reference geometry (a mixed helix keeps its axis for the active part).
  let _refOnlyHelixIds = (() => {
    const ref = new Set(), active = new Set()
    for (const s of (design?.strands ?? [])) {
      const t = s.is_reference ? ref : active
      for (const d of (s.domains ?? [])) t.add(d.helix_id)
    }
    for (const h of active) ref.delete(h)
    return ref
  })()
  if (_hasReference) {
    _installInstanceAlpha(iSpheres)
    _installInstanceAlpha(iCubes)
    _installInstanceAlpha(iFluoros)
    _installInstanceAlpha(iCones)
    _installInstanceAlpha(iSlabs)
    _installInstanceAlpha(iSlabConnectors)
  }
  function _refAlphaFor(strandId) {
    if (!_refIdSet.has(strandId)) return 1.0
    return _refHidden ? 0.0 : REF_ALPHA
  }

  // ── Per-cluster opacity ─────────────────────────────────────────────────────
  // The third factor on the shared instanceAlpha channel. Keyed by the same nucKey
  // strings setHiddenNucs uses ('h:<helix_id>' / 'd:<strand_id>:<domain_index>'),
  // built by scene/cluster_entries.js and pushed in by design_renderer, which
  // re-pushes after every rebuild (a rebuild makes fresh meshes).
  let _clusterAlphaKeys = new Map()
  const _clusterAlphaFor = (nuc) => clusterAlphaForNuc(_clusterAlphaKeys, nuc)
  // A cylinder spans one domain, so it has its own {helixId, strandId, domainIndex}.
  const _clusterAlphaForCyl = (dom) => _clusterAlphaFor(
    dom && { helix_id: dom.helixId, strand_id: dom.strandId, domain_index: dom.domainIndex })
  const _hiddenAlphaFor = (nuc, copy = nuc?.copy_k ?? 0) => _isNucHidden(nuc, copy) ? 0 : 1
  let _assignedNucsByDomain = null
  function _ensureAssignedNucsByDomain() {
    if (_assignedNucsByDomain) return
    _assignedNucsByDomain = new Map()
    for (const nuc of assignedGeometry) {
      const key = `${nuc.strand_id}:${nuc.domain_index}`
      let entries = _assignedNucsByDomain.get(key)
      if (!entries) _assignedNucsByDomain.set(key, entries = [])
      entries.push(nuc)
    }
  }
  function _hiddenAlphaForCyl(dom) {
    // Read source geometry, not backboneEntries: cheap cylinder-only builds
    // intentionally allocate no bead instances, but visibility must still work.
    _ensureAssignedNucsByDomain()
    const nucs = _assignedNucsByDomain.get(`${dom.strandId}:${dom.domainIndex}`) ?? []
    return nucs.length && nucs.every(n => _isNucHidden(n, n.copy_k ?? 0)) ? 0 : 1
  }

  // ── The composite alpha channel ─────────────────────────────────────────────
  // THREE independent factors multiply into ONE instanceAlpha attribute:
  //   reference-geometry ghosting × mixed-representation visibility × cluster opacity
  // They used to be written by two separate ABSOLUTE writers that clobbered each
  // other (the second hand-multiplied the first's factor back in). This is the
  // single writer for the no-override case; _applyRepOverrides is the single writer
  // when overrides are active. A future fourth factor is a new term, not a new sweep.
  const _anyAlpha = () => _hasReference || _repActive || _clusterAlphaKeys.size > 0 || _hiddenNucKeys.size > 0 || _staplesHidden
  function _applyAlphaChannel() {
    if (!_anyAlpha() && !_repAlphaReady) { _refreshMergedCylinderRuns(); return }
    _disableMergedCylinders()
    for (const e of backboneEntries) _setEntryAlpha(e, _refAlphaFor(e.nuc?.strand_id) * _clusterAlphaFor(e.nuc) * _hiddenAlphaFor(e.nuc, e._copy ?? 0))
    for (const e of slabEntries)     _setEntryAlpha(e, _refAlphaFor(e.nuc?.strand_id) * _clusterAlphaFor(e.nuc) * _hiddenAlphaFor(e.nuc, e._copy ?? 0))
    for (const e of fluoroEntries)   _setEntryAlpha(e, _refAlphaFor(e.nuc?.strand_id) * _clusterAlphaFor(e.nuc) * _hiddenAlphaFor(e.nuc, e._copy ?? 0))
    for (const e of coneEntries)     _setEntryAlpha(e, _refAlphaFor(e.strandId) * _clusterAlphaFor(e.fromNuc) * _hiddenAlphaFor(e.fromNuc))
    // Cylinders only once the buffers exist. Reference ghosting never drove them, so
    // this stays a no-op until per-cluster opacity (or a rep override) installs them
    // — and once installed it keeps maintaining them, so clearing a fade restores 1.
    if (_repAlphaReady) {
      for (const dom of _domainCylData)   _setCylAlpha(iHelixCylinders, dom.cylIdx, _refAlphaFor(dom.strandId) * _clusterAlphaForCyl(dom) * _hiddenAlphaForCyl(dom))
      for (const dom of _overhangCylData) _setCylAlpha(_ovhgCylMesh(dom), dom.cylIdx, _refAlphaFor(dom.strandId) * _clusterAlphaForCyl(dom) * _hiddenAlphaForCyl(dom))
      // Bridge cylinders live on synthetic '__lnk__' helices that no cluster lists,
      // so they never carry a cluster fade — restored to opaque, as before.
      for (const br of _bridgeCylData)    _setCylAlpha(iLinkerBridgeCylinders, br.cylIdx, 1)
    }
    // Curved proxies, curved tubes and binding cylinders. Unconditional: the tube
    // compositor has to run even before the instanceAlpha buffers exist, because
    // tube meshes fade through material.opacity, not through the buffers.
    _refreshCurvedAlpha()
    if (!_hasReference) return
    // Helical axis arrows of reference-only helices: hard-hide when reference is
    // hidden; restore via the normal shaft-mode logic when shown (respecting the
    // global axis gate).
    if (_refHidden && _refOnlyHelixIds.size) {
      for (const arrow of axisArrows) {
        if (!_refOnlyHelixIds.has(arrow.helixId)) continue
        if (arrow.shaft)         arrow.shaft.visible         = false
        if (arrow.straightShaft) arrow.straightShaft.visible = false
        for (const seg of arrow.segments ?? []) {
          if (seg.mesh)     seg.mesh.visible     = false
          if (seg.tubeMesh) seg.tubeMesh.visible = false
        }
      }
    } else if (_axisArrowsVisible) {
      _applyShaftModeVisibility(_currentShaftMode)
    }
  }
  // ── Per-region representation overrides (mixed representation) ──────────────
  // Pin some domains/strands to a different render rep than the global LOD, so a
  // focal region can show full bead-and-base detail against a cylinder-bundle
  // background. Implemented with per-instance alpha (NOT scale): bead/cylinder
  // matrices are rewritten by deform-lerp / radius changes, but the alpha
  // attribute is not, so the override survives every overlay. Reference alpha
  // and override visibility multiply.
  let _repColumnRep  = new Map()  // "helixId:bp" -> 'full' | 'cylinders' (both strands)
  let _repActive     = false
  // Latch: once the instanceAlpha buffers exist, every alpha writer keeps
  // maintaining them (so clearing a fade or an override restores 1.0 rather than
  // leaving the last written value baked in).
  let _repAlphaReady = false
  function _setCylAlpha(mesh, idx, a) {
    const attr = mesh._instanceAlpha
    if (!attr) return
    attr.setX(idx, a)
    attr.needsUpdate = true
  }
  /** Install per-instance alpha on every mesh the alpha channel drives. Lazy and
   *  idempotent: _installInstanceAlpha clones geometry and flips the material to
   *  transparent, so a design with no reference strands, no rep override and no
   *  cluster fade must never pay for it. */
  function _ensureAlphaInstalled() {
    if (_repAlphaReady) return
    _installInstanceAlpha(iSpheres)
    _installInstanceAlpha(iCubes)
    _installInstanceAlpha(iFluoros)
    _installInstanceAlpha(iCones)
    _installInstanceAlpha(iSlabs)
    _installInstanceAlpha(iSlabConnectors)
    _installInstanceAlpha(iHelixCylinders)
    _installInstanceAlpha(iClippedHelixCylinders)
    // The curved proxies and the linker BINDING cylinders were the last three
    // cylinder families with no alpha channel. Their material.opacity is owned by
    // the deform cross-fade (proxies) or nothing at all (binding), so a per-instance
    // channel is the only way to fade one domain without touching the rest — and the
    // two compose for free: three multiplies material opacity into diffuseColor.a
    // before the instanceAlpha patch multiplies again.
    _installInstanceAlpha(iCurvedHelixCylinders)
    _installInstanceAlpha(iCurvedOverhangCylinders)
    _installInstanceAlpha(iCurvedOverhangFullCylinders)
    _installInstanceAlpha(iLinkerBindingCylinders)
    _installInstanceAlpha(iOverhangCylinders)
    _installInstanceAlpha(iOverhangFullCylinders)
    _installInstanceAlpha(iLinkerBridgeCylinders)
    _repAlphaReady = true
  }
  // Re-run the LOD .visible toggles for the current _detailLevel (used when
  // overrides are cleared, to hand visibility back to setDetailLevel's scheme).
  function _reapplyDetailVisibility() {
    const coarse = _detailLevel === 2
    iSpheres.visible = !coarse; iCubes.visible = !coarse; iCones.visible = !coarse
    iSlabs.visible = _detailLevel === 0; iSlabConnectors.visible = _detailLevel === 0; iFluoros.visible = !coarse
    iHelixCylinders.visible = coarse; iOverhangCylinders.visible = coarse; iOverhangFullCylinders.visible = coarse
    iCurvedHelixCylinders.visible = coarse; _curvedCylGroup.visible = coarse
    iCurvedOverhangCylinders.visible = coarse; iCurvedOverhangFullCylinders.visible = coarse; _curvedOvhgGroup.visible = coarse
    iLinkerBindingCylinders.visible = coarse; iLinkerBridgeCylinders.visible = coarse
    iMergedHelixCylinders.visible = coarse && _mergedCylActive
  }
  // Effective rep at a duplex column (override wins; else the global rep). Hoisted
  // out of _applyRepOverrides so the curved-tube compositor can consult it too.
  function _effCol(helixId, bp) {
    const r = _repColumnRep.get(`${helixId}:${bp}`)
    return r ?? (_detailLevel === 2 ? 'cylinders' : 'full')
  }
  /** A domain cylinder shows only where EVERY column it spans resolves to
   *  'cylinders' — a region boundary cutting a domain falls back to beads rather
   *  than covering the full-rep half. Returns 1 when no override is active. */
  function _cylRepVis(dom) {
    if (!_repActive) return 1
    if (_repColumnRep.has(`strand:${dom.strandId}`)) return 0
    for (let bp = dom.bp_lo; bp <= dom.bp_hi; bp++) {
      if (_effCol(dom.helixId, bp) !== 'cylinders') return 0
    }
    return 1
  }
  /** The full alpha for one cylinder instance: ghosting x override x cluster. */
  function _cylFactor(dom) {
    return _refAlphaFor(dom.strandId) * _cylRepVis(dom) * _clusterAlphaForCyl(dom) * _hiddenAlphaForCyl(dom)
  }

  function _replaceClippedCylinderMesh(capacity) {
    const previous = iClippedHelixCylinders
    const mesh = new THREE.InstancedMesh(
      GEO_UNIT_CYL, new THREE.MeshLambertMaterial({ color: 0xffffff }), capacity,
    )
    mesh.count = 0; mesh.frustumCulled = false; mesh.visible = false
    mesh.name = 'clippedHelixCylinders'
    root.add(mesh); previous.removeFromParent()
    previous.material.dispose()
    if (!previous.geometry.userData?.shared) previous.geometry.dispose()
    iClippedHelixCylinders = mesh; _clippedCylCapacity = capacity
    if (_repAlphaReady) _installInstanceAlpha(mesh)
  }

  /** Replace a partially overridden straight-domain cylinder with one instance
   * per maximal cylinder bp run. This lets a spatial boundary cut a domain
   * without either drawing the whole domain or leaving a hole. */
  function _rebuildClippedCylinderRuns() {
    const clipped = []
    for (const dom of _domainCylData) {
      const runs = clippedCylinderRuns(dom.bp_lo, dom.bp_hi,
        bp => _effCol(dom.helixId, bp) === 'cylinders')
      if (runs.length === 1 && runs[0][0] === dom.bp_lo && runs[0][1] === dom.bp_hi) continue
      for (const [bpLo, bpHi] of runs) clipped.push({ dom, bpLo, bpHi })
    }
    if (clipped.length > _clippedCylCapacity) {
      let capacity = _clippedCylCapacity
      while (capacity < clipped.length) capacity *= 2
      _replaceClippedCylinderMesh(capacity)
    }
    if (!iClippedHelixCylinders._instanceAlpha) _installInstanceAlpha(iClippedHelixCylinders)
    const p0 = new THREE.Vector3(), p1 = new THREE.Vector3()
    const pos = new THREE.Vector3(), dir = new THREE.Vector3(), quat = new THREE.Quaternion()
    for (let index = 0; index < clipped.length; index++) {
      const { dom, bpLo, bpHi } = clipped[index]
      const [f0, f1] = clippedCylinderFractions(dom.bp_lo, dom.bp_hi, bpLo, bpHi)
      const t0 = THREE.MathUtils.lerp(dom.t0, dom.t1, f0)
      const t1 = THREE.MathUtils.lerp(dom.t0, dom.t1, f1)
      p0.copy(dom.arrow.aStart).lerp(dom.arrow.aEnd, t0)
      p1.copy(dom.arrow.aStart).lerp(dom.arrow.aEnd, t1)
      pos.copy(p0).add(p1).multiplyScalar(.5); dir.copy(p1).sub(p0)
      const length = dir.length()
      quat.setFromUnitVectors(Y_HAT, length > .001 ? dir.divideScalar(length) : Y_HAT)
      _tMatrix.compose(pos, quat, _tScale.set(_cylRadiusScale, length, _cylRadiusScale))
      iClippedHelixCylinders.setMatrixAt(index, _tMatrix)
      iClippedHelixCylinders.setColorAt(index, _tColor.setHex(dom.defaultColor))
      _setCylAlpha(iClippedHelixCylinders, index,
        _refAlphaFor(dom.strandId) * _clusterAlphaForCyl(dom) * _hiddenAlphaForCyl(dom))
    }
    _clippedCylinderDomains = clipped.map(row => row.dom)
    iClippedHelixCylinders.count = clipped.length
    iClippedHelixCylinders.visible = _repActive && clipped.length > 0
    iClippedHelixCylinders.instanceMatrix.needsUpdate = true
    if (iClippedHelixCylinders.instanceColor) iClippedHelixCylinders.instanceColor.needsUpdate = true

    for (const mesh of [..._clippedCurvedCylGroup.children]) {
      mesh.removeFromParent(); mesh.geometry.dispose(); mesh.material.dispose()
    }
    for (const dom of _curvedDomainCylData) {
      const runs = clippedCylinderRuns(dom.bp_lo, dom.bp_hi,
        bp => _effCol(dom.helixId, bp) === 'cylinders')
      if (runs.length === 1 && runs[0][0] === dom.bp_lo && runs[0][1] === dom.bp_hi) continue
      for (const [bpLo, bpHi] of runs) {
        const built = _buildDomainTubeGeo(dom.arrow, bpLo, bpHi, 1.125 * _cylRadiusScale, 2 * Math.PI)
        if (!built) continue
        const alpha = _refAlphaFor(dom.strandId) * _clusterAlphaForCyl(dom) * _hiddenAlphaForCyl(dom)
        const mesh = new THREE.Mesh(built.geo, new THREE.MeshLambertMaterial({
          color: dom.defaultColor, transparent: alpha < 1, opacity: alpha, depthWrite: alpha >= 1,
        }))
        mesh.userData = { ...dom, bp_lo: bpLo, bp_hi: bpHi, clippedCylinder: true }
        _clippedCurvedCylGroup.add(mesh)
      }
    }
    _clippedCurvedCylGroup.visible = _repActive && _clippedCurvedCylGroup.children.length > 0
  }

  let _mergedCylActive = false
  let _mergedCylData = []
  function _disableMergedCylinders() {
    _mergedCylActive = false
    _mergedCylData = []
    iMergedHelixCylinders.count = 0
    iMergedHelixCylinders.visible = false
    iHelixCylinders.material.visible = true
  }
  function _refreshMergedCylinderRuns() {
    if (_clusterSelectionActive || _anyAlpha() || !_domainCylData.length) { _disableMergedCylinders(); return }
    const runs = coalesceCylinderRuns(_domainCylData)
    // Do not substitute an equivalent one-instance-per-domain mesh.
    if (!runs.some(run => run.domains.length > 1)) { _disableMergedCylinders(); return }
    let index = 0
    for (const run of runs) {
      const s = run.arrow?.aStart, e = run.arrow?.aEnd
      if (!s || !e) continue
      const p0 = _tPos.copy(s).lerp(e, run.t0)
      const p1 = _tmpP1.copy(s).lerp(e, run.t1)
      _physDir.copy(p1).sub(p0)
      const length = _physDir.length()
      if (length < 0.001) continue
      _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(length))
      _tPos.copy(p0).add(p1).multiplyScalar(0.5)
      _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, length, _cylRadiusScale))
      iMergedHelixCylinders.setMatrixAt(index, _tMatrix)
      iMergedHelixCylinders.setColorAt(index, _tColor.setHex(run.color))
      run.cylIdx = index++
    }
    iMergedHelixCylinders.count = index
    iMergedHelixCylinders.instanceMatrix.needsUpdate = true
    if (iMergedHelixCylinders.instanceColor) iMergedHelixCylinders.instanceColor.needsUpdate = true
    _mergedCylData = runs
    _mergedCylActive = index > 0
    iHelixCylinders.material.visible = !_mergedCylActive
    iMergedHelixCylinders.visible = _mergedCylActive && (_detailLevel === 2 || _repActive)
  }

  // ── Curved (deformed) tube compositor ───────────────────────────────────────
  // The curved tube meshes and their straight proxies cross-fade against each other
  // (`t` = 0 straight, 1 deformed), and that cross-fade used to write
  // `material.opacity` ABSOLUTELY — so any per-domain factor written there was
  // clobbered on the next lerp frame, which is why deformed designs showed no
  // cluster fade and no region override at cylinders rep. The cross-fade base is now
  // remembered per mesh and multiplied by the same three factors as everything else.
  //
  // Proxies are InstancedMeshes and carry the per-domain factor on their own
  // instanceAlpha channel, so their material only holds the base; the two multiply
  // in the shader. Only the non-instanced tube meshes need this.
  function _curvedTubeFactor(ud) {
    return _refAlphaFor(ud.strandId) * _cylRepVis(ud) *
      _clusterAlphaFor({ helix_id: ud.helixId, strand_id: ud.strandId, domain_index: ud.domainIndex }) *
      _hiddenAlphaForCyl(ud)
  }
  /** Set a curved TUBE's cross-fade base and re-apply base x per-domain factor. */
  function _fadeCurvedTube(mesh, base) {
    mesh.userData.crossfadeBase = base
    _fadeMat(mesh.material, base * _curvedTubeFactor(mesh.userData))
  }
  /** Set a curved PROXY material's cross-fade base. Keeps _fadeMat's depth contract
   *  (depthWrite only when opaque — an invisible occluder is LESSONS D8) but stays
   *  in the transparent queue whenever a per-instance factor is live, or the
   *  instanceAlpha multiply would have nothing to blend into. */
  function _fadeCurvedProxy(mat, base) {
    mat.visible = base > 0
    _fadeMat(mat, base)
    if (_anyAlpha()) mat.transparent = true
  }
  /** Re-apply every curved mesh's stored cross-fade base against current factors. */
  function _refreshCurvedAlpha() {
    for (const mesh of _curvedCylGroup.children)  _fadeCurvedTube(mesh, mesh.userData.crossfadeBase ?? 1)
    for (const mesh of _curvedOvhgGroup.children) _fadeCurvedTube(mesh, mesh.userData.crossfadeBase ?? 1)
    if (!_repAlphaReady) return
    for (const dom of _curvedDomainCylData) _setCylAlpha(iCurvedHelixCylinders, dom.cylIdx, _cylFactor(dom))
    for (const dom of _curvedOvhgCylData)   _setCylAlpha(_curvedOvhgCylMesh(dom), dom.cylIdx, _cylFactor(dom))
    for (const b of _bindingCylData)        _setCylAlpha(iLinkerBindingCylinders, b.cylIdx, _cylFactor(b))
    _fadeCurvedProxy(iCurvedHelixCylinders.material, iCurvedHelixCylinders.material.opacity)
    _fadeCurvedProxy(iCurvedOverhangCylinders.material, iCurvedOverhangCylinders.material.opacity)
    _fadeCurvedProxy(iCurvedOverhangFullCylinders.material, iCurvedOverhangFullCylinders.material.opacity)
  }

  function _applyRepOverrides() {
    _disableMergedCylinders()
    if (!_repActive) {
      iClippedHelixCylinders.count = 0
      iClippedHelixCylinders.visible = false
      for (const mesh of [..._clippedCurvedCylGroup.children]) {
        mesh.removeFromParent(); mesh.geometry.dispose(); mesh.material.dispose()
      }
      _clippedCurvedCylGroup.visible = false
      // Overrides off — hand the channel back to its other two factors.
      _applyAlphaChannel()
      _reapplyDetailVisibility()
      return
    }
    _ensureAlphaInstalled()
    _rebuildClippedCylinderRuns()
    // A bead (either strand) shows only where its column resolves to 'full'.
    const beadVis = (nuc) => (nuc && !_repColumnRep.has(`strand:${nuc.strand_id}`) && _effCol(nuc.helix_id, nuc.bp_index) === 'full' ? 1 : 0)
    for (const e of backboneEntries) _setEntryAlpha(e, _refAlphaFor(e.nuc?.strand_id) * beadVis(e.nuc) * _clusterAlphaFor(e.nuc) * _hiddenAlphaFor(e.nuc, e._copy ?? 0))
    for (const e of slabEntries)     _setEntryAlpha(e, _refAlphaFor(e.nuc?.strand_id) * beadVis(e.nuc) * _clusterAlphaFor(e.nuc) * _hiddenAlphaFor(e.nuc, e._copy ?? 0))
    for (const e of fluoroEntries)   _setEntryAlpha(e, _refAlphaFor(e.nuc?.strand_id) * beadVis(e.nuc) * _clusterAlphaFor(e.nuc) * _hiddenAlphaFor(e.nuc, e._copy ?? 0))
    for (const e of coneEntries) {
      const vis = e.isCrossHelix
        ? (beadVis(e.fromNuc) && beadVis(e.toNuc) ? 1 : 0)
        : beadVis(e.fromNuc)
      _setEntryAlpha(e, _refAlphaFor(e.strandId) * vis * _clusterAlphaFor(e.fromNuc) * _hiddenAlphaFor(e.fromNuc))
    }
    for (const dom of _domainCylData)   _setCylAlpha(iHelixCylinders, dom.cylIdx, _cylFactor(dom))
    for (const dom of _overhangCylData) _setCylAlpha(_ovhgCylMesh(dom), dom.cylIdx, _cylFactor(dom))
    // ds-linker bridge cylinder: keyed on its own __lnk__ bridge helix span, so it
    // needs its own column test rather than _cylRepVis's helixId one.
    const bridgeVis = (br) => {
      for (let bp = br.bp_lo; bp <= br.bp_hi; bp++) {
        if (_effCol(br.bridgeHelixId, bp) !== 'cylinders') return 0
      }
      return 1
    }
    for (const br of _bridgeCylData) _setCylAlpha(iLinkerBridgeCylinders, br.cylIdx, bridgeVis(br))
    // Curved proxies + linker binding cylinders (2026-08-01). Binding cylinders are
    // still not column-driven — only the bridge was ever requested ("dsDNA only for
    // now") — so _cylRepVis contributes nothing new for them beyond the guard.
    _refreshCurvedAlpha()
    // Make every driven mesh renderable; alpha selects what actually shows.
    iSpheres.visible = iCubes.visible = iCones.visible = iSlabs.visible = iSlabConnectors.visible = iFluoros.visible = true
    iHelixCylinders.visible = iOverhangCylinders.visible = iOverhangFullCylinders.visible = iLinkerBridgeCylinders.visible = true
    // Curved domains obey the same per-column alpha as straight cylinders.
    // Their parent groups must remain renderable even when global LOD is Full.
    iCurvedHelixCylinders.visible = _curvedCylGroup.visible = true
    iCurvedOverhangCylinders.visible = iCurvedOverhangFullCylinders.visible = _curvedOvhgGroup.visible = true
    // Re-gate axis lines per-region: only full-rendered columns keep their axis.
    if (_axisArrowsVisible) _applyShaftModeVisibility(_currentShaftMode)
  }

  const polymerizationPreview = createPolymerizationPreview(root, design, backboneEntries, slabEntries, BEAD_RADIUS)

  let temporaryCylinderHelices = new Set(), savedRepColumns = new Map()
  const cornerDomains = new Map()
  for (const domain of [..._domainCylData, ..._curvedDomainCylData]) {
    if (!cornerDomains.has(domain.helixId)) cornerDomains.set(domain.helixId, [])
    cornerDomains.get(domain.helixId).push(domain)
  }
  let cornerColorResolver = null
  const cornerCylinders = createCornerCylinders({ root, design, axes: axisArrows,
    columnRep: _axisColRep, radius: () => 1.125 * _cylRadiusScale, shaftMode: () => _currentShaftMode,
    visible: (id, segment) => !_hiddenNucKeys.has(`h:${id}`) && !(_refHidden && _refOnlyHelixIds.has(id)) &&
      _clusterAlphaForCyl({ ...segment, helixId: id }) > 0 && _hiddenAlphaForCyl({ ...segment, helixId: id }) > 0,
    colorFor: dom => {
      const domain = cornerDomains.get(dom.helixId)?.find(d => d.bp_lo <= dom.bp_lo && d.bp_hi >= dom.bp_hi)
      return cornerColorResolver?.({ ...domain, ...dom }) ?? domain?.defaultColor ?? C.unassigned
    },
  })
  function applyTemporaryRep() {
    _repColumnRep = new Map(savedRepColumns)
    for (const h of design.helices ?? []) if (temporaryCylinderHelices.has(h.id))
      for (let bp = h.bp_start; bp < h.bp_start + h.length_bp; bp++) _repColumnRep.set(`${h.id}:${bp}`, 'cylinders')
    _repActive = _repColumnRep.size > 0
    _applyRepOverrides()
    cornerCylinders.refresh()
  }

  // ── Public interface ───────────────────────────────────────────────────────

  return {
    root,
    /** Permanently relinquish these helices without reallocating retained GPU
     * buffers. Remove every retired entry from later pose/color/visibility
     * writers and their indexes, leaving zeroed holes at the old instance IDs.
     */
    retireHelices(ids) {
      const affected = n => n && ids.has(n.helix_id)
      const zero = new THREE.Matrix4().makeScale(0, 0, 0)
      const prune = (array, matches, remove = () => {}) => {
        let write = 0
        for (const item of array) {
          if (matches(item)) remove(item)
          else array[write++] = item
        }
        array.length = write
      }
      const erase = e => {
        e.instMesh.setMatrixAt(e.id, zero); e.instMesh.instanceMatrix.needsUpdate = true
        if (e.connectorMesh) {
          e.connectorMesh.setMatrixAt(e.connectorId, zero)
          e.connectorMesh.instanceMatrix.needsUpdate = true
        }
      }
      for (const array of [backboneEntries, slabEntries, fluoroEntries]) prune(array, e => affected(e.nuc), erase)
      prune(coneEntries, e => affected(e.fromNuc) || affected(e.toNuc), erase)
      for (const [sid, nucs] of byStrand) {
        prune(nucs, affected)
        if (!nucs.length) byStrand.delete(sid)
      }
      prune(assignedGeometry, affected)
      // Realized lazy indexes must lose retired entries too; unbuilt indexes
      // populate from the now-pruned arrays and remain lazy.
      for (const map of [_nucToEntry, _fluoroNucToEntry, _keyToEntry, _copyKeyToEntry,
        _simKeyToEntry, _simCopyKeyToEntry, _keyToSlab, _copyKeyToSlab, _slabByNuc]) {
        if (map instanceof LazyMap && map._populate) continue
        for (const [key, e] of map) if (affected(e.nuc)) map.delete(key)
      }
      if (!_keyToCones._populate) for (const [key, cones] of _keyToCones) {
        prune(cones, c => affected(c.fromNuc) || affected(c.toNuc))
        if (!cones.length) _keyToCones.delete(key)
      }
      const removeMesh = mesh => {
        if (!mesh) return
        mesh.removeFromParent()
        if (!mesh.geometry.userData?.shared) mesh.geometry.dispose()
        mesh.material.dispose()
      }
      prune(axisArrows, a => ids.has(a.helixId), a => {
        for (const mesh of new Set([a.shaft, a.straightShaft,
          ...(a.segments ?? []).flatMap(s => [s.mesh, s.tubeMesh])])) removeMesh(mesh)
        _arrowByHelixId.delete(a.helixId)
      })
      const retireCylinders = (data, meshOf) => prune(data, d => ids.has(d.helixId ?? d.bridgeHelixId), d => {
        const mesh = meshOf(d)
        mesh.setMatrixAt(d.cylIdx, zero); mesh.instanceMatrix.needsUpdate = true
        removeMesh(d.mesh)
      })
      retireCylinders(_domainCylData, () => iHelixCylinders)
      retireCylinders(_curvedDomainCylData, () => iCurvedHelixCylinders)
      retireCylinders(_overhangCylData, _ovhgCylMesh)
      retireCylinders(_curvedOvhgCylData, _curvedOvhgCylMesh)
      retireCylinders(_bindingCylData, () => iLinkerBindingCylinders)
      retireCylinders(_bridgeCylData, () => iLinkerBridgeCylinders)
      for (const group of [_curvedCylGroup, _curvedOvhgGroup, _clippedCurvedCylGroup])
        for (const mesh of [...group.children]) if (ids.has(mesh.userData.helixId)) removeMesh(mesh)
      _cylEntriesByDomainRef = null
      _assignedNucsByDomain = null
      for (const id of ids) cornerDomains.delete(id)
      _disableMergedCylinders()
      if (_repActive) _rebuildClippedCylinderRuns()
      cornerCylinders.refresh()
      _refreshCylGlow()
    },
    // Private static Full owners may reuse their nucleotide buffers when the
    // complete topology and scalar inventory are unchanged. Curved axes must
    // be rebuilt from the new native samples, never patched as rigid chords.
    updateStaticFullGeometry(nextGeometry, nextAxes) {
      if (curvedCylinders || lod !== 'full' || nextGeometry.length !== geometry.length)
        throw new Error('Static Full update requires an unchanged private inventory')
      for (const nuc of nextGeometry) validateNativePlacement(nuc)
      const axisScene = new THREE.Group()
      let nextArrows
      try { nextArrows = buildAxes(nextAxes, axisScene, []) }
      catch (error) {
        axisScene.traverse(node => { node.geometry?.dispose(); node.material?.dispose() })
        throw error
      }
      for (let i = 0; i < geometry.length; i++) {
        const target = geometry[i], source = nextGeometry[i]
        target.backbone_position = source.backbone_position
        target.base_position = source.base_position
        target.base_normal = source.base_normal
        target.axis_tangent = source.axis_tangent
        target.slab_position = source.slab_position
        target.slab_quaternion = source.slab_quaternion
        target.helical_site = source.helical_site
      }
      // Every entry is present in this complete, same-order inventory. Avoid
      // constructing editing indexes and rediscovering the same cones through
      // each endpoint; consume the native frames directly once per instance.
      for (const entry of backboneEntries) {
        entry.pos.fromArray(entry.nuc.backbone_position)
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
      }
      for (const slab of slabEntries) {
        _slabCenterD.fromArray(slab.nuc.slab_position)
        _slabQuatS.fromArray(slab.nuc.slab_quaternion)
        _tMatrix.compose(_slabCenterD, _slabQuatS,
          _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
        slab.instMesh.setMatrixAt(slab.id, _tMatrix)
      }
      for (const cone of coneEntries) _recomposeCone(cone)
      for (const mesh of [iSpheres, iCubes, iSlabs, iCones]) mesh.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors()
      for (const arrow of axisArrows) {
        for (const mesh of [arrow.shaft, arrow.straightShaft,
          ...arrow.segments.flatMap(segment => [segment.mesh, segment.tubeMesh])]) {
          if (!mesh) continue
          mesh.removeFromParent(); mesh.geometry.dispose(); mesh.material.dispose()
        }
      }
      for (const mesh of [...axisScene.children]) root.add(mesh)
      axisArrows.splice(0, axisArrows.length, ...nextArrows)
      _applyShaftModeVisibility('deformed')
      polymerizationPreview?.refresh()
      // Matrix bounds belong to the old placement; let Three recompute them.
      root.traverse(node => {
        if (node.isInstancedMesh) { node.boundingBox = null; node.boundingSphere = null }
      })
    },
    setPolymerizationDesign(nextDesign) { polymerizationPreview?.setDesign(nextDesign) },
    backboneEntries,
    coneEntries,
    slabEntries,

    /** Exact live slab transforms for the native-VR visualization bridge.
     * These are read from the rendered instances after simulation placement, so VR
     * receives the same center and complete orientation as desktop Full view. */
    getSlabFrames() {
      const matrix = new THREE.Matrix4()
      const center = new THREE.Vector3()
      const quat = new THREE.Quaternion()
      const scale = new THREE.Vector3()
      const axis = new THREE.Vector3()
      const frames = []
      for (const slab of slabEntries) {
        slab.instMesh.getMatrixAt(slab.id, matrix)
        matrix.decompose(center, quat, scale)
        const n = slab.nuc
        const baseKey = `${n.helix_id}:${n.bp_index}:${n.direction}` +
          ((slab._copy ?? 0) ? `:${slab._copy}` : '')
        frames.push({
          base_key: baseKey,
          center: center.toArray(),
          axis_x: axis.set(scale.x, 0, 0).applyQuaternion(quat).toArray(),
          axis_y: axis.set(0, scale.y, 0).applyQuaternion(quat).toArray(),
          axis_z: axis.set(0, 0, scale.z).applyQuaternion(quat).toArray(),
        })
      }
      return frames
    },

    /** Source instance snapshots for a rigid, single-residue transform preview. */
    residueTransformInfo(target) {
      if (!target || target.helix_id === '__xb__') return null
      const key = `${target.helix_id}:${target.bp_index}:${target.direction}:${target.copy ?? 0}`
      const bead = _copyKeyToEntry.get(key)
      const slab = _copyKeyToSlab.get(key)
      if (!bead) return null
      const beadMatrix = new THREE.Matrix4()
      bead.instMesh.getMatrixAt(bead.id, beadMatrix)
      const slabMatrix = slab ? new THREE.Matrix4() : null
      if (slab) slab.instMesh.getMatrixAt(slab.id, slabMatrix)
      return {
        bead, slab, beadMatrix, slabMatrix,
        beadPosition: bead.pos.clone(),
        centroid: new THREE.Vector3().setFromMatrixPosition(beadMatrix),
      }
    },

    /** Apply one world delta to the bead and its slab as a single rigid element. */
    applyResidueTransformMatrix(info, matrix) {
      if (!info?.bead) return false
      info.bead.instMesh.setMatrixAt(info.bead.id, matrix.clone().multiply(info.beadMatrix))
      info.bead.instMesh.instanceMatrix.needsUpdate = true
      info.bead.pos.copy(info.beadPosition).applyMatrix4(matrix)
      const n = info.bead.nuc
      const beadKey = `${n.helix_id}:${n.bp_index}:${n.direction}`
      for (const cone of _keyToCones.get(beadKey) ?? []) _recomposeCone(cone)
      iCones.instanceMatrix.needsUpdate = true
      if (info.slab && info.slabMatrix) {
        info.slab.instMesh.setMatrixAt(info.slab.id, matrix.clone().multiply(info.slabMatrix))
        info.slab.instMesh.instanceMatrix.needsUpdate = true
      }
      // A domain drag calls this once per selected residue. Refreshing every
      // slab here made each input O(selected residues × whole design).
      if (info.slab) _refreshSlabConnectors([info.slab])
      return true
    },

    // Per-domain cylinder data — exposed so the shared assembly renderer's
    // sharedLodMid can build a per-helix colour texture from the
    // instance colors written into iHelixCylinders by applyColoring().
    // Each entry: { helixId, strandId, t0, t1, cylIdx, arrow, defaultColor, ... }
    domainCylData:   _domainCylData,
    overhangCylData: _overhangCylData,

    // Instance update helpers — used by selection_manager.js and design_renderer.js
    setEntryColor:  _writeEntryColor,
    setBeadScale:   _setBeadScale,
    setConeXZScale: _setConeXZScale,

    /** Mark which strand IDs are reference geometry (rendered translucent). */
    setReferenceStrands(idSet, currentDesign = design) {
      _refIdSet = idSet instanceof Set ? idSet : new Set(idSet)
      _hasReference = _refIdSet.size > 0
      // Reference visibility applies to every representation, including straight
      // and curved cylinders.  Install the complete shared alpha channel here;
      // installing only the bead/slab meshes lets reference strands reappear as
      // soon as the global or a regional representation switches to cylinders.
      // This is also lazy, so designs without reference geometry still avoid the
      // transparent-material cost.
      if (_hasReference) {
        _ensureAlphaInstalled()
      }
      const ref = new Set(), active = new Set()
      for (const s of (currentDesign?.strands ?? [])) {
        const target = s.is_reference ? ref : active
        for (const d of (s.domains ?? [])) target.add(d.helix_id)
      }
      for (const hid of active) ref.delete(hid)
      _refOnlyHelixIds = ref
      _applyAlphaChannel()
    },
    /** Hide (alpha→0, fragment-discarded) or show reference geometry. */
    setReferenceHidden(hidden) {
      _refHidden = !!hidden
      _applyAlphaChannel()
      if (_repActive) _applyRepOverrides()   // re-multiply override visibility over ref alpha
    },

    /**
     * Per-cluster opacity. `map` is nucKey → alpha (0..1), keyed exactly like
     * setHiddenNucs ('h:<helix_id>' / 'd:<strand_id>:<domain_index>'); keys absent
     * from the map are opaque. Built by scene/cluster_entries.js::clusterAlphaKeys.
     *
     * Multiplies with reference-ghost alpha and mixed-representation visibility on
     * the shared instanceAlpha channel — it does not replace them. design_renderer
     * re-pushes this after every rebuild, since a rebuild makes fresh meshes.
     *
     * Covers the design-view meshes (beads/cones/slabs/fluoros + the straight
     * cylinders). Curved/deformed tubes, impostor beads, crossover extra-base
     * meshes and the hull prism are NOT covered — same gap list as mixed
     * representation, see .claude/rules/rendering.md.
     */
    setClusterAlphas(map) {
      const next = map instanceof Map ? map : new Map(map ?? [])
      if (!next.size && !_clusterAlphaKeys.size) return   // nothing to do, install nothing
      _clusterAlphaKeys = next
      if (next.size) _ensureAlphaInstalled()
      if (_repActive) _applyRepOverrides(); else _applyAlphaChannel()
    },

    /**
     * Apply per-region representation overrides (mixed representation).
     * @param {Map<string,string>} columnRep  "helixId:bp" -> 'full' | 'cylinders'
     *   (overridden duplex columns only; both strands at a column share the rep).
     * Pass an empty map (or no args) to clear and hand visibility back to the LOD.
     */
    applyRepOverrides(columnRep) {
      savedRepColumns = columnRep instanceof Map ? new Map(columnRep) : new Map()
      applyTemporaryRep()
      return { active: _repActive }
    },

    /** Three-state axis line visibility:
     *    'deformed' — curved shaft visible (TubeGeometry at deformed samples);
     *                 per-domain segments visible (at deformed positions).
     *    'straight' — straight cylinder placeholder visible (at the
     *                 lerped/final straight axis); per-domain segments visible.
     *    'hidden'   — everything axis-related hidden. Used during the
     *                 activate/deactivate lerp so the axis lines don't sweep
     *                 into position — they just disappear, beads animate,
     *                 then the destination axis appears at the end.
     *
     *  Uses `mesh.visible` (hard render skip) rather than opacity. The mode
     *  is cached on `_currentShaftMode` so setAxisArrowsVisible(true) can
     *  re-apply the correct mutually-exclusive visibility instead of turning
     *  both shaft and straightShaft on simultaneously. */
    setAxisShaftMode(mode) {
      _currentShaftMode = mode
      if (!_axisArrowsVisible) return  // the global toggle is off — defer.
      _applyShaftModeVisibility(mode)
    },

    /** Set the global bead display radius (nm).  Resets all backbone bead scales. */
    setBeadRadius(r) {
      _beadScale = r / BEAD_RADIUS
      for (const entry of backboneEntries) _setBeadScale(entry, _beadScale)
    },

    /** Set the base-pair slab PLATE THICKNESS in nm — `slabParams.width`, the
     *  smallest slab dimension (default 0.06); the in-plane footprint is left
     *  alone.  Mutates the live `slabParams` so every inline slab compose in this
     *  file (deform lerp, position lerp, cluster transform, MD/sim updates) picks
     *  the new value up on its next pass, then restretches the slabs that exist
     *  right now IN PLACE — keeping whatever position/orientation/in-plane size
     *  the active display overlay gave them, rather than snapping back to design
     *  geometry. */
    setSlabThickness(nm) {
      slabParams.width = nm
      for (const entry of slabEntries) {
        iSlabs.getMatrixAt(entry.id, _tMatrix)
        _tMatrix.decompose(_tPos, _slabRescaleQ, _tScale)
        // Zero scale = a hidden slab (fade-out / hide toggle) — leave it hidden.
        if (_tScale.lengthSq() < 1e-12) continue
        _tScale.y = nm
        _tMatrix.compose(_tPos, _slabRescaleQ, _tScale)
        iSlabs.setMatrixAt(entry.id, _tMatrix)
      }
      iSlabs.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors()
    },

    /** Set the domain cylinder display radius (nm).  Rebuilds all cylinder matrices. */
    setCylinderRadius(r) {
      _cylRadiusScale = r / 1.125
      for (const dom of _domainCylData) {
        const s = dom.arrow.aStart, e = dom.arrow.aEnd
        const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
        const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cylLen = _physDir.length()
        if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
        else _cylQ.identity()
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
        iHelixCylinders.setMatrixAt(dom.cylIdx, _tMatrix)
      }
      iHelixCylinders.instanceMatrix.needsUpdate = true
      _refreshCylGlow()
      for (const dom of _overhangCylData) {
        const s = dom.arrow.aStart, e = dom.arrow.aEnd
        const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
        const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cylLen = _physDir.length()
        if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
        else _cylQ.identity()
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
        _ovhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
      }
      _markOvhgCylMatricesDirty()

      // Curved-helix proxy matrices (straight proxy follows the same formula).
      for (const dom of _curvedDomainCylData) {
        const s = dom.arrow.aStart, e = dom.arrow.aEnd
        const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
        const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cylLen = _physDir.length()
        if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
        else _cylQ.identity()
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
        iCurvedHelixCylinders.setMatrixAt(dom.cylIdx, _tMatrix)
      }
      iCurvedHelixCylinders.instanceMatrix.needsUpdate = true
      for (const dom of _curvedOvhgCylData) {
        const s = dom.arrow.aStart, e = dom.arrow.aEnd
        const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
        const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cylLen = _physDir.length()
        if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
        else _cylQ.identity()
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
        _curvedOvhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
      }
      _markCurvedOvhgCylMatricesDirty()

      // Rebuild curved tube geometries at new radius.
      for (const mesh of [..._curvedCylGroup.children, ..._curvedOvhgGroup.children]) {
        const { helixId, t0, t1, isOvhg } = mesh.userData
        const arrow = _arrowByHelixId.get(helixId)
        if (!arrow?.samples) continue
        const openAngle = (isOvhg && !mesh.userData.fullCylinder) ? Math.PI : 2 * Math.PI
        const fullCurve = new THREE.CatmullRomCurve3(arrow.samples.map(s => new THREE.Vector3(s[0], s[1], s[2])))
        const nSamples = arrow.samples.length
        const nPts = Math.max(4, Math.ceil(nSamples * (t1 - t0)) + 2)
        const pts  = []
        for (let i = 0; i <= nPts; i++) pts.push(fullCurve.getPoint(t0 + (i / nPts) * (t1 - t0)))
        const segCurve  = new THREE.CatmullRomCurve3(pts)
        const radialSeg = openAngle < 2 * Math.PI ? 4 : 8
        mesh.geometry.dispose()
        mesh.geometry = new THREE.TubeGeometry(segCurve, Math.max(2, nPts), r, radialSeg, false)
      }
    },

    /** Palette colors assigned at build time, before any custom/group overrides.
     *  Used by design_renderer to revert strands to palette when removed from a group. */
    getPaletteColors() { return stapleColorMap },

    /**
     * In-place nucleotide metadata patch (Fix B part 2).
     *
     * Updates strand_id, strand_type, is_five_prime, is_three_prime, domain_index
     * for the supplied nucleotides without tearing down and rebuilding the whole scene.
     * New strand IDs from nicks are assigned the next palette slot.
     * After updating metadata, callers should invoke setMode() to re-apply mode colours.
     *
     * @param {Array}  partialNucs   — nucleotide objects from the partial geometry response
     * @param {object} customColors  — strandId → hex override (store.strandColors)
     * @param {Set}    loopSet       — strand IDs with circular topology
     */
    patchNucleotides(partialNucs, customColors, loopSet) {
      // Extend palette for any new strand IDs introduced by the operation.
      let paletteIdx = stapleColorMap.size
      for (const nuc of partialNucs) {
        if (nuc.strand_id && nuc.strand_type !== 'scaffold' && !stapleColorMap.has(nuc.strand_id)) {
          stapleColorMap.set(nuc.strand_id, STAPLE_PALETTE[paletteIdx % STAPLE_PALETTE.length])
          paletteIdx++
        }
      }
      // Update each entry's complete nucleotide frame and defaultColor. This
      // path consumes authoritative partial geometry after Apply; copying only
      // strand metadata leaves bead matrices at their native positions while
      // slabs adopt the response orientation.
      const positionsByHelix = {}
      for (const nuc of partialNucs) {
        const key = `${nuc.helix_id}:${nuc.bp_index}:${nuc.direction}`
        const entry = _keyToEntry.get(key)
        if (!entry) continue
        entry.nuc.strand_id    = nuc.strand_id
        entry.nuc.strand_type  = nuc.strand_type
        entry.nuc.is_five_prime  = nuc.is_five_prime
        entry.nuc.is_three_prime = nuc.is_three_prime
        entry.nuc.domain_index   = nuc.domain_index
        for (const field of ['helical_site', 'is_reference', 'is_unpaired', 'is_flexible_segment',
          'nucleobase', 'overhang_id', 'extension_id', 'loop_order', 'is_modification', 'modification']) {
          if (Object.hasOwn(nuc, field)) entry.nuc[field] = nuc[field]
          else delete entry.nuc[field]
        }
        for (const field of ['backbone_position', 'base_position', 'base_normal', 'axis_tangent']) {
          if (nuc[field] != null) entry.nuc[field] = [...nuc[field]]
        }
        const byDir = (positionsByHelix[nuc.helix_id] ??= {})
        const data = (byDir[nuc.direction] ??= { bp: [], bb: [], bs: [], bn: [], at: [], sp: [], sq: [], pv: [], sid: [], extid: [], ismod: [], mod: [] })
        data.bp.push(nuc.bp_index)
        data.bb.push(nuc.backbone_position)
        data.bs.push(nuc.base_position)
        data.bn.push(nuc.base_normal)
        data.at.push(nuc.axis_tangent)
        data.sp.push(nuc.slab_position)
        data.sq.push(nuc.slab_quaternion)
        data.pv.push(nuc.placement_source)
        data.sid.push(nuc.strand_id)
        data.extid.push(nuc.extension_id)
        data.ismod.push(nuc.is_modification)
        if (nuc.corner_inserts) (data.corner ??= [])[data.bp.length - 1] = nuc.corner_inserts
        data.mod.push(nuc.modification)
        const color = nucColor(nuc, stapleColorMap, customColors, loopSet)
        entry.defaultColor = color
        _writeEntryColor(entry, color)
      }
      // Reuse the positions-only renderer path so beads, cones, slabs and slab
      // connectors all consume the same authoritative coordinates atomically.
      this.applyPositionsUpdate(positionsByHelix)
      // Also update cone entries that cross the changed helices (strand-ID changed).
      const helixSet = new Set(partialNucs.map(n => n.helix_id))
      for (const cone of coneEntries) {
        const fn = cone.fromNuc, tn = cone.toNuc
        if (!fn || !helixSet.has(fn.helix_id)) continue
        // Re-derive cone color from the (now-updated) fromNuc strand
        const color = nucColor(fn, stapleColorMap, customColors, loopSet)
        cone.defaultColor = color
        _writeEntryColor(cone, color)
      }
    },

    setStrandColor(strandId, hexColor) {
      for (const entry of backboneEntries) {
        if (entry.nuc.strand_id === strandId) {
          _writeEntryColor(entry, hexColor)
          entry.defaultColor = hexColor
        }
      }
      for (const entry of slabEntries) {
        if (entry.nuc.strand_id === strandId) {
          _writeEntryColor(entry, hexColor)
          entry.defaultColor = hexColor
        }
      }
      for (const entry of coneEntries) {
        if (entry.strandId === strandId) {
          _writeEntryColor(entry, hexColor)
          entry.defaultColor = hexColor
        }
      }
      let cylUpdated = false
      for (const dom of _domainCylData) {
        if (dom.strandId === strandId) {
          dom.defaultColor = hexColor
          iHelixCylinders.setColorAt(dom.cylIdx, _tColor.setHex(hexColor))
          cylUpdated = true
        }
      }
      if (cylUpdated && iHelixCylinders.instanceColor) iHelixCylinders.instanceColor.needsUpdate = true
      let ovhgUpdated = false
      for (const dom of _overhangCylData) {
        if (dom.strandId === strandId) {
          dom.defaultColor = hexColor
          _ovhgCylMesh(dom).setColorAt(dom.cylIdx, _tColor.setHex(hexColor))
          ovhgUpdated = true
        }
      }
      if (ovhgUpdated) _markOvhgCylColorsDirty()
      // Curved tube meshes.
      for (const mesh of _curvedCylGroup.children) {
        if (mesh.userData.strandId === strandId) mesh.material.color.setHex(hexColor)
      }
      let curvedUpdated = false
      for (const dom of _curvedDomainCylData) {
        if (dom.strandId === strandId) {
          dom.defaultColor = hexColor
          iCurvedHelixCylinders.setColorAt(dom.cylIdx, _tColor.setHex(hexColor))
          curvedUpdated = true
        }
      }
      if (curvedUpdated && iCurvedHelixCylinders.instanceColor) iCurvedHelixCylinders.instanceColor.needsUpdate = true
      for (const mesh of _curvedOvhgGroup.children) {
        if (mesh.userData.strandId === strandId) mesh.material.color.setHex(hexColor)
      }
      let curvedOvhgUpd = false
      for (const dom of _curvedOvhgCylData) {
        if (dom.strandId === strandId) {
          dom.defaultColor = hexColor
          _curvedOvhgCylMesh(dom).setColorAt(dom.cylIdx, _tColor.setHex(hexColor))
          curvedOvhgUpd = true
        }
      }
      if (curvedOvhgUpd) _markCurvedOvhgCylColorsDirty()
      _refreshMergedCylinderRuns()
    },

    /**
     * Apply a global coloring mode across backbone, slab, cone and cylinder
     * instances.  Re-derives every entry's defaultColor from scratch so that
     * subsequent dim/highlight restores land on the mode-correct colour.
     *
     *   'strand'  — palette/group/custom per strand (the build-time default)
     *   'base'    — A/T/G/C per nucleotide; nucs without a letter fall back to
     *               their strand colour.  Cylinders fall back entirely.
     *   'cluster' — palette per cluster_transforms entry; nucs/cylinders not
     *               covered by any cluster fall back to their strand colour.
     *
     * @param {'strand'|'base'|'cluster'} mode
     * @param {object} design       — current Design (for sequences + clusters)
     * @param {object} effectiveCols — strand_id → hex (strandColors+groups merged)
     * @param {Set<string>} loopSet — circular strand IDs (red overlay in strand)
     */
    setCornerCylinderColorResolver(resolver) { cornerColorResolver = resolver; cornerCylinders.refresh() },
    // Join borrows cylinders without overriding the user's colors or saved representation.
    setTemporaryCylinderHelices(ids = []) {
      temporaryCylinderHelices = new Set(ids)
      applyTemporaryRep()
    },
    cylinderColorForHelix(id) { return cornerDomains.get(id)?.[0]?.defaultColor ?? C.unassigned },
    applyColoring(mode, design, effectiveCols, loopIds) {
      const m = mode || 'strand'
      const eff = effectiveCols || customColors
      const loop = loopIds instanceof Set ? loopIds : new Set(loopIds ?? [])

      let perNuc = () => null
      let clusterColorFn = null

      if (m === 'base') {
        const allNucs = backboneEntries.map(e => e.nuc).filter(Boolean)
        const nucLetter = buildNucLetterMap(design, allNucs)
        perNuc = (nuc) => {
          const ch = nucLetter.get(nuc)
          return ch ? BASE_COLORS[ch] : null
        }
      } else if (m === 'cluster') {
        // A cluster's user-set colour overrides its auto palette slot; unstyled
        // clusters keep STAPLE_PALETTE[index % 12] exactly as before.
        clusterColorFn = buildClusterColorLookup(design)
        perNuc = (nuc) => clusterColorFn(nuc) ?? null
      } else if (m === 'overhang-only') {
        // Overhang nucs return null → fall through to strand color.
        // Everything else gets dim gray.
        perNuc = (nuc) => (nuc?.overhang_id != null ? null : C.dim_gray)
      }

      const strandHexFor = (sid) => {
        if (sid == null) return C.unassigned
        if (loop.has(sid)) return C.highlight_red
        if (eff[sid] != null) return eff[sid]
        return stapleColorMap.get(sid) ?? C.unassigned
      }
      const strandBeadColor  = (nuc) => {
        if (!nuc?.strand_id) return C.unassigned
        if (nuc.strand_type === 'scaffold') return C.scaffold_backbone
        return strandHexFor(nuc.strand_id)
      }
      const strandSlabColor2 = (nuc) => {
        if (!nuc?.strand_id) return C.unassigned
        if (nuc.strand_type === 'scaffold') return C.scaffold_slab
        return strandHexFor(nuc.strand_id)
      }
      const strandArrowCol2  = (nuc, sid) => {
        const sId = nuc?.strand_id ?? sid
        if (!sId) return C.unassigned
        if (nuc?.strand_type === 'scaffold') return C.scaffold_arrow
        return strandHexFor(sId)
      }

      for (const entry of backboneEntries) {
        const c = perNuc(entry.nuc) ?? strandBeadColor(entry.nuc)
        entry.defaultColor = c
        _writeEntryColor(entry, c)
      }
      for (const entry of slabEntries) {
        const c = perNuc(entry.nuc) ?? strandSlabColor2(entry.nuc)
        entry.defaultColor = c
        _writeEntryColor(entry, c)
      }
      for (const entry of coneEntries) {
        const fn = entry.fromNuc
        const c = (fn ? perNuc(fn) : null) ?? strandArrowCol2(fn, entry.strandId)
        entry.defaultColor = c
        _writeEntryColor(entry, c)
      }

      // Cylinders: skip 'base' (cylinders span multiple bps).  In 'cluster'
      // mode use the cluster lookup keyed by helix+domain; otherwise fall back
      // to the (effective) strand colour.  In 'overhang-only' mode regular
      // cylinders go dim gray; overhang cylinders keep their strand colour.
      const cylColorFor = (dom) => {
        if (clusterColorFn) {
          const c = clusterColorFn({
            helix_id:    dom.helixId,
            strand_id:   dom.strandId,
            domain_index: dom.domainIndex ?? 0,
          })
          if (c != null) return c
        }
        return strandHexFor(dom.strandId)
      }
      const isOvhgOnly = (m === 'overhang-only')

      for (const dom of _domainCylData) {
        const c = (isOvhgOnly ? C.dim_gray : cylColorFor(dom))
        dom.defaultColor = c
        iHelixCylinders.setColorAt(dom.cylIdx, _tColor.setHex(c))
      }
      if (iHelixCylinders.instanceColor) iHelixCylinders.instanceColor.needsUpdate = true

      for (const dom of _overhangCylData) {
        const c = cylColorFor(dom)
        dom.defaultColor = c
        _ovhgCylMesh(dom).setColorAt(dom.cylIdx, _tColor.setHex(c))
      }
      _markOvhgCylColorsDirty()

      for (const mesh of _curvedCylGroup.children) {
        const ud = mesh.userData ?? {}
        const c = (isOvhgOnly ? C.dim_gray : cylColorFor(ud))
        mesh.material.color.setHex(c)
        ud.defaultColor = c
      }
      for (const dom of _curvedDomainCylData) {
        const c = (isOvhgOnly ? C.dim_gray : cylColorFor(dom))
        dom.defaultColor = c
        iCurvedHelixCylinders.setColorAt(dom.cylIdx, _tColor.setHex(c))
      }
      if (iCurvedHelixCylinders.instanceColor) iCurvedHelixCylinders.instanceColor.needsUpdate = true

      for (const mesh of _curvedOvhgGroup.children) {
        const ud = mesh.userData ?? {}
        const c = cylColorFor(ud)
        mesh.material.color.setHex(c)
        ud.defaultColor = c
      }
      for (const dom of _curvedOvhgCylData) {
        const c = cylColorFor(dom)
        dom.defaultColor = c
        _curvedOvhgCylMesh(dom).setColorAt(dom.cylIdx, _tColor.setHex(c))
      }
      _markCurvedOvhgCylColorsDirty()
      _refreshMergedCylinderRuns()
      if (_repActive) _rebuildClippedCylinderRuns()
      cornerCylinders.refresh()
    },

    /** Look up a backbone entry by "helix_id:bp_index:direction" key (for Fix B part 2). */
    lookupEntry(key) { return _keyToEntry.get(key) ?? null },

    getCylinderMesh() { return iHelixCylinders },
    getOverhangCylinderMesh() { return iOverhangCylinders },
    getOverhangFullCylinderMesh() { return iOverhangFullCylinders },
    getCylinderDomainData() { return _domainCylData },
    getOverhangCylinderDomainData() { return _overhangCylData },

    /** Return the _domainCylData entry for a given InstancedMesh instanceId. */
    getCylinderDomainAt(instanceId) { return _domainCylData.find(d => d.cylIdx === instanceId) ?? null },
    /** Return the _overhangCylData entry for a given InstancedMesh instanceId. */
    getOverhangCylinderDomainAt(instanceId) {
      _ensureCylinderDomainIndex()
      return _overhangHalfByInstance.get(instanceId) ?? null
    },
    getOverhangFullCylinderDomainAt(instanceId) {
      _ensureCylinderDomainIndex()
      return _overhangFullByInstance.get(instanceId) ?? null
    },
    /** The ds-linker bridge cylinder InstancedMesh (full cylinder per __lnk__ helix). */
    getLinkerBridgeCylinderMesh() { return iLinkerBridgeCylinders },
    /** Return {bridgeHelixId, strandId} for a bridge cylinder instanceId. */
    getLinkerBridgeCylinderAt(instanceId) { return _bridgeCylData.find(d => d.cylIdx === instanceId) ?? null },

    /** Additive glow outline on the cylinders of the given domains (selection feedback).
     *  domainRefs: [{strandId, domainIndex}]. Straight + overhang cylinders only. */
    setClusterSelectionActive(active) {
      if (_clusterSelectionActive === active) return
      _clusterSelectionActive = active
      _refreshMergedCylinderRuns()
    },
    selectionCylinderEntries(domainRefs) {
      const { straight, overhang, overhangFull } = _refsToCylinderEntries(domainRefs)
      const keys = new Set(domainRefs.map(r => `${r.strandId}:${r.domainIndex}`))
      const selected = e => keys.has(`${e.strandId}:${e.domainIndex}`)
      return [
        ...straight.map(e => ({ instMesh: iHelixCylinders, id: e.cylIdx })),
        ...overhang.map(e => ({ instMesh: iOverhangCylinders, id: e.cylIdx })),
        ...overhangFull.map(e => ({ instMesh: iOverhangFullCylinders, id: e.cylIdx })),
        ..._clippedCylinderDomains.flatMap((e, id) => selected(e) ? [{ instMesh: iClippedHelixCylinders, id }] : []),
        ..._curvedDomainCylData.filter(selected).map(e => ({ instMesh: iCurvedHelixCylinders, id: e.cylIdx })),
        ..._curvedOvhgCylData.filter(selected).map(e => ({
          instMesh: e.fullCylinder ? iCurvedOverhangFullCylinders : iCurvedOverhangCylinders, id: e.cylIdx,
        })),
        ...[..._curvedCylGroup.children, ..._curvedOvhgGroup.children, ..._clippedCurvedCylGroup.children]
          .filter(mesh => selected(mesh.userData)).map(mesh => ({ instMesh: mesh, id: 0 })),
      ]
    },
    glowCylinderDomains(domainRefs) {
      // Only glow domains that are ACTUALLY cylinder-rendered (skip bead-rendered
      // ones — they have a cyl record but the solid cylinder is hidden).
      _cylGlowRefs = (Array.isArray(domainRefs) ? domainRefs : [])
        .filter(r => _isDomainCyl(r.strandId, r.domainIndex))
      const { straight, overhang, overhangFull } = _refsToCylinderEntries(_cylGlowRefs)
      _writeCylGlow(iHelixCylGlow, iHelixCylinders, straight)
      _writeCylGlow(iOverhangCylGlow, iOverhangCylinders, overhang)
      _writeCylGlow(iOverhangFullCylGlow, iOverhangFullCylinders, overhangFull)
    },
    clearCylinderDomainGlow() {
      _cylGlowRefs = []
      iHelixCylGlow.count = 0; iOverhangCylGlow.count = 0; iOverhangFullCylGlow.count = 0
      iHelixCylGlow.instanceMatrix.needsUpdate = true
      iOverhangCylGlow.instanceMatrix.needsUpdate = true
      iOverhangFullCylGlow.instanceMatrix.needsUpdate = true
    },
    refreshCylinderDomainGlow() { _refreshCylGlow() },

    /** Effective rep at a duplex column right now: override wins, else the global LOD. */
    columnRepAt(helixId, bp) {
      const baseCyl = _detailLevel === 2
      return _repColumnRep.get(`${helixId}:${bp}`) ?? (baseCyl ? 'cylinders' : 'full')
    },
    /** Is the duplex column (helix_id, bp) rendered as a cylinder right now? */
    isColumnCylinder(helixId, bp) {
      const baseCyl = _detailLevel === 2
      return (_repColumnRep.get(`${helixId}:${bp}`) ?? (baseCyl ? 'cylinders' : 'full')) === 'cylinders'
    },
    /** Is this domain fully cylinder-rendered? (every column resolves to 'cylinders') */
    isDomainCylinder(strandId, domainIndex) { return _isDomainCyl(strandId, domainIndex) },

    /**
     * Highlight all cylinders whose strandId is in strandIds (string or array/Set);
     * all other cylinders are left at their defaultColor.
     */
    highlightCylinderStrands(strandIds) {
      _disableMergedCylinders()
      const idSet = strandIds instanceof Set ? strandIds : new Set(Array.isArray(strandIds) ? strandIds : [strandIds])
      for (const dom of _domainCylData) {
        const c = idSet.has(dom.strandId) ? 0xffffff : dom.defaultColor
        iHelixCylinders.setColorAt(dom.cylIdx, _tColor.setHex(c))
      }
      if (iHelixCylinders.instanceColor) iHelixCylinders.instanceColor.needsUpdate = true
      for (const dom of _overhangCylData) {
        const c = idSet.has(dom.strandId) ? 0xffffff : dom.defaultColor
        _ovhgCylMesh(dom).setColorAt(dom.cylIdx, _tColor.setHex(c))
      }
      _markOvhgCylColorsDirty()
      for (const mesh of _curvedCylGroup.children) {
        const c = idSet.has(mesh.userData.strandId) ? 0xffffff : mesh.material.color.getHex()
        mesh.material.color.setHex(c)
      }
      for (const dom of _curvedDomainCylData) {
        const c = idSet.has(dom.strandId) ? 0xffffff : dom.defaultColor
        iCurvedHelixCylinders.setColorAt(dom.cylIdx, _tColor.setHex(c))
      }
      if (iCurvedHelixCylinders.instanceColor) iCurvedHelixCylinders.instanceColor.needsUpdate = true
      for (const mesh of _curvedOvhgGroup.children) {
        const c = idSet.has(mesh.userData.strandId) ? 0xffffff : mesh.material.color.getHex()
        mesh.material.color.setHex(c)
      }
      for (const dom of _curvedOvhgCylData) {
        const c = idSet.has(dom.strandId) ? 0xffffff : dom.defaultColor
        _curvedOvhgCylMesh(dom).setColorAt(dom.cylIdx, _tColor.setHex(c))
      }
      _markCurvedOvhgCylColorsDirty()
    },

    /** Restore all cylinders to their default colors. */
    clearCylinderHighlight() {
      for (const dom of _domainCylData) {
        iHelixCylinders.setColorAt(dom.cylIdx, _tColor.setHex(dom.defaultColor))
      }
      if (iHelixCylinders.instanceColor) iHelixCylinders.instanceColor.needsUpdate = true
      for (const dom of _overhangCylData) {
        _ovhgCylMesh(dom).setColorAt(dom.cylIdx, _tColor.setHex(dom.defaultColor))
      }
      _markOvhgCylColorsDirty()
      for (const mesh of _curvedCylGroup.children) mesh.material.color.setHex(mesh.userData.defaultColor ?? mesh.material.color.getHex())
      for (const dom of _curvedDomainCylData) {
        iCurvedHelixCylinders.setColorAt(dom.cylIdx, _tColor.setHex(dom.defaultColor))
      }
      if (iCurvedHelixCylinders.instanceColor) iCurvedHelixCylinders.instanceColor.needsUpdate = true
      for (const mesh of _curvedOvhgGroup.children) mesh.material.color.setHex(mesh.userData.defaultColor ?? mesh.material.color.getHex())
      for (const dom of _curvedOvhgCylData) {
        _curvedOvhgCylMesh(dom).setColorAt(dom.cylIdx, _tColor.setHex(dom.defaultColor))
      }
      _markCurvedOvhgCylColorsDirty()
      _refreshMergedCylinderRuns()
      if (_repActive) _rebuildClippedCylinderRuns()
      cornerCylinders.refresh()
    },

    /**
     * Show or hide all staple (non-scaffold) geometry.
     * Uses scale=0 to hide instances without rebuilding.
     */
    setStapleVisibility(visible) {
      _staplesHidden = !visible
      this.setHiddenNucs(_hiddenNucKeys)
    },

    /**
     * Isolate a single staple strand: dim all other non-scaffold instances.
     * Pass null to un-isolate and restore default colours.
     */
    setIsolatedStrand(strandId) {
      if (strandId === null) {
        // Restore defaults
        for (const entry of backboneEntries) {
          if (entry.nuc.strand_type !== 'scaffold') _writeEntryColor(entry, entry.defaultColor)
        }
        for (const entry of coneEntries) {
          if (strandTypeById.get(entry.strandId) !== 'scaffold') {
            _writeEntryColor(entry, entry.defaultColor)
          }
        }
        for (const entry of slabEntries) {
          if (entry.nuc.strand_type !== 'scaffold') _writeEntryColor(entry, entry.defaultColor)
        }
      } else {
        const DIM = C.dim
        for (const entry of backboneEntries) {
          if (entry.nuc.strand_type === 'scaffold') continue
          _writeEntryColor(entry, entry.nuc.strand_id === strandId ? entry.defaultColor : DIM)
        }
        for (const entry of coneEntries) {
          const isScaff = strandTypeById.get(entry.strandId) === 'scaffold'
          if (isScaff) continue
          _writeEntryColor(entry, entry.strandId === strandId ? entry.defaultColor : DIM)
        }
        for (const entry of slabEntries) {
          if (entry.nuc.strand_type === 'scaffold') continue
          _writeEntryColor(entry, entry.nuc.strand_id === strandId ? entry.defaultColor : DIM)
        }
      }
    },

    setMode(mode) {
      switch (mode) {
        case 'normal': modeNormal(); break
        case 'V1.1':  modeV11();    break
        case 'V1.2':  modeV12();    break
        case 'V1.3':  modeV13();    break
        case 'V1.4':  modeV14();    break
        case 'V2.1':  modeV21();    break
        case 'V2.2':  modeV22();    break
        case 'V2.3':  modeV23();    break
        case 'V2.4':  modeV24();    break
      }
    },

    /**
     * Thicken/brighten axis arrows for the bend/twist deformation tool.
     * active=true  → fat cyan shafts (easy to click near)
     * active=false → restore thin grey shafts
     */
    setDeformMode(active) {
      const scaleXZ = active ? (0.18 / AXIS_SHAFT_R) : 1.0   // 0.18/0.05 = 3.6×
      const color   = active ? 0x88ccff : C.axis
      for (const arrow of axisArrows) {
        if (arrow.isCurved) {
          const m = arrow.shaft?.material
          if (m) { m.color.setHex(color); m.opacity = 1.0; m.transparent = false }
        } else {
          for (const seg of arrow.segments ?? []) {
            seg.mesh.scale.set(scaleXZ, 1, scaleXZ)
            const m = seg.mesh.material
            if (m) { m.color.setHex(color); m.opacity = 1.0; m.transparent = false }
          }
        }
      }
    },

    getDistLabelInfo() { return distLabelInfo },

    revertToGeometry,
    applyUnfoldOffsets,

    /**
     * Returns a snapshot of every backbone bead's current rendered position,
     * keyed by "helix_id:bp_index:direction", for position diagnostics.
     * @returns {Map<string, THREE.Vector3>}
     */
    snapshotPositions() {
      const map = new Map()
      for (const entry of backboneEntries) {
        if (entry.nuc.helix_id.startsWith('__ext_')) continue
        const key = `${entry.nuc.helix_id}:${entry.nuc.bp_index}:${entry.nuc.direction}`
        map.set(key, entry.pos.clone())
      }
      return map
    },

    /**
     * Apply mrDNA-relaxed backbone positions as a scene overlay (moves the
     * instanced beads/cones/slabs in place; pass null to revert to geometry).
     * @param {Array<{helix_id, bp_index, direction, backbone_position}>} updates
     */
    /**
     * Surgical per-bead override for a SMALL set of nucleotides — moves only
     * the named beads + their slabs, with no console logging and no full-scene
     * sweep. Safe to call every animation frame (unlike applyFemPositions,
     * which logs + rewrites every slab/cone). Used by the overhang/linker
     * unzip animation to splay just the overhang beads. Display-only.
     *
     * @param {Array<object>} updates complete authoritative poses transported
     * by the animation driver; includes copy_k and slab center/quaternion.
     */
    setBeadOverrides(updates) {
      if (!updates?.length) return
      // Validate the entire batch before touching a displayed molecular matrix.
      for (const update of updates) validateNativePlacement(update)
      let touchedBead = false, touchedSlab = false
      for (const u of updates) {
        const key = `${u.helix_id}:${u.bp_index}:${u.direction}:${u.copy_k ?? u.copy ?? 0}`
        const entry = _copyKeyToEntry.get(key)
        if (entry) {
          entry.pos.fromArray(u.backbone_position)
          _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
          entry.instMesh.setMatrixAt(entry.id, _tMatrix)
          touchedBead = true
        }
        const slab = _copyKeyToSlab.get(key)
        if (slab) {
          _slabCenterD.fromArray(u.slab_position)
          _slabQuatS.fromArray(u.slab_quaternion)
          _tMatrix.compose(_slabCenterD, _slabQuatS,
            _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
          slab.instMesh.setMatrixAt(slab.id, _tMatrix)
          touchedSlab = true
        }
      }
      if (touchedBead) {
        iSpheres.instanceMatrix.needsUpdate = true; iCubes.instanceMatrix.needsUpdate = true
        // Recompose connector cones whose endpoints moved (dedup shared cones).
        const seenCones = new Set()
        for (let i = 0; i < updates.length; i++) {
          const u = updates[i]
          const cones = _keyToCones.get(`${u.helix_id}:${u.bp_index}:${u.direction}`)
          if (!cones) continue
          for (const cone of cones) {
            if (seenCones.has(cone.id)) continue
            seenCones.add(cone.id); _recomposeCone(cone)
          }
        }
        if (seenCones.size) iCones.instanceMatrix.needsUpdate = true
      }
      if (touchedSlab) {
        iSlabs.instanceMatrix.needsUpdate = true
        _refreshSlabConnectors()
      }
    },

    applyFemPositions(updates, amp = 1.0) {
      // DELETE PENDING REVIEW (non-authoritative geometry): FEM overlays carry
      // partial nucleotide coordinates and reconstruct the remaining slab pose.
      if (!updates) { revertToGeometry(); return }

      // 1. Backbone beads — optionally amplify displacement from equilibrium.
      // Build helix-endpoint sample map: first and last bp_index per helix, up to 3 helices.
      const _helixSamples = new Map()   // helix_id → {first, last} entries for logging
      const _samples = []
      let _maxDelta = 0

      for (let _i = 0; _i < updates.length; _i++) {
        const upd   = updates[_i]
        // Address the specific loop copy when the update carries one (copy defaults to
        // 0 → the plain bead, so non-loop designs and copy-less updates are unchanged).
        const _bk = `${upd.helix_id}:${upd.bp_index}:${upd.direction}`
        const entry = _simCopyKeyToEntry.get(`${_bk}:${upd.copy ?? 0}`)
        if (!entry) continue
        const bp = upd.backbone_position
        const eq = entry.nuc.backbone_position
        if (amp === 1.0) {
          entry.pos.set(bp[0], bp[1], bp[2])
        } else {
          entry.pos.set(
            eq[0] + amp * (bp[0] - eq[0]),
            eq[1] + amp * (bp[1] - eq[1]),
            eq[2] + amp * (bp[2] - eq[2]),
          )
        }
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)

        const dx = bp[0]-eq[0], dy = bp[1]-eq[1], dz = bp[2]-eq[2]
        const mag = Math.hypot(dx, dy, dz)
        if (mag > _maxDelta) _maxDelta = mag

        // Track first/last bead of each helix for up to 3 helices
        if (_helixSamples.size < 3 || _helixSamples.has(upd.helix_id)) {
          let hs = _helixSamples.get(upd.helix_id)
          if (!hs) { hs = { first: null, last: null }; _helixSamples.set(upd.helix_id, hs) }
          const snap = { hid: upd.helix_id, bp: upd.bp_index, dir: upd.direction.slice(0,3),
                         mdx: bp[0], mdy: bp[1], mdz: bp[2],
                         eqx: eq[0], eqy: eq[1], eqz: eq[2],
                         dx, dy, dz, mag }
          if (!hs.first) hs.first = snap
          hs.last = snap
        }
      }

      for (const [hid, hs] of _helixSamples) {
        const fmt = (s) => `bp${s.bp}:${s.dir}  md=(${s.mdx.toFixed(3)},${s.mdy.toFixed(3)},${s.mdz.toFixed(3)})  eq=(${s.eqx.toFixed(3)},${s.eqy.toFixed(3)},${s.eqz.toFixed(3)})  Δ=(${s.dx.toFixed(3)},${s.dy.toFixed(3)},${s.dz.toFixed(3)}) |Δ|=${s.mag.toFixed(3)} nm`
        _samples.push(`  ${hid}  ${fmt(hs.first)}`)
        if (hs.last !== hs.first) _samples.push(`  ${hid}  ${fmt(hs.last)}`)
      }
      console.log(`[applyFem] ${new Date().toLocaleTimeString()} amp=${amp}× maxΔ=${_maxDelta.toFixed(3)} nm\n` + _samples.join('\n'))
      iSpheres.instanceMatrix.needsUpdate = true
      iCubes.instanceMatrix.needsUpdate   = true

      // 2. Cones — derived from updated backbone positions.
      for (const cone of coneEntries) {
        if (cone.fromNuc?.is_reference || cone.toNuc?.is_reference) continue
        const fe = _nucToEntry.get(cone.fromNuc)
        const te = _nucToEntry.get(cone.toNuc)
        if (!fe || !te) continue
        _physDir.copy(te.pos).sub(fe.pos)
        const dist = _physDir.length()
        const h    = Math.max(0.001, dist)
        _physDir.divideScalar(dist || 1)
        cone.midPos.copy(fe.pos).addScaledVector(_physDir, dist * 0.5)
        cone.quat.setFromUnitVectors(Y_HAT, _physDir)
        cone.coneHeight = h
        _tMatrix.compose(cone.midPos, cone.quat, _tScale.set(cone.coneRadius, h, cone.coneRadius))
        iCones.setMatrixAt(cone.id, _tMatrix)
      }
      iCones.instanceMatrix.needsUpdate = true

      // 3. Slabs — recompute bead contact; update orientation when base normals are provided.
      // Base normals come from the P→C1' intra-residue vector computed on the backend.
      // Uses module-level scratch: _slabBnS (MD bnDir), _slabAxisDir (tanDir), _slabTanS
      // (tangential = tanDir×bnDir), _slabBasis, _slabQuatS.  No heap allocation per frame.
      const hasNormals = updates.length > 0 && updates[0].nx !== undefined
      let normalMap = null
      if (hasNormals) {
        normalMap = new Map()
        for (const upd of updates) {
          if (upd.nx !== undefined)
            normalMap.set(`${upd.helix_id}:${upd.bp_index}:${upd.direction}:${upd.copy ?? 0}`, upd)
        }
      }
      for (const slab of slabEntries) {
        if (slab.nuc.is_reference) continue
        const entry = _nucToEntry.get(slab.nuc)
        if (!entry) continue
        slab.bbPos.copy(entry.pos)
        if (normalMap) {
          const key = `${slab.nuc.helix_id}:${slab.nuc.bp_index}:${slab.nuc.direction}:${slab._copy ?? 0}`
          const upd = normalMap.get(key)
          if (upd) {
            _slabBnS.set(upd.nx, upd.ny, upd.nz)
            // Prefer the WOUND axis-tangent (CanDo FEM display supplies tx/ty/tz so the slab
            // frame follows the wound backbone); fall back to the design tangent (mrDNA/oxDNA
            // overlays send only nx/ny/nz).
            if (upd.tx !== undefined) _slabAxisDir.set(upd.tx, upd.ty, upd.tz).normalize()
            else _slabAxisDir.set(...slab.nuc.axis_tangent).normalize()
            // Match slabQuaternion(): simulation frames are not guaranteed to
            // provide perfectly perpendicular vectors after interpolation. A raw
            // non-orthogonal makeBasis is a sheared matrix, which a quaternion can
            // misread as a slab facing away from its paired helix center.
            _slabBnS.addScaledVector(
              _slabAxisDir, -_slabBnS.dot(_slabAxisDir),
            ).normalize()
            _slabTanS.crossVectors(_slabAxisDir, _slabBnS).normalize()  // tangential
            _slabBasis.makeBasis(_slabTanS, _slabAxisDir, _slabBnS)
            _slabQuatS.setFromRotationMatrix(_slabBasis)
            // oxDNA interaction sites and native geometry retain the existing
            // slab abstraction; only measured atomistic centroids bypass it.
            // A measured NAMD ring centroid is authoritative for this frame.
            // The native local offset is only a fallback for overlays that do not
            // supply measured atoms; reusing it here loses residue deformation.
            const center = upd.measured_base && upd.base_position
              ? _slabCenterD.fromArray(upd.base_position)
              : _slabCenterAt(
                slab, _slabAxisDir, null, null, _slabCenterD, _slabBnS, _slabQuatS,
              )
            _tMatrix.compose(center, _slabQuatS, _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
          } else {
            _slabAxisDir.set(...slab.nuc.axis_tangent).normalize()
            const center = _slabCenterAt(
              slab, _slabAxisDir, null, null, _slabCenterD, slab.bnDir, slab.quat,
            )
            _tMatrix.compose(center, slab.quat, _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
          }
        } else {
          _slabAxisDir.set(...slab.nuc.axis_tangent).normalize()
          const center = _slabCenterAt(
            slab, _slabAxisDir, null, null, _slabCenterD, slab.bnDir, slab.quat,
          )
          _tMatrix.compose(center, slab.quat, _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
        }
        iSlabs.setMatrixAt(slab.id, _tMatrix)
      }
      iSlabs.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors()

      // 4. Overhang rods — their matrices formerly stayed at equilibrium while
      // their beads moved to MD coordinates. Preserve each endpoint's equilibrium
      // bead→axis offset, then carry that endpoint by the corresponding live bead
      // displacement. This follows translation, rotation and bending without using
      // reference geometry or forcing simulated beads back onto an ideal rod.
      let touchedOverhangRod = false
      for (const dom of _overhangCylData) {
        const strandNucs = assignedGeometry.filter(n =>
          !n.is_reference && n.strand_id === dom.strandId && n.domain_index === dom.domainIndex)
        if (!strandNucs.length) continue
        const firstNuc = strandNucs[0]
        const lastNuc = strandNucs[strandNucs.length - 1]
        const firstEntry = _nucToEntry.get(firstNuc)
        const lastEntry = _nucToEntry.get(lastNuc)
        if (!firstEntry || !lastEntry) continue
        const base0 = dom._mdBaseStart ?? (dom.wsStart?.clone() ?? new THREE.Vector3(
          dom.arrow.aStart.x + (dom.arrow.aEnd.x - dom.arrow.aStart.x) * dom.t0,
          dom.arrow.aStart.y + (dom.arrow.aEnd.y - dom.arrow.aStart.y) * dom.t0,
          dom.arrow.aStart.z + (dom.arrow.aEnd.z - dom.arrow.aStart.z) * dom.t0))
        const base1 = dom._mdBaseEnd ?? (dom.wsEnd?.clone() ?? new THREE.Vector3(
          dom.arrow.aStart.x + (dom.arrow.aEnd.x - dom.arrow.aStart.x) * dom.t1,
          dom.arrow.aStart.y + (dom.arrow.aEnd.y - dom.arrow.aStart.y) * dom.t1,
          dom.arrow.aStart.z + (dom.arrow.aEnd.z - dom.arrow.aStart.z) * dom.t1))
        dom._mdBaseStart ??= base0.clone()
        dom._mdBaseEnd ??= base1.clone()
        const eq0 = firstNuc.backbone_position
        const eq1 = lastNuc.backbone_position
        _connectorCorner.copy(base0).add(_connectorCenter.copy(firstEntry.pos)
          .sub(_tPos.set(eq0[0], eq0[1], eq0[2])))
        const d0x = _connectorCorner.x, d0y = _connectorCorner.y, d0z = _connectorCorner.z
        _connectorCorner.copy(base1).add(_connectorCenter.copy(lastEntry.pos)
          .sub(_tPos.set(eq1[0], eq1[1], eq1[2])))
        const d1x = _connectorCorner.x, d1y = _connectorCorner.y, d1z = _connectorCorner.z
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cylLen = _physDir.length()
        if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
        else _cylQ.identity()
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
        _ovhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
        touchedOverhangRod = true
      }
      if (touchedOverhangRod) _markOvhgCylMatricesDirty()
    },

    /**
     * Recolour by a per-base scalar (the oxDNA flexibility map): backbone beads
     * AND their base-pair slabs AND direction cones all take the colour of their
     * nucleotide, so the whole representation reads as one rigid→flexible map.
     * `colorByKey` maps "helix_id:bp_index:direction" → hex int.  The current
     * colour of every recoloured instance is captured once (keyed by
     * mesh-uuid:instance-id) so clearScalarColors() restores the prior colours
     * exactly — including any live strand/group overrides — with no rebuild.
     */
    applyScalarColors(colorByKey) {
      if (!colorByKey) return
      const get = colorByKey instanceof Map
        ? (k) => colorByKey.get(k)
        : (k) => colorByKey[k]
      const recolor = (mesh, id, hex) => _paintFalse('scalar', mesh, id, hex)
      // colorByKey is keyed "helix:bp:dir:copy" so each loop copy recolours its own
      // bead/slab/cone (copy defaults 0 for plain nucleotides).
      for (const [key, entry] of _copyKeyToEntry) {
        const hex = get(key)
        if (hex === undefined || hex === null) continue
        recolor(entry.instMesh, entry.id, hex)
      }
      for (const cone of coneEntries) {
        const n = cone.fromNuc
        const c = _nucToEntry.get(n)?._copy ?? 0
        const hex = get(`${n.helix_id}:${n.bp_index}:${n.direction}:${c}`)
        if (hex === undefined || hex === null) continue
        recolor(cone.instMesh, cone.id, hex)
      }
      for (const slab of slabEntries) {
        const n = slab.nuc
        const hex = get(`${n.helix_id}:${n.bp_index}:${n.direction}:${slab._copy ?? 0}`)
        if (hex === undefined || hex === null) continue
        recolor(slab.instMesh, slab.id, hex)
        recolor(slab.connectorMesh, slab.connectorId, hex)
      }
      _flagScalarColorMeshes()
    },

    /** Restore the colours captured before the scalar-colour overlay. */
    clearScalarColors() {
      if (_clearFalseLayer('scalar')) _flagScalarColorMeshes()
    },

    /** Paint one entry (bead/cone/slab + its connector) on a named false-colour
     *  layer.  Selection and colour-mode writes land underneath it. */
    paintFalseColor(layer, entry, hex) {
      if (!entry?.instMesh || hex == null) return
      _paintFalse(layer, entry.instMesh, entry.id, hex)
      if (entry.connectorMesh && entry.connectorId != null) {
        _paintFalse(layer, entry.connectorMesh, entry.connectorId, hex)
      }
      _flagScalarColorMeshes()
    },

    /** Remove a false-colour layer, revealing the next layer or the base colour. */
    clearFalseColors(layer) {
      if (_clearFalseLayer(layer)) _flagScalarColorMeshes()
    },

    /**
     * Switch rendering detail level for LOD (Level of Detail).
     *   0 = Full         — all geometry visible
     *   1 = Beads-only   — slabs hidden (cheaper)
     *   2 = Cylinders    — one cylinder per helix, all bead geometry hidden
     *
     * Returns `{ needsRebuild: boolean }`. When the renderer was built with
     * a cheap LOD (e.g. 'cylinders') and the caller asks to upgrade to a
     * level whose meshes weren't populated, `needsRebuild === true` — the
     * assembly renderer must call invalidateInstance + rebuild to actually
     * see the new meshes. Visibility flips alone won't help when the
     * underlying InstancedMesh buffers were never filled.
     */
    setDetailLevel(level) {
      if (level === _detailLevel) return { needsRebuild: false }
      // Detect "level requires meshes we didn't build". Level 0 needs
      // every mesh; level 1 needs beads + cones + fluoros; level 2 only
      // needs cylinders.
      const needsBeads   = level <= 1
      const needsSlabs   = level === 0
      const needsCones   = level <= 1
      const needsFluoros = level <= 1
      const needsRebuild = (
        (needsBeads   && !_builtFlags.beads)   ||
        (needsSlabs   && !_builtFlags.slabs)   ||
        (needsCones   && !_builtFlags.cones)   ||
        (needsFluoros && !_builtFlags.fluoros)
      )
      if (needsRebuild) return { needsRebuild: true }

      _detailLevel = level
      cornerCylinders.refresh()
      const coarse = level === 2
      iSpheres.visible        = !coarse
      iCubes.visible          = !coarse
      iCones.visible          = !coarse
      iSlabs.visible          = level === 0
      iSlabConnectors.visible = level === 0
      iFluoros.visible           = !coarse
      iHelixCylinders.visible          = coarse
      iMergedHelixCylinders.visible    = coarse && _mergedCylActive
      iOverhangCylinders.visible       = coarse
      iOverhangFullCylinders.visible   = coarse
      iCurvedHelixCylinders.visible    = coarse
      _curvedCylGroup.visible          = coarse
      iCurvedOverhangCylinders.visible = coarse
      iCurvedOverhangFullCylinders.visible = coarse
      _curvedOvhgGroup.visible         = coarse
      iLinkerBindingCylinders.visible  = coarse
      iLinkerBridgeCylinders.visible   = coarse
      _refreshMergedCylinderRuns()
      const showArrows = !coarse && _axisArrowsVisible
      if (!showArrows) {
        for (const arrow of axisArrows) {
          if (arrow.shaft) arrow.shaft.visible = false
          if (arrow.straightShaft) arrow.straightShaft.visible = false
          for (const seg of arrow.segments ?? []) {
            if (seg.mesh)     seg.mesh.visible     = false
            if (seg.tubeMesh) seg.tubeMesh.visible = false
          }
        }
      } else {
        // Respect current shaft mode rather than flipping every mesh on,
        // otherwise single-segment curved helices show both deformed and
        // straight shafts simultaneously after switching LOD back to Full.
        _applyShaftModeVisibility(_currentShaftMode)
      }
      // Mixed representation: the override's visibility depends on the global
      // level (which way each unoverridden domain renders), so re-apply it.
      if (_repActive) _applyRepOverrides()
      return { needsRebuild: false }
    },

    /**
     * Lerp all geometry from straight positions to deformed positions.
     *
     * @param {Map<string, THREE.Vector3>} straightPosMap
     *   Key: "helix_id:bp_index:direction" → straight backbone position (t=0 anchor).
     * @param {Map<string, {start:THREE.Vector3, end:THREE.Vector3}>} straightAxesMap
     *   Key: helix_id → straight axis start/end (t=0 anchor for arrows).
     * @param {Map<string, THREE.Vector3>} straightBnMap
     *   Key: "helix_id:bp_index:direction" → straight base_normal (cross-strand unit vector).
     *   Used for slab orientation at t=0; avoids the 30° error from inward-radial approximation.
     * @param {number} t  lerp factor in [0, 1]; 0 = straight, 1 = deformed
     */
    applyDeformLerp(straightPosMap, straightAxesMap, straightBnMap, straightBaseMap, t) {
      validateNativePoseMap(straightPosMap)
      // 1. Backbone beads
      for (const entry of backboneEntries) {
        const nuc = entry.nuc
        const key = `${nuc.helix_id}:${nuc.bp_index}:${nuc.direction}`
        const sp  = nativeMapPosition(straightPosMap, nuc, entry._copy ?? 0)
        const dp  = nuc.backbone_position  // deformed [x, y, z]
        if (sp && dp) {
          entry.pos.set(
            sp.x + (dp[0] - sp.x) * t,
            sp.y + (dp[1] - sp.y) * t,
            sp.z + (dp[2] - sp.z) * t,
          )
        } else if (dp) {
          entry.pos.set(dp[0], dp[1], dp[2])
        }
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
      }
      iSpheres.instanceMatrix.needsUpdate = true
      iCubes.instanceMatrix.needsUpdate   = true

      // 1b. Fluorophore / modification tip beads — the free end of a strand
      //     extension. These live in fluoroEntries (not backboneEntries), so
      //     without this loop they stay pinned at their deformed position and
      //     detach from the extension arc when the deform toggle is OFF (t=0).
      //     Same straight↔deformed lerp as the backbone beads, keyed identically
      //     (`__ext_{id}:bp_index:direction`).
      if (!_skipFluoros) {
        for (const entry of fluoroEntries) {
          const nuc = entry.nuc
          const key = `${nuc.helix_id}:${nuc.bp_index}:${nuc.direction}`
          const sp  = nativeMapPosition(straightPosMap, nuc, entry._copy ?? 0)
          const dp  = nuc.backbone_position
          if (sp && dp) {
            entry.pos.set(
              sp.x + (dp[0] - sp.x) * t,
              sp.y + (dp[1] - sp.y) * t,
              sp.z + (dp[2] - sp.z) * t,
            )
          } else if (dp) {
            entry.pos.set(dp[0], dp[1], dp[2])
          }
          _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(1, 1, 1))
          entry.instMesh.setMatrixAt(entry.id, _tMatrix)
        }
        iFluoros.instanceMatrix.needsUpdate = true
      }

      // 2. Cones — direction from the current lerped bead positions (already updated in step 1).
      //    Using fe.pos/te.pos is correct for both cluster rotations (rigid body — all beads
      //    moved together, so bead-to-bead direction is accurate) and bend deformations
      //    (shows the actual bent path).  Mixing pre-rotation straight positions with
      //    post-rotation bead positions (the old approach) caused mismatched midPos at t=1.
      for (const cone of coneEntries) {
        const fe = _nucToEntry.get(cone.fromNuc)
        const te = _nucToEntry.get(cone.toNuc)
        if (!fe || !te) continue
        _physDir.copy(te.pos).sub(fe.pos)
        const dist = _physDir.length()
        const h    = Math.max(0.001, dist)
        _physDir.divideScalar(dist || 1)
        cone.quat.setFromUnitVectors(Y_HAT, _physDir)
        cone.coneHeight = h
        cone.midPos.copy(fe.pos).addScaledVector(_physDir, dist * 0.5)
        _tMatrix.compose(cone.midPos, cone.quat, _tScale.set(cone.coneRadius, cone.coneHeight, cone.coneRadius))
        iCones.setMatrixAt(cone.id, _tMatrix)
      }
      iCones.instanceMatrix.needsUpdate = true

      // 3. Slabs — lerp both center and orientation between straight (t=0) and deformed (t=1)
      for (const slab of slabEntries) {
        const entry = _nucToEntry.get(slab.nuc)
        if (!entry) continue

        const nuc = slab.nuc
        const key = `${nuc.helix_id}:${nuc.bp_index}:${nuc.direction}`
        const sp  = nativeMapPosition(straightPosMap, nuc, slab._copy ?? 0)
        const sa  = straightAxesMap?.get(nuc.helix_id)

        let slabCenter_, slabQuat_
        if (sp) {
          const pose = requireMappedNativePose(sp, nuc)
          interpolateNativeSlabPose(pose, nuc, entry.pos, t, _slabCenterL, _slabQuatL)
          slabCenter_ = _slabCenterL
          slabQuat_ = _slabQuatL
        } else {
          // No straight data available — stay at deformed orientation.
          slab.bbPos.copy(entry.pos)
          _slabAxisDir.set(...nuc.axis_tangent).normalize()
          slabCenter_ = _slabCenterAt(
            slab, _slabAxisDir, null, null, _slabCenterD, slab.bnDir, slab.quat,
          )
          slabQuat_   = slab.quat
        }

        slab.bbPos.copy(entry.pos)  // keep in sync for non-deform-lerp methods
        _tMatrix.compose(slabCenter_, slabQuat_, _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
        iSlabs.setMatrixAt(slab.id, _tMatrix)
      }
      iSlabs.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors()

      // 4. Axis sticks — lerp from straight (sa) to deformed (arrow.aStart/aEnd).
      for (const arrow of axisArrows) {
        const sa  = straightAxesMap?.get(arrow.helixId)

        // Preserve each domain's endpoints, including straight helices whose
        // domains move independently. A whole-helix chord loses that ownership.
        if (arrow.useSegments) {
          _lerpPerSegment(arrow, sa?.segments, t)
          continue
        }

        const sx0 = sa ? sa.start.x + (arrow.aStart.x - sa.start.x) * t : arrow.aStart.x
        const sy0 = sa ? sa.start.y + (arrow.aStart.y - sa.start.y) * t : arrow.aStart.y
        const sz0 = sa ? sa.start.z + (arrow.aStart.z - sa.start.z) * t : arrow.aStart.z
        const sx1 = sa ? sa.end.x   + (arrow.aEnd.x   - sa.end.x)   * t : arrow.aEnd.x
        const sy1 = sa ? sa.end.y   + (arrow.aEnd.y   - sa.end.y)   * t : arrow.aEnd.y
        const sz1 = sa ? sa.end.z   + (arrow.aEnd.z   - sa.end.z)   * t : arrow.aEnd.z

        if (arrow.isCurved) {
          // Shaft / straightShaft opacities are NOT lerped here — they're
          // a binary switch driven by deformView.setAxisShaftMode() at the
          // start of activate/deactivate. See setAxisShaftMode in the
          // controller below. Keep the straightShaft repositioned along
          // the lerped axis so when the user toggles off it's already in
          // the right place at t=1 and animates correctly to t=0.
          if (arrow.straightShaft && sa) {
            _physDir.set(sx1 - sx0, sy1 - sy0, sz1 - sz0)
            const sLen = _physDir.length()
            if (sLen > 0.001) {
              _physDir.divideScalar(sLen)
              arrow.straightShaft.position.set(
                (sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5, (sz0 + sz1) * 0.5,
              )
              arrow.straightShaft.quaternion.setFromUnitVectors(Y_HAT, _physDir)
              arrow.straightShaft.scale.set(1, sLen, 1)
            }
          }
        } else {
          // Straight: lay segments along the lerped axis line.
          _physDir.set(sx0, sy0, sz0)
          _physDir2.set(sx1, sy1, sz1)
          _layStraightSegments(arrow, _physDir, _physDir2)
        }
      }

      // 5. Straight-helix domain cylinders (LOD) — follow lerped axis endpoints.
      for (const dom of _domainCylData) {
        const sa  = straightAxesMap?.get(dom.helixId)
        const lx0 = sa ? sa.start.x + (dom.arrow.aStart.x - sa.start.x) * t : dom.arrow.aStart.x
        const ly0 = sa ? sa.start.y + (dom.arrow.aStart.y - sa.start.y) * t : dom.arrow.aStart.y
        const lz0 = sa ? sa.start.z + (dom.arrow.aStart.z - sa.start.z) * t : dom.arrow.aStart.z
        const lx1 = sa ? sa.end.x   + (dom.arrow.aEnd.x   - sa.end.x)   * t : dom.arrow.aEnd.x
        const ly1 = sa ? sa.end.y   + (dom.arrow.aEnd.y   - sa.end.y)   * t : dom.arrow.aEnd.y
        const lz1 = sa ? sa.end.z   + (dom.arrow.aEnd.z   - sa.end.z)   * t : dom.arrow.aEnd.z
        const d0x = lx0 + (lx1 - lx0) * dom.t0, d0y = ly0 + (ly1 - ly0) * dom.t0, d0z = lz0 + (lz1 - lz0) * dom.t0
        const d1x = lx0 + (lx1 - lx0) * dom.t1, d1y = ly0 + (ly1 - ly0) * dom.t1, d1z = lz0 + (lz1 - lz0) * dom.t1
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cLen = _physDir.length()
        if (cLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cLen))
        else _cylQ.identity()
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cLen, _cylRadiusScale))
        iHelixCylinders.setMatrixAt(dom.cylIdx, _tMatrix)
      }
      iHelixCylinders.instanceMatrix.needsUpdate = true
      _refreshCylGlow()

      // 5b. Straight-helix overhang cylinders (LOD) — same approach.
      for (const dom of _overhangCylData) {
        const sa  = straightAxesMap?.get(dom.helixId)
        let d0x, d0y, d0z, d1x, d1y, d1z
        if (dom.wsStart && dom.wsEnd) {
          // Protein/overhang rotations carry authoritative per-domain endpoints.
          // The old lerp path discarded them and rebuilt from the parent helix,
          // snapping VoltronCoreArm OH7 back to its pre-move cylinder pose.
          if (sa) {
            const s0x = sa.start.x + (sa.end.x - sa.start.x) * dom.t0
            const s0y = sa.start.y + (sa.end.y - sa.start.y) * dom.t0
            const s0z = sa.start.z + (sa.end.z - sa.start.z) * dom.t0
            const s1x = sa.start.x + (sa.end.x - sa.start.x) * dom.t1
            const s1y = sa.start.y + (sa.end.y - sa.start.y) * dom.t1
            const s1z = sa.start.z + (sa.end.z - sa.start.z) * dom.t1
            d0x = s0x + (dom.wsStart.x - s0x) * t
            d0y = s0y + (dom.wsStart.y - s0y) * t
            d0z = s0z + (dom.wsStart.z - s0z) * t
            d1x = s1x + (dom.wsEnd.x - s1x) * t
            d1y = s1y + (dom.wsEnd.y - s1y) * t
            d1z = s1z + (dom.wsEnd.z - s1z) * t
          } else {
            d0x = dom.wsStart.x; d0y = dom.wsStart.y; d0z = dom.wsStart.z
            d1x = dom.wsEnd.x;   d1y = dom.wsEnd.y;   d1z = dom.wsEnd.z
          }
        } else {
          const lx0 = sa ? sa.start.x + (dom.arrow.aStart.x - sa.start.x) * t : dom.arrow.aStart.x
          const ly0 = sa ? sa.start.y + (dom.arrow.aStart.y - sa.start.y) * t : dom.arrow.aStart.y
          const lz0 = sa ? sa.start.z + (dom.arrow.aStart.z - sa.start.z) * t : dom.arrow.aStart.z
          const lx1 = sa ? sa.end.x   + (dom.arrow.aEnd.x   - sa.end.x)   * t : dom.arrow.aEnd.x
          const ly1 = sa ? sa.end.y   + (dom.arrow.aEnd.y   - sa.end.y)   * t : dom.arrow.aEnd.y
          const lz1 = sa ? sa.end.z   + (dom.arrow.aEnd.z   - sa.end.z)   * t : dom.arrow.aEnd.z
          d0x = lx0 + (lx1 - lx0) * dom.t0; d0y = ly0 + (ly1 - ly0) * dom.t0; d0z = lz0 + (lz1 - lz0) * dom.t0
          d1x = lx0 + (lx1 - lx0) * dom.t1; d1y = ly0 + (ly1 - ly0) * dom.t1; d1z = lz0 + (lz1 - lz0) * dom.t1
        }
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cLen = _physDir.length()
        if (cLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cLen))
        else _cylQ.identity()
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cLen, _cylRadiusScale))
        _ovhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
      }
      _markOvhgCylMatricesDirty()

      // 5c. Curved-helix domain cylinders — proxy follows lerped straight axis; tube opacity = t.
      for (const dom of _curvedDomainCylData) {
        const sa  = straightAxesMap?.get(dom.helixId)
        const lx0 = sa ? sa.start.x + (dom.arrow.aStart.x - sa.start.x) * t : dom.arrow.aStart.x
        const ly0 = sa ? sa.start.y + (dom.arrow.aStart.y - sa.start.y) * t : dom.arrow.aStart.y
        const lz0 = sa ? sa.start.z + (dom.arrow.aStart.z - sa.start.z) * t : dom.arrow.aStart.z
        const lx1 = sa ? sa.end.x   + (dom.arrow.aEnd.x   - sa.end.x)   * t : dom.arrow.aEnd.x
        const ly1 = sa ? sa.end.y   + (dom.arrow.aEnd.y   - sa.end.y)   * t : dom.arrow.aEnd.y
        const lz1 = sa ? sa.end.z   + (dom.arrow.aEnd.z   - sa.end.z)   * t : dom.arrow.aEnd.z
        const d0x = lx0 + (lx1 - lx0) * dom.t0, d0y = ly0 + (ly1 - ly0) * dom.t0, d0z = lz0 + (lz1 - lz0) * dom.t0
        const d1x = lx0 + (lx1 - lx0) * dom.t1, d1y = ly0 + (ly1 - ly0) * dom.t1, d1z = lz0 + (lz1 - lz0) * dom.t1
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cLen = _physDir.length()
        if (cLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cLen))
        else _cylQ.identity()
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cLen, _cylRadiusScale))
        iCurvedHelixCylinders.setMatrixAt(dom.cylIdx, _tMatrix)
      }
      iCurvedHelixCylinders.instanceMatrix.needsUpdate = true
      _fadeCurvedProxy(iCurvedHelixCylinders.material, 1 - t)
      for (const mesh of _curvedCylGroup.children)   _fadeCurvedTube(mesh, t)
      for (const dom of _curvedOvhgCylData) {
        const sa  = straightAxesMap?.get(dom.helixId)
        const lx0 = sa ? sa.start.x + (dom.arrow.aStart.x - sa.start.x) * t : dom.arrow.aStart.x
        const ly0 = sa ? sa.start.y + (dom.arrow.aStart.y - sa.start.y) * t : dom.arrow.aStart.y
        const lz0 = sa ? sa.start.z + (dom.arrow.aStart.z - sa.start.z) * t : dom.arrow.aStart.z
        const lx1 = sa ? sa.end.x   + (dom.arrow.aEnd.x   - sa.end.x)   * t : dom.arrow.aEnd.x
        const ly1 = sa ? sa.end.y   + (dom.arrow.aEnd.y   - sa.end.y)   * t : dom.arrow.aEnd.y
        const lz1 = sa ? sa.end.z   + (dom.arrow.aEnd.z   - sa.end.z)   * t : dom.arrow.aEnd.z
        const d0x = lx0 + (lx1 - lx0) * dom.t0, d0y = ly0 + (ly1 - ly0) * dom.t0, d0z = lz0 + (lz1 - lz0) * dom.t0
        const d1x = lx0 + (lx1 - lx0) * dom.t1, d1y = ly0 + (ly1 - ly0) * dom.t1, d1z = lz0 + (lz1 - lz0) * dom.t1
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cLen = _physDir.length()
        if (cLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cLen))
        else _cylQ.identity()
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cLen, _cylRadiusScale))
        _curvedOvhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
      }
      _markCurvedOvhgCylMatricesDirty()
      _fadeCurvedProxy(iCurvedOverhangCylinders.material, 1 - t)
      _fadeCurvedProxy(iCurvedOverhangFullCylinders.material, 1 - t)
      for (const mesh of _curvedOvhgGroup.children)  _fadeCurvedTube(mesh, t)
    },

    /**
     * Lerp all geometry between two arbitrary world-space position states.
     * Unlike applyDeformLerp, both endpoints are explicit Maps — no reference
     * to nuc.backbone_position or internal straight maps.  Used by the animation
     * player to smoothly transition between pre-baked keyframe geometry states.
     *
     * BakedGeometry shape (both fromBaked and toBaked):
     *   { posMap:  Map<"hid:bp:dir", THREE.Vector3>,
     *     axesMap: Map<helix_id, {start, end}>,
     *     bnMap:   Map<"hid:bp:dir", THREE.Vector3> }
     *
     * @param {object} fromBaked  — geometry state at t=0
     * @param {object} toBaked    — geometry state at t=1
     * @param {number} t          — lerp factor in [0, 1]
     */
    applyPositionLerp(fromBaked, toBaked, t, excludeHelixIds = null, fadeOpts = null) {
      // Baked animation transports fully authoritative endpoint poses.
      if (!fromBaked || !toBaked) return
      validateNativePoseMap(fromBaked.posMap)
      validateNativePoseMap(toBaked.posMap)
      const { posMap: fromPosMap, axesMap: fromAxesMap, bnMap: fromBnMap } = fromBaked
      const { posMap: toPosMap,   axesMap: toAxesMap,   bnMap: toBnMap   } = toBaked

      // Helper: returns true if this helix belongs to an excluded (rigid-body) cluster.
      // Handles both real helix IDs and __ext_ extension helices via _extToRealHelix.
      const _isExcluded = excludeHelixIds
        ? (hid) => {
            if (excludeHelixIds.has(hid)) return true
            if (hid.startsWith('__ext_')) {
              const parent = _extToRealHelix.get(hid.slice('__ext_'.length))
              if (parent && excludeHelixIds.has(parent)) return true
            }
            return false
          }
        : () => false

      // ── Per-element fade for "this is how I made this" reveal ────────────
      // fadeOpts: { revealInStrandIds, revealOutStrandIds, revealInHelixIds, revealOutHelixIds }
      // Returns scale-multiplier in [0, 1]:
      //   1.0 → element exists in BOTH from and to (full visible throughout)
      //     t → element only in to-state ("revealing in" — grows from 0 to 1)
      // 1 - t → element only in from-state ("fading out" — shrinks from 1 to 0)
      // Scale-based fade keeps positions intact; instance just shrinks to a
      // point when invisible. Cheap (no shader / per-instance opacity needed).
      const _strandFade = fadeOpts
        ? (sid) => {
            if (!sid) return 1
            if (fadeOpts.revealInStrandIds?.has(sid))  return t
            if (fadeOpts.revealOutStrandIds?.has(sid)) return 1 - t
            return 1
          }
        : () => 1
      const _helixFade = fadeOpts
        ? (hid) => {
            if (!hid) return 1
            if (fadeOpts.revealInHelixIds?.has(hid))  return t
            if (fadeOpts.revealOutHelixIds?.has(hid)) return 1 - t
            return 1
          }
        : () => 1

      // 1. Backbone beads
      // Position lerp is skipped for helices owned by rigid-body cluster
      // transforms (applyClusterTransform handles those). But the FADE scale
      // must still apply to those beads — otherwise default-cluster designs
      // (where every helix belongs to "Cluster 1") never see the fade.
      //
      // PER-NUCLEOTIDE fade granularity: a nucleotide is "new" iff its
      // (helix_id, bp_index, direction) key isn't in fromPosMap. This catches
      // extension-of-existing-strand cases (continuation extrudes) where the
      // strand_id stays the same but new bps appear — per-strand fade alone
      // would miss those and pop them in at t=0. Per-helix is similarly too
      // coarse: a helix that's extended in bp range stays the same helix_id.
      for (const entry of backboneEntries) {
        const isExcluded = _isExcluded(entry.nuc.helix_id)
        const key = `${entry.nuc.helix_id}:${entry.nuc.bp_index}:${entry.nuc.direction}`
        const fp  = animationNativePosition(fromBaked, entry.nuc, entry._copy ?? 0)
        const tp  = animationNativePosition(toBaked, entry.nuc, entry._copy ?? 0)

        if (!isExcluded) {
          if (fp && tp) {
            entry.pos.lerpVectors(fp, tp, t)
          } else if (tp) {
            entry.pos.copy(tp)
          } else if (fp) {
            entry.pos.copy(fp)
          }
        }
        // Per-nuc fade from posMap presence:
        //   both       → 1   (existed throughout)
        //   to-only    → t   (new in to-state, fade in)
        //   from-only  → 1-t (removed in to-state, fade out)
        let fade
        if (fp && tp)       fade = 1
        else if (tp)        fade = t
        else if (fp)        fade = 1 - t
        else                fade = 0   // defensive — bead exists in scene but neither baked
        fade = fadeOpts?.sweepReveal?.scale(entry.nuc, fade) ?? fade
        if (isExcluded && fade === 1) continue   // applyClusterTransform already set the matrix
        const s = _beadScale * fade
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(s, s, s))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
      }
      iSpheres.instanceMatrix.needsUpdate = true
      iCubes.instanceMatrix.needsUpdate   = true

      // 2. Cones — per-nucleotide fade based on both endpoint nucs' presence
      // in fromPosMap / toPosMap. A cone exists iff both of its endpoint
      // nucleotides exist; if either endpoint is missing in a side, the cone
      // is missing on that side too. For cluster-owned helices,
      // applyClusterTransform already wrote the matrix; we re-write only
      // when fade != 1.
      for (const cone of coneEntries) {
        const isExcluded = _isExcluded(cone.fromNuc.helix_id) || _isExcluded(cone.toNuc.helix_id)
        const fe = _nucToEntry.get(cone.fromNuc)
        const te = _nucToEntry.get(cone.toNuc)
        if (!fe || !te) continue
        const fp_f = animationNativePosition(fromBaked, cone.fromNuc, fe._copy ?? 0)
        const fp_t = animationNativePosition(fromBaked, cone.toNuc, te._copy ?? 0)
        const tp_f = animationNativePosition(toBaked, cone.fromNuc, fe._copy ?? 0)
        const tp_t = animationNativePosition(toBaked, cone.toNuc, te._copy ?? 0)
        const existedBefore = !!(fp_f && fp_t)
        const existsAfter   = !!(tp_f && tp_t)
        let coneFade
        if (existedBefore && existsAfter)       coneFade = 1
        else if (existsAfter)                   coneFade = t
        else if (existedBefore)                 coneFade = 1 - t
        else                                    coneFade = 0
        if (fadeOpts?.sweepReveal) coneFade = Math.min(
          fadeOpts.sweepReveal.scale(cone.fromNuc, coneFade),
          fadeOpts.sweepReveal.scale(cone.toNuc, coneFade))
        if (isExcluded && coneFade === 1) continue   // cluster transform already wrote the matrix

        if (!isExcluded) {
          // Prefer fromPosMap endpoints when both exist (gives a smooth lerp
          // anchor); otherwise use entry.pos which already holds the lerped
          // or copied per-nuc position from the bead pass above.
          if (fp_f && fp_t) {
            _physDir.copy(fp_t).sub(fp_f)
          } else {
            _physDir.copy(te.pos).sub(fe.pos)
          }
          const dist = _physDir.length()
          const h    = Math.max(0.001, dist)
          _physDir.divideScalar(dist || 1)
          cone.quat.setFromUnitVectors(Y_HAT, _physDir)
          cone.coneHeight = h
          cone.midPos.copy(fe.pos).addScaledVector(_physDir, dist * 0.5)
        }
        // For excluded entries, cone.midPos / cone.quat / cone.coneHeight
        // already reflect the cluster-transformed positions from
        // applyClusterTransform; we just override scale to apply the fade.
        _tMatrix.compose(
          cone.midPos, cone.quat,
          _tScale.set(cone.coneRadius * coneFade, cone.coneHeight * coneFade, cone.coneRadius * coneFade),
        )
        iCones.setMatrixAt(cone.id, _tMatrix)
      }
      iCones.instanceMatrix.needsUpdate = true

      // Slab endpoint poses come from the exact same geometry authority as beads.
      for (const slab of slabEntries) {
        const isExcluded = _isExcluded(slab.nuc.helix_id)
        const fp = animationNativePosition(fromBaked, slab.nuc, slab._copy ?? 0)
        const tp = animationNativePosition(toBaked, slab.nuc, slab._copy ?? 0)
        const defaultFade = fp && tp ? 1 : tp ? t : fp ? 1 - t : 0
        const fade = fadeOpts?.sweepReveal?.scale(slab.nuc, defaultFade) ?? defaultFade
        if (isExcluded && fade === 1) continue
        const entry = _nucToEntry.get(slab.nuc)
        if (!entry) continue
        slab.bbPos.copy(entry.pos)
        let center = slab.center
        let quaternion = slab.quat
        if (!isExcluded && (fp || tp)) {
          const from = requireMappedNativePose(fp ?? tp, slab.nuc)
          const to = requireMappedNativePose(tp ?? fp, slab.nuc)
          center = interpolateNativeSlabPose(from, to, entry.pos, t, _slabCenterL, _slabQuatL)
          quaternion = _slabQuatL
        }
        _tMatrix.compose(center, quaternion,
          _tScale.set(slabParams.length * fade, slabParams.width * fade, slabParams.thickness * fade))
        iSlabs.setMatrixAt(slab.id, _tMatrix)
      }
      iSlabs.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors()

      // 4. Axis sticks — lerp from "from" axes (fa) to "to" axes (ta).
      // Per-domain fade: each segment's bp range [bp_lo, bp_hi] is checked
      // against the from/to posMaps for its helix. A segment is "present"
      // on a side iff at least one bp in its range exists in that posMap.
      // This matches the bead/slab/cone treatment and lets a helix carrying
      // both a pre-existing and a freshly-extruded domain fade in only the
      // new domain's axis stick.
      const _bpSetByHelix = (posMap) => {
        const m = new Map()
        if (!posMap) return m
        for (const key of posMap.keys()) {
          const lastColon = key.lastIndexOf(':')
          const midColon  = key.lastIndexOf(':', lastColon - 1)
          if (midColon < 0) continue
          const hid = key.slice(0, midColon)
          const bp  = +key.slice(midColon + 1, lastColon)
          if (fadeOpts?.sweepReveal?.scale({ helix_id: hid, bp_index: bp }) === 0) continue
          let s = m.get(hid)
          if (!s) { s = new Set(); m.set(hid, s) }
          s.add(bp)
        }
        return m
      }
      const _fromBpsByHelix = _bpSetByHelix(fromPosMap)
      const _toBpsByHelix   = _bpSetByHelix(toPosMap)
      const _segCovers = (bpSetByHelix, helixId, bp_lo, bp_hi) => {
        const s = bpSetByHelix.get(helixId)
        if (!s) return false
        for (let bp = bp_lo; bp <= bp_hi; bp++) if (s.has(bp)) return true
        return false
      }
      const _segFadeFor = (helixId, bp_lo, bp_hi) => {
        const before = _segCovers(_fromBpsByHelix, helixId, bp_lo, bp_hi)
        const after  = _segCovers(_toBpsByHelix,   helixId, bp_lo, bp_hi)
        if (before && after) return 1
        if (after)           return t
        if (before)          return 1 - t
        return 0
      }
      // Returns [lo, hi] of the actual covered bp subrange within [bp_lo, bp_hi]
      // on the given side, or null if no bp in that range is populated. Used
      // to shrink the visible axis stick to match where nucleotides actually
      // exist — finer-grained than per-domain when a single domain spans the
      // whole helix and a continuation extrude has populated only a subrange.
      const _coveredBpRange = (bpSet, bp_lo, bp_hi) => {
        if (!bpSet) return null
        let lo = -1, hi = -1
        for (let bp = bp_lo; bp <= bp_hi; bp++) {
          if (bpSet.has(bp)) {
            if (lo < 0) lo = bp
            hi = bp
          }
        }
        return lo < 0 ? null : [lo, hi]
      }
      // Helix-level presence (any bp in any posMap entry for this helix).
      // Used for curved helices, which have a single shaft tube and can't
      // be split per-domain.
      const _helixPresent = (bpSetByHelix, helixId) => bpSetByHelix.has(helixId)
      const _helixFadeFromBps = (helixId) => {
        const before = _helixPresent(_fromBpsByHelix, helixId)
        const after  = _helixPresent(_toBpsByHelix,   helixId)
        if (before && after) return 1
        if (after)           return t
        if (before)          return 1 - t
        return 0
      }

      for (const arrow of axisArrows) {
        const isExcluded = _isExcluded(arrow.helixId)
        if (!isExcluded) {
          const fa = fromAxesMap?.get(arrow.helixId)
          const ta = toAxesMap?.get(arrow.helixId)
          if (!fa && !ta) {
            // Skip position update; segment scale fade still applies below.
          } else if (!fa || !ta) {
            // Helix only in one of the two states — position from whichever
            // side's axis exists; per-segment scale fade below handles
            // grow/shrink.
            const lone = ta || fa
            arrow.aStart.copy(lone.start)
            arrow.aEnd.copy(lone.end)
            if (arrow.straightShaft) {
              const fadeLone = _helixFadeFromBps(arrow.helixId)
              _physDir.copy(lone.end).sub(lone.start)
              const sLen = _physDir.length()
              if (sLen > 0.001) {
                _physDir.divideScalar(sLen)
                arrow.straightShaft.position.set(
                  (lone.start.x + lone.end.x) * 0.5,
                  (lone.start.y + lone.end.y) * 0.5,
                  (lone.start.z + lone.end.z) * 0.5,
                )
                arrow.straightShaft.quaternion.setFromUnitVectors(Y_HAT, _physDir)
                arrow.straightShaft.scale.set(fadeLone, sLen * fadeLone, fadeLone)
              }
            } else {
              if (!arrow.useSegments) _layStraightSegments(arrow, lone.start, lone.end)
            }
          } else {
            const sx0 = fa.start.x + (ta.start.x - fa.start.x) * t
            const sy0 = fa.start.y + (ta.start.y - fa.start.y) * t
            const sz0 = fa.start.z + (ta.start.z - fa.start.z) * t
            const sx1 = fa.end.x   + (ta.end.x   - fa.end.x)   * t
            const sy1 = fa.end.y   + (ta.end.y   - fa.end.y)   * t
            const sz1 = fa.end.z   + (ta.end.z   - fa.end.z)   * t
            arrow.aStart.set(sx0, sy0, sz0)
            arrow.aEnd.set(sx1, sy1, sz1)
            if (arrow.isCurved) {
              const mat = arrow.shaft?.material
              if (mat) { mat.transparent = true; mat.opacity = t }
              if (arrow.straightShaft) {
                _physDir.set(sx1 - sx0, sy1 - sy0, sz1 - sz0)
                const sLen = _physDir.length()
                if (sLen > 0.001) {
                  _physDir.divideScalar(sLen)
                  arrow.straightShaft.position.set(
                    (sx0 + sx1) * 0.5, (sy0 + sy1) * 0.5, (sz0 + sz1) * 0.5,
                  )
                  arrow.straightShaft.quaternion.setFromUnitVectors(Y_HAT, _physDir)
                  arrow.straightShaft.scale.set(1, sLen, 1)
                  arrow.straightShaft.material.transparent = true
                  arrow.straightShaft.material.opacity = 1 - t
                }
              }
            } else {
              _physDir.set(sx0, sy0, sz0)
              _physDir2.set(sx1, sy1, sz1)
              if (!arrow.useSegments) _layStraightSegments(arrow, _physDir, _physDir2)
            }
          }
        }

        // Per-bp-range axis-segment recomputation (straight helices). Each
        // segment is positioned + scaled to span the actual covered bp
        // subrange on each side, with endpoints lerped between sides.
        //
        // SKIPPED for excluded (cluster-owned) helices: applyClusterTransform's
        // slerp already wrote the correct rotated segment positions, and
        // re-running this block would replace them with a linear (chord) lerp
        // of the segment endpoints — visibly diverging from the beads' slerp
        // arc whenever the keyframe transition spans multiple cluster_op
        // entries (FX → FX+2 with two rotations between).
        if (!arrow.isCurved && arrow.segments?.length && !_isExcluded(arrow.helixId)) {
          const fa = fromAxesMap?.get(arrow.helixId)
          const ta = toAxesMap?.get(arrow.helixId)
          const fromBpSet = _fromBpsByHelix.get(arrow.helixId)
          const toBpSet   = _toBpsByHelix.get(arrow.helixId)

          // Helper: project bp [lo, hi+1] onto the axis (start, end). Writes
          // to outStart/outEnd. Uses arrow.bpStart as the bp anchor (assumed
          // common across states; helices don't typically change bp_start).
          const _projectBpRange = (axStart, axEnd, lo, hi, outStart, outEnd) => {
            _physDir.set(axEnd.x - axStart.x, axEnd.y - axStart.y, axEnd.z - axStart.z)
            const aLen = _physDir.length()
            if (aLen < 0.001) { outStart.copy(axStart); outEnd.copy(axStart); return }
            _physDir.divideScalar(aLen)
            const tS = (lo - arrow.bpStart) * BDNA_RISE_PER_BP
            const tE = (hi - arrow.bpStart + 1) * BDNA_RISE_PER_BP
            outStart.copy(axStart).addScaledVector(_physDir, tS)
            outEnd.copy(axStart).addScaledVector(_physDir, tE)
          }

          for (const seg of arrow.segments) {
            const fromRange = _coveredBpRange(fromBpSet, seg.bp_lo, seg.bp_hi)
            const toRange   = _coveredBpRange(toBpSet,   seg.bp_lo, seg.bp_hi)

            if (!fromRange && !toRange) {
              seg.mesh.scale.set(0, 0, 0)
              continue
            }

            // World endpoints of covered subrange on each side (when available).
            let haveFrom = false, haveTo = false
            if (fa && fromRange) {
              const own = segmentAxisEndpoints(fa, seg, fromRange[0], fromRange[1])
              if (own) { _segS_from.set(...own[0]); _segE_from.set(...own[1]); haveFrom = true }
              else if (!fa.segments) {
                _projectBpRange(fa.start, fa.end, fromRange[0], fromRange[1], _segS_from, _segE_from)
                haveFrom = true
              }
            }
            if (ta && toRange) {
              const own = segmentAxisEndpoints(ta, seg, toRange[0], toRange[1])
              if (own) { _segS_to.set(...own[0]); _segE_to.set(...own[1]); haveTo = true }
              else if (!ta.segments) {
                _projectBpRange(ta.start, ta.end, toRange[0], toRange[1], _segS_to, _segE_to)
                haveTo = true
              }
            }

            let segStart, segEnd, fadeXZ
            if (haveFrom && haveTo) {
              _segS.lerpVectors(_segS_from, _segS_to, t)
              _segE.lerpVectors(_segE_from, _segE_to, t)
              segStart = _segS; segEnd = _segE
              fadeXZ = 1
            } else if (haveTo) {
              segStart = _segS_to; segEnd = _segE_to
              fadeXZ = t
            } else if (haveFrom) {
              segStart = _segS_from; segEnd = _segE_from
              fadeXZ = 1 - t
            } else {
              // Coverage exists but no axis on that side — fall back to a
              // pure scale fade using whichever subrange is present, leaving
              // the segment at its current position.
              const f = haveFrom || haveTo ? 1 : 0
              seg.mesh.scale.set(f, f, f)
              continue
            }

            _physDir.set(segEnd.x - segStart.x, segEnd.y - segStart.y, segEnd.z - segStart.z)
            const segLen = _physDir.length()
            if (segLen < 0.001) {
              seg.mesh.scale.set(0, 0, 0)
              continue
            }
            _physDir.divideScalar(segLen)
            seg.mesh.position.set(
              (segStart.x + segEnd.x) * 0.5,
              (segStart.y + segEnd.y) * 0.5,
              (segStart.z + segEnd.z) * 0.5,
            )
            seg.mesh.quaternion.setFromUnitVectors(_AY, _physDir)
            const yScale = segLen / Math.max(0.001, seg.adjLen)
            seg.mesh.scale.set(fadeXZ, yScale * fadeXZ, fadeXZ)
          }
        }
      }

      // 5. Helix shaft cylinders — per-domain fade is more granular than
      // per-helix because a single helix can carry both a scaffold AND a
      // staple domain; an extrude that adds only the scaffold strand should
      // fade in just that domain's cylinder while a pre-existing staple
      // cylinder on the same helix stays solid.
      // For cluster-excluded helices: cluster transform already wrote the
      // matrix, so we only re-write when fade != 1.
      const _writeCylMatrix = (dom, mesh, fade) => {
        const s = dom.arrow.aStart, e = dom.arrow.aEnd
        const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
        const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
        _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
        _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
        const cylLen = _physDir.length()
        if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
        else _cylQ.identity()
        const r = _cylRadiusScale * fade
        _tMatrix.compose(_tPos, _cylQ, _tScale.set(r, cylLen * fade, r))
        mesh.setMatrixAt(dom.cylIdx, _tMatrix)
      }
      const _processCylArr = (arr, meshFor) => {
        let touched = false
        const touchedMeshes = new Set()
        for (const dom of arr) {
          const isExcluded = _isExcluded(dom.helixId)
          // Per-domain fade based on bp range coverage in fromPosMap/toPosMap.
          // Falls back to strand+helix fade only when bp_lo/bp_hi aren't
          // available (legacy code paths).
          const fade = fadeOpts?.sweepReveal?.ranges.has(dom.helixId) && dom.arrow.isCurved ? 0
            : (dom.bp_lo != null && dom.bp_hi != null)
            ? _segFadeFor(dom.helixId, dom.bp_lo, dom.bp_hi)
            : Math.min(_strandFade(dom.strandId), _helixFade(dom.helixId))
          if (isExcluded && fade === 1) continue   // cluster transform already wrote the matrix
          const mesh = typeof meshFor === 'function' ? meshFor(dom) : meshFor
          _writeCylMatrix(dom, mesh, fade)
          touched = true
          touchedMeshes.add(mesh)
        }
        if (touched) for (const mesh of touchedMeshes) mesh.instanceMatrix.needsUpdate = true
      }
      _processCylArr(_domainCylData,       iHelixCylinders)
      _processCylArr(_overhangCylData,     _ovhgCylMesh)
      _processCylArr(_curvedDomainCylData, iCurvedHelixCylinders)
      _processCylArr(_curvedOvhgCylData,   _curvedOvhgCylMesh)
      for (const group of [_curvedCylGroup, _curvedOvhgGroup]) {
        for (const mesh of group.children) {
          const data = mesh.userData
          revealSweepTube(mesh, fadeOpts?.sweepReveal?.ranges.get(data.helixId), data.bp_lo, data.bp_hi)
        }
      }
      for (const arrow of axisArrows) {
        const range = fadeOpts?.sweepReveal?.ranges.get(arrow.helixId)
        if (range && arrow.straightShaft && arrow.isCurved) arrow.straightShaft.scale.set(0, 0, 0)
        revealSweepTube(arrow.shaft, range, arrow.bpStart, arrow.bpStart + arrow.bpLen - 1)
        for (const seg of arrow.segments ?? []) revealSweepTube(seg.tubeMesh, range, seg.bp_lo, seg.bp_hi)
      }
    },

    /**
     * Return cross-helix backbone connections at their current world positions.
     * Used by unfold_view.js to build arc overlays for the 3D view.
     */
    getCrossHelixConnections() {
      return crossHelixInventory(design, coneEntries, _keyToEntry, stapleColorMap)
    },

    /** Returns the raw axisArrows array for debug hit-testing. */
    getAxisArrows() { return axisArrows },

    /** Show or hide all axis sticks (per-domain segments + curved tube shaft). Persists across LOD changes.
     *
     *  When making visible, re-applies the current shaft mode (`_currentShaftMode`)
     *  rather than flipping every mesh to visible. In straight view, restore
     *  straightShaft-only visibility without showing both the
     *  deformed curve and the straight chord for single-segment curved helices. */
    setAxisArrowsVisible(visible) {
      _axisArrowsVisible = visible
      if (!visible) {
        // Hide every axis mesh wholesale.
        for (const arrow of axisArrows) {
          if (arrow.shaft) arrow.shaft.visible = false
          if (arrow.straightShaft) arrow.straightShaft.visible = false
          for (const seg of arrow.segments ?? []) {
            if (seg.mesh)     seg.mesh.visible     = false
            if (seg.tubeMesh) seg.tubeMesh.visible = false
          }
        }
      } else {
        _applyShaftModeVisibility(_currentShaftMode)
      }
    },

    /**
     * Given a __ext_* synthetic helix ID, return its parent real helix ID.
     * Used by the display-frame extension layout to check cluster membership
     * for extension-arc endpoints.
     * Returns null for non-extension helix IDs.
     */
    getExtParentHelixId(extHelixId) {
      if (!extHelixId?.startsWith('__ext_')) return null
      return _extToRealHelix.get(extHelixId.slice('__ext_'.length)) ?? null
    },

    /**
     * Snapshot current rendered positions for the given cluster helices.
     * Must be called once at gizmo attach time, before any drag begins.
     * applyClusterTransform uses these snapshots as the base for incremental transforms,
     * avoiding double-application of already-baked cluster transforms.
     *
     * @param {string[]} helixIds
     */
    captureClusterBase(helixIds, domainIds = null, append = false, { forceAxes = false } = {}) {
      const helixSet = new Set(helixIds)
      const baseKeys = domainIds?.[0]?.bp_index != null ? new Set(domainIds.map(clusterBaseKey)) : null
      const inSelection = n => baseKeys ? baseKeys.has(clusterBaseKey(n)) : (!domainKeySet || domainKeySet.has(`${n.strand_id}:${n.domain_index}`))
      const domainKeySet = domainIds?.length
        ? new Set(domainIds.map(d => `${d.strand_id}:${d.domain_index}`))
        : null
      if (!append) {
        _cbEntries.clear()
        _cbSlabs.clear()
        _cbArrows.clear()
        _cbExtEntries.clear()
        _cbFluoEntries.clear()
        _cbOvhgCyls.clear()
        _cbSegments.clear()
      }
      for (const entry of backboneEntries) {
        if (!helixSet.has(entry.nuc.helix_id)) continue
        if (!inSelection(entry.nuc)) continue
        const key = `${entry.nuc.helix_id}:${entry.nuc.bp_index}:${entry.nuc.direction}`
        _cbEntries.set(entry.nuc, entry.pos.clone())
      }
      for (const slab of slabEntries) {
        if (!slabInCluster(slab.nuc, helixSet, inSelection, _extToRealHelix, _extToTerminalDomainKey, domainKeySet, baseKeys, forceAxes)) continue
        // Snapshot the ACTUAL rendered center. Re-solving it later from
        // nuc.base_position is invalid during a Plan-B preview because those
        // authoritative arrays intentionally remain unchanged until Apply.
        slab.instMesh.getMatrixAt(slab.id, _tMatrix)
        const renderedCenter = new THREE.Vector3().setFromMatrixPosition(_tMatrix)
        _cbSlabs.set(slab.nuc, {
          center: renderedCenter,
          bnDir: slab.bnDir.clone(),
          quat: slab.quat.clone(),
          basePos: slab.nuc.base_position
            ? new THREE.Vector3(...slab.nuc.base_position)
            : null,
          axisTangent: slab.nuc.axis_tangent
            ? new THREE.Vector3(...slab.nuc.axis_tangent)
            : null,
        })
      }
      // Helix-level axis snapshot (aStart/aEnd + curved-tube transforms). aStart/aEnd
      // are still consumed by overhang half-cylinder math; for partial-coverage clusters
      // they remain anchored to the build-time positions because no domainKeySet match
      // can identify "the helix's overall extent".
      if (!domainKeySet || forceAxes) {
        for (const arrow of axisArrows) {
          if (!helixSet.has(arrow.helixId)) continue
          _cbArrows.set(arrow.helixId, {
            aStart:    arrow.aStart.clone(),
            aEnd:      arrow.aEnd.clone(),
            shaftPos:  arrow.isCurved && arrow.shaft  ? arrow.shaft.position.clone()   : null,
            shaftQuat: arrow.isCurved && arrow.shaft  ? arrow.shaft.quaternion.clone()  : null,
            ssPos:     arrow.isCurved && arrow.straightShaft ? arrow.straightShaft.position.clone()   : null,
            ssQuat:    arrow.isCurved && arrow.straightShaft ? arrow.straightShaft.quaternion.clone()  : null,
          })
        }
      }
      // Extension and fluorophore beads are anchored at one strand terminus,
      // so we can snapshot/transform them per-extension regardless of whether
      // the cluster covers the whole helix or just one of its domains.
      // Sub-cluster mode: only snapshot if the extension's terminal domain
      // (5' → first domain, 3' → last domain) is in the moved set.
      const _extInScope = (nuc) => {
        const parentHelix = _extToRealHelix.get(nuc.extension_id)
        if (!parentHelix || !helixSet.has(parentHelix)) return false
        if (!domainKeySet || forceAxes) return true
        const termKey = _extToTerminalDomainKey.get(nuc.extension_id)
        return termKey != null && domainKeySet.has(termKey)
      }
      for (const entry of backboneEntries) {
        if (!entry.nuc.helix_id.startsWith('__ext_')) continue
        if (!_extInScope(entry.nuc)) continue
        _cbExtEntries.set(`${entry.nuc.helix_id}:${entry.nuc.bp_index}`, entry.pos.clone())
      }
      for (const entry of fluoroEntries) {
        if (!_extInScope(entry.nuc)) continue
        _cbFluoEntries.set(`${entry.nuc.helix_id}:${entry.nuc.bp_index}`, entry.pos.clone())
      }
      // Snapshot overhang cylinder world-space endpoints (shared-stub overhangs only).
      for (const dom of _overhangCylData) {
        if (!dom.wsStart) continue
        if (!helixSet.has(dom.helixId)) continue
        if (domainKeySet && !domainKeySet.has(`${dom.strandId}:${dom.domainIndex}`)) continue
        _cbOvhgCyls.set(dom, { wsStart: dom.wsStart.clone(), wsEnd: dom.wsEnd.clone() })
      }
      // Snapshot per-domain axis segments. Domain filter is enforced per segment so
      // a partial-coverage cluster only captures (and later transforms) segments that
      // belong to it; segments outside the cluster remain anchored to their build-time
      // world-space positions.
      for (const arrow of axisArrows) {
        if (!helixSet.has(arrow.helixId)) continue
        for (const seg of arrow.segments) {
          if (baseKeys) {
            let covered = true
            for (let bp = seg.bp_lo; bp <= seg.bp_hi; bp++) for (const direction of ['FORWARD', 'REVERSE']) {
              if (!baseKeys.has(`${arrow.helixId}:${bp}:${direction}`)) covered = false
            }
            if (!covered) continue
          } else if (domainKeySet) {
            const inScope = seg.domainIds.some(
              d => domainKeySet.has(`${d.strand_id}:${d.domain_index}`))
            if (!inScope) continue
          }
          _cbSegments.set(seg, {
            wsStart: seg.wsStart.clone(),
            wsEnd: seg.wsEnd.clone(),
            tubePos: seg.tubeMesh?.position.clone() ?? null,
            tubeQuat: seg.tubeMesh?.quaternion.clone() ?? null,
          })
        }
      }
    },

    /**
     * Apply an incremental cluster transform directly to Three.js instance matrices.
     * Called on every gizmo drag event for zero-latency preview.
     *
     * Formula: pos' = R_incr*(base − center) + dummyPos
     * where base = position at captureClusterBase() time, center = dummy position at
     * attach time, dummyPos = current dummy position, R_incr = rotation since attach.
     *
     * This correctly handles re-activation after previous drags because backbone_position
     * in currentGeometry already has the old transform baked in; using the snapshot base
     * instead means the incremental formula never double-applies a prior transform.
     *
     * @param {string[]}         helixIds
     * @param {THREE.Vector3}    centerVec    dummy position at attach time
     * @param {THREE.Vector3}    dummyPosVec  current dummy position
     * @param {THREE.Quaternion} incrRotQuat  R_incr = current_quat * start_quat.invert()
     */
    applyClusterTransform(helixIds, centerVec, dummyPosVec, incrRotQuat, domainIds = null, { forceAxes = false } = {}) {
      // DELETE PENDING REVIEW (non-authoritative geometry): live drag mutates
      // renderer-local poses before the backend emits authoritative coordinates.
      const helixSet = new Set(helixIds)
      const baseKeys = domainIds?.[0]?.bp_index != null ? new Set(domainIds.map(clusterBaseKey)) : null
      const inSelection = n => baseKeys ? baseKeys.has(clusterBaseKey(n)) : (!domainKeySet || domainKeySet.has(`${n.strand_id}:${n.domain_index}`))
      const domainKeySet = domainIds?.length
        ? new Set(domainIds.map(d => `${d.strand_id}:${d.domain_index}`))
        : null

      // 1. Backbone beads — incremental transform from snapshot base
      for (const entry of backboneEntries) {
        if (!helixSet.has(entry.nuc.helix_id)) continue
        if (!inSelection(entry.nuc)) continue
        const key  = `${entry.nuc.helix_id}:${entry.nuc.bp_index}:${entry.nuc.direction}`
        const base = _cbEntries.get(entry.nuc)
        if (!base) continue
        _clusterV.copy(base).sub(centerVec).applyQuaternion(incrRotQuat)
        entry.pos.set(_clusterV.x + dummyPosVec.x, _clusterV.y + dummyPosVec.y, _clusterV.z + dummyPosVec.z)
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
      }

      // 1b. Extension beads — must be updated before cone recompute so that
      //     cones connecting real terminal nucs to __ext_ beads are correct.
      //     Sub-cluster mode: an extension moves when its terminal domain
      //     (5' → first domain, 3' → last domain on its parent strand) is in
      //     the moved domain set. captureClusterBase already filtered the
      //     snapshot to those extensions, so the `_cbExtEntries.get` /
      //     `_cbFluoEntries.get` lookups double as the in-scope check here.
      let fluoroTouched = false
      for (const entry of backboneEntries) {
        const nuc = entry.nuc
        if (!nuc.helix_id.startsWith('__ext_')) continue
        const parentHelix = _extToRealHelix.get(nuc.extension_id)
        if (!parentHelix || !helixSet.has(parentHelix)) continue
        const base = _cbExtEntries.get(`${nuc.helix_id}:${nuc.bp_index}`)
        if (!base) continue   // not in the captured-base set → skipped by sub-cluster filter
        _clusterV.copy(base).sub(centerVec).applyQuaternion(incrRotQuat)
        entry.pos.set(_clusterV.x + dummyPosVec.x, _clusterV.y + dummyPosVec.y, _clusterV.z + dummyPosVec.z)
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
      }
      for (const entry of fluoroEntries) {
        const nuc = entry.nuc
        const parentHelix = _extToRealHelix.get(nuc.extension_id)
        if (!parentHelix || !helixSet.has(parentHelix)) continue
        const base = _cbFluoEntries.get(`${nuc.helix_id}:${nuc.bp_index}`)
        if (!base) continue
        _clusterV.copy(base).sub(centerVec).applyQuaternion(incrRotQuat)
        entry.pos.set(_clusterV.x + dummyPosVec.x, _clusterV.y + dummyPosVec.y, _clusterV.z + dummyPosVec.z)
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(1, 1, 1))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
        fluoroTouched = true
      }
      if (fluoroTouched) iFluoros.instanceMatrix.needsUpdate = true

      iSpheres.instanceMatrix.needsUpdate = true
      iCubes.instanceMatrix.needsUpdate   = true

      // 2. Cones — update edges touching this body (including cross-cluster edges,
      //    including real→__ext_ and intra-__ext_ cones).
      const movedHelix = n => helixSet.has(n.helix_id) || helixSet.has(_extToRealHelix.get(n.extension_id))
      for (const cone of coneEntries) {
        if (!movedHelix(cone.fromNuc) && !movedHelix(cone.toNuc)) continue
        const fe = _nucToEntry.get(cone.fromNuc)
        const te = _nucToEntry.get(cone.toNuc)
        if (!fe || !te) continue
        _physDir.copy(te.pos).sub(fe.pos)
        const dist = _physDir.length()
        const h    = Math.max(0.001, dist)
        _physDir.divideScalar(dist || 1)
        cone.midPos.copy(fe.pos).addScaledVector(_physDir, dist * 0.5)
        cone.quat.setFromUnitVectors(Y_HAT, _physDir)
        cone.coneHeight = h
        _tMatrix.compose(cone.midPos, cone.quat, _tScale.set(cone.coneRadius, h, cone.coneRadius))
        iCones.setMatrixAt(cone.id, _tMatrix)
      }
      iCones.instanceMatrix.needsUpdate = true

      // 3. Slabs — rigidly transform the rendered center and frame. Deriving
      //    the center from nuc.base_position here leaves slabs behind because
      //    currentGeometry is deliberately not mutated during preview.
      const movedSlabs = []
      for (const slab of slabEntries) {
        if (!slabInCluster(slab.nuc, helixSet, inSelection, _extToRealHelix, _extToTerminalDomainKey, domainKeySet, baseKeys, forceAxes)) continue
        const entry    = _nucToEntry.get(slab.nuc)
        const baseData = _cbSlabs.get(slab.nuc)
        if (!entry || !baseData) continue
        movedSlabs.push(slab)
        slab.bbPos.copy(entry.pos)
        _clusterV.copy(baseData.bnDir).applyQuaternion(incrRotQuat)
        _clusterQ.multiplyQuaternions(incrRotQuat, baseData.quat)
        // Write back so captureClusterBase sees the current rendered orientation on the
        // next animation, not the stale original-geometry values (same reason
        // arrow.aStart/aEnd are written back in step 4).
        slab.bnDir.copy(_clusterV)
        slab.quat.copy(_clusterQ)
        _clusterV.copy(baseData.center).sub(centerVec).applyQuaternion(incrRotQuat)
        slab.center.set(
          _clusterV.x + dummyPosVec.x,
          _clusterV.y + dummyPosVec.y,
          _clusterV.z + dummyPosVec.z,
        )
        if (baseData.basePos) {
          if (!slab.liveBasePos) slab.liveBasePos = new THREE.Vector3()
          _clusterV.copy(baseData.basePos).sub(centerVec).applyQuaternion(incrRotQuat)
          slab.liveBasePos.set(
            _clusterV.x + dummyPosVec.x,
            _clusterV.y + dummyPosVec.y,
            _clusterV.z + dummyPosVec.z,
          )
        }
        if (baseData.axisTangent) {
          if (!slab.liveAxisTangent) slab.liveAxisTangent = new THREE.Vector3()
          slab.liveAxisTangent.copy(baseData.axisTangent).applyQuaternion(incrRotQuat)
        }
        _tMatrix.compose(slab.center, _clusterQ,
          _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
        iSlabs.setMatrixAt(slab.id, _tMatrix)
      }
      iSlabs.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors(movedSlabs)

      // 4. Helix-level axis aStart/aEnd + curved tube transform.
      //    Partial-coverage clusters skip this (only individual segments move; aStart/aEnd
      //    can't represent the helix's overall extent under partial movement).
      if (!domainKeySet || forceAxes) for (const arrow of axisArrows) {
        if (!helixSet.has(arrow.helixId)) continue
        const baseData = _cbArrows.get(arrow.helixId)
        if (!baseData) continue
        _clusterV.copy(baseData.aStart).sub(centerVec).applyQuaternion(incrRotQuat)
        const sx0 = _clusterV.x + dummyPosVec.x, sy0 = _clusterV.y + dummyPosVec.y, sz0 = _clusterV.z + dummyPosVec.z
        _clusterV.copy(baseData.aEnd).sub(centerVec).applyQuaternion(incrRotQuat)
        const sx1 = _clusterV.x + dummyPosVec.x, sy1 = _clusterV.y + dummyPosVec.y, sz1 = _clusterV.z + dummyPosVec.z
        arrow.aStart.set(sx0, sy0, sz0)
        arrow.aEnd.set(sx1, sy1, sz1)

        if (arrow.isCurved) {
          // Rigidly transform the TubeGeometry shaft mesh + straight placeholder.
          if (arrow.shaft && baseData.shaftPos !== null) {
            _clusterV.copy(baseData.shaftPos).sub(centerVec).applyQuaternion(incrRotQuat)
            arrow.shaft.position.set(_clusterV.x + dummyPosVec.x, _clusterV.y + dummyPosVec.y, _clusterV.z + dummyPosVec.z)
            _clusterQ.multiplyQuaternions(incrRotQuat, baseData.shaftQuat)
            arrow.shaft.quaternion.copy(_clusterQ)
          }
          if (arrow.straightShaft && baseData.ssPos !== null) {
            _clusterV.copy(baseData.ssPos).sub(centerVec).applyQuaternion(incrRotQuat)
            arrow.straightShaft.position.set(_clusterV.x + dummyPosVec.x, _clusterV.y + dummyPosVec.y, _clusterV.z + dummyPosVec.z)
            _clusterQ.multiplyQuaternions(incrRotQuat, baseData.ssQuat)
            arrow.straightShaft.quaternion.copy(_clusterQ)
          }
        }
      }

      // 5. Overhang half-cylinders.
      //    Entries with wsStart use world-space snapshot/rotate (per-domain shared-stub fix).
      //    Entries without wsStart fall back to arrow.aStart/aEnd (extrude overhangs, forceAxes).
      {
        let anyOvhg = false
        for (const dom of _overhangCylData) {
          if (!helixSet.has(dom.helixId)) continue
          let d0x, d0y, d0z, d1x, d1y, d1z
          if (dom.wsStart) {
            const snap = _cbOvhgCyls.get(dom)
            if (!snap) continue
            if (domainKeySet && !domainKeySet.has(`${dom.strandId}:${dom.domainIndex}`)) continue
            const ns = _clusterV.copy(snap.wsStart).sub(centerVec).applyQuaternion(incrRotQuat)
            d0x = ns.x + dummyPosVec.x; d0y = ns.y + dummyPosVec.y; d0z = ns.z + dummyPosVec.z
            dom.wsStart.set(d0x, d0y, d0z)
            const ne = _clusterV.copy(snap.wsEnd).sub(centerVec).applyQuaternion(incrRotQuat)
            d1x = ne.x + dummyPosVec.x; d1y = ne.y + dummyPosVec.y; d1z = ne.z + dummyPosVec.z
            dom.wsEnd.set(d1x, d1y, d1z)
          } else {
            if (domainKeySet && !forceAxes) continue
            const s = dom.arrow.aStart, e = dom.arrow.aEnd
            d0x = s.x + (e.x - s.x) * dom.t0; d0y = s.y + (e.y - s.y) * dom.t0; d0z = s.z + (e.z - s.z) * dom.t0
            d1x = s.x + (e.x - s.x) * dom.t1; d1y = s.y + (e.y - s.y) * dom.t1; d1z = s.z + (e.z - s.z) * dom.t1
          }
          _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
          _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
          const cylLen = _physDir.length()
          if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
          else _cylQ.identity()
          _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
          _ovhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
          anyOvhg = true
        }
        if (anyOvhg) _markOvhgCylMatricesDirty()

        // 5b. Curved-helix proxy cylinders — same formula as overhang cylinders above.
        let anyCurved = false
        for (const dom of _curvedDomainCylData) {
          if (!helixSet.has(dom.helixId)) continue
          const s = dom.arrow.aStart, e = dom.arrow.aEnd
          const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
          const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
          _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
          _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
          const cylLen = _physDir.length()
          if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
          else _cylQ.identity()
          _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
          iCurvedHelixCylinders.setMatrixAt(dom.cylIdx, _tMatrix)
          anyCurved = true
        }
        for (const dom of _curvedOvhgCylData) {
          if (!helixSet.has(dom.helixId)) continue
          const s = dom.arrow.aStart, e = dom.arrow.aEnd
          const d0x = s.x + (e.x - s.x) * dom.t0, d0y = s.y + (e.y - s.y) * dom.t0, d0z = s.z + (e.z - s.z) * dom.t0
          const d1x = s.x + (e.x - s.x) * dom.t1, d1y = s.y + (e.y - s.y) * dom.t1, d1z = s.z + (e.z - s.z) * dom.t1
          _tPos.set((d0x + d1x) * 0.5, (d0y + d1y) * 0.5, (d0z + d1z) * 0.5)
          _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
          const cylLen = _physDir.length()
          if (cylLen > 0.001) _cylQ.setFromUnitVectors(Y_HAT, _physDir.divideScalar(cylLen))
          else _cylQ.identity()
          _tMatrix.compose(_tPos, _cylQ, _tScale.set(_cylRadiusScale, cylLen, _cylRadiusScale))
          _curvedOvhgCylMesh(dom).setMatrixAt(dom.cylIdx, _tMatrix)
          anyCurved = true
        }
        if (anyCurved) {
          iCurvedHelixCylinders.instanceMatrix.needsUpdate   = true
          _markCurvedOvhgCylMatricesDirty()
        }

        // 5c. Per-domain axis segments (world-space cylinders, straight helices).
        //     Each segment moves independently based on its (strandId:domainIndex) match.
        for (const arrow of axisArrows) {
          if (!helixSet.has(arrow.helixId)) continue
          for (const seg of arrow.segments) {
            const snap = _cbSegments.get(seg)
            if (!snap) continue
            const ns = _clusterV.copy(snap.wsStart).sub(centerVec).applyQuaternion(incrRotQuat)
            const d0x = ns.x + dummyPosVec.x, d0y = ns.y + dummyPosVec.y, d0z = ns.z + dummyPosVec.z
            seg.wsStart.set(d0x, d0y, d0z)
            const ne = _clusterV.copy(snap.wsEnd).sub(centerVec).applyQuaternion(incrRotQuat)
            const d1x = ne.x + dummyPosVec.x, d1y = ne.y + dummyPosVec.y, d1z = ne.z + dummyPosVec.z
            seg.wsEnd.set(d1x, d1y, d1z)
            _physDir.set(d1x - d0x, d1y - d0y, d1z - d0z)
            const segLen = _physDir.length()
            if (segLen > 0.001) {
              seg.mesh.position.copy(_clusterV.set(d0x, d0y, d0z).addScaledVector(_physDir, seg.adjLen * 0.5 / segLen))
              seg.mesh.quaternion.setFromUnitVectors(_AY, _physDir.divideScalar(segLen))
            }
            if (seg.tubeMesh && snap.tubePos && snap.tubeQuat) {
              _clusterV.copy(snap.tubePos).sub(centerVec).applyQuaternion(incrRotQuat)
              seg.tubeMesh.position.copy(_clusterV).add(dummyPosVec)
              seg.tubeMesh.quaternion.multiplyQuaternions(incrRotQuat, snap.tubeQuat)
            }
          }
        }
      }
    },

    /**
     * Sync the in-memory geometry data (entry.nuc fields) to match the
     * currently rendered positions for the given helices. Used by Plan B's
     * cluster-transform commit path: after the gizmo's live drag has set
     * entry.pos / slab.bnDir to the new cluster-transformed values, we
     * reconcile nuc.backbone_position and nuc.base_normal so the store's
     * currentGeometry array stays consistent (entry.nuc is a shared
     * reference into currentGeometry items, so mutating it propagates).
     *
     * Without this sync, downstream consumers that read currentGeometry
     * (mrDNA relax / atomistic / surface mesh / save-to-disk / undo
     * round-trip) would see stale pre-cluster-transform positions even
     * though the on-screen visuals are correct.
     *
     * Note: nuc.base_position and nuc.axis_tangent are not updated here. Slab placement
     * uses base_position for the paired plane, backbone_position for bead contact, and
     * axis_tangent/base_normal for its frame. Consumers needing a fully authoritative
     * post-transform frame must trigger a fresh GET /design/geometry.
     */
    commitClusterPositions(helixIds) {
      const helixSet = new Set(helixIds)
      // Extensions (sequence beads on __ext_* helices and fluorophore beads)
      // inherit their parent helix's cluster transform — applyClusterTransform
      // step 1b moves them in lockstep with the parent. Sync their nuc data
      // so cross-helix arcs (rendered from nuc.backbone_position via
      // getCrossHelixConnections) and downstream consumers see post-transform
      // positions; otherwise the bead and the arc disagree.
      const _extParentInSet = (extId) => {
        const parent = _extToRealHelix.get(extId)
        return parent != null && helixSet.has(parent)
      }
      for (const entry of backboneEntries) {
        const hid = entry.nuc.helix_id
        const aff = hid.startsWith('__ext_')
          ? _extParentInSet(entry.nuc.extension_id)
          : helixSet.has(hid)
        if (!aff) continue
        if (!entry.nuc.backbone_position) continue
        entry.nuc.backbone_position[0] = entry.pos.x
        entry.nuc.backbone_position[1] = entry.pos.y
        entry.nuc.backbone_position[2] = entry.pos.z
      }
      for (const entry of fluoroEntries) {
        if (!_extParentInSet(entry.nuc.extension_id)) continue
        if (!entry.nuc.backbone_position) continue
        entry.nuc.backbone_position[0] = entry.pos.x
        entry.nuc.backbone_position[1] = entry.pos.y
        entry.nuc.backbone_position[2] = entry.pos.z
      }
      for (const slab of slabEntries) {
        if (!(slab.nuc.extension_id ? _extParentInSet(slab.nuc.extension_id) : helixSet.has(slab.nuc.helix_id))) continue
        slab.nuc.slab_position = slab.center.toArray()
        slab.nuc.slab_quaternion = slab.quat.toArray()
        if (slab.nuc.base_normal) {
          slab.nuc.base_normal[0] = slab.bnDir.x
          slab.nuc.base_normal[1] = slab.bnDir.y
          slab.nuc.base_normal[2] = slab.bnDir.z
        }
        if (slab.liveBasePos && slab.nuc.base_position) {
          slab.nuc.base_position[0] = slab.liveBasePos.x
          slab.nuc.base_position[1] = slab.liveBasePos.y
          slab.nuc.base_position[2] = slab.liveBasePos.z
        }
        if (slab.liveAxisTangent && slab.nuc.axis_tangent) {
          slab.nuc.axis_tangent[0] = slab.liveAxisTangent.x
          slab.nuc.axis_tangent[1] = slab.liveAxisTangent.y
          slab.nuc.axis_tangent[2] = slab.liveAxisTangent.z
        }
      }
    },

    /**
     * Patch in-place the rendered positions of ds-linker bridge nucs.
     *
     * Called after a cluster commit (Plan B): the backend's
     * /design/refresh-bridges endpoint re-emits bridge nucs from the live OH
     * anchor positions and returns the updated dicts. We locate the matching
     * `backboneEntries` entry for each by `(helix_id, bp_index, direction)`,
     * mutate `entry.nuc.{backbone_position, base_position, base_normal,
     * axis_tangent}` (the shared reference into `currentGeometry`), update
     * `entry.pos`, and re-write the bead matrix. We then recompute slabs and
     * cones whose endpoints touch any updated bridge nuc — they need to track
     * the new positions/orientations so the bridge looks coherent.
     *
     * @param {Array<{helix_id: string, bp_index: number, direction: string,
     *                backbone_position: number[], base_position?: number[],
     *                base_normal?: number[], axis_tangent?: number[]}>} bridgeNucs
     */
    applyBridgeNucsUpdate(bridgeNucs) {
      if (!bridgeNucs?.length) return
      for (const nuc of bridgeNucs) validateNativePlacement(nuc)
      const updateByKey = new Map()
      for (const u of bridgeNucs) {
        updateByKey.set(`${u.helix_id}:${u.bp_index}:${u.direction}`, u)
      }

      const updatedNucs = new Set()
      for (const entry of backboneEntries) {
        const n = entry.nuc
        const key = `${n.helix_id}:${n.bp_index}:${n.direction}`
        const u = updateByKey.get(key)
        if (!u) continue
        replaceNativePlacement(n, u)
        entry.pos.fromArray(u.backbone_position)
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
        updatedNucs.add(n)
      }
      if (!updatedNucs.size) return

      iSpheres.instanceMatrix.needsUpdate = true
      iCubes.instanceMatrix.needsUpdate   = true

      // Cones — recompute any cone with an updated endpoint (handles
      // bridge↔bridge intra-strand cones AND the bridge↔OH cross-helix cone
      // at each side). Cross-helix cones keep their radius-0 invisibility.
      let conesUpdated = false
      for (const cone of coneEntries) {
        if (!updatedNucs.has(cone.fromNuc) && !updatedNucs.has(cone.toNuc)) continue
        const fe = _nucToEntry.get(cone.fromNuc)
        const te = _nucToEntry.get(cone.toNuc)
        if (!fe || !te) continue
        _physDir.copy(te.pos).sub(fe.pos)
        const dist = _physDir.length()
        const h    = Math.max(0.001, dist)
        _physDir.divideScalar(dist || 1)
        cone.midPos.copy(fe.pos).addScaledVector(_physDir, dist * 0.5)
        cone.quat.setFromUnitVectors(Y_HAT, _physDir)
        cone.coneHeight = h
        const r = cone.isCrossHelix ? 0 : cone.coneRadius
        _tMatrix.compose(cone.midPos, cone.quat, _tScale.set(r, h, r))
        iCones.setMatrixAt(cone.id, _tMatrix)
        conesUpdated = true
      }
      if (conesUpdated) iCones.instanceMatrix.needsUpdate = true

      // Slabs — recompute any slab whose nuc was updated, using the fresh
      // base_normal / axis_tangent / backbone_position from the response.
      let slabsUpdated = false
      for (const slab of slabEntries) {
        if (!updatedNucs.has(slab.nuc)) continue
        const center = _refreshAuthoritativeSlab(slab)
        _tMatrix.compose(center, slab.quat, _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
        iSlabs.setMatrixAt(slab.id, _tMatrix)
        slabsUpdated = true
      }
      if (slabsUpdated) iSlabs.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors()
    },

    /**
     * Patch positions in place for an arbitrary set of helices. Used by the
     * `positions_only` diff path on seek / undo / redo: backend ships a
     * compact ``positions_by_helix`` payload (parallel arrays per helix &
     * direction) and this method walks the renderer state and updates
     * matrices without a full scene rebuild.
     *
     * @param {Object<string, Object<string, {bp:number[], bb:number[][],
     *                                         bs?:number[][], bn?:number[][],
     *                                         at?:number[][]}>>} positionsByHelix
     *   Per-helix, per-direction parallel arrays. ``bp`` is the bp_index
     *   list; ``bb`` / ``bs`` / ``bn`` / ``at`` are per-bp [x,y,z] arrays
     *   for backbone_position / base_position / base_normal / axis_tangent.
     * @param {Array<{helix_id, start, end, samples?, ovhg_axes?, segments?}>} helixAxes
     *   Updated per-helix axis endpoints; needed so axis cylinders track the
     *   new positions. Curved tubes' geometry is NOT rebuilt — the
     *   `_topology_unchanged` precondition guarantees no helix flipped
     *   between straight and curved, so existing tube shapes stay valid.
     */
    applyPositionsUpdate(positionsByHelix, helixAxes = null) {
      // ── 1. Build (helix:bp:dir) → position lookup ──────────────────────────
      const updateByKey = positionUpdateLookup(positionsByHelix)
      const affected = new Set(Object.keys(positionsByHelix))
      const copyByNuc = new Map()
      const seen = new Map()
      for (const n of geometry) {
        if (!affected.has(n.helix_id)) continue
        const key = `${n.helix_id}:${n.bp_index}:${n.direction}`
        const copy = seen.get(key) ?? 0
        seen.set(key, copy + 1)
        copyByNuc.set(n, copy)
      }

      // ── 2. Update bead matrices (backbone + fluoro) ────────────────────────
      // entry.nuc was already mutated in client._syncPositionsOnlyDiff so the
      // nuc fields are fresh; here we copy positions into entry.pos and write
      // matrices. We track which nucs were touched so cones / slabs only
      // recompute for the affected ones.
      const updatedNucs = new Set()
      for (const entry of backboneEntries) {
        const n = entry.nuc
        if (!affected.has(n.helix_id)) continue
        const u = updateByKey.get(`${n.helix_id}:${n.bp_index}:${n.direction}:${copyByNuc.get(n) ?? 0}`)
        if (!u) continue
        replaceNativePlacement(n, u)
        syncPatchedBeadPosition(entry, u.backbone_position)
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
        updatedNucs.add(n)
      }
      for (const entry of fluoroEntries) {
        const n = entry.nuc
        if (!affected.has(n.helix_id)) continue
        const u = updateByKey.get(`${n.helix_id}:${n.bp_index}:${n.direction}:${copyByNuc.get(n) ?? 0}`)
        if (!u) continue
        replaceNativePlacement(n, u)
        syncPatchedBeadPosition(entry, u.backbone_position)
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(1, 1, 1))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
        updatedNucs.add(n)
      }
      iSpheres.instanceMatrix.needsUpdate = true
      iCubes.instanceMatrix.needsUpdate   = true
      iFluoros.instanceMatrix.needsUpdate = true

      // ── 3. Recompute cones whose endpoints moved ───────────────────────────
      let conesUpdated = false
      for (const cone of coneEntries) {
        if (!updatedNucs.has(cone.fromNuc) && !updatedNucs.has(cone.toNuc)) continue
        const fe = _nucToEntry.get(cone.fromNuc) ?? _fluoroNucToEntry.get(cone.fromNuc)
        const te = _nucToEntry.get(cone.toNuc)   ?? _fluoroNucToEntry.get(cone.toNuc)
        if (!fe || !te) continue
        _physDir.copy(te.pos).sub(fe.pos)
        const dist = _physDir.length()
        const h    = Math.max(0.001, dist)
        _physDir.divideScalar(dist || 1)
        cone.midPos.copy(fe.pos).addScaledVector(_physDir, dist * 0.5)
        cone.quat.setFromUnitVectors(Y_HAT, _physDir)
        cone.coneHeight = h
        const r = cone.isCrossHelix ? 0 : cone.coneRadius
        _tMatrix.compose(cone.midPos, cone.quat, _tScale.set(r, h, r))
        iCones.setMatrixAt(cone.id, _tMatrix)
        conesUpdated = true
      }
      if (conesUpdated) iCones.instanceMatrix.needsUpdate = true

      // ── 4. Recompute slabs for moved nucs ──────────────────────────────────
      let slabsUpdated = false
      for (const slab of slabEntries) {
        if (!updatedNucs.has(slab.nuc)) continue
        const center = _refreshAuthoritativeSlab(slab)
        _tMatrix.compose(center, slab.quat, _tScale.set(slabParams.length, slabParams.width, slabParams.thickness))
        iSlabs.setMatrixAt(slab.id, _tMatrix)
        slabsUpdated = true
      }
      if (slabsUpdated) iSlabs.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors()

      // ── 5. Update axis arrows (aStart/aEnd + per-domain segments) ──────────
      if (Array.isArray(helixAxes) && helixAxes.length) {
        const axesByHelix = new Map()
        for (const ax of helixAxes) axesByHelix.set(ax.helix_id, ax)
        for (const arrow of axisArrows) {
          const ax = axesByHelix.get(arrow.helixId)
          if (!ax) continue
          arrow.aStart.set(ax.start[0], ax.start[1], ax.start[2])
          arrow.aEnd.set(ax.end[0],   ax.end[1],   ax.end[2])
          if (arrow.isCurved && ax.samples?.length > 2) {
            arrow.samples = ax.samples
            if (arrow.shaft) refreshAxisTube(arrow.shaft, ax.samples)
            const helix = { bp_start: arrow.bpStart, length_bp: arrow.bpLen }
            for (const [i, seg] of arrow.segments.entries()) {
              if (!seg.tubeMesh) continue
              const source = ax.segments?.[i]
              const samples = source?.samples ?? ax.samples
              refreshAxisTube(seg.tubeMesh, segmentAxisSamples(helix, seg, samples,
                source?.start ?? seg.wsStart.toArray(), source?.end ?? seg.wsEnd.toArray()))
            }
          }
          if (arrow.useSegments && ax.segments) {
            for (const seg of arrow.segments) {
              const own = segmentAxisEndpoints(ax, seg)
              if (own) { seg.wsStart.set(...own[0]); seg.wsEnd.set(...own[1]) }
            }
            _lerpPerSegment(arrow, null, 1)
          } else if (!arrow.isCurved) {
            _layStraightSegments(arrow, arrow.aStart, arrow.aEnd)
          }
        }
      }
    },

    /**
     * Lerp strand extension beads (sequence + fluorophore) toward their 2D unfold positions.
     *
     * @param {Map<string, Map<number, {x,y,z}>>} extArcMap
     *   Maps extension_id → Map<bp_index, target world position at full unfold>.
     * @param {number} unfoldT  Animation progress 0 (3D) → 1 (unfold).
     */
    applyUnfoldOffsetsExtensions(extArcMap, unfoldT, straightPosMap = null) {
      // Sequence beads (in backboneEntries, synthetic __ext_ helix).
      for (const entry of backboneEntries) {
        const nuc = entry.nuc
        if (!nuc.helix_id?.startsWith('__ext_')) continue
        const beadMap = extArcMap?.get(nuc.extension_id)
        const target  = beadMap?.get(nuc.bp_index)
        const sp = straightPosMap?.get(`${nuc.helix_id}:${nuc.bp_index}:${nuc.direction}`)
        const gx = sp ? sp.x : nuc.backbone_position[0]
        const gy = sp ? sp.y : nuc.backbone_position[1]
        const gz = sp ? sp.z : nuc.backbone_position[2]
        if (target) {
          entry.pos.set(
            gx + (target.x - gx) * unfoldT,
            gy + (target.y - gy) * unfoldT,
            gz + (target.z - gz) * unfoldT,
          )
        } else {
          entry.pos.set(gx, gy, gz)
        }
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(_beadScale, _beadScale, _beadScale))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
      }
      iSpheres.instanceMatrix.needsUpdate = true
      iCubes.instanceMatrix.needsUpdate   = true

      // Fluorophore beads.
      for (const entry of fluoroEntries) {
        const nuc     = entry.nuc
        const beadMap = extArcMap?.get(nuc.extension_id)
        const target  = beadMap?.get(nuc.bp_index)
        const sp = straightPosMap?.get(`${nuc.helix_id}:${nuc.bp_index}:${nuc.direction}`)
        const gx = sp ? sp.x : nuc.backbone_position[0]
        const gy = sp ? sp.y : nuc.backbone_position[1]
        const gz = sp ? sp.z : nuc.backbone_position[2]
        if (target) {
          entry.pos.set(
            gx + (target.x - gx) * unfoldT,
            gy + (target.y - gy) * unfoldT,
            gz + (target.z - gz) * unfoldT,
          )
        } else {
          entry.pos.set(gx, gy, gz)
        }
        _tMatrix.compose(entry.pos, ID_QUAT, _tScale.set(1, 1, 1))
        entry.instMesh.setMatrixAt(entry.id, _tMatrix)
      }
      iFluoros.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors(unfoldExtensionSlabs(slabEntries, n => _nucToEntry.get(n), straightPosMap, slabParams))
    },

    /** Return fluorophore entries for raycasting and selection. */
    getFluoroEntries() { return fluoroEntries },

    /** Inspect the exact world endpoints currently stored in an overhang's
     * cylinder instance matrix. Intended for visual-regression diagnostics. */
    getOverhangCylinderDiagnostics(overhangId) {
      const rows = []
      for (const dom of _overhangCylData) {
        if (dom.overhangId !== overhangId) continue
        const matrix = new THREE.Matrix4()
        _ovhgCylMesh(dom).getMatrixAt(dom.cylIdx, matrix)
        rows.push({
          overhangId,
          strandId: dom.strandId,
          domainIndex: dom.domainIndex,
          start: new THREE.Vector3(0, -0.5, 0).applyMatrix4(matrix).toArray(),
          end: new THREE.Vector3(0, 0.5, 0).applyMatrix4(matrix).toArray(),
          expectedStart: dom.wsStart?.toArray?.() ?? null,
          expectedEnd: dom.wsEnd?.toArray?.() ?? null,
        })
      }
      return rows
    },

    /** Returns the live rendered position of a nucleotide entry, or null if not found.
     *  Used by unfold_view to update arc endpoints after cluster transforms.
     *  Falls back to fluoroEntries so cross-helix arcs to fluorophore beads
     *  track cluster transforms (the fluorophore bead is moved by
     *  applyClusterTransform step 1b but lives outside _nucToEntry). */
    getNucLivePos(nuc) {
      return (_nucToEntry.get(nuc) ?? _fluoroNucToEntry.get(nuc))?.pos ?? null
    },

    /**
     * Show or hide nucleotides by cluster membership.
     * Keys accept baseKey(nuc, copy), plus the legacy container formats:
     *   'h:<helix_id>'                 — hide the whole helix (helix-level cluster)
     *   'd:<strand_id>:<domain_index>' — hide specific domain (domain-level cluster)
     * This lets two domain-level clusters sharing the same helix be toggled independently.
     * Hidden state survives resetAllToDefault because resetAllToDefault checks _isNucHidden.
     *
     * @param {Set<string>} keys
     */
    setHiddenNucs(keys) {
      _hiddenNucKeys = keys instanceof Set ? keys : new Set(keys)
      // Axis meshes are not instanced nucleotides. Map hidden domains onto
      // their duplex columns so both straight and curved axes follow containers.
      // The shared visibility controller expands every UI selector (including
      // the movable-cluster eye button) to base keys; use _isNucHidden below
      // so those keys and legacy helix/domain selectors share the same gate.
      _hiddenAxisColumns.clear()
      for (const strand of design.strands ?? []) {
        for (const [di, domain] of (strand.domains ?? []).entries()) {
          if (!_hiddenNucKeys.has(`d:${strand.id}:${di}`)) continue
          const lo = Math.min(domain.start_bp, domain.end_bp)
          const hi = Math.max(domain.start_bp, domain.end_bp)
          for (let bp = lo; bp <= hi; bp++) _hiddenAxisColumns.add(`${domain.helix_id}:${bp}`)
        }
      }
      for (const entry of backboneEntries) {
        if (_isNucHidden(entry.nuc, entry._copy ?? 0)) {
          _hiddenAxisColumns.add(`${entry.nuc.helix_id}:${entry.nuc.bp_index}`)
        }
      }
      _hiddenAxisRanges.clear()
      if (_hiddenAxisColumns.size) for (const arrow of axisArrows) {
        for (const range of [arrow, ...(arrow.segments ?? [])]) {
          for (let bp = range.bp_lo; bp <= range.bp_hi; bp++) {
            if (!_hiddenAxisColumns.has(`${arrow.helixId}:${bp}`)) continue
            _hiddenAxisRanges.add(`${arrow.helixId}:${range.bp_lo}:${range.bp_hi}`)
            break
          }
        }
      }
      _applyShaftModeVisibility(_currentShaftMode)

      for (const entry of backboneEntries) {
        _setBeadScale(entry, _isNucHidden(entry.nuc, entry._copy ?? 0) ? 0 : _beadScale)
      }
      for (const entry of fluoroEntries) {
        _setBeadScale(entry, _isNucHidden(entry.nuc, entry._copy ?? 0) ? 0 : _beadScale)
      }
      for (const entry of coneEntries) {
        if (entry.isCrossHelix) continue
        _setConeXZScale(entry, _isNucHidden(entry.fromNuc) ? 0 : CONE_RADIUS)
      }
      for (const entry of slabEntries) {
        const hidden = _isNucHidden(entry.nuc, entry._copy ?? 0)
        // Visibility must not re-seat slabs at their authored pose while the
        // corresponding beads are displaying a simulation frame.
        rescaleInstanceInPlace(
          entry.instMesh, entry.id,
          hidden ? _tScale.set(0, 0, 0)
            : _tScale.set(slabParams.length, slabParams.width, slabParams.thickness),
          _tMatrix, _tPos, _slabRescaleQ, _physDir,
        )
      }
      if (slabEntries.length) iSlabs.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors()
      _ensureAlphaInstalled()
      if (_repActive) _applyRepOverrides(); else _applyAlphaChannel()
      _refreshCylGlow()
    },

    /** Temporarily suppress complete helices while an authoritative structural
     * partial patch is rendered by a small overlay controller. Nucleotide
     * instances use the existing hidden-key machinery; axis meshes need an
     * explicit visibility gate because they are ordinary Mesh objects.
     * Passing an empty set restores the caller's normal hidden-nucleotide set
     * separately and reapplies the current shaft mode. */
    setStructuralHelicesSuppressed(ids) {
      const hidden = ids instanceof Set ? ids : new Set(ids ?? [])
      if (!hidden.size && _structuralCylSaved.length) {
        for (const { mesh, idx, matrix } of _structuralCylSaved) mesh.setMatrixAt(idx, matrix)
        for (const mesh of new Set(_structuralCylSaved.map(x => x.mesh))) {
          mesh.instanceMatrix.needsUpdate = true
        }
        _structuralCylSaved = []
      } else if (hidden.size && !_structuralCylSaved.length) {
        const suppress = (data, meshOf, helixOf = d => d.helixId) => {
          for (const d of data) {
            if (!hidden.has(helixOf(d))) continue
            const mesh = meshOf(d), idx = d.cylIdx
            if (!mesh || idx == null) continue
            const matrix = new THREE.Matrix4()
            mesh.getMatrixAt(idx, matrix)
            _structuralCylSaved.push({ mesh, idx, matrix })
            mesh.setMatrixAt(idx, new THREE.Matrix4().makeScale(0, 0, 0))
            mesh.instanceMatrix.needsUpdate = true
          }
        }
        suppress(_domainCylData, () => iHelixCylinders)
        suppress(_overhangCylData, d => _ovhgCylMesh(d))
        suppress(_bindingCylData, () => iLinkerBindingCylinders)
      }
      for (const arrow of axisArrows) {
        if (!hidden.has(arrow.helixId)) continue
        if (arrow.shaft) arrow.shaft.visible = false
        if (arrow.straightShaft) arrow.straightShaft.visible = false
        for (const seg of arrow.segments ?? []) {
          if (seg.mesh) seg.mesh.visible = false
          if (seg.tubeMesh) seg.tubeMesh.visible = false
        }
      }
      if (!hidden.size) _applyShaftModeVisibility(_currentShaftMode)
    },

    /**
     * Show or hide all extension beads and fluorophores.
     * Used by the extensionLocations toolFilter toggle.
     */
    setExtensionsVisible(visible) {
      const s = visible ? 1 : 0
      for (const entry of backboneEntries) {
        if (!entry.nuc.helix_id?.startsWith('__ext_')) continue
        _setBeadScale(entry, s)
      }
      for (const entry of fluoroEntries) {
        _setBeadScale(entry, s)
      }
      for (const slab of slabEntries) {
        if (!slab.nuc.extension_id) continue
        rescaleInstanceInPlace(iSlabs, slab.id,
          _tScale.set(s * slabParams.length, s * slabParams.width, s * slabParams.thickness),
          _tMatrix, _tPos, _slabRescaleQ, _physDir)
      }
      iSlabs.instanceMatrix.needsUpdate = true
      _refreshSlabConnectors()
    },

    /**
     * Log a comparison of each cone's rendered midpoint vs the midpoint
     * implied by its two backbone-bead entry.pos values.
     *
     * Call before and after a cluster rotation to see which cones drift.
     * Rows where err_nm > 0 indicate a stale cone matrix that doesn't match
     * the bead positions it's supposed to connect.
     *
     * @param {string} label  Prefix for the console group (e.g. "BEFORE", "AFTER-XB")
     */
    logConeDebug(label = '') {
      const _tmp = new THREE.Vector3()
      const rows = []
      let mismatchCount = 0

      for (const cone of coneEntries) {
        const fe = _nucToEntry.get(cone.fromNuc)
        const te = _nucToEntry.get(cone.toNuc)
        if (!fe || !te) continue

        _tmp.addVectors(fe.pos, te.pos).multiplyScalar(0.5)
        const err = cone.midPos.distanceTo(_tmp)

        const fromH = cone.fromNuc.helix_id
        const toH   = cone.toNuc.helix_id
        const isCross = fromH !== toH

        // Include cross-helix cones always; include intra-helix only if mismatch
        if (err > 5e-4 || isCross) {
          mismatchCount += err > 5e-4 ? 1 : 0
          rows.push({
            type:         isCross ? 'CROSS' : 'intra',
            from:         `${fromH.length > 16 ? fromH.slice(-12) : fromH}:${cone.fromNuc.bp_index}:${cone.fromNuc.direction[0]}`,
            to:           `${toH.length > 16 ? toH.slice(-12) : toH}:${cone.toNuc.bp_index}:${cone.toNuc.direction[0]}`,
            fromPos:      `(${fe.pos.x.toFixed(3)}, ${fe.pos.y.toFixed(3)}, ${fe.pos.z.toFixed(3)})`,
            toPos:        `(${te.pos.x.toFixed(3)}, ${te.pos.y.toFixed(3)}, ${te.pos.z.toFixed(3)})`,
            midExpected:  `(${_tmp.x.toFixed(3)}, ${_tmp.y.toFixed(3)}, ${_tmp.z.toFixed(3)})`,
            midActual:    `(${cone.midPos.x.toFixed(3)}, ${cone.midPos.y.toFixed(3)}, ${cone.midPos.z.toFixed(3)})`,
            err_nm:       err.toFixed(5),
          })
        }
      }

      const tag = label ? `[ConeDebug:${label}]` : '[ConeDebug]'
      console.group(`${tag}  ${mismatchCount} mismatches / ${coneEntries.length} total cones`)
      if (rows.length) console.table(rows)
      else console.log('No XB cones and no intra-helix mismatches.')
      console.groupEnd()
    },
  }
}
