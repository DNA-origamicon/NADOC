import { Vector3 } from 'three'
import { C } from './helix_renderer/palette.js'
import { expect, it } from 'vitest'
import { endSidePose, joinPivot } from './end_side_layout.js'
import { endSidePreview } from './end_side_preview.js'
function fixture() {
  const axes = offset => Array.from({length:16},(_,i)=>({helix_id:`${offset}-${i}`,start:[offset+2.5*(Math.floor(i/4)-1.5),2.5*(i%4-1.5),0],end:[offset+2.5*(Math.floor(i/4)-1.5),2.5*(i%4-1.5),32]}))
  const catalog=[0,30].map(offset=>({cluster_id:String(offset),min_bp:0,max_bp:100,display_frame:{axis:[0,0,1],row:[1,0,0],rise:.32,axes:axes(offset)},faces:[{id:'row-',normal:[-1,0,0],center:[offset-4.875,0,16]},{id:'end',normal:[0,0,1],center:[offset,0,32]},{id:'start',normal:[0,0,-1],center:[offset,0,0]}]}))
  return {catalog,first:{cluster_id:'0',face_id:'row-'},second:{cluster_id:'30',face_id:'end'},params:{attachment_bp:50,quarter_turns:0,corner_depth:1},design:{strands:catalog.flatMap(c=>c.display_frame.axes.map((a,i)=>({strand_type:'scaffold',domains:[{helix_id:a.helix_id,start_bp:i%2?100:0,end_bp:i%2?0:100,direction:i%2?'REVERSE':'FORWARD'}]}))),helices:catalog.flatMap(c=>c.display_frame.axes.map((a,i)=>({id:a.helix_id,direction:i%2?'REVERSE':'FORWARD'})))}}
}
it('shows the requested oblique beam angle and retains every outer endpoint',()=>{
  for(const angle of [60,75,90,105,120]) for(const depth of [1,2]) {
    const input=fixture();input.params={...input.params,intersection_angle_deg:angle,corner_depth:depth}
    const root=endSidePreview(input), paths=root.children.filter(m=>m.userData.path)
    for(const mesh of paths.filter(m=>m.name==='join-miter-path')) {
      const [a,b,c]=mesh.userData.path.map(p=>new Vector3(...p))
      const actual=Math.acos(c.clone().sub(b).normalize().dot(new Vector3(0,0,1)))*180/Math.PI
      expect(actual).toBeCloseTo(angle)
      expect(a.x).toBeCloseTo(b.x)
      expect(mesh.geometry.attributes.position.array.every(Number.isFinite)).toBe(true)
    }
    const endpoints=paths.flatMap(m=>[m.userData.path[0],m.userData.path.at(-1)])
    const outer=root.userData.outerSections
    for(const p of [...outer.host.flatMap(h=>[h.start,h.end]),...outer.stem.map(h=>h.point)])
      expect(endpoints.some(q=>q.every((x,i)=>Math.abs(x-p[i])<1e-8))).toBe(true)
  }
})
it('replaces participating straight helices with complete right-angle miter paths at every depth and rotation',()=>{
  for(const corner_depth of [1,2]) for(const quarter_turns of [0,1,2,3]) for(const face_id of ['start','end']) {
    const input=fixture();input.params={...input.params,corner_depth,quarter_turns};input.second.face_id=face_id
    const before=JSON.stringify(input), root=endSidePreview(input)
    const paths=root.children.filter(m=>m.name==='join-miter-path')
    expect(paths).toHaveLength(corner_depth*8)
    for(const mesh of paths) {
      const [a,b,c]=mesh.userData.path
      expect(a[0]).toBeCloseTo(b[0]);expect(b[2]).toBeCloseTo(c[2])
      expect(a[2]).not.toBeCloseTo(b[2]);expect(b[0]).not.toBeCloseTo(c[0])
      expect(mesh.geometry.attributes.position.array.every(Number.isFinite)).toBe(true)
    }
    const used=new Set(paths.flatMap(m=>m.userData.helixIds))
    expect(root.children.filter(m=>m.name==='join-preview-cylinder').every(m=>!used.has(m.userData.helixIds[0]))).toBe(true)
    expect(JSON.stringify(input)).toBe(before)
  }
})
it('moves the miter attachment immediately with bp and rejects unavailable depth',()=>{
  const input=fixture(), a=endSidePreview(input).children[0].userData.path[1]
  input.params.attachment_bp+=10
  const b=endSidePreview(input).children[0].userData.path[1]
  expect(b[2]-a[2]).toBeCloseTo(3.2)
  input.params.corner_depth=3
  expect(()=>endSidePreview(input)).toThrow('depth')
})
it('rejects unequal host arms and inner stem assignments before drawing',()=>{
  const input=fixture()
  for(const pairs of [
    [{host_layer:0,stem_layer:0,side:-1},{host_layer:1,stem_layer:2,side:1}],
    [{host_layer:0,stem_layer:0,side:-1},{host_layer:0,stem_layer:1,side:1}],
  ]) {
    input.arrangement={id:'bad',pairs,short_host_layer:2}
    expect(()=>endSidePreview(input)).toThrow('outer arm')
  }
})
it('preserves the three outer sections and points all 48 end arrows along scaffold traversal',()=>{
  for(const end of ['start','end']) for(const turn of [0,1,2,3]) {
    const input=fixture();input.second.face_id=end;input.params.quarter_turns=turn
    const root=endSidePreview(input), paths=root.children.filter(m=>m.userData.path)
    const endpoints=paths.flatMap(m=>[m.userData.path[0],m.userData.path.at(-1)])
    const outer=root.userData.outerSections
    for(const p of [...outer.host.flatMap(h=>[h.start,h.end]),...outer.stem.map(h=>h.point)])
      expect(endpoints.some(q=>q.every((x,i)=>Math.abs(x-p[i])<1e-8))).toBe(true)
    const arrows=root.children.filter(m=>m.name==='join-scaffold-end-arrow')
    expect(arrows).toHaveLength(48)
    expect(arrows.filter(a=>a.userData.moving).every(a=>a.userData.end!==end)).toBe(true)
    for(const a of arrows.filter(a=>!a.userData.moving))
      expect(a.userData.direction[2]).toBe(a.userData.scaffoldDirection==='FORWARD'?1:-1)
  }
})

