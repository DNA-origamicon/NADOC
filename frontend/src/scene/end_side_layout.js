import * as THREE from 'three'
const vec = a => new THREE.Vector3(...a)
function layers(axes, direction) {
  const groups = []
  for (const a of [...axes].sort((a,b) => a.start.dot(direction)-b.start.dot(direction))) {
    const height = a.start.dot(direction)
    if (!groups.length || Math.abs(groups.at(-1).height-height) > .05) groups.push({height, axes:[]})
    groups.at(-1).axes.push(a)
  }
  return groups
}

// Discrete columns move along the original face. The settled continuous
// registration moves in the rotated lateral direction, already in nm.
export function joinPivot(host, side, bp, shift = 0, azimuth = 0, offsetNm = 0, stationNm = 0) {
  const { axis, rise } = host.display_frame
  const u = vec(axis)
  const pivot = vec(side.center).addScaledVector(u, rise * (bp - (host.min_bp + host.max_bp) / 2) + stationNm)
  if (shift || offsetNm) {
    const lateral = vec(side.normal).cross(u)
    pivot.addScaledVector(lateral, (host.lattice_type === 'HONEYCOMB' ? 1 : 2.25) * shift)
    pivot.addScaledVector(lateral.applyAxisAngle(u, azimuth * Math.PI / 180), offsetNm)
  }
  return pivot
}

/** Shared selected-pose alignment for the display and direction precheck. */
export function endSidePose({catalog, first, second, params}) {
  const host = catalog.find(c => c.cluster_id === first?.cluster_id)
  const stem = catalog.find(c => c.cluster_id === second?.cluster_id)
  if (!host?.display_frame || !stem?.display_frame) return null
  const side = host.faces.find(f => f.id === first.face_id), end = stem.faces.find(f => f.id === second.face_id)
  if (!side || !end) return null
  const angle=(params.intersection_angle_deg ?? 90)*Math.PI/180
  const u = vec(host.display_frame.axis)
  const normal = vec(side.normal).applyAxisAngle(u, (params.azimuth_deg ?? 0) * Math.PI / 180)
  const away = u.clone().multiplyScalar(Math.cos(angle)).addScaledVector(normal,Math.sin(angle))
  const v=away.clone().negate(), cosine=u.dot(v), sine=new THREE.Vector3().crossVectors(u,v).length()
  const hn=v.clone().addScaledVector(u,-cosine).divideScalar(sine), sn=u.clone().addScaledVector(v,-cosine).divideScalar(sine)
  const w = new THREE.Vector3().crossVectors(u,v).normalize()
  const sourceAxis = vec(stem.display_frame.axis), sourceRow = vec(stem.display_frame.row)
  const targetAxis = away.clone().multiplyScalar(second.face_id === 'start' ? 1 : -1)
  const transverse=u.clone().addScaledVector(targetAxis,-targetAxis.dot(u)).normalize()
  const source = new THREE.Matrix4().makeBasis(sourceRow,new THREE.Vector3().crossVectors(sourceAxis,sourceRow),sourceAxis)
  const rotation = new THREE.Matrix4().makeRotationAxis(targetAxis,(params.rotation_deg ?? params.quarter_turns*90)*Math.PI/180)
    .multiply(new THREE.Matrix4().makeBasis(transverse,new THREE.Vector3().crossVectors(targetAxis,transverse),targetAxis)).multiply(source.transpose())
  const target = joinPivot(host, side, params.attachment_bp, params.lateralShift)
  const translation = target.sub(vec(end.center).applyMatrix4(rotation))
  const convert = (a, moving) => ({id:a.helix_id, scaffoldDirection:a.scaffold_direction, start: moving ? vec(a.start).applyMatrix4(rotation).add(translation) : vec(a.start), end:moving ? vec(a.end).applyMatrix4(rotation).add(translation) : vec(a.end)})
  const hs=host.display_frame.axes.map(a=>convert(a,false)), ss=stem.display_frame.axes.map(a=>convert(a,true))
  const hg=layers(hs,hn), sg=layers(ss,sn), depth=params.corner_depth/(host.depth_step ?? 1)
  const intersection=(h,s)=>{
    const delta=s.start.clone().sub(h.start)
    return h.start.clone().addScaledVector(u,(delta.dot(u)-cosine*delta.dot(v))/(1-cosine*cosine))
  }
  return {host, stem, u, v, hn, w, hs, ss, hg, sg, depth, intersection}
}

export function endSideLayout(input) {
  const pose = endSidePose(input)
  if (!pose) return null
  const {host, u, w, hg, sg, depth} = pose
  const {params, arrangement} = input
  if (depth > Math.min(hg.length,Math.floor(sg.length/2))) throw new Error('Corner depth exceeds the available beam layers.')
  if (params.attachment_bp < host.min_bp || params.attachment_bp > host.max_bp) throw new Error('Attachment bp is outside the selected face.')
  if (sg.length > 2*depth && depth >= hg.length) throw new Error('Inner helices need a remaining side layer for short connections.')
  const widths = group => group.axes.map(a=>a.start.dot(w)).sort((a,b)=>a-b)
  const pairRows=arrangement?.pairs ?? Array.from({length:depth},(_,i)=>[
    {host_layer:i,stem_layer:i,side:-1},{host_layer:i,stem_layer:sg.length-1-i,side:1}]).flat()
  const expected = new Set(Array.from({length:depth},(_,i)=>[`${i}/${i}/-1`,`${i}/${sg.length-1-i}/1`]).flat())
  if (pairRows.length !== 2*depth || new Set(pairRows.map(p=>`${p.host_layer}/${p.stem_layer}/${p.side}`)).size !== expected.size ||
      pairRows.some(p=>!expected.has(`${p.host_layer}/${p.stem_layer}/${p.side}`)))
    throw new Error('This arrangement would remove an outer arm or cross retained cylinders.')
  for (const pair of pairRows) {
    const hw=widths(hg[pair.host_layer]), sw=widths(sg[pair.stem_layer])
    if (hw.length !== sw.length || hw.some((x,i)=>Math.abs(x-sw[i])>.05))
      throw new Error('Helix positions across the join width do not match at this depth and rotation. Choose another face or rotation.')
  }
  for (const row of params.intersection_angle_deg == null ? pairRows : []) {
    const hsRow=[...hg[row.host_layer].axes].sort((a,b)=>a.start.dot(w)-b.start.dot(w))
    const ssRow=[...sg[row.stem_layer].axes].sort((a,b)=>a.start.dot(w)-b.start.dot(w))
    if (hsRow.some((h,i)=>Math.min(ssRow[i].start.dot(u)-h.start.dot(u),h.end.dot(u)-ssRow[i].start.dot(u)) < 2.25))
      throw new Error('Move the attachment farther from the end to preserve the side cross-section.')
  }
  const deepest=Math.max(...pairRows.map(p=>p.host_layer)), shortLayer=arrangement ? arrangement.short_host_layer : depth
  if (sg.length>2*depth && shortLayer!==depth) throw new Error('Short connections must stay below the first continuous side layer.')
  return {...pose, pairRows, deepest, shortLayer}
}
