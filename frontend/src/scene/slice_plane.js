import { createLatticeAuthoringStage } from './lattice_authoring_stage.js'
/**
 * Slice plane — a draggable cross-section plane for extruding new helix segments.
 *
 * Usage:
 *   const sp = initSlicePlane(scene, camera, canvas, controls, { onExtrude, getDesign })
 *   sp.show('XY', offsetNm)   // display at given plane / offset
 *   sp.hide()                 // remove from scene
 *
 * Interaction:
 *   Drag the yellow handle to slide the plane along the bundle axis (snaps to 0.334 nm grid).
 *   Click the plane face → honeycomb lattice appears; occupied cells are greyed.
 *   Left-click cells to select (blue); right-click with selection → Extrude context menu.
 */

import * as THREE from 'three'
import { recommendedExtrudeBp } from './extrude_scaffold_recommendation.js'
import { freezeOptimisticPreview } from './optimistic_preview.js'
import {
  HONEYCOMB_LATTICE_RADIUS,
  HONEYCOMB_COL_PITCH,
  HONEYCOMB_ROW_PITCH,
  HELIX_RADIUS,
  BDNA_RISE_PER_BP,
  SQUARE_HELIX_SPACING,
  SQUARE_TWIST_PER_BP_RAD,
} from '../constants.js'
import { store } from '../state/store.js'
import { showToast } from '../ui/toast.js'
import { deferrableContextMenu } from './right_click_menu.js'
import {
  _mod,
  isForwardCell,
  isValidHoneycombCell,
  honeycombCellWorldPos,
  isValidSquareCell,
  squareCellWorldPos,
} from './slice_plane/lattice_math.js'
import { translateFootprint, validParityCandidates } from './primitive_placement_logic.js'
import { rectangleCells } from './slice_plane/rectangle_cells.js'
import { latticeLengthStepBp } from '../ui/extrude_panel_logic.js'

// Default grid extents when no design is loaded.
// Origin (0,0) is at the world origin; row/col indices start at 0.
// MARGIN adds empty padding cells on all sides around the design extent.
//   col 0..10 + margin → −5..+15  →  X ≈ −9.7..+29.2 nm
//   row 0..8  + margin → −5..+13  →  Y ≈ −9.7..+43.9 nm (standard Y-up)
const DEFAULT_ROW_MAX = 8    // default max row index when empty
const DEFAULT_COL_MAX = 10   // default max col index when empty
const MARGIN           = 5   // extra cells around the design extent in each direction
const HARD_LIMIT       = 250 // max |row| or |col| — grid never expands beyond ±250
const EDGE_TRIGGER     = 5   // expand when cursor is within this many cells of the boundary
const EDGE_EXPAND      = 15  // cells added per expansion step
const RISE             = BDNA_RISE_PER_BP

// Proximity-based opacity: cells brighten as the cursor approaches
const PROX_FULL_PX = 70    // pixel radius — full opacity
const PROX_FADE_PX = 220   // pixel radius — minimum opacity reached

// Min / max opacity values per cell state
const FILL_MIN_FREE  = 0.04   // free cell fill, far from cursor
const FILL_MAX_FREE  = 0.55   // free cell fill, near cursor
const RING_MIN_FREE  = 0.07   // free cell ring, far
const RING_MAX_FREE  = 0.85   // free cell ring, near
const FILL_MIN_OCC   = 0.02   // occupied cell fill, far
const FILL_MAX_OCC   = 0.18   // occupied cell fill, near
const RING_MIN_OCC   = 0.03   // occupied cell ring, far
const RING_MAX_OCC   = 0.18   // occupied cell ring, near

// Handle anchor: cell (0,0) sits at origin in world space.
const LATTICE_CX = 0
const LATTICE_CY = 0

// ── Plane configs ─────────────────────────────────────────────────────────────

const PLANE_CFG = {
  XY: {
    normal:       new THREE.Vector3(0, 0, 1),
    rotation:     new THREE.Euler(0, 0, 0),
    // centre of the handle sits at (LATTICE_CX, LATTICE_CY, offset)
    handleCenter: (offset) => new THREE.Vector3(LATTICE_CX, LATTICE_CY, offset),
    // quaternion that makes circles face +Z
    latticeQuat:  new THREE.Quaternion(),
    // extract offset component from a helix
    axisRange:    (h) => [
      Math.min(h.axis_start.z, h.axis_end.z),
      Math.max(h.axis_start.z, h.axis_end.z),
    ],
  },
  XZ: {
    normal:       new THREE.Vector3(0, 1, 0),
    rotation:     new THREE.Euler(-Math.PI / 2, 0, 0),
    handleCenter: (offset) => new THREE.Vector3(LATTICE_CX, offset, LATTICE_CY),
    latticeQuat:  (() => {
      const q = new THREE.Quaternion()
      q.setFromEuler(new THREE.Euler(-Math.PI / 2, 0, 0))
      return q
    })(),
    axisRange: (h) => [
      Math.min(h.axis_start.y, h.axis_end.y),
      Math.max(h.axis_start.y, h.axis_end.y),
    ],
  },
  YZ: {
    normal:       new THREE.Vector3(1, 0, 0),
    rotation:     new THREE.Euler(0, Math.PI / 2, 0),
    handleCenter: (offset) => new THREE.Vector3(offset, LATTICE_CX, LATTICE_CY),
    latticeQuat:  (() => {
      const q = new THREE.Quaternion()
      q.setFromEuler(new THREE.Euler(0, Math.PI / 2, 0))
      return q
    })(),
    axisRange: (h) => [
      Math.min(h.axis_start.x, h.axis_end.x),
      Math.max(h.axis_start.x, h.axis_end.x),
    ],
  },
}

// Legacy aliases — overwritten per-call in _buildLattice based on lattice type.
let isValidCell   = isValidHoneycombCell
let cellWorldPos  = honeycombCellWorldPos

// ── Colours ───────────────────────────────────────────────────────────────────

// Free selectable cells are coloured by their lattice polarity so the user can
// read forward vs reverse before extruding — same convention + colours as the
// cadnano-editor sliceview (CLR_FORWARD_STROKE / CLR_REVERSE_STROKE).
const C_FWD         = new THREE.Color(0x29b6f6)  // blue   — FORWARD position (even parity)
const C_REV         = new THREE.Color(0xef5350)  // red    — REVERSE position (odd parity)
const C_CONTINUABLE = new THREE.Color(0xff9900)  // amber  — selectable (continuation)
const C_SELECTED    = new THREE.Color(0x58a6ff)  // blue   — selected
const C_OCCUPIED    = new THREE.Color(0x444444)  // grey   — occupied (non-selectable)
const C_HOVER       = new THREE.Color(0xffffff)  // white  — hover

// Free-cell base colour keyed on caDNAno2 parity (forward=blue, reverse=red).
function _freeColor(row, col) { return isForwardCell(row, col) ? C_FWD : C_REV }

// ── Main export ───────────────────────────────────────────────────────────────

/**
 * @param {THREE.Scene}          scene
 * @param {THREE.Camera}         camera
 * @param {HTMLCanvasElement}    canvas
 * @param {import('three').OrbitControls} controls
 * @param {{ onExtrude: Function, getDesign: Function }} opts
 */