it('keeps every cylinder volume separate at both corner depths (including the miter regions)',async()=>{
  const {Vector3}=await import('three')
  for(const depth of [1,2]) {
    const input=fixture();input.params.corner_depth=depth
    // Native square spacing: tangency is allowed, penetration is not.
    for(const c of input.catalog) for(const a of c.display_frame.axes) {
      const offset=Number(c.cluster_id)
      for(const p of [a.start,a.end]) {p[0]=offset+(p[0]-offset)*.9;p[1]*=.9}
    }
    const root=endSidePreview(input)
    const meshes=root.children.filter(m=>m.userData.path)
    const solids=meshes.map(m=>{
      const points=m.userData.path.map(p=>new Vector3(...p)), dirs=points.slice(1).map((p,i)=>p.clone().sub(points[i]).normalize())
      return points.slice(1).map((end,i)=>({start:points[i],end,axis:dirs[i],
        n0:dirs[i].clone().add(dirs[Math.max(0,i-1)]).normalize(),
        n1:dirs[i].clone().add(dirs[Math.min(dirs.length-1,i+1)]).normalize()}))
    })
    const inside=(p,s)=>{
      const v=p.clone().sub(s.start)
      return v.dot(s.n0)>1e-5 && p.clone().sub(s.end).dot(s.n1)<-1e-5 && v.clone().addScaledVector(s.axis,-v.dot(s.axis)).length()<1.125-1e-5
    }
    for(let i=0;i<meshes.length;i++) {
      const attr=meshes[i].geometry.attributes.position
      const samples=Array.from({length:attr.count},(_,k)=>new Vector3().fromBufferAttribute(attr,k))
      for(const s of solids[i]) for(let k=0;k<=20;k++) samples.push(s.start.clone().lerp(s.end,k/20))
      for(let j=0;j<meshes.length;j++) if(i!==j)
        expect(samples.some(p=>solids[j].some(s=>inside(p,s))),`cylinder ${i} penetrates ${j} at depth ${depth}`).toBe(false)
    }
  }
})

it('does not infer scaffold arrows from a bare helix direction',()=>{
  const input=fixture();input.design.strands=[]
  expect(endSidePreview(input).children.filter(m=>m.name==='join-scaffold-end-arrow')).toHaveLength(0)
})

