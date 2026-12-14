import { residualColor } from './join_preview_regions.js'
import { addJoinEndArrows } from './join_end_arrows.js'
import * as THREE from 'three'
import { miterCylinderGeometry } from './corner_cylinder_geometry.js'
import { scaffoldPolarityLookup } from './helix_polarity.js'
import { joinAxisPaths } from './join_axis_paths.js'
import { endSideLayout, endSidePose } from './end_side_layout.js'
const vec = a => new THREE.Vector3(...a)

/** Display-only layout from native face frames. Atom/routing validation remains server-owned. */
export function endSidePreview({catalog, first, second, params, arrangement, design, axes = {}, layout, rejectedAlignment = false}) {
  layout ??= (rejectedAlignment ? endSidePose : endSideLayout)({catalog, first, second, params, arrangement})
  if (!layout) return null
  const {host, u, v, hn, w, hs, ss, hg, sg, pairRows, deepest, shortLayer, intersection} = layout
  if (!rejectedAlignment) {
  const targetHeight=params.intersection_angle_deg == null ? hg[deepest].height : Math.max(...pairRows.flatMap(p=>{
    const a=[...hg[p.host_layer].axes].sort((x,y)=>x.start.dot(w)-y.start.dot(w))
    const b=[...sg[p.stem_layer].axes].sort((x,y)=>x.start.dot(w)-y.start.dot(w))
    return a.map((h,i)=>intersection(h,b[i]).dot(v))
  }))
  const shift=targetHeight+3-Math.min(...ss.map(a=>Math.max(a.start.dot(v),a.end.dot(v))))
  ss.forEach(a=>{a.start.addScaledVector(v,shift);a.end.addScaledVector(v,shift)})
  }
  const root=new THREE.Group();root.name='end-side-cylinder-preview'
  const used=new Set(), selected=new Set([...hs,...ss].map(a=>a.id))
  const stemIds=new Set(ss.map(a=>a.id))
  function tube(points, ids, corner=false, radius=1.125, contact=null) {
    // Each segment owns a solid material, including its end cap. Shared miter
    // vertices keep the tube connected without interpolating blue into red.
    // Insert color boundaries along the same axis without adding another
    // overlapping tube or changing the path used for picking and clearance.
    let stations = points, band = -1
    if (contact) {
      const [start, end] = points
      const length = start.distanceTo(end), direction = end.clone().sub(start).normalize()
      const lo = Math.max(0, contact[0]), hi = Math.min(length, contact[1])
      if (hi > lo) {
        stations = [start]
        if (lo > 0) stations.push(start.clone().addScaledVector(direction, lo))
        band = stations.length - 1
        if (hi < length) stations.push(start.clone().addScaledVector(direction, hi))
        stations.push(end)
      }
    }
    const geometry=miterCylinderGeometry(stations,radius,[],true)
    if (!geometry) return
    const materials=stations.slice(1).map((_,i)=>{
      const id = ids[i+1] ?? ids.at(-1)
      const color = rejectedAlignment && ids.some(h=>selected.has(h)) ? 0xffb347
        : i === band ? residualColor : stemIds.has(id) ? (params.phaseAware ? 0xe7a346 : 0xef5350) : (params.phaseAware ? 0x318acb : 0x58a6ff)
      return new THREE.MeshBasicMaterial({color, transparent:true,
        opacity:rejectedAlignment ? .5 : i === band ? .9 : .28,depthWrite:false,side:THREE.DoubleSide})
    })
    const mesh=new THREE.Mesh(geometry,materials)
    mesh.name=corner?'join-miter-path':'join-preview-cylinder'
    mesh.userData={residualBand:band, helixIds:ids, path:points.map(p=>p.toArray()), provisional:true}
    root.add(mesh)
  }
  if (rejectedAlignment) {
    for (const h of [...hs,...ss]) tube([h.start,h.end],[h.id,h.id])
  } else {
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
  const contacts = new Map()
  for(const s of ss) if(!used.has(s.id)) {
    const bottom=s.start.dot(v)<s.end.dot(v)?s.start:s.end
    const layer=host.lattice_type === 'HONEYCOMB' ? hg.slice(shortLayer).find(g=>g.axes.some(h=>Math.abs(h.start.dot(w)-s.start.dot(w))<=.05)) : hg[shortLayer]
    if (!layer) throw new Error('No continuous side helix aligns with an unjoined half-layer. Reduce depth or change the face/rotation.')
    const tip=bottom.clone().addScaledVector(v,(layer.height-1.2-bottom.dot(hn))/v.dot(hn))
    const length = bottom.distanceTo(tip)
    tube([bottom,tip],[s.id,s.id],false,1.125,[length-1.125,length])
    for (const h of layer.axes) {
      if (Math.abs(h.start.dot(w)-s.start.dot(w)) > .05) continue
      const center = intersection(h,s).sub(h.start).dot(u)
      const [low,high] = contacts.get(h.id) ?? [Infinity,-Infinity]
      contacts.set(h.id,[Math.min(low,center-1.125),Math.max(high,center+1.125)])
    }
  }
  for(const h of hs) if(!used.has(h.id)) tube([h.start,h.end],[h.id,h.id],false,1.125,contacts.get(h.id))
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
  root.userData.rejectedAlignment = rejectedAlignment
  root.userData.provisional=true
  root.userData.arrangementId=arrangement?.id??null
  return root
}
