import { displayHelixOffset } from './revolute_expansion.js'
/**
 * Loop/Skip highlight overlay.
 *
 * Renders coloured markers at every loop (+1) and skip (-1) position:
 *   Loop  (delta=+1) → orange ring around the two duplicate backbone beads
 *   Skip  (delta=-1) → red X cross at the axis point where the bead would be
 *
 * Positions follow the current view state:
 *   applyDeformLerp(straightPosMap, straightAxesMap, t)  — deform animation
 *   applyUnfoldOffsets(helixOffsets, t, straightAxesMap)  — unfold animation
 *
 * Usage:
 *   const lsh = initLoopSkipHighlight(scene)
 *   lsh.rebuild(design, geometry, helixAxes)  // helixAxes = store.currentHelixAxes
 *   lsh.setVisible(bool)
 *   lsh.applyDeformLerp(straightPosMap, straightAxesMap, t)
 *   lsh.applyUnfoldOffsets(helixOffsets, t, straightAxesMap)
 *   lsh.dispose()
 */

import * as THREE from 'three'
import { loopSkipGlyphMaterial, configureLoopSkipGlyph, GLYPH_SIZE } from './loop_skip_glyph.js'
import { BDNA_RISE_PER_BP } from '../constants.js'

/**
 * Interpolate along a polyline (array of [x,y,z]) at a uniform parameter frac ∈ [0,1].
 * Treats each segment as having equal weight — appropriate when samples are at equal
 * bp-index steps (as produced by deformed_helix_axes with _AXIS_SAMPLE_STEP=7).
 */
function _samplePolyline(samples, frac) {
  if (!samples || samples.length === 0) return null
  if (samples.length === 1) return samples[0]
  const f = Math.max(0, Math.min(1, frac)) * (samples.length - 1)
  const i = Math.min(Math.floor(f), samples.length - 2)
  const u = f - i
  const a = samples[i], b = samples[i + 1]
  return [
    a[0] + (b[0] - a[0]) * u,
    a[1] + (b[1] - a[1]) * u,
    a[2] + (b[2] - a[2]) * u,
  ]
}

const COL_LOOP = 0xff8800
const COL_SKIP = 0xff2222
const _GEO_GLYPH = new THREE.PlaneGeometry(GLYPH_SIZE, GLYPH_SIZE)