export function initSlicePlane(scene, camera, canvas, controls, { onExtrude, getDesign, getHelixAxes, onOffsetChange, onPreviewToggle, onCancel, onPlace, onPlacePaste, getBluntEnds } = {}) {
  const liveDesign = getDesign, liveAxes = getHelixAxes, liveBluntEnds = getBluntEnds
  let privateContext = null
  getDesign = () => privateContext ? privateContext.design : liveDesign?.()
  getHelixAxes = () => privateContext ? privateContext.helixAxes : liveAxes?.()
  getBluntEnds = () => privateContext ? null : liveBluntEnds?.()
  const displayLayer = () => privateContext?.displayLayer ?? 0
  // Mutable camera ref — replaced by setCamera() when an ortho camera takes over (cadnano mode).
  let _camera = camera

  // ── Scene graph ─────────────────────────────────────────────────────────────

  const _root = new THREE.Group()
  scene.add(_root)
  _root.visible = false

  // Semi-transparent volume slab (one bp thick along the helix axis)
  const _planeMat = new THREE.MeshBasicMaterial({
    color: 0x58a6ff, transparent: true, opacity: 0.07,
    side: THREE.DoubleSide, depthWrite: false,
  })
  const _planeMesh = new THREE.Mesh(new THREE.BoxGeometry(40, 40, RISE), _planeMat)
  _planeMesh.userData.isSlicePlane = true
  _root.add(_planeMesh)

  // Border outline (12 edges of the slab)
  const _borderMat = new THREE.LineBasicMaterial({ color: 0x58a6ff, transparent: true, opacity: 0.35 })
  const _borderMesh = new THREE.LineSegments(
    new THREE.EdgesGeometry(new THREE.BoxGeometry(40, 40, RISE)),
    _borderMat,
  )
  _root.add(_borderMesh)

  // Handle group: sphere + two directional cones
  const _handleGroup = new THREE.Group()
  _root.add(_handleGroup)

  const _handleMat = new THREE.MeshBasicMaterial({ color: 0xfcba03 })
  const _sphere    = new THREE.Mesh(new THREE.SphereGeometry(0.4, 16, 8), _handleMat)
  _handleGroup.add(_sphere)

  const _coneGeoFwd  = new THREE.ConeGeometry(0.22, 0.8, 12)
  const _coneGeoBack = new THREE.ConeGeometry(0.22, 0.8, 12)
  const _coneFwd  = new THREE.Mesh(_coneGeoFwd,  _handleMat.clone())
  const _coneBack = new THREE.Mesh(_coneGeoBack, _handleMat.clone())
  _handleGroup.add(_coneFwd)
  _handleGroup.add(_coneBack)

  // Lattice group (circles + number labels, built on demand)
  const _latGroup  = new THREE.Group()
  _latGroup.frustumCulled = false
  _root.add(_latGroup)
  const _circleGeo = new THREE.CircleGeometry(HELIX_RADIUS, 32)
  const _ringGeo   = new THREE.RingGeometry(HELIX_RADIUS * 0.82, HELIX_RADIUS, 32)

  // Extrude preview: translucent ghost cylinders showing the helices the current
  // selection + length + direction would create.  One unit-height cylinder per
  // selected cell (reused across updates; scale.y carries the length in nm).
  const _previewGroup = new THREE.Group()
  _previewGroup.name = 'slice-extrude-preview'
  _previewGroup.frustumCulled = false
  _root.add(_previewGroup)
  // Unit cylinder: radius = HELIX_RADIUS, height 1 (along +Y), open-ended.
  const _previewCylGeo = new THREE.CylinderGeometry(HELIX_RADIUS, HELIX_RADIUS, 1, 16, 1, true)
  const _previewMat = new THREE.MeshBasicMaterial({
    color: 0x58a6ff, transparent: true, opacity: 0.28,
    depthWrite: false, side: THREE.DoubleSide,
  })
  // Red variant: the extrude at this cell would overlap existing DNA (conflict).
  const _previewConflictMat = new THREE.MeshBasicMaterial({
    color: 0xf85149, transparent: true, opacity: 0.4,
    depthWrite: false, side: THREE.DoubleSide,
  })
  const _PREVIEW_UP = new THREE.Vector3(0, 1, 0)
  const _previewQuat = new THREE.Quaternion()
  let _previewHasConflict = false   // set by _updatePreview; read by _doExtrude to block
  let _commitInFlight = false
  let _pendingPreview = null

  /**
   * Freeze the live extrude ghost into a scene-level pending object. The slice
   * plane and sidebar can close immediately while this remains visible, making
   * click-to-feedback one frame instead of one backend round trip. Geometry is
   * still authoritative on the server: this group is removed as soon as the
   * response has updated the store, or rolled back on failure.
   */
  function _beginPendingPreview() {
    _clearPendingPreview()
    _previewGroup.updateWorldMatrix(true, true)
    _pendingPreview = freezeOptimisticPreview(scene, _previewMeshes, {
      name: 'optimistic-extrude-pending',
    })
    return _pendingPreview
  }

  function _clearPendingPreview() {
    if (!_pendingPreview) return
    _pendingPreview.settle()
    _pendingPreview = null
  }

  // ── Cell label sprite helpers ─────────────────────────────────────────────

  /**
   * Helix-number label: dark circle + blue ring + bold white number.
   * Used for occupied / continuable cells (shows which helix is here).
   */
  function _makeHelixLabel(num) {
    const size = 128
    const cv   = document.createElement('canvas')
    cv.width   = size; cv.height = size
    const ctx  = cv.getContext('2d')
    const r    = size / 2
    // Opaque background so texture is not all-transparent
    ctx.clearRect(0, 0, size, size)
    ctx.beginPath()
    ctx.arc(r, r, r * 0.80, 0, Math.PI * 2)
    ctx.fillStyle = 'rgba(13,17,23,0.90)'
    ctx.fill()
    ctx.beginPath()
    ctx.arc(r, r, r * 0.80, 0, Math.PI * 2)
    ctx.strokeStyle = 'rgba(88,166,255,0.90)'
    ctx.lineWidth   = r * 0.14
    ctx.stroke()
    const str = String(num)
    ctx.fillStyle = '#ffffff'
    ctx.font      = `bold ${str.length > 2 ? Math.floor(r * 0.66) : Math.floor(r * 0.84)}px sans-serif`
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
    ctx.fillText(str, r, r + 1)
    const tex = new THREE.CanvasTexture(cv)
    tex.needsUpdate = true
    const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, depthTest: false })
    const spr = new THREE.Sprite(mat)
    spr.scale.set(0.80, 0.80, 1)
    spr.frustumCulled = false
    return spr
  }

  /**
   * Free-cell coordinate label: dark pill background + dim text "r,c".
   * Helps users identify which cell they're hovering / selecting.
   */
  function _makeCellCoordLabel(row, col) {
    const size = 128
    const cv   = document.createElement('canvas')
    cv.width   = size; cv.height = size
    const ctx  = cv.getContext('2d')
    const r    = size / 2
    ctx.clearRect(0, 0, size, size)
    // Subtle dark background so text is readable regardless of scene lighting
    ctx.beginPath()
    ctx.arc(r, r, r * 0.72, 0, Math.PI * 2)
    ctx.fillStyle = 'rgba(13,17,23,0.65)'
    ctx.fill()
    const str  = `${row},${col}`
    ctx.fillStyle = 'rgba(220,220,220,0.90)'
    ctx.font      = `${Math.floor(r * 0.44)}px sans-serif`
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
    ctx.fillText(str, r, r)
    const tex = new THREE.CanvasTexture(cv)
    tex.needsUpdate = true
    const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, depthTest: false })
    const spr = new THREE.Sprite(mat)
    spr.scale.set(0.75, 0.75, 1)
    spr.frustumCulled = false
    return spr
  }

  // ── Reusable canvas label helpers ────────────────────────────────────────────

  const _LABEL_SIZE = 128

  /** Redraw a coord label "(row,col)" onto an existing canvas in-place. */
  function _drawCoordLabel(cv, ctx, tex, row, col) {
    const r = _LABEL_SIZE / 2
    ctx.clearRect(0, 0, _LABEL_SIZE, _LABEL_SIZE)
    ctx.beginPath()
    ctx.arc(r, r, r * 0.72, 0, Math.PI * 2)
    ctx.fillStyle = 'rgba(13,17,23,0.65)'
    ctx.fill()
    ctx.fillStyle = 'rgba(220,220,220,0.92)'
    ctx.font = `${Math.floor(r * 0.44)}px sans-serif`
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
    ctx.fillText(`${row},${col}`, r, r)
    tex.needsUpdate = true
  }

  /** Redraw a helix-number badge onto an existing canvas in-place. */
  function _drawNumberLabel(cv, ctx, tex, num) {
    const r = _LABEL_SIZE / 2
    ctx.clearRect(0, 0, _LABEL_SIZE, _LABEL_SIZE)
    ctx.beginPath()
    ctx.arc(r, r, r * 0.80, 0, Math.PI * 2)
    ctx.fillStyle = 'rgba(13,17,23,0.92)'
    ctx.fill()
    ctx.beginPath()
    ctx.arc(r, r, r * 0.80, 0, Math.PI * 2)
    ctx.strokeStyle = 'rgba(88,166,255,0.90)'
    ctx.lineWidth = r * 0.14
    ctx.stroke()
    const str = String(num)
    ctx.fillStyle = '#ffffff'
    ctx.font = `bold ${Math.floor(str.length > 2 ? r * 0.66 : r * 0.84)}px sans-serif`
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle'
    ctx.fillText(str, r, r + 1)
    tex.needsUpdate = true
  }

  /** Create a label entry with a reusable canvas/texture.  Initial content = coord label. */
  function _makeLabelEntry(row, col) {
    const cv  = document.createElement('canvas')
    cv.width  = _LABEL_SIZE; cv.height = _LABEL_SIZE
    const ctx = cv.getContext('2d')
    const tex = new THREE.CanvasTexture(cv)
    const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, depthTest: false })
    const spr = new THREE.Sprite(mat)
    spr.scale.set(0.80, 0.80, 1)
    spr.frustumCulled = false
    spr.renderOrder = 10
    _drawCoordLabel(cv, ctx, tex, row, col)
    return { spr, cv, ctx, tex, row, col }
  }

  /**
   * Redraw all label sprites to reflect current selection state.
   * Selected cells show their provisional helix number (existing count + selection order).
   * Occupied/continuable cells show their actual helix number.
   * All other cells show their (row,col) coordinate.
   */
  function _updateLabels() {
    const base = getDesign?.()?.helices?.length ?? 0
    const orderMap = new Map()
    for (let i = 0; i < _selectionOrder.length; i++) {
      orderMap.set(_selectionOrder[i], base + i)
    }
    for (const entry of _labelEntries) {
      const key = `${entry.row},${entry.col}`
      const selNum = orderMap.get(key)
      if (selNum !== undefined) {
        _drawNumberLabel(entry.cv, entry.ctx, entry.tex, selNum)
      } else {
        // Find cell state from _circleMeshes (parallel array)
        const cm = _circleMeshes.find(c => c.row === entry.row && c.col === entry.col)
        if (cm && (cm.state === 'occupied' || cm.state === 'continuable')) {
          const num = _helixNumberForCell(entry.row, entry.col)
          if (num !== null) _drawNumberLabel(entry.cv, entry.ctx, entry.tex, num)
          else _drawCoordLabel(entry.cv, entry.ctx, entry.tex, entry.row, entry.col)
        } else {
          _drawCoordLabel(entry.cv, entry.ctx, entry.tex, entry.row, entry.col)
        }
      }
    }
  }

  // ── Selection helpers (maintain _selected Set + _selectionOrder array) ────────

  function _selectCell(key) {
    if (_selected.has(key)) return
    _selected.add(key)
    _selectionOrder.push(key)
  }

  function _deselectCell(key) {
    if (!_selected.has(key)) return
    _selected.delete(key)
    const idx = _selectionOrder.indexOf(key)
    if (idx >= 0) _selectionOrder.splice(idx, 1)
  }

  function _toggleCell(key) {
    if (_selected.has(key)) { _deselectCell(key); return false }
    else { _selectCell(key); return true }
  }

  // ── Lattice type detection ──────────────────────────────────────────────────

  function _isSquareLattice() {
    const helices = getDesign?.()?.helices
    if (!helices?.length) return (getDesign?.()?.lattice_type ?? _latticeType) === 'SQUARE'
    return Math.abs(helices[0].twist_per_bp_rad - SQUARE_TWIST_PER_BP_RAD) < 1e-4
  }

  // ── State ───────────────────────────────────────────────────────────────────

  let _plane            = 'XY'
  let _offset           = 0.0
  let _latticeMode      = false
  let _continuationMode = false
  let _newBundle        = false   // true when opened from workspace (new design, no existing helices)
  let _latticeType      = 'HONEYCOMB'  // 'HONEYCOMB' | 'SQUARE' — used before any helices exist
  let _deformedFrame    = null   // { grid_origin, axis_dir, frame_right, frame_up } when in deformed mode
  let _refHelixId       = null   // helix that opened the deformed frame (for cluster membership)
  let _deformedSourceBp = null   // bp where the deformed frame was sampled (lets the backend re-place this segment after an upstream bend/twist edit/delete)
  let _readOnly         = false  // when true: no lattice, no extrude — display + snap only
  let _planeW           = 40    // current plane width  (nm) — updated by _resizePlane
  let _planeH           = 40    // current plane height (nm)
  let _unfoldT          = 0     // lerp factor from 3D cross-section (0) to unfold cross-section (1)
  const _lateralCenter  = new THREE.Vector3()  // centroid of helices in tangent axes (read-only mode)
  let _latticeOffsetX   = 0        // world-space X shift: cell(0,0) → this X in nm
  let _latticeOffsetY   = 0        // world-space Y shift: cell(0,0) → this Y in nm
  let _circleMeshes     = []       // { fill, ring, row, col, state }  state ∈ 'free'|'continuable'|'occupied'
  let _labelEntries     = []       // { spr, cv, ctx, tex, row, col } — canvas reused on selection change; parallel to _circleMeshes
  // helix_id → display index (design.helices position — user-determined creation order)
  let _sortedHelixIndexMap = new Map()
  const _selectionListeners = new Set()
  let _selected         = new Set()
  let _selectionOrder   = []       // 'row,col' keys in click/lasso order — determines provisional helix numbers
  let _hoverCell        = null
  let _visible          = false
  // ── Primitive-placement mode ─────────────────────────────────────────────────
  // When active, a fixed cross-section footprint follows the cursor and snaps its
  // anchor cell to the hovered cell; a left-click commits it as an additive extrude
  // (bundle-segment) via onPlace. Distinct from the per-cell selection extrude.
  let _placementMode    = false
  let _placementSpec    = null   // { cells, anchorCell, lengthBp, cellLengths?, centered?, strandFilter, ligateAdjacent, latticeType }
  // A primitive is "armed" the moment it's selected, even before any grid is shown:
  // on an existing structure we suppress the origin grid and wait for the user to pick
  // a plane (dropdown) or click a blunt end. _placementArmed stays true across that wait
  // so a blunt-end click knows to retarget (isPlacement() needs the grid actually shown).
  let _placementArmed   = false
  let _placementHasConflict = false
  let _previewEnabled   = false      // ghost-cylinder extrude preview on/off (driven by sidebar toggle)
  let _previewMeshes    = []         // reusable THREE.Mesh ghost cylinders (parallel to selected cells)
  let _cursorPx         = null     // { x, y } canvas-local pixels for proximity opacity
  let _canvasRect       = null     // cached getBoundingClientRect() — updated once per pointermove
  let _dynBounds        = null     // dynamic grid bounds — grows as cursor nears edges
  let _baseBounds       = null     // stable bounds from _computeGridBounds() (occupied + MARGIN)

  // ── Drag state ─────────────────────────────────────────────────────────────

  let _isDragging       = false    // handle drag
  let _isDragSelecting  = false    // lasso-select drag over cells (activated after >4px movement)
  let _pendingCellClick = false    // pointerdown landed on plane/cell but hasn't moved yet
  let _dragStartOffset  = 0
  let _dragPlane        = new THREE.Plane()
  let _dragStartPoint   = new THREE.Vector3()
  let _pointerDownPos   = null
  let _rightDownPos     = null

  const _raycaster    = new THREE.Raycaster()
  const _ndc          = new THREE.Vector2()
  const _tmp          = new THREE.Vector3()
  const _projVec      = new THREE.Vector3()   // reused for screen-space projection
  const _approxPlane  = new THREE.Plane()     // reused in _cursorGridApprox
  const _approxHitPt  = new THREE.Vector3()   // reused in _cursorGridApprox
  const _approxPlaneP = new THREE.Vector3()   // reused in _cursorGridApprox
  const _latQuat      = new THREE.Quaternion()// current lattice orientation — set by _refreshLatTransform
  const _latNudge     = new THREE.Vector3()   // current label offset     — set by _refreshLatTransform

  function _setNDC(e) {
    _canvasRect = canvas.getBoundingClientRect()
    _ndc.set(
      ((e.clientX - _canvasRect.left) / _canvasRect.width)  *  2 - 1,
      -((e.clientY - _canvasRect.top)  / _canvasRect.height) *  2 + 1,
    )
    _raycaster.setFromCamera(_ndc, _camera)
    _cursorPx = { x: e.clientX - _canvasRect.left, y: e.clientY - _canvasRect.top }
  }

  // ── Snapping ────────────────────────────────────────────────────────────────

  function _snap(val) { return Math.round(val / RISE) * RISE }

  // ── Plane sizing ────────────────────────────────────────────────────────────

  const PLANE_SIZE_MARGIN = 4.5  // nm — padding beyond outermost helix axis

  function _computePlaneDimensions() {
    const helices = getDesign?.()?.helices ?? []
    if (!helices.length) {
      // Default grid: cols 0..DEFAULT_COL_MAX, rows 0..DEFAULT_ROW_MAX (+ MARGIN on each side).
      // Centre of that range: col = DEFAULT_COL_MAX/2 = 5, row = DEFAULT_ROW_MAX/2 = 4.
      // Always HC when no design is loaded (_isSquareLattice returns false with no helices).
      const cx = (DEFAULT_COL_MAX / 2) * HONEYCOMB_COL_PITCH
      const cy = (DEFAULT_ROW_MAX / 2) * HONEYCOMB_ROW_PITCH
      return { width: 20, height: 20, cx, cy }
    }
    const t = { XY: ['x', 'y'], XZ: ['x', 'z'], YZ: ['y', 'z'] }[_plane] ?? ['x', 'y']
    let mn0 = Infinity, mx0 = -Infinity, mn1 = Infinity, mx1 = -Infinity
    for (const h of helices) {
      for (const pt of [h.axis_start, h.axis_end]) {
        const v0 = pt[t[0]], v1 = pt[t[1]]
        if (v0 < mn0) mn0 = v0; if (v0 > mx0) mx0 = v0
        if (v1 < mn1) mn1 = v1; if (v1 > mx1) mx1 = v1
      }
    }
    return {
      width:  Math.max((mx0 - mn0) + PLANE_SIZE_MARGIN * 2, 10),
      height: Math.max((mx1 - mn1) + PLANE_SIZE_MARGIN * 2, 10),
      cx: (mn0 + mx0) / 2,
      cy: (mn1 + mx1) / 2,
    }
  }

  /**
   * Compute slice plane dimensions for the unfolded cross-section layout.
   * In unfold mode all helix midpoints converge to (x=0, y=−row×spacing),
   * so the lateral footprint collapses to nearly a point in X and stretches
   * vertically by N×spacing.  Only meaningful for XY-plane (Z-axis bundles).
   */
  function _computeUnfoldDimensions() {
    const { currentDesign, unfoldSpacing = 3.0 } = store.getState()
    const nHelices = currentDesign?.helices?.length ?? 0
    if (!nHelices || _plane !== 'XY') return _computePlaneDimensions()
    const spacing = unfoldSpacing
    return {
      width:  3,
      height: Math.max((nHelices - 1) * spacing + PLANE_SIZE_MARGIN * 2, 10),
      cx:     0,
      cy:     -(nHelices - 1) * spacing / 2,
    }
  }

  /** Linearly interpolate between 3D and unfold dimensions at lerp factor t. */
  function _computeLerpedDimensions(t) {
    const d3 = _computePlaneDimensions()
    if (t === 0) return d3
    const du = _computeUnfoldDimensions()
    return {
      width:  d3.width  + (du.width  - d3.width)  * t,
      height: d3.height + (du.height - d3.height) * t,
      cx:     d3.cx     + (du.cx     - d3.cx)     * t,
      cy:     d3.cy     + (du.cy     - d3.cy)     * t,
    }
  }

  function _resizePlane() {
    const { width, height, cx, cy } = _computeLerpedDimensions(_unfoldT)
    _planeW = width
    _planeH = height
    // Set lateral center: centroid of all helix positions in the plane's two tangent axes.
    if      (_plane === 'XY') _lateralCenter.set(cx, cy, 0)
    else if (_plane === 'XZ') _lateralCenter.set(cx, 0,  cy)
    else                      _lateralCenter.set(0,  cx, cy)
    _planeMesh.geometry.dispose()
    _planeMesh.geometry = new THREE.BoxGeometry(width, height, RISE)
    _borderMesh.geometry.dispose()
    _borderMesh.geometry = new THREE.EdgesGeometry(new THREE.BoxGeometry(width, height, RISE))
  }

  // ── BP corner label sprites ──────────────────────────────────────────────────

  const _BP_LABEL_W  = 128   // canvas pixels
  const _BP_LABEL_H  = 40
  const _BP_LABEL_NM = 1.1   // sprite height in world units (nm)

  /** Create a reusable sprite whose canvas texture can be redrawn. */
  function _makeBpLabelSprite() {
    const cv  = document.createElement('canvas')
    cv.width  = _BP_LABEL_W
    cv.height = _BP_LABEL_H
    const tex = new THREE.CanvasTexture(cv)
    tex.needsUpdate = true
    const mat = new THREE.SpriteMaterial({
      map: tex, transparent: true, depthWrite: false, depthTest: false,
    })
    const spr = new THREE.Sprite(mat)
    const aspect = _BP_LABEL_W / _BP_LABEL_H
    spr.scale.set(_BP_LABEL_NM * aspect, _BP_LABEL_NM, 1)
    spr.frustumCulled = false
    spr.renderOrder   = 999
    spr.visible       = false
    spr.userData._canvas = cv
    return spr
  }

  /** Redraw both bp-corner sprites with just the bp number. */
  function _updateBpLabelText(bp) {
    const text = String(bp)
    for (const spr of [_bpLabelLeft, _bpLabelRight]) {
      const cv  = spr.userData._canvas
      const ctx = cv.getContext('2d')
      ctx.clearRect(0, 0, cv.width, cv.height)
      ctx.font = 'bold 22px sans-serif'
      const tw = ctx.measureText(text).width
      // Subtle semi-transparent pill
      const pad = 6, r = 6
      const x0 = (cv.width - tw - pad * 2) / 2, y0 = 3, w = tw + pad * 2, h = cv.height - 6
      ctx.beginPath()
      ctx.moveTo(x0 + r, y0)
      ctx.lineTo(x0 + w - r, y0)
      ctx.arcTo(x0 + w, y0, x0 + w, y0 + r, r)
      ctx.lineTo(x0 + w, y0 + h - r)
      ctx.arcTo(x0 + w, y0 + h, x0 + w - r, y0 + h, r)
      ctx.lineTo(x0 + r, y0 + h)
      ctx.arcTo(x0, y0 + h, x0, y0 + h - r, r)
      ctx.lineTo(x0, y0 + r)
      ctx.arcTo(x0, y0, x0 + r, y0, r)
      ctx.closePath()
      ctx.fillStyle = 'rgba(8,16,32,0.65)'
      ctx.fill()
      ctx.fillStyle    = 'rgba(200,220,255,0.90)'
      ctx.textAlign    = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(text, cv.width / 2, cv.height / 2)
      spr.material.map.needsUpdate = true
    }
  }

  const _bpLabelLeft  = _makeBpLabelSprite()
  const _bpLabelRight = _makeBpLabelSprite()
  _root.add(_bpLabelLeft)
  _root.add(_bpLabelRight)

  // ── Deformed mode helpers ───────────────────────────────────────────────────

  /** Cell world position using the deformed cross-section frame. */
  function _cellWorldPosDeformed(row, col) {
    let lx, ly
    if (_isSquareLattice()) {
      lx = col * SQUARE_HELIX_SPACING
      ly = row * SQUARE_HELIX_SPACING
    } else {
      lx = col * HONEYCOMB_COL_PITCH
      const _odd = (((row + col) % 2) + 2) % 2
      ly = row * HONEYCOMB_ROW_PITCH + (_odd ? HONEYCOMB_LATTICE_RADIUS : 0)
    }
    const go = new THREE.Vector3(..._deformedFrame.grid_origin)
    const fr = new THREE.Vector3(..._deformedFrame.frame_right)
    const fu = new THREE.Vector3(..._deformedFrame.frame_up)
    return go.clone().addScaledVector(fr, lx).addScaledVector(fu, ly)
  }

  /**
   * Cell state in deformed mode: uses 3-D proximity of deformed helix endpoints.
   * Falls back to 'free' if no axes available.
   */
  function _cellStateDeformed(row, col) {
    const design    = getDesign?.()
    const helixAxes = getHelixAxes?.()
    if (!design || !helixAxes) return 'free'

    const cellPos = _cellWorldPosDeformed(row, col)
    const TOL = 0.5  // nm

    for (const h of design.helices) {
      const ax = helixAxes[h.id]
      if (!ax) continue
      const endPt   = new THREE.Vector3(...ax.end)
      const startPt = new THREE.Vector3(...ax.start)
      if (cellPos.distanceTo(endPt) < TOL || cellPos.distanceTo(startPt) < TOL) {
        return _continuationMode ? 'continuable' : 'occupied'
      }
    }
    return 'free'
  }

  // ── Position update ─────────────────────────────────────────────────────────

  function _updatePosition() {
    if (_deformedFrame) {
      const origin  = new THREE.Vector3(..._deformedFrame.grid_origin)
      const axisDir = new THREE.Vector3(..._deformedFrame.axis_dir).normalize()
      const quat    = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), axisDir)

      _planeMesh.position.copy(origin)
      _planeMesh.quaternion.copy(quat)
      _borderMesh.position.copy(origin)
      _borderMesh.quaternion.copy(quat)

      const fr = new THREE.Vector3(..._deformedFrame.frame_right)
      const fu = new THREE.Vector3(..._deformedFrame.frame_up)
      _handleGroup.position.copy(
        origin.clone().addScaledVector(fr, LATTICE_CX).addScaledVector(fu, LATTICE_CY),
      )

      const up    = new THREE.Vector3(0, 1, 0)
      const qFwd  = new THREE.Quaternion().setFromUnitVectors(up, axisDir)
      const qBack = new THREE.Quaternion().setFromUnitVectors(up, axisDir.clone().negate())
      _coneFwd.position.copy(axisDir.clone().multiplyScalar(1.3))
      _coneFwd.quaternion.copy(qFwd)
      _coneBack.position.copy(axisDir.clone().negate().multiplyScalar(1.3))
      _coneBack.quaternion.copy(qBack)
      return
    }

    const cfg = PLANE_CFG[_plane]

    // Plane mesh at offset along normal + lateral centroid of helix cross-section
    _planeMesh.position.copy(cfg.normal).multiplyScalar(_offset).add(_lateralCenter)
    _planeMesh.setRotationFromEuler(cfg.rotation)
    _borderMesh.position.copy(_planeMesh.position)
    _borderMesh.setRotationFromEuler(cfg.rotation)

    // Handle at lattice centre + offset along normal (lateral center is zero in non-read-only mode)
    _handleGroup.position.copy(cfg.handleCenter(_offset)).add(_lateralCenter)

    // Orient cones along +normal / -normal
    const up = new THREE.Vector3(0, 1, 0)
    const qFwd  = new THREE.Quaternion().setFromUnitVectors(up, cfg.normal)
    const qBack = new THREE.Quaternion().setFromUnitVectors(up, cfg.normal.clone().negate())
    _coneFwd.position.copy(cfg.normal.clone().multiplyScalar(1.3))
    _coneFwd.quaternion.copy(qFwd)
    _coneBack.position.copy(cfg.normal.clone().negate().multiplyScalar(1.3))
    _coneBack.quaternion.copy(qBack)

    // Reposition lattice circles and labels if visible
    if (_latticeMode) {
      const nudge = _labelNudge()
      for (let i = 0; i < _circleMeshes.length; i++) {
        const { fill, ring, row, col } = _circleMeshes[i]
        const pos = cellWorldPos(row, col, _plane, _offset, _latticeOffsetX, _latticeOffsetY)
        fill.position.copy(pos)
        ring.position.copy(pos)
        if (i < _labelEntries.length) _labelEntries[i].spr.position.copy(pos).add(nudge)
      }
      _updatePreview()   // cells moved (e.g. handle drag) → follow with the ghost
    }

    if (_readOnly && _visible) {
      onOffsetChange?.(_offset, _plane)

      // Position bp-corner labels at upper-left and upper-right of the plane.
      // The plane's local axes in world space: use the rotation of _planeMesh.
      const halfW   = _planeW / 2
      const halfH   = _planeH / 2
      const insetX  = _BP_LABEL_NM * (_BP_LABEL_W / _BP_LABEL_H) * 0.55
      const insetY  = _BP_LABEL_NM * 0.55

      // Build local-space corner offsets, then rotate to world space.
      const localL = new THREE.Vector3(-halfW + insetX,  halfH - insetY, 0)
      const localR = new THREE.Vector3( halfW - insetX,  halfH - insetY, 0)
      localL.applyEuler(cfg.rotation)
      localR.applyEuler(cfg.rotation)

      // Translate to plane's world position (offset along normal + lateral centroid).
      const planePos = cfg.normal.clone().multiplyScalar(_offset).add(_lateralCenter)
      _bpLabelLeft.position.copy(planePos).add(localL)
      _bpLabelRight.position.copy(planePos).add(localR)

      const bp = Math.round(_offset / RISE)
      _updateBpLabelText(bp)
      _bpLabelLeft.visible  = true
      _bpLabelRight.visible = true
    }
  }

  // ── Lattice ────────────────────────────────────────────────────────────────

  // Returns 'free' | 'continuable' | 'occupied'
  function _cellState(row, col) {
    if (_deformedFrame) return _cellStateDeformed(row, col)

    const helices = getDesign?.()?.helices ?? []
    const cfg     = PLANE_CFG[_plane]
    const tol     = RISE * 0.05

    for (const h of helices) {
      // Match by grid_pos when available (works for any ID format, including h_sc_*).
      // Fall back to ID parsing for legacy helices without grid_pos.
      let hRow, hCol
      if (h.grid_pos) {
        ;[hRow, hCol] = h.grid_pos
      } else {
        const m = /^h_(?:XY|XZ|YZ)_(-?\d+)_(-?\d+)/.exec(h.id)
        if (!m) continue
        hRow = parseInt(m[1], 10); hCol = parseInt(m[2], 10)
      }
      if (hRow !== row || hCol !== col) continue
      const [lo, hi] = cfg.axisRange(h)
      // Helix ends exactly at this offset → continuable in continuation mode
      if (Math.abs(hi - _offset) < tol || Math.abs(lo - _offset) < tol) {
        return _continuationMode ? 'continuable' : 'occupied'
      }
      // Helix strictly spans this offset → always occupied
      if (_offset > lo + tol && _offset < hi - tol) return 'occupied'
    }
    return 'free'
  }

  // Compute row/col extent of existing helices + margin.
  // Uses grid_pos when available; falls back to ID parsing for legacy helices.
  function _computeGridBounds() {
    const helices = getDesign?.()?.helices ?? []
    let minRow = 0, maxRow = DEFAULT_ROW_MAX
    let minCol = 0, maxCol = DEFAULT_COL_MAX
    let found = false
    for (const h of helices) {
      let row, col
      if (h.grid_pos) {
        ;[row, col] = h.grid_pos
      } else {
        const m = /^h_(?:XY|XZ|YZ)_(-?\d+)_(-?\d+)/.exec(h.id)
        if (!m) continue
        row = parseInt(m[1], 10); col = parseInt(m[2], 10)
      }
      if (!isFinite(row) || !isFinite(col)) continue
      if (!found) {
        minRow = maxRow = row
        minCol = maxCol = col
        found = true
      } else {
        minRow = Math.min(minRow, row); maxRow = Math.max(maxRow, row)
        minCol = Math.min(minCol, col); maxCol = Math.max(maxCol, col)
      }
    }
    return {
      rowStart: minRow - MARGIN,
      rowEnd:   maxRow + MARGIN,
      colStart: minCol - MARGIN,
      colEnd:   maxCol + MARGIN,
    }
  }

  // Returns 0–1: 1 = cursor is close (full opacity), 0 = cursor is far / absent
  function _proximityFactor(worldPos) {
    if (!_cursorPx || !_canvasRect) return 0
    _projVec.copy(worldPos).project(camera)
    const sx   = (_projVec.x *  0.5 + 0.5) * _canvasRect.width
    const sy   = (_projVec.y * -0.5 + 0.5) * _canvasRect.height
    // During box selection, brighten the entire box with the usual soft halo
    // outside its edges, rather than leaving the far end of the drag dim.
    let dist = Math.hypot(sx - _cursorPx.x, sy - _cursorPx.y)
    if (_boxDrag?.moved) {
      const { start, end } = _boxDrag
      const x = sx + _canvasRect.left, y = sy + _canvasRect.top
      dist = Math.hypot(
        Math.max(Math.min(start.x, end.x) - x, 0, x - Math.max(start.x, end.x)),
        Math.max(Math.min(start.y, end.y) - y, 0, y - Math.max(start.y, end.y)),
      )
    }
    if (dist <= PROX_FULL_PX) return 1
    if (dist >= PROX_FADE_PX) return 0
    return (PROX_FADE_PX - dist) / (PROX_FADE_PX - PROX_FULL_PX)
  }

  /** Return 0-based helix index for the occupied cell (row, col), or null if not found. */
  function _helixNumberForCell(row, col) {
    const design = getDesign?.()
    if (!design?.helices) return null
    if (_deformedFrame) {
      // Deformed mode: find helix whose deformed endpoint is nearest to this cell position.
      // Use design-order index so deformed labels match cadnano editor + pathview.
      const helixAxes = getHelixAxes?.()
      if (!helixAxes) return null
      const cellPos = _cellWorldPosDeformed(row, col)
      const TOL = 0.6
      for (const h of design.helices) {
        const ax = helixAxes[h.id]
        if (!ax) continue
        if (cellPos.distanceTo(new THREE.Vector3(...ax.end))   < TOL ||
            cellPos.distanceTo(new THREE.Vector3(...ax.start)) < TOL) {
          return _sortedHelixIndexMap.get(h.id) ?? null
        }
      }
      return null
    }
    // Normal mode: find helix at this (row, col) and return its design-order index.
    const isHC = !design.lattice_type || design.lattice_type === 'HONEYCOMB'
    for (const h of design.helices) {
      let hRow, hCol
      if (h.grid_pos) {
        ;[hRow, hCol] = h.grid_pos
      } else {
        const RE = /^h_(?:XY|XZ|YZ)_(-?\d+)_(-?\d+)/
        const m  = RE.exec(h.id)
        if (m) { hRow = parseInt(m[1]); hCol = parseInt(m[2]) }
        else {
          const pitch = isHC ? 2.6 : 2.25
          hRow = Math.round(h.axis_start.y / pitch)
          hCol = Math.round(h.axis_start.x / pitch)
        }
      }
      if (hRow === row && hCol === col) return _sortedHelixIndexMap.get(h.id) ?? null
    }
    return null
  }

  // Small nudge vector to put labels in front of the plane face (avoids z-fighting)
  function _labelNudge() {
    if (_deformedFrame) {
      return new THREE.Vector3(..._deformedFrame.axis_dir).normalize().multiplyScalar(0.05)
    }
    return PLANE_CFG[_plane].normal.clone().multiplyScalar(0.05)
  }

  // Convert current raycaster ray to an approximate grid (row, col) on the slice plane.
  // Returns null in deformed mode or if the ray misses the plane. Zero allocations.
  function _cursorGridApprox() {
    if (_deformedFrame) return null
    const planeNorm = PLANE_CFG[_plane].normal
    _approxPlaneP.copy(planeNorm).multiplyScalar(_offset).add(_lateralCenter)
    _approxPlane.setFromNormalAndCoplanarPoint(planeNorm, _approxPlaneP)
    if (!_raycaster.ray.intersectPlane(_approxPlane, _approxHitPt)) return null
    let lx = _plane === 'YZ' ? _approxHitPt.y : _approxHitPt.x
    let ly = _plane === 'XY' ? _approxHitPt.y : _approxHitPt.z
    lx -= _latticeOffsetX
    ly -= _latticeOffsetY
    if (_isSquareLattice()) {
      return { row: Math.round(ly / SQUARE_HELIX_SPACING), col: Math.round(lx / SQUARE_HELIX_SPACING) }
    } else {
      return { row: Math.round(ly / HONEYCOMB_ROW_PITCH), col: Math.round(lx / HONEYCOMB_COL_PITCH) }
    }
  }

  // Update _latQuat and _latNudge from current plane/deformed state.
  function _refreshLatTransform() {
    if (_deformedFrame) {
      const axisDir = new THREE.Vector3(..._deformedFrame.axis_dir).normalize()
      _latQuat.setFromUnitVectors(new THREE.Vector3(0, 0, 1), axisDir)
      _latNudge.set(..._deformedFrame.axis_dir).normalize().multiplyScalar(0.05)
    } else {
      _latQuat.copy(PLANE_CFG[_plane].latticeQuat)
      _latNudge.copy(PLANE_CFG[_plane].normal).multiplyScalar(0.05)
    }
  }

  // Add a single cell mesh + label to the scene without clearing anything.
  function _addCell(row, col) {
    if (!isValidCell(row, col)) return
    const state = _cellState(row, col)
    const pos   = _deformedFrame
      ? _cellWorldPosDeformed(row, col)
      : cellWorldPos(row, col, _plane, _offset, _latticeOffsetX, _latticeOffsetY)

    const baseColor = state === 'occupied'    ? C_OCCUPIED
                    : state === 'continuable' ? C_CONTINUABLE
                    :                           _freeColor(row, col)

    const fillMat = new THREE.MeshBasicMaterial({
      color: baseColor.clone(), transparent: true,
      opacity: state === 'occupied' ? FILL_MIN_OCC : FILL_MIN_FREE,
      side: THREE.DoubleSide,
    })
    const fill = new THREE.Mesh(_circleGeo, fillMat)
    fill.position.copy(pos)
    fill.quaternion.copy(_latQuat)
    fill.userData = { row, col, state }

    const ringMat = new THREE.MeshBasicMaterial({
      color: baseColor.clone(), transparent: true,
      opacity: state === 'occupied' ? RING_MIN_OCC : RING_MIN_FREE,
      side: THREE.DoubleSide,
    })
    const ring = new THREE.Mesh(_ringGeo, ringMat)
    ring.position.copy(pos)
    ring.quaternion.copy(_latQuat)
    ring.userData = { row, col, state }

    _latGroup.add(fill)
    _latGroup.add(ring)
    fill.layers.set(displayLayer()); ring.layers.set(displayLayer())
    _circleMeshes.push({ fill, ring, row, col, state })

    const entry = _makeLabelEntry(row, col)
    if (state === 'occupied' || state === 'continuable') {
      const num = _helixNumberForCell(row, col)
      if (num !== null) _drawNumberLabel(entry.cv, entry.ctx, entry.tex, num)
    }
    entry.spr.position.copy(pos).add(_latNudge)
    _latGroup.add(entry.spr)
    entry.spr.layers.set(displayLayer())
    _labelEntries.push(entry)
  }

  // Add only the cells in newBounds that are not already in prevBounds — no full rebuild.
  function _appendCells(prevBounds, newBounds) {
    _refreshLatTransform()
    const { rowStart, rowEnd, colStart, colEnd } = newBounds
    const { rowStart: pr, rowEnd: pr2, colStart: pc, colEnd: pc2 } = prevBounds
    // New rows above old range (full new width)
    for (let r = rowStart; r < pr; r++)
      for (let c = colStart; c <= colEnd; c++) _addCell(r, c)
    // New rows below old range (full new width)
    for (let r = pr2 + 1; r <= rowEnd; r++)
      for (let c = colStart; c <= colEnd; c++) _addCell(r, c)
    // New cols left, existing rows only
    for (let r = pr; r <= pr2; r++)
      for (let c = colStart; c < pc; c++) _addCell(r, c)
    // New cols right, existing rows only
    for (let r = pr; r <= pr2; r++)
      for (let c = pc2 + 1; c <= colEnd; c++) _addCell(r, c)
  }

  // Expand the visible grid when the cursor approaches a boundary, up to ±HARD_LIMIT.
  function _maybeExpandGrid(cursorCell) {
    if (!cursorCell || !_dynBounds || !_baseBounds) return
    const { row, col } = cursorCell
    let { rowStart, rowEnd, colStart, colEnd } = _dynBounds
    let changed = false
    if (row - rowStart < EDGE_TRIGGER && rowStart > -HARD_LIMIT) {
      rowStart = Math.max(rowStart - EDGE_EXPAND, -HARD_LIMIT); changed = true
    }
    if (rowEnd - row < EDGE_TRIGGER && rowEnd < HARD_LIMIT) {
      rowEnd = Math.min(rowEnd + EDGE_EXPAND, HARD_LIMIT); changed = true
    }
    if (col - colStart < EDGE_TRIGGER && colStart > -HARD_LIMIT) {
      colStart = Math.max(colStart - EDGE_EXPAND, -HARD_LIMIT); changed = true
    }
    if (colEnd - col < EDGE_TRIGGER && colEnd < HARD_LIMIT) {
      colEnd = Math.min(colEnd + EDGE_EXPAND, HARD_LIMIT); changed = true
    }
    if (!changed) return
    const prevBounds = { ..._dynBounds }
    _dynBounds = { rowStart, rowEnd, colStart, colEnd }
    _appendCells(prevBounds, _dynBounds)
    _updateCircleColors()
    _updateLabels()
  }

  function _buildLattice() {
    _clearLattice()

    // Rebuild index map: helix display index = its position in design.helices (user-determined).
    {
      const design = getDesign?.()
      _sortedHelixIndexMap = new Map()
      if (design?.helices) {
        design.helices.forEach((h, i) => _sortedHelixIndexMap.set(h.id, h.label ?? i))
      }
    }

    // Pick cell helpers based on the current design's lattice type.
    const sq = _isSquareLattice()
    isValidCell  = sq ? isValidSquareCell  : isValidHoneycombCell
    cellWorldPos = sq ? squareCellWorldPos : honeycombCellWorldPos

    // Compute lattice origin: the world-space XY position of cell (0,0).
    // Derived from a helix with a known grid_pos by inverting the cell formula.
    // Without this offset the lattice is anchored at (0,0) and won't align with
    // designs that have been translated (e.g. after re-centering on import).
    _latticeOffsetX = 0
    _latticeOffsetY = 0
    const _helices = getDesign?.()?.helices ?? []
    for (const h of _helices) {
      if (!h.grid_pos) continue
      const [r, c] = h.grid_pos
      if (sq) {
        _latticeOffsetX = h.axis_start.x - c * SQUARE_HELIX_SPACING
        _latticeOffsetY = h.axis_start.y - r * SQUARE_HELIX_SPACING
      } else {
        const odd = (((r + c) % 2) + 2) % 2
        _latticeOffsetX = h.axis_start.x - c * HONEYCOMB_COL_PITCH
        _latticeOffsetY = h.axis_start.y - r * HONEYCOMB_ROW_PITCH - (odd ? HONEYCOMB_LATTICE_RADIUS : 0)
      }
      break
    }

    _baseBounds = _computeGridBounds()
    if (!_dynBounds) {
      _dynBounds = { ..._baseBounds }
    } else {
      // Merge: never let _dynBounds shrink below what the design now requires
      _dynBounds = {
        rowStart: Math.min(_dynBounds.rowStart, _baseBounds.rowStart),
        rowEnd:   Math.max(_dynBounds.rowEnd,   _baseBounds.rowEnd),
        colStart: Math.min(_dynBounds.colStart, _baseBounds.colStart),
        colEnd:   Math.max(_dynBounds.colEnd,   _baseBounds.colEnd),
      }
    }
    const { rowStart, rowEnd, colStart, colEnd } = _dynBounds

    _refreshLatTransform()
    for (let row = rowStart; row <= rowEnd; row++)
      for (let col = colStart; col <= colEnd; col++)
        _addCell(row, col)
    // In interactive (non-read-only) mode, center the plane mesh on the design's XY
    // centroid so it visually tracks the design even when helices are not near origin.
    // (Read-only mode does this via _resizePlane; deformed mode uses grid_origin.)
    if (!_readOnly && !_deformedFrame && _helices.length) {
      const xs = _helices.map(h => h.axis_start.x)
      const ys = _helices.map(h => h.axis_start.y)
      const cx = (Math.min(...xs) + Math.max(...xs)) / 2
      const cy = (Math.min(...ys) + Math.max(...ys)) / 2
      if      (_plane === 'XY') _lateralCenter.set(cx, cy, 0)
      else if (_plane === 'XZ') _lateralCenter.set(cx, 0, cy)
      else                      _lateralCenter.set(0, cx, cy)
      _updatePosition()  // reposition plane mesh at design center
    }

    _latGroup.visible = true
    _updatePreview()
  }

  function _clearLattice() {
    _hidePreview()
    for (const { fill, ring } of _circleMeshes) {
      fill.material.dispose()
      ring.material.dispose()
      _latGroup.remove(fill)
      _latGroup.remove(ring)
    }
    for (const { spr } of _labelEntries) {
      spr.material.map?.dispose()
      spr.material.dispose()
      _latGroup.remove(spr)
    }
    _circleMeshes = []
    _labelEntries = []
    _selected.clear()
    _selectionOrder = []
    _hoverCell = null
    _latGroup.visible = false
  }

  function _updateCircleColors() {
    _updateSelectionHint()
    for (const { fill, ring, row, col, state } of _circleMeshes) {
      const key     = `${row},${col}`
      const isSel   = _selected.has(key)
      const isHover = _hoverCell?.row === row && _hoverCell?.col === col
      const prox    = _proximityFactor(fill.position)

      if (state === 'occupied') {
        // Occupied: dim at all times, slightly brighter near cursor
        fill.material.opacity = FILL_MIN_OCC + prox * (FILL_MAX_OCC - FILL_MIN_OCC)
        ring.material.opacity = RING_MIN_OCC + prox * (RING_MAX_OCC - RING_MIN_OCC)
        continue
      }

      // Selected: always fully visible regardless of cursor proximity
      if (isSel) {
        fill.material.color.copy(C_SELECTED)
        fill.material.opacity = 0.9
        ring.material.color.copy(C_SELECTED)
        ring.material.opacity = 1.0
        continue
      }

      const baseColor = state === 'continuable' ? C_CONTINUABLE : _freeColor(row, col)

      if (_boxDrag?.candidates.has(key)) {
        // A subtle blue tint previews inclusion without looking committed.
        fill.material.color.copy(baseColor).lerp(C_SELECTED, 0.35)
        fill.material.opacity = 0.65
        ring.material.color.copy(baseColor).lerp(C_SELECTED, 0.35)
        ring.material.opacity = RING_MAX_FREE
      } else if (isHover && !_boxDrag) {
        fill.material.color.copy(C_HOVER)
        fill.material.opacity = 0.75
        ring.material.color.copy(baseColor)
        ring.material.opacity = RING_MAX_FREE
      } else {
        fill.material.color.copy(baseColor)
        fill.material.opacity = FILL_MIN_FREE + prox * (FILL_MAX_FREE - FILL_MIN_FREE)
        ring.material.color.copy(baseColor)
        ring.material.opacity = RING_MIN_FREE + prox * (RING_MAX_FREE - RING_MIN_FREE)
      }
    }
  }

  // ── Extrude preview (ghost cylinders) ────────────────────────────────────────

  /** Absolute bp length from the context-menu inputs (defaults to 1 if blank). */
  function _previewLengthBp() {
    const rawVal = parseFloat(_sliceLengthInput?.value ?? '')
    if (isNaN(rawVal)) return 0
    const unit = _sliceUnitSelect?.value ?? 'bp'
    // Return the TRUE magnitude — 0 stays 0 (no `|| 1` fallback) so a 0-length
    // selection shows no preview ghost. The preview only appears once the user
    // enters a non-zero length.
    return unit === 'bp'
      ? Math.abs(Math.trunc(rawVal))
      : Math.max(0, Math.round(Math.abs(rawVal) / RISE))
  }

  /** Hide all ghost meshes without disposing them (kept for reuse). */
  function _hidePreview() {
    for (const m of _previewMeshes) m.visible = false
  }

  /** Grow the ghost-mesh pool to at least n meshes. */
  function _ensurePreviewCount(n) {
    while (_previewMeshes.length < n) {
      const m = new THREE.Mesh(_previewCylGeo, _previewMat)
      m.frustumCulled = false
      m.renderOrder = 4
      _previewGroup.add(m)
      m.layers.set(displayLayer())
      _previewMeshes.push(m)
    }
  }

  /**
   * World extrude direction for one selected cell: plane normal (or deformed axis)
   * × the ±dir sign.  Blunt-end continuations default the sign to "away from the
   * body" (set by showAtEnd/showDeformed: −1 near, +1 far), so the default ghost
   * grows outward.  Flipping the sign points it the other way; if that runs into an
   * existing helix, _cellExtrudeConflict flags it red and _doExtrude blocks it.
   * (This matches the backend: away-direction continuations hit the backward/forward
   * branch and ligate; into-body extrudes are prevented before reaching the backend.)
   */
  function _extrudeDirForCell(_cm) {
    const base = _deformedFrame
      ? new THREE.Vector3(..._deformedFrame.axis_dir)
      : PLANE_CFG[_plane].normal.clone()
    return base.multiplyScalar(_sliceDirSign).normalize()
  }

  /**
   * Would extruding `lengthNm` from (row,col) along `dir` overlap existing DNA in
   * that lattice cell?  Compares the new segment's axis interval against every
   * existing helix interval at the cell, with a ~0.4-bp strip at each end so a
   * boundary touch at the ligation point is NOT a conflict.  Deformed mode: skipped (v1).
   */
  function _cellExtrudeConflict(row, col, dir, lengthNm, centerNm = null) {
    if (_deformedFrame) return false
    const comp   = _plane === 'XY' ? 'z' : _plane === 'XZ' ? 'y' : 'x'
    const dComp  = dir.dot(PLANE_CFG[_plane].normal)   // ±1
    // Circle: the helix is centred on the disc mid-line at centerNm (spans ±L/2);
    // otherwise it extrudes from the plane in one direction.
    const c0 = centerNm != null ? centerNm - lengthNm / 2 : _offset
    const c1 = centerNm != null ? centerNm + lengthNm / 2 : _offset + dComp * lengthNm
    const eps = RISE * 0.4
    const gLo = Math.min(c0, c1) + eps
    const gHi = Math.max(c0, c1) - eps
    if (gHi <= gLo) return false
    for (const h of (getDesign?.()?.helices ?? [])) {
      let hRow, hCol
      if (h.grid_pos) { [hRow, hCol] = h.grid_pos }
      else {
        const m = /^h_(?:XY|XZ|YZ)_(-?\d+)_(-?\d+)/.exec(h.id)
        if (!m) continue
        hRow = parseInt(m[1], 10); hCol = parseInt(m[2], 10)
      }
      if (hRow !== row || hCol !== col) continue
      const hLo = Math.min(h.axis_start[comp], h.axis_end[comp])
      const hHi = Math.max(h.axis_start[comp], h.axis_end[comp])
      if (gLo < hHi && gHi > hLo) return true   // interiors overlap → would clash
    }
    return false
  }

  /** True if any selected cell's extrude would overlap existing DNA (used to block apply). */
  function _anySelectedConflict() {
    if (_deformedFrame) return false
    const absBp = _previewLengthBp()
    if (!absBp) return false
    const lengthNm = absBp * RISE
    for (const cm of _circleMeshes) {
      if (!_selected.has(`${cm.row},${cm.col}`)) continue
      if (_cellExtrudeConflict(cm.row, cm.col, _extrudeDirForCell(cm), lengthNm)) return true
    }
    return false
  }

  /**
   * Rebuild/reposition the ghost cylinders for the current selection.  Each selected
   * cell gets a unit cylinder at the cell's world position, scaled to length_bp × RISE,
   * pointing the way the extrude will grow (see _extrudeDirForCell).  Cells whose
   * extrude would overlap existing DNA are drawn RED (and _previewHasConflict is set).
   *
   * Length-gated (2026-06-11): the preview appears ONLY once a non-zero length is
   * entered — the default length is 0, so selecting cells doesn't paint ghosts over
   * them.  No on/off checkbox; it's purely a function of (cells selected × length>0).
   * Cleared when the lattice is hidden, read-only, the panel is closed, nothing is
   * selected, or the length is 0.
   */
  function _updatePreview() {
    _previewHasConflict = false
    if (!_latticeMode || _readOnly || !_extrudeUiOpen) { _hidePreview(); return }
    const selected = _circleMeshes.filter(c => _selected.has(`${c.row},${c.col}`))
    const absBp = _previewLengthBp()
    if (!selected.length || !absBp) { _hidePreview(); return }   // length 0 → no ghosts

    const lengthNm = absBp * RISE
    _ensurePreviewCount(selected.length)
    for (let i = 0; i < _previewMeshes.length; i++) {
      const m = _previewMeshes[i]
      if (i >= selected.length) { m.visible = false; continue }
      const cell = selected[i]
      const dir  = _extrudeDirForCell(cell)
      const conflict = _cellExtrudeConflict(cell.row, cell.col, dir, lengthNm)
      if (conflict) _previewHasConflict = true
      _previewQuat.setFromUnitVectors(_PREVIEW_UP, dir)
      m.visible  = true
      m.material = conflict ? _previewConflictMat : _previewMat
      m.scale.set(1, lengthNm, 1)
      m.quaternion.copy(_previewQuat)
      // Cylinder is centred on its axis → offset by half-length so it starts at the cell.
      m.position.copy(cell.fill.position).addScaledVector(dir, lengthNm / 2)
    }
  }

  // ── Primitive placement ─────────────────────────────────────────────────────

  const _placementPlane = new THREE.Plane()
  const _placementPt    = new THREE.Vector3()

  /** Where the cursor ray meets the current lattice plane (world), or null. */
  function _cursorPlanePoint() {
    if (_deformedFrame) {
      const n = new THREE.Vector3(..._deformedFrame.axis_dir).normalize()
      _placementPlane.setFromNormalAndCoplanarPoint(n, _tmp.set(..._deformedFrame.grid_origin))
      return _raycaster.ray.intersectPlane(_placementPlane, _placementPt) ? _placementPt : null
    }
    const n = PLANE_CFG[_plane].normal
    _placementPlane.setFromNormalAndCoplanarPoint(n, _tmp.copy(n).multiplyScalar(_offset))
    return _raycaster.ray.intersectPlane(_placementPlane, _placementPt) ? _placementPt : null
  }

  /** Canonical _placementSpec shape from a caller spec (shared by arm + showPlacement). */
  function _normalizeSpec(spec) {
    return {
      cells: spec.cells, anchorCell: spec.anchorCell, lengthBp: spec.lengthBp ?? 0,
      // Parametric circle: per-cell lengths (parallel to cells) + helices centred on
      // the slice plane. Absent for the fixed uniform-length primitives.
      cellLengths: spec.cellLengths ?? null,
      centered: spec.centered ?? false,
      strandFilter: spec.strandFilter ?? 'both',
      ligateAdjacent: spec.ligateAdjacent ?? true,
      latticeType: spec.latticeType ?? 'HONEYCOMB',
      // ── Escape hatch for non-segment placements (cluster paste) ──────────────
      // 'segment' (the default) draws the pooled ghost cylinders and commits via
      // onPlace. Any other kind delegates the ghost drawing (onGhostUpdate) and the
      // commit (onPlacePaste) to the caller, while still reusing this module's hover
      // raycast, anchor snapping and occupied-cell conflict detection.
      commitKind: spec.commitKind ?? 'segment',
      onGhostUpdate: spec.onGhostUpdate ?? null,
      // Override the anchor-snap candidate rule. Cluster paste needs even (row+col)
      // parity on BOTH lattices (it grafts helices verbatim, so an odd SQUARE shift
      // keeps the shape but inverts every polarity) — stricter than
      // validParityCandidates, whose question is only "does the shape survive".
      candidateCells: spec.candidateCells ?? null,
    }
  }

  /** True when an existing helix occupies this lattice cell, at ANY bp range.
   *
   * Reads the DESIGN, not `_circleMeshes`: a circle's state is computed at the current
   * slice offset, so a helix spanning z=2.3–14 nm reads 'free' at offset 0. Cluster
   * paste is offset-independent (Δbp=0, whole helices), and this must agree exactly
   * with the backend's collision guard, which compares helix `grid_pos`. */
  function _cellOccupied(row, col) {
    const helices = getDesign?.()?.helices ?? []
    return helices.some(h => h.grid_pos && h.grid_pos[0] === row && h.grid_pos[1] === col)
  }

  /** Cell world position for the placement ghost/snap — deformed frame when active, else flat. */
  function _placementCellWorldPos(row, col) {
    return _deformedFrame
      ? _cellWorldPosDeformed(row, col)
      : cellWorldPos(row, col, _plane, _offset, _latticeOffsetX, _latticeOffsetY)
  }

  /**
   * Snap the raw hovered cell to the nearest cell that PRESERVES the primitive's
   * shape. On honeycomb, only cells with the anchor's (row+col) parity are valid
   * (an odd shift flips the y-stagger + scaffold polarity → distorts the footprint);
   * a wrong-parity hover snaps to whichever same-parity edge-neighbour is closest to
   * the cursor. Square lattice: every cell is valid → identity.
   */
  function _snapPlacementCell(raw) {
    if (!raw || !_placementSpec) return raw
    const candidateFn = _placementSpec.candidateCells ?? validParityCandidates
    const cands = candidateFn(raw, _placementSpec.anchorCell, _placementSpec.latticeType)
    if (cands.length === 1) return { row: cands[0][0], col: cands[0][1] }
    const cw = _cursorPlanePoint()
    let best = null, bestD = Infinity
    for (const [r, c] of cands) {
      const p = _placementCellWorldPos(r, c)
      const d = cw ? p.distanceToSquared(cw) : 0
      if (d < bestD) { bestD = d; best = { row: r, col: c } }
    }
    return best
  }

  /** World extrude direction for placement: plane normal × sign(lengthBp) (+axis default). */
  function _placementDir(lengthBp) {
    return PLANE_CFG[_plane].normal.clone().multiplyScalar(lengthBp < 0 ? -1 : 1).normalize()
  }

  /**
   * {plane, offsetNm} of the helix axis at diskBp — the face a continuation opens at.
   * Plane comes from the helix-ID prefix; the offset is the axis point interpolated at
   * diskBp (using the live deformed axis when present). Shared by showAtEnd (blunt-end
   * extrude) and showPlacementAtEnd (primitive-on-face).
   */
  function _endPlaneOffset(helixId, diskBp) {
    const plane = helixId.match(/^h_(XY|XZ|YZ)_/)?.[1] ?? 'XY'
    const h     = getDesign?.()?.helices?.find(x => x.id === helixId)
    const axDef = getHelixAxes?.()?.[helixId]
    let offsetNm = 0
    if (h) {
      const sx = axDef ? axDef.start[0] : h.axis_start.x, sy = axDef ? axDef.start[1] : h.axis_start.y, sz = axDef ? axDef.start[2] : h.axis_start.z
      const ex = axDef ? axDef.end[0]   : h.axis_end.x,   ey = axDef ? axDef.end[1]   : h.axis_end.y,   ez = axDef ? axDef.end[2]   : h.axis_end.z
      const dLen = Math.sqrt((ex-sx)**2 + (ey-sy)**2 + (ez-sz)**2)
      const physLen = Math.max(1, Math.round(dLen / BDNA_RISE_PER_BP) + 1)
      const t  = physLen > 1 ? (diskBp - (h.bp_start ?? 0)) / (physLen - 1) : 0
      const px = sx + (ex - sx) * t, py = sy + (ey - sy) * t, pz = sz + (ez - sz) * t
      offsetNm = plane === 'XY' ? pz : plane === 'XZ' ? py : px
    }
    return { plane, offsetNm }
  }

  /**
   * Render the primitive footprint as ghost cylinders anchored at the hovered cell.
   * Reuses the extrude ghost-mesh pool + the per-cell conflict guard (red = the
   * placement would overlap existing DNA). Cleared when there's no hover cell or
   * length. Sets _placementHasConflict (read by _commitPlacement to block).
   */
  function _updatePlacementPreview() {
    _placementHasConflict = false
    if (!_placementMode || !_placementSpec) { _hidePreview(); return }
    const { cells, anchorCell, lengthBp, cellLengths } = _placementSpec

    // Cluster paste (and any future non-segment placement) owns its own ghost: this
    // module contributes the snapped hover cell + occupied-cell conflict, and the
    // caller draws. No pooled cylinders — the ghost is a posed clone of real helices.
    if (_placementSpec.commitKind !== 'segment') {
      _hidePreview()
      if (!_hoverCell) { _placementSpec.onGhostUpdate?.(null); return }
      const placed = translateFootprint(cells, anchorCell, _hoverCell)
      _placementHasConflict = placed.some(([r, c]) => _cellOccupied(r, c))
      const worldOffset = _placementCellWorldPos(_hoverCell.row, _hoverCell.col)
        .clone()
        .sub(_placementCellWorldPos(anchorCell[0], anchorCell[1]))
      _placementSpec.onGhostUpdate?.({
        worldOffset,
        conflict: _placementHasConflict,
        gridDelta: [_hoverCell.row - anchorCell[0], _hoverCell.col - anchorCell[1]],
      })
      return
    }

    // A circle carries per-cell lengths; a uniform primitive carries one lengthBp.
    const hasLen = cellLengths ? cellLengths.length > 0 : !!lengthBp
    if (!_hoverCell || !hasLen) { _hidePreview(); return }

    const placed   = translateFootprint(cells, anchorCell, _hoverCell)
    // A face (continuation) placement extrudes away from the body along the current
    // dir sign; an origin placement extrudes +axis (or −, per lengthBp sign).
    const dir      = _placementSpec.continuation ? _extrudeDirForCell() : _placementDir(lengthBp || 1)
    _previewQuat.setFromUnitVectors(_PREVIEW_UP, dir)
    // A circle sits entirely on the +normal side, tangent to the plane: every helix
    // is centred on the disc mid-line, R above the plane (R = longest half-chord).
    const shiftNm  = cellLengths ? (Math.max(...cellLengths) * RISE) / 2 : 0
    _ensurePreviewCount(placed.length)
    for (let i = 0; i < _previewMeshes.length; i++) {
      const m = _previewMeshes[i]
      if (i >= placed.length) { m.visible = false; continue }
      const [row, col] = placed[i]
      const lenNm    = (cellLengths ? cellLengths[i] : Math.abs(lengthBp)) * RISE
      const conflict = cellLengths
        ? _cellExtrudeConflict(row, col, dir, lenNm, _offset + shiftNm)
        : _cellExtrudeConflict(row, col, dir, lenNm)
      if (conflict) _placementHasConflict = true
      m.visible  = true
      m.material = conflict ? _previewConflictMat : _previewMat
      m.scale.set(1, lenNm, 1)
      m.quaternion.copy(_previewQuat)
      m.position.copy(_placementCellWorldPos(row, col))
                 .addScaledVector(dir, cellLengths ? shiftNm : lenNm / 2)
    }
  }

  /** Commit the placement at the current hover cell via onPlace (additive segment). */
  async function _commitPlacement() {
    if (privateContext || _commitInFlight || !_placementMode || !_placementSpec || !_hoverCell) return
    if (_placementHasConflict) {
      showToast('Placement overlaps existing DNA — move to a clear spot.', { severity: 'error' })
      return
    }
    if (_placementSpec.commitKind !== 'segment') {
      const { anchorCell: aCell } = _placementSpec
      const gridDelta = [_hoverCell.row - aCell[0], _hoverCell.col - aCell[1]]
      onPlacePaste?.({ gridDelta, anchorCell: aCell, hoverCell: { ..._hoverCell } })
      return
    }
    const { cells, anchorCell, lengthBp, cellLengths, strandFilter, ligateAdjacent, latticeType, continuation } = _placementSpec
    const placed = translateFootprint(cells, anchorCell, _hoverCell)
    // Continuation extrudes away from the body → sign the length by the dir sign.
    const outLen = continuation ? _sliceDirSign * Math.abs(lengthBp || 0) : lengthBp
    _commitInFlight = true
    _beginPendingPreview()
    _hidePreview()
    try {
      await onPlace?.({
        cells: placed, lengthBp: outLen, cellLengths, plane: _plane, offsetNm: _offset,
        strandFilter, ligateAdjacent, latticeType,
        continuationMode: !!continuation,
        // Present when the face is a BENT end → deformed-frame continuation.
        deformedFrame: _deformedFrame, refHelixId: _refHelixId, sourceBp: _deformedSourceBp,
      })
    } catch (err) {
      console.error('Primitive placement failed:', err)
      showToast(err?.message ?? 'Primitive placement failed', { severity: 'error' })
      _updatePlacementPreview()
    } finally {
      _clearPendingPreview()
      _commitInFlight = false
    }
  }

  // ── Raycasting helpers ──────────────────────────────────────────────────────

  function _rayHandle() {
    return _handleGroup.visible && _raycaster.intersectObjects([_sphere, _coneFwd, _coneBack]).length > 0
  }

  function _rayPlane() {
    return _raycaster.intersectObject(_planeMesh).length > 0
  }

  function _rayCells() {
    const selectable = _circleMeshes.filter(c => c.state !== 'occupied').map(c => c.fill)
    const hits = _raycaster.intersectObjects(selectable)
    return hits.length ? hits[0].object.userData : null
  }

  /** Raycast ALL cells (including occupied) — used to detect hits for propagation blocking. */
  function _rayAnyCells() {
    const allFills = _circleMeshes.map(c => c.fill)
    const hits = _raycaster.intersectObjects(allFills)
    return hits.length ? hits[0].object.userData : null
  }

  let _boxSelectionMode = false
  let _boxDrag = null
  const _selectionHint = document.createElement('div')
  _selectionHint.style.cssText = 'position:fixed;bottom:18px;left:50%;transform:translateX(-50%);pointer-events:none;z-index:1000;padding:6px 10px;border-radius:4px;background:#161b22;color:#c9d1d9;font:12px sans-serif;display:none'
  document.body.appendChild(_selectionHint)

  function _updateSelectionHint() {
    _selectionHint.style.display = _visible && _latticeMode && !_readOnly && !_placementMode ? '' : 'none'
    _selectionHint.textContent = _boxSelectionMode
      ? 'Box select · Drag right: fully inside · Drag left: touching · Tab: paint cells'
      : 'Click / drag to select cells · Tab: box select'
  }

  function _endBoxDrag() {
    if (!_boxDrag) return
    const { pointerId, overlay } = _boxDrag
    _boxDrag = null
    overlay.remove()
    if (canvas.hasPointerCapture?.(pointerId)) canvas.releasePointerCapture(pointerId)
    _pendingCellClick = false
    _pointerDownPos = null
    _hoverCell = null
    _updateCircleColors()
  }

  function _moveBoxDrag(e) {
    _setNDC(e)
    const { start, overlay } = _boxDrag
    _boxDrag.end = { x: e.clientX, y: e.clientY }
    _boxDrag.moved ||= Math.hypot(e.clientX - start.x, e.clientY - start.y) > 4
    Object.assign(overlay.style, {
      display: _boxDrag.moved ? '' : 'none',
      left: `${Math.min(start.x, e.clientX)}px`, top: `${Math.min(start.y, e.clientY)}px`,
      width: `${Math.abs(e.clientX - start.x)}px`, height: `${Math.abs(e.clientY - start.y)}px`,
      borderStyle: e.clientX < start.x ? 'dashed' : 'solid',
    })
    _boxDrag.candidates = new Set(_boxDrag.moved
      ? rectangleCells(_circleMeshes, _camera, _canvasRect, start, _boxDrag.end)
        .map(cell => `${cell.row},${cell.col}`)
      : [])
    _updateCircleColors()
  }

  window.addEventListener('keydown', e => {
    if (e.key !== 'Tab' || e.ctrlKey || e.altKey || e.metaKey || e.shiftKey ||
        !_visible || !authoring.canPick() || !_latticeMode || _readOnly || _placementMode ||
        !['CANVAS', 'BODY'].includes(e.target?.tagName)) return
    e.preventDefault()
    e.stopImmediatePropagation()
    if (e.repeat || _boxDrag || _isDragging || _pendingCellClick || _isDragSelecting) return
    _boxSelectionMode = !_boxSelectionMode
    _updateSelectionHint()
  }, { capture: true })

  // ── Event handlers ──────────────────────────────────────────────────────────

  function _onPointerDown(e) {
    if (!_visible || !authoring.canPick()) return
    _pointerDownPos = { x: e.clientX, y: e.clientY }

    if (e.button === 0) {
      _setNDC(e)
      // Primitive placement, not yet on a face: if the click is on a blunt-end ring,
      // YIELD it (don't consume) so domain_ends can pick the ring and retarget the
      // footprint onto that face. The lattice cells sit at the SAME screen positions
      // as the rings, so without this the cell-hit below swallows the click. Once on a
      // face (continuation), clicks commit normally — rings no longer steal them.
      if (_placementMode && !_placementSpec?.continuation && getBluntEnds?.()?.isRingHit(e)) return
      if (_boxSelectionMode && e.pointerType === 'mouse' && _latticeMode && !_readOnly &&
          !_placementMode && !_rayHandle()) {
        const overlay = document.createElement('div')
        overlay.style.cssText = 'position:fixed;display:none;border:1.5px solid #74b9ff;background:rgba(116,185,255,.07);pointer-events:none;z-index:1000;box-sizing:border-box'
        document.body.appendChild(overlay)
        _boxDrag = { start: _pointerDownPos, end: _pointerDownPos, pointerId: e.pointerId, overlay, moved: false, candidates: new Set() }
        canvas.setPointerCapture(e.pointerId)
        e.preventDefault()
        e.stopImmediatePropagation()
        return
      }
      if (_rayHandle()) {
        _isDragging = true
        _isDragSelecting = false
        _dragStartOffset = _offset
        // Billboard drag plane: perpendicular to camera at handle position
        _camera.getWorldDirection(_tmp)
        _dragPlane.setFromNormalAndCoplanarPoint(_tmp, _handleGroup.position)
        _raycaster.ray.intersectPlane(_dragPlane, _dragStartPoint)
        controls.enabled = false
        e.stopImmediatePropagation()
      } else if (_rayPlane() || (_latticeMode && _rayAnyCells())) {
        if (_readOnly) {
          // In read-only mode: clicking the plane face initiates a drag to slide the slice position
          const hits = _raycaster.intersectObject(_planeMesh)
          if (hits.length) {
            _isDragging      = true
            _isDragSelecting = false
            _dragStartOffset = _offset
            _camera.getWorldDirection(_tmp)
            _dragPlane.setFromNormalAndCoplanarPoint(_tmp, hits[0].point)
            _raycaster.ray.intersectPlane(_dragPlane, _dragStartPoint)
            controls.enabled = false
          }
        } else {
          // Intercept ALL plane/cell clicks — prevent OrbitControls from starting rotation
          _pendingCellClick = true
        }
        e.stopImmediatePropagation()
      }
    } else if (e.button === 2) {
      _rightDownPos = { x: e.clientX, y: e.clientY }
    }
  }

  function _onPointerMove(e) {
    if (!_visible || !authoring.canPick()) return
    if (_boxDrag && e.pointerId === _boxDrag.pointerId) {
      _moveBoxDrag(e)
      e.stopImmediatePropagation()
      return
    }
    _setNDC(e)  // also updates _canvasRect and _cursorPx

    if (_isDragging) {
      if (_raycaster.ray.intersectPlane(_dragPlane, _tmp)) {
        const n     = PLANE_CFG[_plane].normal
        const delta = _tmp.clone().sub(_dragStartPoint).dot(n)
        _offset = _snap(_dragStartOffset + delta)
        _updatePosition()
      }
      return
    }

    if (_latticeMode) {
      _hoverCell = _rayCells()

      // Primitive placement: the footprint follows the cursor, snapping the anchor
      // to a shape-preserving (same-parity on honeycomb) cell; no lasso selection.
      if (_placementMode) {
        _hoverCell = _snapPlacementCell(_hoverCell)
        _updatePlacementPreview()
        _updateCircleColors()
        _maybeExpandGrid(_cursorGridApprox())
        return
      }

      // Upgrade pending click → lasso once movement exceeds 4px
      if (_pendingCellClick && _pointerDownPos &&
          Math.hypot(e.clientX - _pointerDownPos.x, e.clientY - _pointerDownPos.y) > 4) {
        _pendingCellClick = false
        _isDragSelecting  = true
      }

      // Lasso drag-select: add cells to selection as cursor sweeps over them
      if (_isDragSelecting && _hoverCell) {
        const key = `${_hoverCell.row},${_hoverCell.col}`
        if (!_selected.has(key)) {
          _selectCell(key)
          _updateLabels()
          _updatePreview()
        }
      }

      _updateCircleColors()   // always refresh — cursor moved so proximity changed

      _maybeExpandGrid(_cursorGridApprox())
    }
  }

  function _onPointerUp(e) {
    if (!_visible || !authoring.canPick()) return

    if (_boxDrag && e.pointerId === _boxDrag.pointerId) {
      _moveBoxDrag(e)
      if (_boxDrag.moved) {
        for (const key of _boxDrag.candidates) _selectCell(key)
      } else {
        _setNDC(e)
        const cell = _rayCells()
        if (cell) _toggleCell(`${cell.row},${cell.col}`)
      }
      _endBoxDrag()
      _updateCircleColors()
      _updateLabels()
      _refreshExtrudeUi()
      e.stopImmediatePropagation()
      return
    }

    // Primitive placement: a clean left-click (no camera drag) commits the footprint.
    if (_placementMode) {
      _pendingCellClick = false
      const dragged = _pointerDownPos &&
        Math.hypot(e.clientX - _pointerDownPos.x, e.clientY - _pointerDownPos.y) > 4
      if (e.button === 0 && !dragged && _hoverCell) _commitPlacement()
      return
    }

    if (_isDragging) {
      _isDragging = false
      controls.enabled = true
      // Rebuild lattice so occupied state matches new offset
      if (_latticeMode) _buildLattice()
      return
    }

    if (_isDragSelecting) {
      _isDragSelecting = false
      // Lasso drag ended — selection already accumulated during pointermove, nothing more to do
      _updateCircleColors()
      _updateLabels()
      _refreshExtrudeUi()
      return
    }

    // pendingCellClick that never became a drag → fall through to single-click toggle below
    _pendingCellClick = false

    if (e.button !== 0) return
    if (_pointerDownPos && Math.hypot(e.clientX - _pointerDownPos.x, e.clientY - _pointerDownPos.y) > 4) return

    _setNDC(e)

    if (_latticeMode) {
      const cell = _rayCells()
      if (cell) {
        const key = `${cell.row},${cell.col}`
        _toggleCell(key)
        _updateCircleColors()
        _updateLabels()
        _refreshExtrudeUi()
      }
      // Clicks on empty plane surface are no-ops — lattice stays open,
      // selection is preserved.  Lattice only closes via hide() or Escape.
    }
  }

  function _onContextMenu(e) {
    if (!_visible || !authoring.canPick() || !_latticeMode || _readOnly) return
    if (_placementMode) { e.preventDefault(); return }  // no per-cell select during placement
    if (_rightDownPos) {
      const moved = Math.hypot(e.clientX - _rightDownPos.x, e.clientY - _rightDownPos.y)
      _rightDownPos = null
      if (moved > 4) return
    }
    e.preventDefault()
    _setNDC(e)
    // Auto-select cell under cursor
    const cell = _rayCells()
    if (cell) {
      const key = `${cell.row},${cell.col}`
      _selectCell(key)
      _updateCircleColors()
      _updateLabels()
      _refreshExtrudeUi()
    }
  }

  // ── Context menu ────────────────────────────────────────────────────────────

  // The extrude controls now live in the right-sidebar #extrude-panel (relocated
  // from the old floating #slice-ctx-menu, child IDs preserved). This module reads
  // them by ID; the extrude_panel module owns the panel's visibility.
  const _ctxEl = document.getElementById('extrude-panel')

  const _sliceTotalBpEl   = _ctxEl?.querySelector('#slice-total-bp')
  const _sliceScaffoldRec = _ctxEl?.querySelector('#slice-scaffold-rec')
  const _sliceLengthInput = _ctxEl?.querySelector('#slice-length')
  const _sliceUnitSelect  = _ctxEl?.querySelector('#slice-unit')
  const _sliceDirFwd      = _ctxEl?.querySelector('#slice-dir-fwd')
  const _sliceDirBwd      = _ctxEl?.querySelector('#slice-dir-bwd')
  // Forward/reverse polarity legend — shown only while the extrude lattice grid is up.
  const _legendEl         = document.getElementById('extrude-legend')
  function _setLegendVisible(v) { if (_legendEl) _legendEl.style.display = v ? 'flex' : 'none' }
  let _sliceDirSign = 1   // default +axis
  // True while the sidebar Extrude panel (which now hosts these controls) is open.
  // Gates the live count refresh; set via setExtrudeUiOpen() by the extrude_panel
  // module on activate()/hide(). Replaces the old "floating menu is display:block" check.
  let _extrudeUiOpen = false

  // (The "Show preview" ghost-cylinder toggle was removed 2026-06-11 — see _updatePreview.)

  // Set the extrude direction (+1 = +axis, -1 = -axis), sync the ctx-menu buttons,
  // and refresh the bp readout + ghost preview.  Used by the buttons and by
  // showAtEnd/showDeformed to default a blunt-end continuation to "away from the body".
  function _setDirSign(sign) {
    _sliceDirSign = sign < 0 ? -1 : 1
    _sliceDirFwd?.classList.toggle('ctx-dir-active', _sliceDirSign === 1)
    _sliceDirBwd?.classList.toggle('ctx-dir-active', _sliceDirSign === -1)
    _updateSliceTotalBp()
    _updatePreview()
  }

  if (_sliceDirFwd) _sliceDirFwd.addEventListener('click', () => _setDirSign(1))
  if (_sliceDirBwd) _sliceDirBwd.addEventListener('click', () => _setDirSign(-1))

  // Scaffold targets: M13mp18 and p8064
  const _SCAFFOLD_TARGETS = [{ name: 'M13', nt: 7249 }, { name: 'p8064', nt: 8064 }]
  // 7 bp extension assumed at each end of every helix for scaffold end loops/crossovers
  const _END_MARGIN_BP = 7

  function _updateSliceTotalBp() {
    if (!_sliceTotalBpEl || !_sliceLengthInput) return
    const count  = _selected.size
    const rawVal = parseFloat(_sliceLengthInput.value)
    const unit   = _sliceUnitSelect?.value ?? 'bp'
    const absBp  = unit === 'bp'
      ? Math.abs(Math.trunc(rawVal))
      : Math.max(0, Math.round(Math.abs(rawVal) / RISE))
    const bp     = _sliceDirSign * absBp
    if (!count || isNaN(rawVal)) {
      _sliceTotalBpEl.textContent = ''
      if (_sliceScaffoldRec) _sliceScaffoldRec.textContent = ''
      return
    }
    // A manually cleared/zero length still leaves scaffold recommendations available.
    _sliceTotalBpEl.textContent = absBp === 0
      ? 'Set a length (or pick a recommendation) →'
      : `${count} × ${bp < 0 ? '-' : ''}${absBp} bp = ${bp < 0 ? '-' : ''}${count * absBp} bp total`

    // Size this extrusion alone to the target scaffold. Existing structure is
    // intentionally irrelevant: these chips describe the segment being created.
    if (_sliceScaffoldRec) {
      const chips = _SCAFFOLD_TARGETS.map(({ name, nt }) => {
        const recBp = recommendedExtrudeBp({
          targetNt: nt, selectedCount: count, endMarginBp: _END_MARGIN_BP,
        })
        return `<button class="rec-chip" data-bp="${recBp}" title="Set length to ${recBp} bp">
          <span style="font-size:18px;font-weight:600;color:#c9d1d9;line-height:1.1">${nt}</span>
          <span style="font-size:var(--text-xs);color:#8b949e"> nt</span><br>
          <span style="font-size:11px;color:#79c0ff">${recBp} bp</span>
        </button>`
      }).join('')
      _sliceScaffoldRec.innerHTML = `
        <div style="font-size:var(--text-xs);color:#6e7681;margin-bottom:4px">Recommended length (14 nt scaffold loops/helix)</div>
        <div style="display:flex;gap:6px">${chips}</div>`
    }
  }

  // Drive the length field's native step so BOTH the keyboard arrow keys AND the
  // spinner buttons increment by the lattice's crossover period — 7 bp on honeycomb,
  // 8 bp on square (scaled by RISE in nm units) — instead of the HTML default of 1.
  function _applyLengthStep() {
    if (!_sliceLengthInput) return
    const stepBp = latticeLengthStepBp(_isSquareLattice() ? 'SQUARE' : 'HONEYCOMB')
    const unit   = _sliceUnitSelect?.value ?? 'bp'
    _sliceLengthInput.step = unit === 'bp' ? String(stepBp) : (stepBp * RISE).toFixed(3)
  }

  if (_sliceLengthInput) _sliceLengthInput.addEventListener('input', () => { _updateSliceTotalBp(); _updatePreview() })
  if (_sliceUnitSelect)  _sliceUnitSelect.addEventListener('change', () => { _applyLengthStep(); _updateSliceTotalBp(); _updatePreview() })
  if (_sliceScaffoldRec) _sliceScaffoldRec.addEventListener('click', e => {
    const btn = e.target.closest('.rec-chip')
    if (!btn || !_sliceLengthInput) return
    e.stopPropagation()
    _sliceUnitSelect && (_sliceUnitSelect.value = 'bp')
    _sliceLengthInput.value = btn.dataset.bp
    _applyLengthStep()
    // Update the preview first, then let the panel fit its new bounds. The click
    // cannot bubble: rebuilding the chips also detaches its original target.
    _sliceLengthInput.dispatchEvent(new Event('input', { bubbles: true }))
  })

  // Refresh the sidebar Extrude panel's live readouts (helix count, total bp,
  // scaffold-length recommendations) from the current selection. The panel's
  // visibility is owned by the extrude_panel module (via setExtrudeUiOpen), not here.
  function _refreshExtrudeUi() {
    for (const listener of _selectionListeners) listener(_selectionOrder.map(k => k.split(',').map(Number)))
    if (!_ctxEl || !_extrudeUiOpen) return
    const cnt = _ctxEl.querySelector('.ctx-count')
    if (cnt) cnt.textContent = `${_selected.size} helix${_selected.size > 1 ? 'es' : ''}`
    _updateSliceTotalBp()
    _updatePreview()   // length-gated: only paints ghosts once a non-zero length is set
  }

  if (_ctxEl) {
    async function _doExtrude() {
      if (!authoring.canCommit() || (privateContext && !privateContext.onExtrude) || _commitInFlight) return
      const rawVal  = parseFloat(_ctxEl.querySelector('#slice-length').value)
      const unit    = _ctxEl.querySelector('#slice-unit').value
      const absVal  = Math.abs(rawVal)
      const absLengthBp = unit === 'bp'
        ? Math.abs(Math.trunc(rawVal)) || 1
        : Math.max(1, Math.round(absVal / RISE))
      const lengthBp = _sliceDirSign * absLengthBp

      // Default length is 0 — require a real length before building.
      if (_previewLengthBp() === 0) {
        showToast('Enter a length (bp) before extruding.', { severity: 'error' })
        return
      }

      // Block the extrude if any selected cell would overlap existing DNA. Leave the
      // menu + red preview up so the user can change length/direction or deselect.
      if (_anySelectedConflict()) {
        showToast('Extrude would overlap existing DNA — change length/direction or deselect the conflicting helix.', { severity: 'error' })
        return
      }

      const cells = _selectionOrder.map(k => k.split(',').map(Number))
      const filterEl = _ctxEl.querySelector('input[name="slice-strand-filter"]:checked')
      const strandFilter = filterEl?.value ?? 'both'
      const ligateAdjacent = _ctxEl.querySelector('#slice-ligate-adjacent')?.checked ?? true
      _commitInFlight = true
      _beginPendingPreview()
      _hidePreview()
      let succeeded = false
      try {
        await (privateContext?.onExtrude ?? onExtrude)?.({
          cells, lengthBp, plane: _plane, offsetNm: _offset,
          continuationMode: _continuationMode,
          newBundle: _newBundle,
          latticeType: _latticeType,
          deformedFrame: _deformedFrame,
          refHelixId: _refHelixId,
          sourceBp: _deformedSourceBp,
          strandFilter,
          ligateAdjacent,
        })
        succeeded = true
      } catch (err) {
        console.error('Slice extrude failed:', err)
      } finally {
        _clearPendingPreview()
        _commitInFlight = false
      }
      // Only consume the selection after the authoritative operation succeeds.
      // On failure the exact inputs remain available for correction/retry.
      if (succeeded) {
        if (_latticeMode) _buildLattice()
        _selected.clear()
        _selectionOrder = []
      }
      _refreshExtrudeUi()
    }

    _ctxEl.querySelector('#slice-extrude-btn').addEventListener('click', _doExtrude)

    _ctxEl.querySelector('#slice-length').addEventListener('keydown', e => {
      if (e.key === 'Enter') _doExtrude()
    })
    // The "Cancel" button tears down the whole tool via onCancel (wired to the
    // extrude_panel module's hide()); the panel itself is module-owned.
    _ctxEl.querySelector('#slice-cancel-btn').addEventListener('click', () => onCancel?.())
  }

  // ── Attach events ───────────────────────────────────────────────────────────

  canvas.addEventListener('pointerdown',  _onPointerDown, { capture: true })
  canvas.addEventListener('pointermove',  _onPointerMove, { capture: true })
  canvas.addEventListener('pointerup',    _onPointerUp, { capture: true })
  canvas.addEventListener('pointercancel', _endBoxDrag)
  canvas.addEventListener('lostpointercapture', _endBoxDrag)
  window.addEventListener('blur', _endBoxDrag)
  // Deferred to pointer-up so a right-drag-pan isn't mistaken for a per-cell click
  // on Linux (press-time contextmenu). See right_click_menu.js.
  canvas.addEventListener('contextmenu',  deferrableContextMenu(canvas, _onContextMenu))
  canvas.addEventListener('pointerleave', () => {
    if (!_visible || !_latticeMode) return
    _cursorPx  = null
    _hoverCell = null
    _updateCircleColors()
  })

  const authoring = createLatticeAuthoringStage({
    pickerNodes: [_latGroup, _planeMesh, _borderMesh, _handleGroup, _bpLabelLeft, _bpLabelRight], preview: _previewGroup,
    getCells: () => _circleMeshes, isSelected: cell => _selected.has(`${cell.row},${cell.col}`),
    getDirection: _extrudeDirForCell, getLengthNm: () => _previewLengthBp() * RISE, getDesign, getAxes: getHelixAxes,
  })

  // ── Public API ──────────────────────────────────────────────────────────────

  return {
    /** Temporarily bind this existing picker to an owned feature prefix. */
    usePrivateContext({ design, helixAxes, displayLayer: layer, onExtrude: editExtrude }) {
      if (!design || !helixAxes || !Number.isInteger(layer) || layer < 0 || layer > 31) throw new Error('Invalid private lattice context')
      this.hide()
      const token = { design, helixAxes, displayLayer: layer, onExtrude: editExtrude }
      privateContext = token
      _root.traverse(node => node.layers.set(layer)); _raycaster.layers.set(layer)
      const release = () => {
        if (privateContext !== token) return
        this.hide(); privateContext = null
        _root.traverse(node => node.layers.set(0)); _raycaster.layers.set(0)
      }
      release.isCurrent = () => privateContext === token
      return release
    },
    /**
     * Show the slice plane at the given lattice plane + offset.
     * @param {string}  plane          - 'XY' | 'XZ' | 'YZ'
     * @param {number}  offsetNm       - starting offset along the axis in nm
     * @param {boolean} [continuation] - if true, cells ending at offset are amber/selectable
     */
    show(plane, offsetNm, continuation = false, readOnly = false, { latticeType = 'HONEYCOMB', newBundle = false } = {}) {
      authoring.restore()
      _endBoxDrag()
      _placementMode    = false
      _placementSpec    = null
      _placementHasConflict = false
      _dynBounds        = null
      _baseBounds       = null
      _plane            = plane ?? 'XY'
      _offset           = _snap(offsetNm ?? 0)
      _continuationMode = !!continuation
      _readOnly         = !!readOnly
      _latticeMode      = !readOnly   // no lattice in read-only mode
      _latticeType      = latticeType
      _newBundle        = newBundle && !readOnly
      _visible          = true
      _root.visible     = true
      // Orbit rotation stays enabled in all modes so the user can freely rotate
      // during extrude/lattice operations.
      _handleGroup.visible = !readOnly && !_newBundle
      // Hide the volume slab and border for new-bundle mode (only show lattice)
      _planeMesh.visible  = !_newBundle
      _borderMesh.visible = !_newBundle
      if (readOnly) {
        _resizePlane()
        _clearLattice()             // ensure no stale lattice cells are visible
        _latGroup.visible = false
      }
      _updatePosition()
      if (!readOnly) {
        _buildLattice()
        _applyLengthStep()   // lattice now known → step arrows/spinner by 7 (HC) / 8 (SQ)
        _setDirSign(1)   // new bundle / segment defaults to +axis
        _setLegendVisible(true)   // forward/reverse polarity key for cell picking
      } else {
        _hidePreview()
        _setLegendVisible(false)
      }
      _updateSelectionHint()
      authoring.sourceReady()
    },

    /**
     * Show the slice plane positioned at a domain-end disk.
     * Derives plane orientation from helixId prefix and offset from axis position at diskBp.
     * opts.defaultDirSign sets the initial ±dir (blunt-end continuations default to
     * "away from the body": -1 for a near end, +1 for a far end).
     */
    showAtEnd(helixId, diskBp, continuation = false, { defaultDirSign = 1 } = {}) {
      const { plane, offsetNm } = _endPlaneOffset(helixId, diskBp)
      this.show(plane, offsetNm, continuation)
      _setDirSign(defaultDirSign)
    },

    hide() {
      _endBoxDrag()
      _selectionHint.style.display = 'none'
      _dynBounds     = null
      _baseBounds    = null
      _visible       = false
      _root.visible  = false
      _latticeMode   = false
      _readOnly      = false
      _newBundle     = false
      _latticeType   = 'HONEYCOMB'
      _handleGroup.visible = true
      _planeMesh.visible   = true
      _borderMesh.visible  = true
      _deformedFrame  = null
      _refHelixId     = null
      _deformedSourceBp = null
      _latticeOffsetX = 0
      _latticeOffsetY = 0
      _lateralCenter.set(0, 0, 0)
      _bpLabelLeft.visible  = false
      _bpLabelRight.visible = false
      // Reset plane mesh to constructor default (40×40) so any subsequent show()
      // starts from the same baseline. Without this, a prior readOnly call (e.g.
      // read-only indicator) leaves the mesh shrunk for the next show.
      _planeW = 40
      _planeH = 40
      _planeMesh.geometry.dispose()
      _planeMesh.geometry = new THREE.BoxGeometry(40, 40, RISE)
      _borderMesh.geometry.dispose()
      _borderMesh.geometry = new THREE.EdgesGeometry(new THREE.BoxGeometry(40, 40, RISE))
      _clearLattice()
      _hidePreview()
      _setLegendVisible(false)
      _placementMode    = false
      _placementSpec    = null
      _placementArmed   = false
      _placementHasConflict = false
      _extrudeUiOpen    = false
      _isDragging       = false
      _isDragSelecting  = false
      _pendingCellClick = false
      controls.enabled = true
    },

    setAuthoringStage(stage) {
      _endBoxDrag(); authoring.set(stage)
      _setLegendVisible(_visible && stage !== 'length')
      _selectionHint.style.display = _visible && stage === 'section' ? '' : 'none'
    },
    subscribeSource(listener) { return authoring.subscribe(listener) },
    getAuthoringBounds(includeLength) { return authoring.bounds(includeLength) },
    isVisible() { return _visible },
    isContinuation() { return _visible && _continuationMode },
    isDeformed() { return _visible && !!_deformedFrame },

    /**
     * Mark the sidebar Extrude panel open/closed. The extrude_panel module calls
     * this on activate()/hide() — it gates the live count refresh + ghost preview
     * (the controls' DOM is shared, but the panel's visibility is module-owned).
     */
    setExtrudeUiOpen(open) {
      _extrudeUiOpen = !!open
      if (_extrudeUiOpen) {
        // Start each session in bp; the section stage hides the length preview.
        if (_sliceUnitSelect) _sliceUnitSelect.value = 'bp'
        if (_sliceLengthInput) _sliceLengthInput.value = _isSquareLattice() ? '64' : '42'
        _applyLengthStep()
        _refreshExtrudeUi()
      } else {
        _hidePreview()
      }
    },

    getSelectedCells() { return _selectionOrder.map(k => k.split(',').map(Number)) },
    getExtrudeInputs() {
      const raw = Math.abs(Number(_sliceLengthInput?.value))
      return { cells: this.getSelectedCells(), length_bp: _sliceDirSign *
        (_sliceUnitSelect?.value === 'nm' ? Math.round(raw / RISE) : Math.trunc(raw)),
        strand_filter: _ctxEl?.querySelector('input[name="slice-strand-filter"]:checked')?.value ?? 'both',
        ligate_adjacent: _ctxEl?.querySelector('#slice-ligate-adjacent')?.checked ?? true }
    },
    /** Restore native extrusion controls without changing the authored design. */
    setExtrudeInputs(params) {
      if (_sliceUnitSelect) _sliceUnitSelect.value = 'bp'
      if (_sliceLengthInput) _sliceLengthInput.value = String(Math.abs(params.length_bp))
      for (const input of _ctxEl?.querySelectorAll('input[name="slice-strand-filter"]') ?? [])
        input.checked = input.value === (params.strand_filter ?? 'both')
      const ligate = _ctxEl?.querySelector('#slice-ligate-adjacent')
      if (ligate) ligate.checked = params.ligate_adjacent ?? true
      _setDirSign(params.length_bp < 0 ? -1 : 1)
      _applyLengthStep()
      this.setSelectedCells(params.cells)
    },
    getPlaneCenterWorld() {
      const selected = _circleMeshes.filter(cell => _selected.has(`${cell.row},${cell.col}`))
      if (!selected.length) return _planeMesh.getWorldPosition(new THREE.Vector3())
      const center = new THREE.Vector3()
      for (const cell of selected) center.add(cell.fill.getWorldPosition(new THREE.Vector3()))
      return center.multiplyScalar(1 / selected.length)
    },
    setSelectedCells(cells) {
      _selected.clear(); _selectionOrder = []
      for (const [row, col] of cells) _selectCell(`${row},${col}`)
      _updateCircleColors(); _updateLabels(); _refreshExtrudeUi()
    },
    subscribeSelection(listener) { _selectionListeners.add(listener); return () => _selectionListeners.delete(listener) },

    /** Deterministic lattice selection for the browser e2e harness. */
    selectCellForTest(row, col) {
      _selectCell(`${row},${col}`)
      _updateCircleColors()
      _updateLabels()
      _refreshExtrudeUi()
    },

    /** Enable/disable the ghost-cylinder extrude preview (driven by the sidebar toggle). */
    setPreviewEnabled(v) {
      _previewEnabled = !!v
      _updatePreview()
    },
    isPreviewEnabled() { return _previewEnabled },

    /**
     * Called by unfold_view each animation frame (and at t=0/1 on activate/deactivate).
     * Lerps the slice-plane dimensions from the 3D cross-section footprint (t=0)
     * to the unfolded stacked-helix cross-section (t=1).
     * Always updates _unfoldT so that the next show() uses the right dimensions,
     * even if the plane is currently hidden.
     */
    applyUnfoldT(t) {
      _unfoldT = t
      if (!_visible || !_readOnly) return
      _resizePlane()
      _updatePosition()
    },

    /** Re-render the lattice if it is currently shown (e.g. after a design update). */
    refreshLattice() {
      if (_latticeMode) _buildLattice()
    },

    /**
     * Enter primitive-placement mode on the given origin plane. Shows the lattice
     * (existing helices greyed) and a fixed cross-section footprint that follows the
     * cursor, snapping its anchor cell to the hovered cell; a left-click commits it
     * as an additive bundle-segment via the onPlace callback.
     * @param {'XY'|'XZ'|'YZ'} plane
     * @param {{cells:Array<[number,number]>, anchorCell:[number,number], lengthBp:number,
     *          strandFilter?:string, ligateAdjacent?:boolean, latticeType?:string}} spec
     */
    showPlacement(plane, spec) {
      this.show(plane, 0, false, false, { latticeType: spec?.latticeType ?? 'HONEYCOMB', newBundle: true })
      _placementMode = true
      _placementArmed = true
      _placementSpec = _normalizeSpec(spec)
      _hidePreview()
    },

    /**
     * Arm a primitive WITHOUT showing any grid (existing-structure case): records the
     * footprint and waits. The grid appears only when the user picks an origin plane
     * (→ showPlacement) or clicks a blunt end (→ showPlacementAtEnd/Deformed). Keeps the
     * 3D scene uncluttered until the user chooses a target.
     */
    armPlacement(spec) {
      _placementSpec  = _normalizeSpec(spec)
      _placementArmed = true
    },

    /** True while a primitive is selected and waiting for (or placed on) a target. */
    isArmed() { return _placementArmed },

    /** Drop the armed primitive entirely (Cancel/Esc) — clears the wait + any shown grid. */
    disarmPlacement() {
      _placementArmed = false
      _placementSpec  = null
      if (_visible && _placementMode) this.hide()
    },

    /** Live-update the placement footprint length (driven by the inline length input). */
    setPlacementLength(lengthBp) {
      if (!_placementSpec) return
      _placementSpec.lengthBp = lengthBp
      _updatePlacementPreview()
    },

    /**
     * Retarget the *armed* primitive placement onto a blunt-end face at diskBp, in
     * CONTINUATION mode: the footprint's cells that sit on an existing helix-end extend
     * it; cells on empty lattice spots become fresh helices (exactly make_bundle_
     * continuation). Keeps the armed footprint; the disc/circle case (cellLengths) isn't
     * supported on a face yet. Returns true if it armed, false otherwise.
     */
    showPlacementAtEnd(helixId, diskBp, { defaultDirSign = 1 } = {}) {
      const spec = _placementSpec
      if (!spec || spec.cellLengths) return false   // beam footprints only (for now)
      const { plane, offsetNm } = _endPlaneOffset(helixId, diskBp)
      // Open the continuation lattice at the face (this wipes placement state)…
      this.show(plane, offsetNm, true, false, { latticeType: spec.latticeType })
      // …then re-arm the footprint on top of it, flagged as a continuation.
      _placementMode = true
      _placementSpec = { ...spec, continuation: true, plane }
      _setDirSign(defaultDirSign)   // extrude away from the body (openSide)
      _hidePreview()
      return true
    },

    /**
     * Retarget the armed primitive placement onto a BENT end face, using the deformed
     * cross-section frame (same path as the deformed blunt-end continuation). Keeps the
     * armed footprint; commits via `bundle-deformed-continuation`. Beam footprints only.
     */
    showPlacementDeformed(frame, { plane = 'XY', refHelixId = null, defaultDirSign = 1, sourceBp = null } = {}) {
      const spec = _placementSpec
      if (!spec || spec.cellLengths) return false   // beam footprints only (for now)
      this.showDeformed(frame, { plane, continuation: true, refHelixId, sourceBp })
      _placementMode = true
      _placementSpec = { ...spec, continuation: true, plane }
      _setDirSign(defaultDirSign)
      _hidePreview()
      return true
    },

    /** Live-update a circle placement's footprint (driven by the inline radius input). */
    setPlacementCircle({ cells, cellLengths }) {
      if (!_placementSpec) return
      _placementSpec.cells = cells
      _placementSpec.cellLengths = cellLengths
      _placementSpec.centered = true
      _updatePlacementPreview()
    },

    isPlacement() { return _visible && _placementMode },

    /**
     * Show the slice plane in deformed mode at the given cross-section frame.
     * Cells are positioned using grid_origin + frame_right*lx + frame_up*ly.
     * @param {object} frame  - { grid_origin, axis_dir, frame_right, frame_up }
     * @param {object} [opts] - { plane, continuation }
     */
    showDeformed(frame, { plane = 'XY', continuation = false, refHelixId = null, defaultDirSign = 1, sourceBp = null, allowOrbit = false } = {}) {
      authoring.restore()
      _dynBounds        = null
      _baseBounds       = null
      _deformedFrame    = frame
      _refHelixId       = refHelixId
      _deformedSourceBp = sourceBp
      _plane            = plane
      _continuationMode = !!continuation
      _latticeMode      = true
      _visible          = true
      _root.visible     = true
      controls.enableRotate = allowOrbit
      _updatePosition()
      _buildLattice()
      _setDirSign(defaultDirSign)
      _setLegendVisible(true)   // forward/reverse polarity key for cell picking
      authoring.sourceReady()
    },

    /** Replace the camera used for raycasting (called by cadnano_view when switching to ortho). */
    setCamera(cam) {
      if (privateContext && cam !== _camera) {
        // A different view has taken the picker before its store notification.
        // Retire this binding before that view resolves its own live topology.
        privateContext = null
        _root.traverse(node => node.layers.set(0)); _raycaster.layers.set(0)
      }
      _camera = cam
    },

    /** Current plane and offset getters (used by cadnano_view to save/restore state). */
    getPlane()  { return _plane },
    getPlaneOffset() { return _offset },

    /**
     * World-space unit normal of the current lattice grid (deformed-aware).
     * For axis-aligned planes this is the plane's ±X/±Y/±Z; in a deformed bundle
     * it's the local axis direction. Used by the 'n' camera-snap shortcut.
     */
    getPlaneNormalWorld() {
      return _deformedFrame
        ? new THREE.Vector3(..._deformedFrame.axis_dir).normalize()
        : PLANE_CFG[_plane].normal.clone()
    },

    /** A sensible camera "up" for viewing the grid face-on (deformed-aware). */
    getPlaneUpWorld() {
      if (_deformedFrame) return new THREE.Vector3(..._deformedFrame.frame_up).normalize()
      // Match view-cube convention: Y-axis views roll up to +Z, others to +Y.
      return Math.abs(PLANE_CFG[_plane].normal.y) > 0.5
        ? new THREE.Vector3(0, 0, 1)
        : new THREE.Vector3(0, 1, 0)
    },

    /** Debug: call window.SLICE.debug() in browser console to inspect internal state. */
    debug() {
      console.group('[SlicePlane] debug state')
      console.log('visible:', _visible, '_root.visible:', _root.visible)
      console.log('latticeMode:', _latticeMode)
      console.log('plane:', _plane, 'offset:', _offset)
      console.log('_latGroup.visible:', _latGroup.visible)
      console.log('_latGroup children:', _latGroup.children.length)
      console.log('_circleMeshes:', _circleMeshes.length)
      console.log('_labelEntries:', _labelEntries.length)
      if (_labelEntries.length > 0) {
        const s = _labelEntries[0].spr
        console.log('label[0] pos:', s.position.toArray().map(v => +v.toFixed(3)))
        console.log('label[0] scale:', s.scale.toArray())
        console.log('label[0] renderOrder:', s.renderOrder)
        console.log('label[0] depthTest:', s.material.depthTest)
        console.log('label[0] opacity:', s.material.opacity)
        console.log('label[0] visible:', s.visible)
        console.log('label[0] map:', s.material.map)
        console.log('label[0] frustumCulled:', s.frustumCulled)
        // Check world position
        const wp = new THREE.Vector3()
        s.getWorldPosition(wp)
        console.log('label[0] worldPos:', wp.toArray().map(v => +v.toFixed(3)))
      }
      if (_circleMeshes.length > 0) {
        const c = _circleMeshes[0]
        console.log('circle[0] pos:', c.fill.position.toArray().map(v => +v.toFixed(3)))
        console.log('circle[0] state:', c.state)
        const wp = new THREE.Vector3()
        c.fill.getWorldPosition(wp)
        console.log('circle[0] worldPos:', wp.toArray().map(v => +v.toFixed(3)))
      }
      console.groupEnd()
    },
  }
}