it.each([60,75,90,105,120])('uses solid cluster colors meeting at the %s° miter, with standard arrows',angle=>{
  const input=fixture();input.colorFor=()=>0x6bcb77
  input.params.intersection_angle_deg=angle
  const root=endSidePreview(input)
  for(const mesh of root.children.filter(m=>m.userData.path)) {
    for(const [i, material] of mesh.material.entries()) {
      if (i === mesh.userData.residualBand) {
        expect(material.color.getHex()).toBe(0x7141ad)
        expect(mesh.name).toBe('join-preview-cylinder')
        continue
      }
      expect(material.opacity).toBe(.28)
      expect(material.depthWrite).toBe(false)
      expect(material.vertexColors).toBe(false)
      expect(material.color.getHex()).toBe((mesh.userData.helixIds[i+1] ?? mesh.userData.helixIds.at(-1)).startsWith('30-')?0xef5350:0x58a6ff)
    }
    if(mesh.name==='join-miter-path') {
      const geometry=mesh.geometry, [blue,red]=geometry.groups
      expect(mesh.material.map(m=>m.color.getHex())).toEqual([0x58a6ff,0xef5350])
      const indices=group=>Array.from(geometry.index.array.slice(group.start,group.start+group.count))
      const shared=new Set(indices(blue).filter(i=>indices(red).includes(i)))
      expect(shared.size).toBeGreaterThan(2)
      const [a,b,c]=mesh.userData.path.map(p=>new Vector3(...p))
      const normal=b.clone().sub(a).normalize().add(c.clone().sub(b).normalize()).normalize()
      for(const i of shared) {
        const p=new Vector3().fromBufferAttribute(geometry.attributes.position,i)
        expect(p.sub(b).dot(normal)).toBeCloseTo(0,5)
      }
      expect(geometry.groups.slice(2).map(g=>g.materialIndex)).toEqual([0,1])
    }
  }
  const arrows=root.children.filter(m=>m.name==='join-scaffold-end-arrow')
  expect(new Set(arrows.map(a=>a.userData.scaffoldDirection)).size).toBe(2)
  for(const a of arrows) {
    expect(a.line.material.color.getHex()).toBe(C.axis)
    expect(a.cone.material.color.getHex()).toBe(C.axis)
  }
})

function honeycombFixture() {
  const centers=Array.from({length:16},(_,i)=>{const r=Math.floor(i/4),c=i%4;return [c*Math.sqrt(3)*1.125,-(3*r+(r+c)%2)*1.125]})
  const mean=centers.reduce((s,p)=>[s[0]+p[0]/16,s[1]+p[1]/16],[0,0])
  const catalog=[0,30].map((offset,i)=>({cluster_id:String(i),lattice_type:'HONEYCOMB',depth_step:.5,min_bp:0,max_bp:95,
    display_frame:{axis:[0,0,1],row:[0,-1,0],rise:.34,
      axes:centers.map(([x,y],j)=>({helix_id:`${i}-${j}`,start:[x,y-offset,0],end:[x,y-offset,32.3]}))},
    faces:[{id:'hc-0',normal:[0,1,0],center:[mean[0],1.125-offset,16.15]},
      {id:'end',normal:[0,0,1],center:[mean[0],mean[1]-offset,32.3]}]}))
  return {catalog,first:{cluster_id:'0',face_id:'hc-0'},second:{cluster_id:'1',face_id:'end'},
    params:{attachment_bp:48,quarter_turns:0,rotation_deg:180,corner_depth:.5,intersection_angle_deg:90},design:{helices:[],strands:[]}}
}

it('renders the four honeycomb half-depths without losing any outer cross-section',()=>{
 for(const depth of [.5,1,1.5,2]) {
  const input=honeycombFixture();input.params.corner_depth=depth
  const root=endSidePreview(input),paths=root.children.filter(m=>m.userData.path)
  expect(paths.filter(m=>m.name==='join-miter-path')).toHaveLength(8*depth)
  const ends=paths.flatMap(m=>[m.userData.path[0],m.userData.path.at(-1)])
  const outer=root.userData.outerSections
  for(const p of [...outer.host.flatMap(h=>[h.start,h.end]),...outer.stem.map(h=>h.point)])
    expect(ends.some(q=>q.every((x,i)=>Math.abs(x-p[i])<1e-7))).toBe(true)
  for(const m of paths.filter(m=>m.name==='join-miter-path')) {
    const [a,b,c]=m.userData.path
    expect(a[0]).toBeCloseTo(b[0]);expect(b[0]).toBeCloseTo(c[0])
    expect(m.geometry.attributes.position.array.every(Number.isFinite)).toBe(true)
  }
 }
})