export function initLoopSkipHighlight(scene) {
  const _group = new THREE.Group()
  _group.name = 'loop-skip-highlights'
  _group.renderOrder = 10   // render on top
  scene.add(_group)

  let _visible = false
  let _featureMarks = [], _source = null
  const markKey = (helixId, bpIndex, delta) => JSON.stringify([helixId, bpIndex, delta])
  let _featureKeys = new Set()

  /**
   * Per-marker entries — stored so applyDeformLerp / applyUnfoldOffsets can
   * move them without a full rebuild.
   *
   * Loop entry:  { type:'loop', helixId, bpIndex, frac, pos3D, mesh }
   * Skip entry:  { type:'skip', helixId, frac, pos3D, mesh }
   *
   * pos3D is the DEFORMED position at the time of rebuild.
   * frac  is bpIndex / helix.length_bp — used to interpolate along the axis.
   */
  let _entries = []

  const _loopMat      = loopSkipGlyphMaterial('loop',COL_LOOP)
  const _skipMat      = loopSkipGlyphMaterial('skip',COL_SKIP)
  const _highlightLoop = loopSkipGlyphMaterial('loop',0xffffff)
  const _highlightSkip = loopSkipGlyphMaterial('skip',0xffffff)
  const _featureLoop = loopSkipGlyphMaterial('loop', 0xffdd55)
  const _featureSkip = loopSkipGlyphMaterial('skip', 0xffdd55)

  function paintEntry(e) {
    const selected = _featureKeys.has(markKey(e.helixId, e.bpIndex, e.delta))
    e.mesh.visible = selected || (_visible && !e.historical)
    e.mesh.material = selected ? (e.type === 'loop' ? _featureLoop : _featureSkip)
      : e.manualHighlight ? (e.type === 'loop' ? _highlightLoop : _highlightSkip)
        : (e.type === 'loop' ? _loopMat : _skipMat)
  }
  function paint() {
    _group.visible = _visible || _featureKeys.size > 0
    for (const e of _entries) paintEntry(e)
  }

  // ── Build ──────────────────────────────────────────────────────────────────

  /**
   * Rebuild all markers from current design + geometry.
   *
   * @param {object|null} design
   * @param {Array|null}  geometry     nucleotide position list
   * @param {object|null} helixAxes    store.currentHelixAxes  (deformed axes)
   */
  function rebuild(design, geometry, helixAxes) {
    _source = [design, geometry, helixAxes]
    for (const child of [..._group.children]) _group.remove(child)
    _entries = []
    if (!design || !geometry) return

    // Index geometry: "helix_id:bp_index" → list of backbone positions
    const geoMap = new Map()
    for (const nuc of geometry) {
      const key = `${nuc.helix_id}:${nuc.bp_index}`
      let arr = geoMap.get(key)
      if (!arr) { arr = []; geoMap.set(key, arr) }
      arr.push(nuc.backbone_position)
    }

    const historical = new Map()
    for (const mark of _featureMarks) {
      if (!historical.has(mark.helixId)) historical.set(mark.helixId, [])
      historical.get(mark.helixId).push(mark)
    }
    for (const helix of design.helices) {
      const marks = new Map((helix.loop_skips ?? []).map(m => [markKey(helix.id, m.bp_index, m.delta), m]))
      for (const m of historical.get(helix.id) ?? []) {
        const key = markKey(m.helixId, m.bpIndex, m.delta)
        if (!marks.has(key)) marks.set(key, { bp_index: m.bpIndex, delta: m.delta, historical: true })
      }
      if (!marks.size) continue

      const as = helix.axis_start
      const ae = helix.axis_end
      const axLen = Math.sqrt(
        (ae.x - as.x) ** 2 + (ae.y - as.y) ** 2 + (ae.z - as.z) ** 2,
      )

      // Deformed axis endpoints from the geometry API (arrays [x,y,z]).
      const dAx = helixAxes?.[helix.id] ?? null

      // Active bp span: last_active_bp - bp_start = (axis_end.z - axis_start.z) / RISE.
      // helix.length_bp is the full caDNAno array length and must NOT be used as the
      // denominator — for imported designs it includes inactive padding on both ends.
      const activeBpSpan = axLen > 0 ? axLen / BDNA_RISE_PER_BP : helix.length_bp

      for (const ls of marks.values()) {
        const frac = activeBpSpan > 0 ? (ls.bp_index - helix.bp_start) / activeBpSpan : 0

        if (ls.delta >= 1) {
          // ── Loop: torus at deformed backbone midpoint ──────────────────────
          const key = `${helix.id}:${ls.bp_index}`
          const positions = geoMap.get(key)
          let cx, cy, cz
          if (positions && positions.length >= 2) {
            cx = 0; cy = 0; cz = 0
            for (const p of positions) { cx += p[0]; cy += p[1]; cz += p[2] }
            cx /= positions.length; cy /= positions.length; cz /= positions.length
          } else if (dAx) {
            const p = _samplePolyline(dAx.samples?.length ? dAx.samples : [dAx.start, dAx.end], frac)
            ;[cx, cy, cz] = p
          } else if (axLen > 0) {
            cx = as.x + (ae.x - as.x) * frac
            cy = as.y + (ae.y - as.y) * frac
            cz = as.z + (ae.z - as.z) * frac
          } else {
            continue
          }
          const mesh = configureLoopSkipGlyph(new THREE.Mesh(_GEO_GLYPH, _loopMat),'loop')
          mesh.position.set(cx, cy, cz)
          _group.add(mesh)
          _entries.push({
            type: 'loop', helixId: helix.id, bpIndex: ls.bp_index, delta: ls.delta, historical: !!ls.historical, frac,
            pos3D: new THREE.Vector3(cx, cy, cz), mesh,
          })

        } else if (ls.delta <= -1) {
          // ── Skip: X at deformed axis point ────────────────────────────────
          let px, py, pz
          if (dAx) {
            // Use curved samples (CatmullRom spine) when available — same axis the
            // tube shaft follows.  Fall back to linear interpolation for straight helices.
            const samps = dAx.samples
            if (samps && samps.length > 2) {
              const p = _samplePolyline(samps, frac)
              px = p[0]; py = p[1]; pz = p[2]
            } else {
              const ds = dAx.start, de = dAx.end
              px = ds[0] + (de[0] - ds[0]) * frac
              py = ds[1] + (de[1] - ds[1]) * frac
              pz = ds[2] + (de[2] - ds[2]) * frac
            }
          } else if (axLen > 0) {
            px = as.x + (ae.x - as.x) * frac
            py = as.y + (ae.y - as.y) * frac
            pz = as.z + (ae.z - as.z) * frac
          } else {
            continue
          }

          const mesh = configureLoopSkipGlyph(new THREE.Mesh(_GEO_GLYPH, _skipMat),'skip')
          mesh.position.set(px, py, pz)
          _group.add(mesh)
          _entries.push({
            type: 'skip', helixId: helix.id, bpIndex: ls.bp_index, delta: ls.delta, historical: !!ls.historical, frac,
            pos3D: new THREE.Vector3(px, py, pz), mesh,
          })
        }
      }
    }

    paint()
  }

  // ── Deform lerp ────────────────────────────────────────────────────────────

  /**
   * Lerp all marker positions between straight (t=0) and deformed (t=1).
   *
   * @param {Map<string,THREE.Vector3>}                straightPosMap   key "hid:bp:dir"
   * @param {Map<string,{start:THREE.Vector3,end:THREE.Vector3}>} straightAxesMap
   * @param {number} t  0=straight, 1=deformed
   */
  function applyDeformLerp(straightPosMap, straightAxesMap, t) {
    for (const e of _entries) {
      let lx, ly, lz

      if (e.type === 'loop') {
        // Straight position: average FORWARD + REVERSE backbone positions.
        const spF = straightPosMap?.get(`${e.helixId}:${e.bpIndex}:FORWARD`)
        const spR = straightPosMap?.get(`${e.helixId}:${e.bpIndex}:REVERSE`)
        let sx, sy, sz
        if (spF && spR) {
          sx = (spF.x + spR.x) * 0.5; sy = (spF.y + spR.y) * 0.5; sz = (spF.z + spR.z) * 0.5
        } else if (spF || spR) {
          const sp = spF ?? spR; sx = sp.x; sy = sp.y; sz = sp.z
        } else {
          sx = e.pos3D.x; sy = e.pos3D.y; sz = e.pos3D.z
        }
        lx = sx + (e.pos3D.x - sx) * t
        ly = sy + (e.pos3D.y - sy) * t
        lz = sz + (e.pos3D.z - sz) * t
        e.mesh.position.set(lx, ly, lz)

      } else {
        // Skip: straight axis point → deformed axis point.
        const sa = straightAxesMap?.get(e.helixId)
        let sx, sy, sz
        if (sa) {
          sx = sa.start.x + (sa.end.x - sa.start.x) * e.frac
          sy = sa.start.y + (sa.end.y - sa.start.y) * e.frac
          sz = sa.start.z + (sa.end.z - sa.start.z) * e.frac
        } else {
          sx = e.pos3D.x; sy = e.pos3D.y; sz = e.pos3D.z
        }
        lx = sx + (e.pos3D.x - sx) * t
        ly = sy + (e.pos3D.y - sy) * t
        lz = sz + (e.pos3D.z - sz) * t
        e.mesh.position.set(lx, ly, lz)
      }
    }
  }

  // ── Unfold offsets ─────────────────────────────────────────────────────────

  /**
   * Translate all markers by their helix's unfold offset.
   * Uses straight axis positions as base (same convention as domain_ends.js).
   *
   * @param {Map<string,THREE.Vector3>}                             helixOffsets
   * @param {number}                                                t  lerp 0→1
   * @param {Map<string,{start:THREE.Vector3,end:THREE.Vector3}>}   straightAxesMap
   */
  function applyUnfoldOffsets(helixOffsets, t, straightAxesMap) {
    for (const e of _entries) {
      const off = displayHelixOffset(helixOffsets, e.helixId, e.pos3D, e.bpIndex)
      const ox = off ? off.x * t : 0
      const oy = off ? off.y * t : 0
      const oz = off ? off.z * t : 0

      let bx, by, bz
      const sa = straightAxesMap?.get(e.helixId)
      if (sa) {
        bx = sa.start.x + (sa.end.x - sa.start.x) * e.frac
        by = sa.start.y + (sa.end.y - sa.start.y) * e.frac
        bz = sa.start.z + (sa.end.z - sa.start.z) * e.frac
      } else {
        bx = e.pos3D.x; by = e.pos3D.y; bz = e.pos3D.z
      }

      const fx = bx + ox, fy = by + oy, fz = bz + oz
      e.mesh.position.set(fx, fy, fz)
    }
  }

  /**
   * Snap all markers back to their geometric positions (pos3D from last rebuild).
   * Called when physics is toggled off.
   */
  function revertPhysics() {
    for (const e of _entries) {
      e.mesh.position.copy(e.pos3D)
    }
  }

  // ── Public API ─────────────────────────────────────────────────────────────

  function setVisible(v) {
    _visible = v
    paint()
  }

  function setFeatureHighlights(refs, source = _source) {
    _featureMarks = refs.filter(ref => ref.kind === 'feature-loop-skip')
    _featureKeys = new Set(_featureMarks.map(m => markKey(m.helixId, m.bpIndex, m.delta)))
    if (source) rebuild(...source)
  }

  function dispose() {
    for (const child of [..._group.children]) _group.remove(child)
    scene.remove(_group)
    for (const material of [_loopMat,_skipMat,_highlightLoop,_highlightSkip,_featureLoop,_featureSkip]) material.dispose()
  }

  /**
   * Return a snapshot of current marker entries for external use (e.g. selection_manager).
   * Each entry exposes type, helixId, bpIndex, and the current mesh position.
   * Callers must NOT mutate the returned objects.
   */
  function getEntries() {
    return _entries.filter(e => !e.historical && e.mesh.visible).map(e => ({
      type:    e.type,      // 'loop' | 'skip'
      helixId: e.helixId,
      bpIndex: e.bpIndex,
      // Current rendered position (updated by applyDeformLerp / applyUnfoldOffsets).
      getPosition() {
        return e.mesh.position
      },
      // Highlight/restore helpers.
      setHighlight(on) {
        e.manualHighlight = on
        paintEntry(e)
      },
    }))
  }

  return { rebuild, setVisible, setFeatureHighlights, isVisible: () => _visible || _featureKeys.size > 0, getEntries, applyDeformLerp, applyUnfoldOffsets, revertPhysics, dispose }
}
