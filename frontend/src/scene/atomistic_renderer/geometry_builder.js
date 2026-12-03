import { displayHelixOffset } from '../revolute_expansion.js'
// Atomistic geometry builder — pure helpers extracted from atomistic_renderer.js
// (Refactor 13-F). Bundles the THREE scratch objects with the geometry helpers
// to preserve the allocation-avoidance contract: callers reuse one state bag
// per renderer rather than allocating per-call.
//
// Leaf module: imports `three` (external) and the sibling LEAF
// `../impostor_material.js` (which itself imports only `three`) — NO imports from
// `atomistic_renderer.js` or other modules under `atomistic_renderer/`
// (substantive precondition #19). The impostor import was added 2026-07-30 for
// Phase C so the atom-sphere geometry/material pair is chosen in ONE place.
//
// Public API:
//   createGeometryState() → state bag of THREE temps + shared geometry constants
//   atomOffset(state, atom, offsets, t)            → THREE.Vector3 (clone — safe to keep)
//   sphereMatrix(state, x, y, z, r)                → THREE.Matrix4 (clone — safe to keep)
//   bondMatrix(state, ax, ay, az, bx, by, bz, r)   → THREE.Matrix4 | null
//   makeSphereMaterial()                            → THREE.MeshStandardMaterial
//   makeBondMaterial()                              → THREE.MeshStandardMaterial
//   atomSphereGeometry()                            → quad (impostors) | SPHERE_GEO
//   makeAtomSphereMaterial(radius)                  → impostor Phong | MeshStandardMaterial
//   atomInstanceScale(radius)                       → the INSTANCE-MATRIX scale for that radius
//
// All helpers take `state` as the first argument so the THREE scratch buffers
// (tmpMat / tmpQ / tmpS / yAxis / zeroVec) live with the renderer instance and
// are not module-globals leaking across multiple `initAtomisticRenderer` calls
// (assembly_renderer.js builds one renderer per assembly entry).

import * as THREE from 'three'

import {
  impostorsEnabled, IMPOSTOR_QUAD, makeImpostorPhongMaterial,
} from '../impostor_material.js'

// ── Shared geometry constants (module-level — pure data, safe to share) ──────

export const SPHERE_GEO   = new THREE.SphereGeometry(1, 10, 8)
export const CYLINDER_GEO = new THREE.CylinderGeometry(1, 1, 1, 6, 1)

/**
 * Allocate a per-renderer state bag of THREE scratch buffers + axis constants.
 * Each renderer instance gets its own bag so concurrent renderers (e.g. one
 * per assembly entry) cannot stomp on each other's temporaries.
 *
 * @returns {{
 *   tmpMat:  THREE.Matrix4,
 *   tmpQ:    THREE.Quaternion,
 *   tmpS:    THREE.Vector3,
 *   tColor:  THREE.Color,
 *   yAxis:   THREE.Vector3,
 *   zeroVec: THREE.Vector3,
 * }}
 */
export function createGeometryState() {
  return {
    tmpMat:  new THREE.Matrix4(),
    tmpQ:    new THREE.Quaternion(),
    tmpS:    new THREE.Vector3(),
    tColor:  new THREE.Color(),
    yAxis:   new THREE.Vector3(0, 1, 0),
    zeroVec: new THREE.Vector3(),
    bondDir: new THREE.Vector3(),
    bondMid: new THREE.Vector3(),
  }
}

// ── Materials (factory functions — fresh material per call) ──────────────────

// Material base colour stays white so that the per-instance colour in
// InstancedBufferAttribute is the final rendered colour (Three.js multiplies
// material.color × instanceColor channel-wise — a non-white base would tint
// every strand/base/cluster colour).
export function makeSphereMaterial() {
  return new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.4, metalness: 0.05 })
}

export function makeBondMaterial() {
  return new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.6 })
}

// ── Atom spheres: impostor quad or real sphere (impostor Phase C) ────────────
//
// The flag is read at BUILD time, so flipping `window.NADOC_IMPOSTORS` mid-session
// only takes effect on the next rebuild (`update()` / `setMode()` / `setVdwScale()`).
//
// These three MUST agree with each other. `atomInstanceScale` is the subtle one:
// the impostor shader computes its painted radius as
//   v_impR = u_impostorRadius * length(instanceMatrix[0].xyz)
// (impostor_material.js `_VERT_PROJECT`), i.e. the uniform TIMES the instance
// scale. So an impostor instance matrix must carry scale 1 and let the uniform
// own the radius; baking the radius into the matrix as well renders every atom
// at radius² (0.14 nm → 0.02 nm). A real sphere is the opposite: SPHERE_GEO is a
// unit sphere, so the matrix scale IS the radius.

/** Geometry for one atom instance: a 2-triangle billboard, or a ~160-tri sphere. */
export function atomSphereGeometry(useImpostors = impostorsEnabled()) {
  return useImpostors ? IMPOSTOR_QUAD : SPHERE_GEO
}

