import { clusterBaseKey } from './cluster_base_members.js'
import { clusterMemberFilter } from './cluster_entries.js'
import { nearestLocationArrow } from './overhang_location_picker.js'
import { displayHelixOffset } from './revolute_expansion.js'
/**
 * Overhang Locations overlay.
 *
 * For each staple 5′/3′ end (nick), looks up the one canonical staple-crossover
 * neighbor for that bp and, when it is vacant, draws an arrow from the nick's
 * backbone bead toward that cell's XY centre.
 *
 * These arrows show the user where overhangs can be extruded without
 * clashing with the existing structure.
 *
 * Usage:
 *   const ol = initOverhangLocations(scene)
 *   ol.rebuild(design, geometry)
 *   ol.setVisible(bool)
 *   ol.applyDeformLerp(straightPosMap, straightAxesMap, t)
 *   ol.applyUnfoldOffsets(helixOffsets, t, straightAxesMap)
 *   ol.dispose()
 */

import * as THREE from 'three'
import { SQUARE_HELIX_SPACING, SQUARE_TWIST_PER_BP_RAD } from '../constants.js'
import { stapleCrossoverNeighbor } from './staple_crossover_positions.js'

// Module-level scratch for cluster transform updates (avoid per-frame allocation).
const _olV = new THREE.Vector3()
const _arrowAxis = new THREE.Vector3(0, 1, 0)
const _latticeAxis = new THREE.Vector3(0, 0, 1)

// ArrowHelper.setDirection snaps near-vertical arrows to ±Y. Keep the
// exact normal even on a shallow bend or a nearly vertical cluster.
function _pointArrow(arrow, dir) {
  arrow.quaternion.setFromUnitVectors(_arrowAxis, dir)
}

// ── Constants ─────────────────────────────────────────────────────────────────

// Honeycomb lattice geometry (must match backend/core/constants.py)
const LATTICE_R   = 1.125                        // nm
const HC_COL_PITCH  = LATTICE_R * Math.sqrt(3)  // ≈ 1.9486 nm
const HC_ROW_PITCH  = 3.0 * LATTICE_R           // = 3.375 nm (cadnano2: 3 × radius)
const HC_SPACING    = 2.0 * LATTICE_R           // = 2.25 nm (helix centre-to-centre distance)
const SPACING_EPS   = 0.12                       // tolerance for distance match

// Arrow appearance
const ARROW_COLOR     = 0x00e5ff   // bright cyan
const ARROW_LENGTH    = 2.2        // nm — total arrow length (~1× helix spacing)
const ARROW_HEAD_LEN  = 0.7        // nm — cone portion
const ARROW_HEAD_W    = 0.3        // nm — cone base radius

// ── Lattice detection ─────────────────────────────────────────────────────────

function _isSquareLattice(design) {
  if (design?.lattice_type) return design.lattice_type === 'SQUARE'
  const h = design?.helices?.[0]
  return h ? Math.abs(h.twist_per_bp_rad - SQUARE_TWIST_PER_BP_RAD) < 1e-4 : false
}

// ── Honeycomb geometry helpers ────────────────────────────────────────────────

// cadnano2: x = col × COL_PITCH, y = row × ROW_PITCH + (R if (row+col) odd else 0)
function _hcCellXY(row, col) {
  const x   = col * HC_COL_PITCH
  const odd = (((row + col) % 2) + 2) % 2   // 1 if odd parity, 0 if even
  const y   = row * HC_ROW_PITCH + (odd ? LATTICE_R : 0)
  return [x, y]
}

// cadnano2: all cells are valid (no holes)
function _hcIsValid(_row, _col) { return true }

// ── Square lattice geometry helpers ──────────────────────────────────────────

function _sqCellXY(row, col) {
  return [col * SQUARE_HELIX_SPACING, row * SQUARE_HELIX_SPACING]
}

// ── Neighbor search ───────────────────────────────────────────────────────────

const _Z_EPS = 0.2   // nm — half a base-pair tolerance

/**
 * Return all vacant neighbors of (row, col) that have no helix covering z_nick.
 * Uses the appropriate geometry for the given lattice type.
 */