it('keeps honeycomb layout invariant when the entire example rotates 30°, and rejects mismatched relative rolls',async()=>{
 const {Quaternion}=await import('three'),q=new Quaternion().setFromAxisAngle(new Vector3(0,0,1),Math.PI/6)
 const input=honeycombFixture(),before=endSidePreview(input).children.filter(m=>m.userData.path).map(m=>m.userData.path)
 const rotate=p=>new Vector3(...p).applyQuaternion(q).toArray()
 for(const c of input.catalog) {
   for(const key of ['row','axis']) c.display_frame[key]=rotate(c.display_frame[key])
   for(const a of c.display_frame.axes) {a.start=rotate(a.start);a.end=rotate(a.end)}
   for(const f of c.faces) {f.center=rotate(f.center);f.normal=rotate(f.normal)}
 }
 const after=endSidePreview(input).children.filter(m=>m.userData.path).map(m=>m.userData.path)
 expect(after).toHaveLength(before.length)
 after.forEach((path,i)=>path.forEach((p,j)=>p.forEach((v,k)=>expect(v).toBeCloseTo(rotate(before[i][j])[k]))))
 input.params.rotation_deg=30
 expect(()=>endSidePreview(input)).toThrow('width')
})

it('keeps rejected alignment in the selected pose as separate cylinders without false corner joins',()=>{
  const input=fixture()
  input.params={...input.params,rotation_deg:30,intersection_angle_deg:90}
  expect(()=>endSidePreview(input)).toThrow('width')
  const before=JSON.stringify(input)
  const rejected=endSidePreview({...input,rejectedAlignment:true})
  expect(rejected.userData.rejectedAlignment).toBe(true)
  const cylinders=rejected.children.filter(m=>m.name==='join-preview-cylinder')
  expect(cylinders).toHaveLength(32)
  expect(rejected.children.some(m=>m.name==='join-miter-path')).toBe(false)
  expect(cylinders.every(m=>m.userData.path.length===2)).toBe(true)
  expect(cylinders.every(m=>m.material.every(v=>v.color.getHex()===0xffb347))).toBe(true)
  expect(JSON.stringify(input)).toBe(before)
})

it('marks only the contacting through windows and the straight stem tips purple', () => {
  for (const angle of [60, 90, 120]) for (const depth of [1, 2]) {
    const input = fixture()
    input.params = {...input.params, intersection_angle_deg: angle, corner_depth: depth}
    const root = endSidePreview(input)
    const residual = root.children.filter(mesh => mesh.userData.residualBand >= 0)
    expect(residual.length).toBe(depth === 1 ? 12 : 0)
    for (const mesh of residual) {
      expect(mesh.material.filter(m => m.color.getHex() === 0x7141ad)).toHaveLength(1)
      expect(mesh.material[0].color.getHex()).not.toBe(0x7141ad)
    }
  }
})

it('keeps the discrete shift on the face and the lateral offset in the rotated frame', () => {
  const host = fixture().catalog[0]
  const point = joinPivot(host, host.faces[0], 50, 1, 90, -.75)
  expect(point.distanceTo(new Vector3(-4.125, 2.25, 16))).toBeLessThan(1e-10)
})

it('rotates the provisional stem around the fixed face pivot for either end', () => {
  for (const face_id of ['start', 'end']) {
    const input = fixture()
    input.second.face_id = face_id
    Object.assign(input.params, {intersection_angle_deg:60, azimuth_deg:30, lateralShift:1})
    const pose = endSidePose(input)
    expect(pose.v.x).toBeCloseTo(.75)
    expect(pose.v.y).toBeCloseTo(Math.sqrt(3)/4)
    expect(pose.v.z).toBeCloseTo(-.5)
    const pivot = pose.ss.reduce((sum, axis) => sum.add(axis[face_id]), new Vector3()).divideScalar(pose.ss.length)
    expect(pivot.distanceTo(new Vector3(-4.875, 2.25, 16))).toBeLessThan(1e-10)
  }
})