/** Material for an atom-sphere InstancedMesh of the given true radius (nm). */
export function makeAtomSphereMaterial(radius, useImpostors = impostorsEnabled()) {
  return useImpostors ? makeImpostorPhongMaterial({ radius }) : makeSphereMaterial()
}

/** Instance-matrix scale that pairs with `atomSphereGeometry()` for `radius`. */
export function atomInstanceScale(radius, useImpostors = impostorsEnabled()) {
  return useImpostors ? 1 : radius
}

// ── Pure geometry helpers ────────────────────────────────────────────────────

/** Interpolated world offset for an atom using aux_helix_id / aux_t. */
export function atomOffset(state, atom, offsets, t) {
  const base = displayHelixOffset(offsets, atom.helix_id, atom, atom.bp_index) ?? state.zeroVec
  if (!atom.aux_helix_id || atom.aux_t === 0) return base.clone().multiplyScalar(t)
  const aux = displayHelixOffset(offsets, atom.aux_helix_id, atom) ?? state.zeroVec
  return base.clone().lerp(aux, atom.aux_t).multiplyScalar(t)
}

/** Build a translation+uniform-scale Matrix4 for a sphere instance. */
export function sphereMatrix(state, x, y, z, r) {
  state.tmpMat.identity()
  state.tmpMat.makeScale(r, r, r)
  state.tmpMat.setPosition(x, y, z)
  return state.tmpMat.clone()
}

/**
 * Build a transform Matrix4 for a cylinder instance spanning a → b with the
 * given radius, oriented along the segment direction.
 *
 * Returns null for degenerate (zero-length) bonds so callers can skip them.
 */
export function bondMatrix(state, ax, ay, az, bx, by, bz, radius) {
  const start = new THREE.Vector3(ax, ay, az)
  const end   = new THREE.Vector3(bx, by, bz)
  const dir   = new THREE.Vector3().subVectors(end, start)
  const len   = dir.length()
  if (len < 1e-9) return null
  const mid = new THREE.Vector3().addVectors(start, end).multiplyScalar(0.5)
  state.tmpQ.setFromUnitVectors(state.yAxis, dir.normalize())
  state.tmpS.set(radius, len, radius)
  state.tmpMat.compose(mid, state.tmpQ, state.tmpS)
  return state.tmpMat.clone()
}

/** Write an instance directly; no temporary Matrix4 or clone per atom. */
export function writeSphereMatrix(out, offset, x, y, z, scale) {
  out[offset] = out[offset + 5] = out[offset + 10] = scale
  out[offset + 1] = out[offset + 2] = out[offset + 3] = out[offset + 4] = 0
  out[offset + 6] = out[offset + 7] = out[offset + 8] = out[offset + 9] = out[offset + 11] = 0
  out[offset + 12] = x; out[offset + 13] = y; out[offset + 14] = z
  out[offset + 15] = 1
}

/** Same transform as bondMatrix, written without allocations. False leaves a
 * degenerate bond's buffer untouched so each caller retains its hiding policy. */
export function writeBondMatrix(state, out, offset, ax, ay, az, bx, by, bz, radius) {
  const dir = state.bondDir.set(bx - ax, by - ay, bz - az)
  const len = dir.length()
  if (len < 1e-9) return false
  state.bondMid.set(ax + bx, ay + by, az + bz).multiplyScalar(0.5)
  state.tmpQ.setFromUnitVectors(state.yAxis, dir.multiplyScalar(1 / (len || 1)))
  state.tmpS.set(radius, len, radius)
  // Same arithmetic/order as Matrix4.compose, directly into the destination.
  // Avoid writing then copying a temporary 16-number matrix for every bond.
  const { x, y, z, w } = state.tmpQ
  const x2 = x + x, y2 = y + y, z2 = z + z
  const xx = x * x2, xy = x * y2, xz = x * z2
  const yy = y * y2, yz = y * z2, zz = z * z2
  const wx = w * x2, wy = w * y2, wz = w * z2
  out[offset] = (1 - (yy + zz)) * radius
  out[offset + 1] = (xy + wz) * radius
  out[offset + 2] = (xz - wy) * radius
  out[offset + 3] = 0
  out[offset + 4] = (xy - wz) * len
  out[offset + 5] = (1 - (xx + zz)) * len
  out[offset + 6] = (yz + wx) * len
  out[offset + 7] = 0
  out[offset + 8] = (xz + wy) * radius
  out[offset + 9] = (yz - wx) * radius
  out[offset + 10] = (1 - (xx + yy)) * radius
  out[offset + 11] = 0
  out[offset + 12] = state.bondMid.x
  out[offset + 13] = state.bondMid.y
  out[offset + 14] = state.bondMid.z
  out[offset + 15] = 1
  return true
}