function _vacantNeighborsAtZ(row, col, cellZMap, z_nick, sq) {
  const cellXY   = sq ? _sqCellXY   : _hcCellXY
  const isValid  = sq ? () => true   : _hcIsValid
  const spacing  = sq ? SQUARE_HELIX_SPACING : HC_SPACING
  const [x0, y0] = cellXY(row, col)

  // Square lattice: 4 cardinal neighbors only.
  // Honeycomb: full 3×3 neighborhood (diagonal cells are also direct neighbors).
  const deltas = sq
    ? [[-1, 0], [1, 0], [0, -1], [0, 1]]
    : [[-1,-1],[-1,0],[-1,1],[0,-1],[0,1],[1,-1],[1,0],[1,1]]

  const result = []
  for (const [dr, dc] of deltas) {
    const nr = row + dr, nc = col + dc
    if (!isValid(nr, nc)) continue

    const ranges = cellZMap.get(`${nr},${nc}`)
    if (ranges) {
      const blocked = ranges.some(r => z_nick >= r.zMin - _Z_EPS && z_nick <= r.zMax + _Z_EPS)
      if (blocked) continue
    }

    const [x1, y1] = cellXY(nr, nc)
    const dist = Math.hypot(x1 - x0, y1 - y0)
    if (Math.abs(dist - spacing) < SPACING_EPS) {
      result.push({ row: nr, col: nc, x: x1, y: y1 })
    }
  }
  return result
}

/** Create a THREE.ArrowHelper pointing in direction dir from origin. */
function _makeArrow(origin, dir) {
  const arrow = new THREE.ArrowHelper(dir, origin, ARROW_LENGTH, ARROW_COLOR, ARROW_HEAD_LEN, ARROW_HEAD_W)
  _pointArrow(arrow, dir)
  arrow.line.material.depthTest = false
  arrow.line.material.transparent = true
  arrow.line.material.opacity = 0.88
  arrow.cone.material.depthTest = false
  arrow.cone.material.transparent = true
  arrow.cone.material.opacity = 0.88
  arrow.renderOrder = 11
  return arrow
}

// The frame pair retains twist and compound-bend roll when straight geometry
// is available; tangent-only transport is the legacy/assembly fallback.
function _frameRotation(tangent, normal) {
  const x = new THREE.Vector3(...normal)
  x.projectOnPlane(tangent)
  if (!(x.lengthSq() > 1e-12)) return null
  x.normalize()
  const y = new THREE.Vector3().crossVectors(tangent, x).normalize()
  return new THREE.Quaternion().setFromRotationMatrix(
    new THREE.Matrix4().makeBasis(x, y, tangent),
  )
}

function _unit(values, fallback) {
  const v = values && new THREE.Vector3().fromArray(values)
  return v && v.lengthSq() > 1e-12 && Number.isFinite(v.lengthSq()) ? v.normalize() : fallback.clone()
}

// Straight geometry is in the unposed lattice frame. The per-nucleotide
// frame change already contains the cluster rotation, including axial roll.
// Only use the rigid cluster pose as a fallback when a frame is unavailable.
function _arrowFrame(localDir, axis, straight, displayed, xf) {
  const straightTangent = _unit(straight?.axis_tangent, axis)
  const straightDir = localDir.clone().applyQuaternion(
    new THREE.Quaternion().setFromUnitVectors(_latticeAxis, straightTangent),
  )
  const posedTangent = straightTangent.clone()
  if (xf) posedTangent.applyQuaternion(xf.q)
  const bentTangent = _unit(displayed.axis_tangent, posedTangent)
  const dir = straightDir.clone()
  _transport(dir, straightTangent, bentTangent, straight?.axis_tangent && straight.base_normal,
    displayed.axis_tangent && displayed.base_normal, xf?.q)
  return { straightDir, straightTangent, bentTangent, dir }
}

function _transport(dir, from, to, fromNormal, toNormal, rigid) {
  const source = fromNormal && _frameRotation(from, fromNormal)
  const target = toNormal && _frameRotation(to, toNormal)
  if (source && target) {
    dir.applyQuaternion(target.multiply(source.invert()))
  } else {
    if (rigid) dir.applyQuaternion(rigid)
    const axis = rigid ? from.clone().applyQuaternion(rigid) : from
    dir.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(axis, to))
  }
  dir.projectOnPlane(to).normalize()
}

function _entryFilter(helixIds, scope) {
  const ids = new Set(helixIds)
  if (!scope?.length) return e => ids.has(e.helixId)
  const key = scope[0].bp_index != null ? clusterBaseKey : n => `${n.strand_id}:${n.domain_index}`
  const members = new Set(scope.map(key))
  return e => ids.has(e.helixId) && members.has(key(e.nuc))
}

