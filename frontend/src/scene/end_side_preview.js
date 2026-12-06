import { addJoinEndArrows } from './join_end_arrows.js'
import * as THREE from 'three'
import { miterCylinderGeometry } from './corner_cylinder_geometry.js'
import { scaffoldPolarityLookup } from './helix_polarity.js'
import { joinAxisPaths } from './join_axis_paths.js'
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

/** Display-only layout from native face frames. Atom/routing validation remains server-owned. */
export function endSidePreview({catalog, first, second, params, arrangement, design, axes = {}}) {
  const host = catalog.find(c => c.cluster_id === first?.cluster_id)
  const stem = catalog.find(c => c.cluster_id === second?.cluster_id)
  if (!host?.display_frame || !stem?.display_frame) return null
  const side = host.faces.find(f => f.id === first.face_id), end = stem.faces.find(f => f.id === second.face_id)
  if (!side || !end) return null
  const angle=(params.intersection_angle_deg ?? 90)*Math.PI/180
  const u = vec(host.display_frame.axis), away=u.clone().multiplyScalar(Math.cos(angle)).addScaledVector(vec(side.normal),Math.sin(angle))
  const v=away.clone().negate(), cosine=u.dot(v), sine=new THREE.Vector3().crossVectors(u,v).length()
  const hn=v.clone().addScaledVector(u,-cosine).divideScalar(sine), sn=u.clone().addScaledVector(v,-cosine).divideScalar(sine)
  const w = new THREE.Vector3().crossVectors(u,v).normalize()
  const sourceAxis = vec(stem.display_frame.axis), sourceRow = vec(stem.display_frame.row)
  const targetAxis = away.clone().multiplyScalar(second.face_id === 'start' ? 1 : -1)
  const transverse=u.clone().addScaledVector(targetAxis,-targetAxis.dot(u)).normalize()
  const source = new THREE.Matrix4().makeBasis(sourceRow,new THREE.Vector3().crossVectors(sourceAxis,sourceRow),sourceAxis)
  const rotation = new THREE.Matrix4().makeRotationAxis(targetAxis,(params.rotation_deg ?? params.quarter_turns*90)*Math.PI/180)
    .multiply(new THREE.Matrix4().makeBasis(transverse,new THREE.Vector3().crossVectors(targetAxis,transverse),targetAxis)).multiply(source.transpose())
  const target = vec(side.center).addScaledVector(u,host.display_frame.rise*(params.attachment_bp-(host.min_bp+host.max_bp)/2))
  const translation = target.sub(vec(end.center).applyMatrix4(rotation))
  const convert = (a, moving) => ({id:a.helix_id, start: moving ? vec(a.start).applyMatrix4(rotation).add(translation) : vec(a.start), end:moving ? vec(a.end).applyMatrix4(rotation).add(translation) : vec(a.end)})
  const hs=host.display_frame.axes.map(a=>convert(a,false)), ss=stem.display_frame.axes.map(a=>convert(a,true))
  const hg=layers(hs,hn), sg=layers(ss,sn), depth=params.corner_depth/(host.depth_step ?? 1)
  const intersection=(h,s)=>{
    const delta=s.start.clone().sub(h.start)
    return h.start.clone().addScaledVector(u,(delta.dot(u)-cosine*delta.dot(v))/(1-cosine*cosine))
  }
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
  const targetHeight=params.intersection_angle_deg == null ? hg[deepest].height : Math.max(...pairRows.flatMap(p=>{
    const a=[...hg[p.host_layer].axes].sort((x,y)=>x.start.dot(w)-y.start.dot(w))
    const b=[...sg[p.stem_layer].axes].sort((x,y)=>x.start.dot(w)-y.start.dot(w))
    return a.map((h,i)=>intersection(h,b[i]).dot(v))
  }))
  const shift=targetHeight+3-Math.min(...ss.map(a=>Math.max(a.start.dot(v),a.end.dot(v))))
  ss.forEach(a=>{a.start.addScaledVector(v,shift);a.end.addScaledVector(v,shift)})
  const root=new THREE.Group();root.name='end-side-cylinder-preview'
  const used=new Set(), selected=new Set([...hs,...ss].map(a=>a.id))
  const stemIds=new Set(ss.map(a=>a.id))
  function tube(points, ids, corner=false, radius=1.125) {
    // Each segment owns a solid material, including its end cap. Shared miter
    // vertices keep the tube connected without interpolating blue into red.
    const geometry=miterCylinderGeometry(points,radius,[],true)
    if (!geometry) return
    const materials=ids.slice(1).map(id=>new THREE.MeshBasicMaterial({
      color:stemIds.has(id)?0xef5350:0x58a6ff,transparent:true,opacity:.28,depthWrite:false,side:THREE.DoubleSide}))
    const mesh=new THREE.Mesh(geometry,materials)
    mesh.name=corner?'join-miter-path':'join-preview-cylinder'
    mesh.userData={helixIds:ids, path:points.map(p=>p.toArray()), provisional:true}
    root.add(mesh)
  }
  for(const row of pairRows) {
    const sign=row.side
    const hosts=[...hg[row.host_layer].axes].sort((a,b)=>a.start.dot(w)-b.start.dot(w))
    const stems=[...sg[row.stem_layer].axes].sort((a,b)=>a.start.dot(w)-b.start.dot(w))
    if(hosts.length!==stems.length) throw new Error('Matching beam widths are required.')
    hosts.forEach((h,j)=>{
      const s=stems[j], center=intersection(h,s)
      const outer=(h.start.dot(u)<h.end.dot(u))===(sign<0)?h.start:h.end
      const bottom=s.start.dot(v)<s.end.dot(v)?s.start:s.end
      tube([outer,center,bottom],[h.id,h.id,s.id],true)
      used.add(h.id);used.add(s.id)
    })
  }
  for(const h of hs) if(!used.has(h.id)) tube([h.start,h.end],[h.id,h.id])
  for(const s of ss) if(!used.has(s.id)) {
    const bottom=s.start.dot(v)<s.end.dot(v)?s.start:s.end
    const layer=host.lattice_type === 'HONEYCOMB' ? hg.slice(shortLayer).find(g=>g.axes.some(h=>Math.abs(h.start.dot(w)-s.start.dot(w))<=.05)) : hg[shortLayer]
    if (!layer) throw new Error('No continuous side helix aligns with an unjoined half-layer. Reduce depth or change the face/rotation.')
    const tip=bottom.clone().addScaledVector(v,(layer.height-1.2-bottom.dot(hn))/v.dot(hn))
    tube([bottom,tip],[s.id,s.id])
  }
  // Preserve other clusters as context while the original display is hidden.
  const hiddenClusters=new Set(design?.visibility_state?.hidden_cluster_ids??[])
  const hidden=new Set((design?.cluster_transforms??[]).filter(c=>hiddenClusters.has(c.id)).flatMap(c=>c.helix_ids))
  for(const h of design?.helices??[]) if(!selected.has(h.id) && !hidden.has(h.id)) for(const path of joinAxisPaths(axes[h.id],h)) tube(path.map(vec),path.map(()=>h.id))
  const scaffoldFlow = scaffoldPolarityLookup({...design,helices:[]})
  addJoinEndArrows(root,hs,scaffoldFlow)
  addJoinEndArrows(root,ss,scaffoldFlow,true,second.face_id)
  root.userData.outerSections={host:hs.map(h=>({id:h.id,start:h.start.toArray(),end:h.end.toArray()})),
    stem:ss.map(s=>({id:s.id,point:s[second.face_id==='end'?'start':'end'].toArray()}))}
  root.userData.provisional=true
  root.userData.arrangementId=arrangement?.id??null
  return root
}
