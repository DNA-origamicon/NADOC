import * as THREE from 'three'
import { C } from './helix_renderer/palette.js'

// The same read-only connection projection serves resident and partial controllers.
export function crossHelixInventory(design, coneEntries, keyToEntry, stapleColorMap) {
  const conns = []
  // Track cross-helix cone site keys so we can skip crossover records
  // that already have a strand-topology cone (e.g. scaffold routing imports).
  const coneSiteKeys = new Set()
  const linkerOwnedSiteKeys = new Set()

  // Linker strand domain transitions (real OH helix ↔ virtual `__lnk__`
  // helix) are owned by overhang_link_arcs.js, which draws its own
  // anchor → bridge-boundary arc. Skipping them here avoids a duplicate
  // arc per linker side.
  const _isLinkerHelix = (hid) => typeof hid === 'string' && hid.startsWith('__lnk__')

  for (const cone of coneEntries) {
    if (!cone.isCrossHelix) continue
    const fn = cone.fromNuc
    const tn = cone.toNuc
    // Surface-capture strands are standalone appended oxDNA chains. They have no
    // design-topology crossover/ligation to the origami; never promote one of their
    // connector cones into the shared crossover-arc layer.
    if (fn?.is_surface_capture || tn?.is_surface_capture) continue
    if (_isLinkerHelix(fn.helix_id) || _isLinkerHelix(tn.helix_id)) continue
    // Also skip linker bridge strands themselves (`__lnk__*__a` / `__b` / `__s`).
    // For ss linkers we already filter the bridge nucs from byStrand, which
    // collapses the strand's nucs to just complement-A and complement-B on
    // real OH helices — without this check, the cross-helix "cone" between
    // them sneaks through `_isLinkerHelix` and unfold_view draws it as a
    // straight chord between the two anchors. The whole linker visualization
    // is owned by overhang_link_arcs.js; no crossover arc should be added.
    if (typeof cone.strandId === 'string' && cone.strandId.startsWith('__lnk__')) {
      const fk = `${fn.helix_id}:${fn.bp_index}:${fn.direction}`
      const tk = `${tn.helix_id}:${tn.bp_index}:${tn.direction}`
      linkerOwnedSiteKeys.add(`${fk}|${tk}`)
      linkerOwnedSiteKeys.add(`${tk}|${fk}`)
      continue
    }
    // Use backbone_position (the deformed geometry position) rather than
    // fe.pos (the current rendered position, which may be at straight
    // coordinates if deform view is off at the time this is called).
    // This ensures from3D/to3D in arc entries always represent the deformed
    // state so the deform lerp can interpolate correctly.
    const fp = fn.backbone_position
    const tp = tn.backbone_position
    conns.push({
      from:        new THREE.Vector3(fp[0], fp[1], fp[2]),
      to:          new THREE.Vector3(tp[0], tp[1], tp[2]),
      color:       cone.defaultColor,
      fromHelixId: fn.helix_id,
      toHelixId:   tn.helix_id,
      strandId:    cone.strandId,
      fromNuc:     fn,
      toNuc:       tn,
          isPeriodicSeam: !!cone.isPeriodicSeam,
          isBackboneBond: true,
    })
    const fk = `${fn.helix_id}:${fn.bp_index}:${fn.direction}`
    const tk = `${tn.helix_id}:${tn.bp_index}:${tn.direction}`
    coneSiteKeys.add(`${fk}|${tk}`)
    coneSiteKeys.add(`${tk}|${fk}`)
  }

  // Add connections for crossover records not already covered by strand
  // cones (i.e. crossovers placed without ligation).
  for (const xo of (design.crossovers ?? [])) {
    const ak = `${xo.half_a.helix_id}:${xo.half_a.index}:${xo.half_a.strand}`
    const bk = `${xo.half_b.helix_id}:${xo.half_b.index}:${xo.half_b.strand}`
    if (coneSiteKeys.has(`${ak}|${bk}`) || linkerOwnedSiteKeys.has(`${ak}|${bk}`)) continue
    if (_isLinkerHelix(xo.half_a.helix_id) || _isLinkerHelix(xo.half_b.helix_id)) continue
    const entryA = keyToEntry.get(`${xo.half_a.helix_id}:${xo.half_a.index}:${xo.half_a.strand}`)
    const entryB = keyToEntry.get(`${xo.half_b.helix_id}:${xo.half_b.index}:${xo.half_b.strand}`)
    if (!entryA || !entryB) continue
    const fnuc = entryA.nuc
    const tnuc = entryB.nuc
    const fp = fnuc.backbone_position
    const tp = tnuc.backbone_position
    const color = fnuc.strand_type === 'scaffold'
      ? 0x0070bb
      : (stapleColorMap.get(fnuc.strand_id) ?? 0x445566)
    conns.push({
      from:        new THREE.Vector3(fp[0], fp[1], fp[2]),
      to:          new THREE.Vector3(tp[0], tp[1], tp[2]),
      color,
      fromHelixId: fnuc.helix_id,
      toHelixId:   tnuc.helix_id,
      strandId:    fnuc.strand_id,
      fromNuc:     fnuc,
          toNuc:       tnuc,
          isBackboneBond: false, // an unligated crossover record is not a realized bond
    })
  }

  return conns
}