// ── Main export ───────────────────────────────────────────────────────────────

export function initOverhangLocations(scene, displayGeometry = null) {
  const _group = new THREE.Group()
  _group.name = 'overhang-locations'
  _group.renderOrder = 11
  scene.add(_group)

  let _visible = false
  let _hovered = null

  /**
   * Per-arrow entry:
   *   { helixId, bpIndex, direction, isFivePrime, neighborRow, neighborCol,
   *     frac, pos3D, arrow }
   *
   * pos3D       is the backbone position at rebuild time (deformed / geometric).
   * frac        is bpIndex / helix.length_bp — used for deform lerp fallback.
   * isFivePrime / neighborRow / neighborCol are passed to the extrude API.
   */
  let _entries = []

  // Display-only displacement frames update in place without a store rebuild.
  // Reuse the existing entries so playback never changes site eligibility.
  function followDisplay(frame) {
    if (!_visible || _group.parent !== scene) return
    for (const e of _entries) {
      const sample = frame.simulationRecord(e.nuc)
      const tangent = sample?.axis_tangent ?? (Number.isFinite(sample?.tx) ? [sample.tx, sample.ty, sample.tz] : null)
      const normal = sample?.base_normal ?? (Number.isFinite(sample?.nx) ? [sample.nx, sample.ny, sample.nz] : null)
      e.arrow.position.copy(e.pos3D)
      if (sample) frame.position(e.nuc, e.arrow.position)
      e.dir.copy(e.bentDir)
      if (tangent) {
        const axis = _unit(tangent, e.bentTangent)
        _transport(e.dir, e.bentTangent, axis, e.nuc.base_normal, normal)
      }
      _pointArrow(e.arrow, e.dir)
    }
  }

  const release = displayGeometry?.register('overhang-locations', {
    update(frame) { if (frame.changed('simulation')) followDisplay(frame) },
  })

  // Map from ArrowHelper cone mesh → entry, for raycasting.
  const _coneMap = new Map()

  // ── Rebuild ────────────────────────────────────────────────────────────────

  /**
   * @param {object|null} design
   * @param {Array|null}  geometry   nucleotide position list (design-local frame)
   * @param {object}      [opts]
   * @param {object|null} [opts.parentGroup]  Three.Group to attach arrows to.
   *   In design mode pass null/omit → arrows are parented to the top-level
   *   scene. In assembly mode pass the active PartInstance's group → arrows
   *   inherit the instance transform and are rendered in world space without
   *   per-arrow transform math.
   * @param {string|null} [opts.instanceId]   Tag stamped onto each entry. Click
   *   handlers branch on this to route the extrude to the right backend route.
   */
  function rebuild(design, geometry, opts = {}) {
    const parentGroup = opts.parentGroup ?? null
    const instanceId  = opts.instanceId  ?? null
    // Candidate eligibility is a lattice/topology question. `geometry` is the
    // displayed frame and may be bent/deformed, so callers provide straight
    // geometry for the vacancy-at-Z test while displayed positions remain the
    // arrow origins.
    const candidateGeometry = opts.candidateGeometry
    const candidateNucs = new Map()
    for (const n of candidateGeometry === geometry ? [] : (candidateGeometry ?? [])) {
      candidateNucs.set(clusterBaseKey(n), n)
    }
    // Re-parent _group to the correct parent (instance group in assembly mode,
    // scene in design mode). Three.js handles removing-from-old-parent in add().
    const desiredParent = parentGroup ?? scene
    if (_group.parent !== desiredParent) desiredParent.add(_group)

    setHovered(null)
    for (const child of [..._group.children]) _group.remove(child)
    _entries = []
    _coneMap.clear()
    if (!design || !geometry) return

    // Build helix lookup and per-cell Z-range map.
    // Row/col live on helix.grid_pos for every helix that has lattice context:
    // native, caDNAno, and scadnano importers all populate it; legacy native
    // files get it back-filled from the h_XY_{r}_{c} ID pattern by the Helix
    // model validator. We only parse the ID as a last-resort fallback.
    const sq       = _isSquareLattice(design)
    const cellXY   = sq ? _sqCellXY : _hcCellXY
    const helixMap  = new Map()   // id → { row, col, x, y, length_bp }
    const cellZMap  = new Map()   // "row,col" → [{zMin, zMax}]
    const domainsByHelix = new Map()
    for (const strand of (design.strands ?? [])) {
      for (const domain of (strand.domains ?? [])) {
        if (!domainsByHelix.has(domain.helix_id)) domainsByHelix.set(domain.helix_id, [])
        domainsByHelix.get(domain.helix_id).push(domain)
      }
    }
    const _ID_RE = /^h_\w+_(-?\d+)_(-?\d+)$/

    function _rowColForHelix(h) {
      if (Array.isArray(h.grid_pos) && h.grid_pos.length === 2) {
        return [h.grid_pos[0], h.grid_pos[1]]
      }
      const m = _ID_RE.exec(h.id)
      return m ? [parseInt(m[1], 10), parseInt(m[2], 10)] : null
    }

    // A shared helix can have several distinct domain or base transforms.
    //   q    — forward quaternion (local → world)
    //   invQ — inverse quaternion (world → local)
    //   pivot, trans — as THREE.Vector3
    // Used to: (a) un-transform backbone positions to the local frame for lattice
    // calculations when no straight response is available and
    // (b) rotate the resulting direction to world space.
    // rotation stored as [qx, qy, qz, qw] (Three.js convention).
    const clusterXfMap = new Map()
    for (const ct of (design.cluster_transforms ?? [])) {
      const q    = new THREE.Quaternion().fromArray(ct.rotation).normalize()
      const invQ = q.clone().invert()
      const pivot = new THREE.Vector3(ct.pivot[0], ct.pivot[1], ct.pivot[2])
      const trans = new THREE.Vector3(ct.translation[0], ct.translation[1], ct.translation[2])
      const matches = clusterMemberFilter(ct, design)
      if (!matches) continue
      for (const hid of ct.helix_ids) {
        if (!clusterXfMap.has(hid)) clusterXfMap.set(hid, [])
        clusterXfMap.get(hid).push({ matches, q, invQ, pivot, trans })
      }
    }

    for (const h of design.helices) {
      const rc = _rowColForHelix(h)
      if (!rc) continue
      const [row, col] = rc
      // Use the actual axis XY centre from the design response rather than
      // recomputing from row/col.  This keeps native and caDNAno-imported
      // designs consistent (caDNAno negates the X axis).
      const x = h.axis_start.x
      const y = h.axis_start.y
      // Formula-derived cell centre — used only to compute neighbor directions
      // for _vacantNeighborsAtZ (which needs consistent XY for both helix and
      // candidate cell).  Stored separately so the radial test uses real coords.
      const [cx, cy] = cellXY(row, col)
      const axis = _unit([h.axis_end.x - x, h.axis_end.y - y, h.axis_end.z - h.axis_start.z], _latticeAxis)
      helixMap.set(h.id, { row, col, x, y, cx, cy, axis, length_bp: h.length_bp })
      const key  = `${row},${col}`
      if (!cellZMap.has(key)) cellZMap.set(key, [])
      const domains = domainsByHelix.get(h.id) ?? []
      if (domains.length && h.length_bp > 0) {
        // A helix may host disconnected domains (for example two extruded
        // overhangs at opposite ends).  Preserve their empty middle instead of
        // marking the entire shared axis occupied.
        const bpZ = bp => h.axis_start.z
          + (h.axis_end.z - h.axis_start.z) * (bp - (h.bp_start ?? 0)) / h.length_bp
        for (const d of domains) {
          const z0 = bpZ(d.start_bp), z1 = bpZ(d.end_bp)
          cellZMap.get(key).push({ zMin: Math.min(z0, z1), zMax: Math.max(z0, z1) })
        }
      } else {
        // Legacy/topology-free helix fallback. The final axis rise is an empty
        // end-cap and is not nucleotide occupancy.
        let z0 = h.axis_start.z, z1 = h.axis_end.z
        if (h.length_bp > 0) z1 = z0 + (z1 - z0) * (h.length_bp - 1) / h.length_bp
        cellZMap.get(key).push({ zMin: Math.min(z0, z1), zMax: Math.max(z0, z1) })
      }
    }

    // Iterate over all staple 5′/3′ nuc positions
    for (const nuc of geometry) {
      if (nuc.strand_type !== 'staple') continue
      if (!nuc.is_five_prime && !nuc.is_three_prime) continue

      const helix = helixMap.get(nuc.helix_id)
      if (!helix) continue

      const [px, py, pz] = nuc.backbone_position
      const canonicalNuc = candidateNucs.get(clusterBaseKey(nuc))
      const canonical = canonicalNuc?.backbone_position
      const usingCanonical = !!canonical

      // For cluster-transformed helices, un-transform the backbone position back to
      // the pre-rotation local frame before all lattice-based calculations.
      // Formula: p_local = R^{-1} * (p_world − pivot − trans) + pivot
      // This ensures the Z-range check and neighbour direction are computed in
      // the lattice frame, giving the correct arrow count and base direction.
      const xf = clusterXfMap.get(nuc.helix_id)?.findLast(item => item.matches(nuc))
      let [lx, ly, lz] = canonical ?? nuc.backbone_position
      if (xf && !usingCanonical) {
        _olV.set(px - xf.pivot.x - xf.trans.x, py - xf.pivot.y - xf.trans.y, pz - xf.pivot.z - xf.trans.z)
              .applyQuaternion(xf.invQ)
        lx = _olV.x + xf.pivot.x
        ly = _olV.y + xf.pivot.y
        lz = _olV.z + xf.pivot.z
      }

      const vacants = _vacantNeighborsAtZ(helix.row, helix.col, cellZMap, lz, sq)
      if (!vacants.length) continue

      // A staple end has exactly one possible lattice destination at a canonical
      // crossover bp. At every other bp it has none. Vacancy is checked above;
      // this lookup supplies the topology/phase constraint without inferring it
      // from a rendered backbone bead.
      const crossoverCell = stapleCrossoverNeighbor(
        sq ? 'SQUARE' : 'HONEYCOMB', helix.row, helix.col, nuc.bp_index,
      )
      if (!crossoverCell) continue

      // Keep the radial vector as diagnostic information only.  A duplex bead's
      // azimuth locates that bead around the duplex; it is not the outgoing
      // tangent of a flexible ssDNA overhang and must not suppress a valid cell.
      const rx = lx - helix.x
      const ry = ly - helix.y
      const rLen = Math.hypot(rx, ry)

      const origin = new THREE.Vector3(px, py, pz)  // world-space arrow origin

      for (const v of vacants) {
        if (v.row !== crossoverCell[0] || v.col !== crossoverCell[1]) continue
        // Arrow direction in local frame (from formula cell centre → vacant cell centre).
        const dx = v.x - helix.cx
        const dy = v.y - helix.cy
        const len = Math.hypot(dx, dy)
        if (len < 0.01) continue

        const localDir = new THREE.Vector3(dx / len, dy / len, 0)  // pre-rotation direction
        const { straightDir, straightTangent, bentTangent, dir } = _arrowFrame(
          localDir, helix.axis, usingCanonical ? canonicalNuc : null, nuc, xf,
        )

        const arrow = _makeArrow(origin, dir)
        _group.add(arrow)

        const frac  = helix.length_bp > 0 ? (nuc.bp_index - helix.bp_start) / helix.length_bp : 0
        const entry = {
          helixId:      nuc.helix_id,
          bpIndex:      nuc.bp_index,
          direction:    nuc.direction,
          isFivePrime:  nuc.is_five_prime,
          neighborRow:  v.row,
          neighborCol:  v.col,
          instanceId,
          frac,
          nuc,
          pos3D: origin.clone(),
          straightPos: usingCanonical ? new THREE.Vector3(...canonical) : null,
          straightDir, straightTangent, bentTangent, bentDir: dir.clone(),
          dir:   dir.clone(),   // current world-space direction (rotated with cluster)
          cbPos: null,          // snapshot set by captureClusterBase
          cbDir: null,
          arrow, length: ARROW_LENGTH,
          // ── Debug fields (set at rebuild, frozen) ──────────────────────────
          _worldPos:  origin.clone(),          // world-space backbone position
          _localPos:  new THREE.Vector3(lx, ly, lz), // un-transformed local-frame position
          _localDir:  localDir.clone(),        // direction in local (lattice) frame
          _dot:       rLen > 0.01 ? (rx * dx + ry * dy) / (rLen * len) : null,
          _inCluster: !!xf,
          _xfQ:       xf ? { x: xf.q.x, y: xf.q.y, z: xf.q.z, w: xf.q.w } : null,
          _xfPivot:   xf ? xf.pivot.clone() : null,
          _xfTrans:   xf ? xf.trans.clone() : null,
        }
        _entries.push(entry)
        _coneMap.set(arrow.cone, entry)
      }
    }

    if (displayGeometry?.simulated) followDisplay(displayGeometry)
    else if (opts.deformT < 1) applyDeformLerp(null, null, opts.deformT)
    _group.visible = _visible
    if (globalThis.__nadocOverhangDebug) {
      console.debug(`[OverhangLocations] rebuilt: ${_entries.length} arrows`)
    }
  }

  // ── Deform lerp ────────────────────────────────────────────────────────────

  /**
   * Lerp arrow origins between straight (t=0) and deformed (t=1) geometry.
   * Keep directions in the local normal plane throughout the transition.
   *
   * @param {Map<string,THREE.Vector3>} straightPosMap  key "hid:bp:dir"
   * @param {Map}                       _straightAxesMap  (unused — reserved)
   * @param {number}                    t  0=straight, 1=deformed
   */
  function applyDeformLerp(straightPosMap, _straightAxesMap, t) {
    for (const e of _entries) {
      const sp = straightPosMap?.get(clusterBaseKey(e.nuc)) ?? e.straightPos
      const tangent = e.straightTangent.clone().lerp(e.bentTangent, t).normalize()
      const dir = e.straightDir.clone().lerp(e.bentDir, t)
      dir.addScaledVector(tangent, -dir.dot(tangent))
      if (dir.lengthSq() < 1e-12) {
        dir.copy(e.straightDir).applyQuaternion(
          new THREE.Quaternion().setFromUnitVectors(e.straightTangent, tangent),
        )
      }
      e.dir.copy(dir.normalize())
      _pointArrow(e.arrow, e.dir)
      if (!sp) continue
      const lx = sp.x + (e.pos3D.x - sp.x) * t
      const ly = sp.y + (e.pos3D.y - sp.y) * t
      const lz = sp.z + (e.pos3D.z - sp.z) * t
      e.arrow.position.set(lx, ly, lz)
    }
  }

  // ── Unfold offsets ──────────────────────────────────────────────────────────

  /**
   * Translate arrows by their helix's unfold offset.
   *
   * @param {Map<string,THREE.Vector3>} helixOffsets
   * @param {number}                    t  lerp 0→1
   * @param {Map}                       _straightAxesMap  present for unfolded straight view
   */
  function applyUnfoldOffsets(helixOffsets, t, _straightAxesMap) {
    for (const e of _entries) {
      const off = displayHelixOffset(helixOffsets, e.helixId, e.pos3D, e.bpIndex)
      const ox = off ? off.x * t : 0
      const oy = off ? off.y * t : 0
      const oz = off ? off.z * t : 0
      const pos = _straightAxesMap && e.straightPos ? e.straightPos : e.pos3D
      e.arrow.position.set(pos.x + ox, pos.y + oy, pos.z + oz)
    }
  }

  // ── Public API ─────────────────────────────────────────────────────────────

  function setVisible(v) {
    _visible = v
    _group.visible = v
    if (!v) setHovered(null)
  }

  function isVisible() { return _visible }

  function setHovered(entry) {
    if (!_visible) entry = null
    if (_hovered === entry) return
    for (const [target, active] of [[_hovered, false], [entry, true]]) {
      if (!target) continue
      target.arrow.setColor(active ? 0xffe066 : ARROW_COLOR)
      target.arrow.line.material.opacity = active ? 1 : 0.88
      target.arrow.cone.material.opacity = active ? 1 : 0.88
    }
    _hovered = entry
  }

  function nearestAt(clientX, clientY, camera, canvas, radius) {
    if (!_visible) return null
    return nearestLocationArrow(_entries, camera, canvas.getBoundingClientRect(), clientX, clientY, radius)
  }

  /**
   * Raycast against overhang arrow cones.
   * @param {THREE.Raycaster} raycaster
   * @returns {object|null} The matching entry, or null if none hit.
   */
  function hitTest(raycaster) {
    if (!_visible || _entries.length === 0) return null
    const cones = [..._coneMap.keys()]
    const hits  = raycaster.intersectObjects(cones)
    if (!hits.length) return null
    return _coneMap.get(hits[0].object) ?? null
  }

  /**
   * Log current arrow state to the console for debugging.
   * Call via  window.nadocOverhangSnap('label')  from the browser console.
   *
   * Columns:
   *   helix     — last 16 chars of helix_id
   *   bp        — bp_index
   *   5p        — is_five_prime
   *   inCluster — whether a cluster transform was applied
   *   wPos      — world-space arrow origin (x,y,z at time of call)
   *   localPos  — un-transformed local-frame position used for lattice checks (at rebuild)
   *   dot       — dot-product used for the 0.75 threshold (at rebuild)
   *   localDir  — direction in lattice frame (at rebuild)
   *   worldDir  — direction in world frame (current)
   *   q         — cluster quaternion applied (at rebuild), or "—"
   *   cbPos     — drag-start snapshot position, or "—"
   *   cbDir     — drag-start snapshot direction, or "—"
   */
  function logOverhangDebug(label = '') {
    const tag = `[OverhangDebug:${label}]`
    const fmt = v => v != null ? v.toFixed(3) : '—'
    const fmtV = v => v ? `(${v.x.toFixed(3)}, ${v.y.toFixed(3)}, ${v.z.toFixed(3)})` : '—'
    const fmtQ = q => q ? `[${q.x.toFixed(3)},${q.y.toFixed(3)},${q.z.toFixed(3)},${q.w.toFixed(3)}]` : '—'
    const rows = _entries.map(e => ({
      helix:     e.helixId.slice(-16),
      bp:        e.bpIndex,
      '5p':      e.isFivePrime,
      inCluster: e._inCluster,
      wPos:      fmtV(e.arrow.position),
      localPos:  fmtV(e._localPos),
      dot:       fmt(e._dot),
      localDir:  fmtV(e._localDir),
      worldDir:  fmtV(e.dir),
      q:         fmtQ(e._xfQ),
      pivot:     fmtV(e._xfPivot),
      trans:     fmtV(e._xfTrans),
      cbPos:     fmtV(e.cbPos),
      cbDir:     fmtV(e.cbDir),
    }))
    const clusterCount = _entries.filter(e => e._inCluster).length
    console.group(`${tag}  ${_entries.length} arrows  (${clusterCount} in cluster)`)
    if (rows.length) console.table(rows)
    else console.log('No arrows.')
    console.groupEnd()
  }

  /**
   * Snapshot arrow positions and directions for the given cluster helices.
   * Must be called once at gizmo attach time before any drag begins.
   */
  function captureClusterBase(helixIds, _append, scope) {
    const selected = _entryFilter(helixIds, scope)
    for (const e of _entries) {
      if (!selected(e)) continue
      e.cbPos = e.arrow.position.clone()
      e.cbDir = e.dir.clone()
    }
    if (globalThis.__nadocOverhangDebug) logOverhangDebug('DRAG-START')
  }

  /**
   * Apply an incremental cluster transform to arrow positions and directions.
   * Formula: pos' = R_incr*(cbPos − center) + dummyPos
   *          dir' = R_incr * cbDir  (normalised)
   *
   * @param {string[]}         helixIds
   * @param {THREE.Vector3}    centerVec    pivot at attach time
   * @param {THREE.Vector3}    dummyPosVec  current dummy position
   * @param {THREE.Quaternion} incrRotQuat  rotation since attach
   */
  function applyClusterTransform(helixIds, centerVec, dummyPosVec, incrRotQuat, scope) {
    const selected = _entryFilter(helixIds, scope)
    for (const e of _entries) {
      if (!selected(e) || !e.cbPos || !e.cbDir) continue
      // Position
      _olV.copy(e.cbPos).sub(centerVec).applyQuaternion(incrRotQuat)
      e.arrow.position.set(_olV.x + dummyPosVec.x, _olV.y + dummyPosVec.y, _olV.z + dummyPosVec.z)
      // Direction
      _olV.copy(e.cbDir).applyQuaternion(incrRotQuat).normalize()
      e.dir.copy(_olV)
      _pointArrow(e.arrow, _olV)
    }
    if (globalThis.__nadocOverhangDebug) logOverhangDebug('AFTER-TRANSFORM')
  }

  function clear() {
    setHovered(null)
    for (const child of [..._group.children]) _group.remove(child)
    _entries = []
    _coneMap.clear()
  }

  function dispose() {
    release?.()
    clear()
    if (_group.parent) _group.parent.remove(_group)
  }

  return { rebuild, clear, setVisible, isVisible, hitTest, nearestAt, setHovered, applyDeformLerp, applyUnfoldOffsets, captureClusterBase, applyClusterTransform, logOverhangDebug, dispose }
}
