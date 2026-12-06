// @vitest-environment node
import { expect, it } from 'vitest'
import * as THREE from 'three'
import { miterCylinderGeometry, cornerIntersection } from './corner_cylinder_geometry.js'
import { cornerDuplexPairs, createCornerCylinders } from './corner_cylinders.js'

it.each([30,60,90,120])('welds a %s degree miter with finite vertices and only two open boundaries', angle => {
  const r=angle*Math.PI/180
  const geo=miterCylinderGeometry([[-5,0,0],[0,0,0],[5*Math.cos(r),5*Math.sin(r),0]],1)
  expect([...geo.attributes.position.array].every(Number.isFinite)).toBe(true)
  const edges=new Map(),idx=geo.index.array
  for(let i=0;i<idx.length;i+=3) for(const [a,b] of [[idx[i],idx[i+1]],[idx[i+1],idx[i+2]],[idx[i+2],idx[i]]]) {
    const key=[a,b].sort((x,y)=>x-y).join(':');edges.set(key,(edges.get(key)??0)+1)
  }
  expect([...edges.values()].filter(n=>n===1)).toHaveLength(48)
  expect([...edges.values()].every(n=>n<=2)).toBe(true)
  geo.dispose()
})
it('rejects skew, parallel and backward terminal intersections',()=>{
  const V=(...p)=>new THREE.Vector3(...p)
  expect(cornerIntersection(V(-1,0,0),V(1,0,0),V(0,1,0),V(0,-1,0)).length()).toBeCloseTo(0)
  expect(cornerIntersection(V(-1,0,0),V(1,0,0),V(0,1,2),V(0,-1,0))).toBeNull()
  expect(cornerIntersection(V(-1,0,0),V(-1,0,0),V(0,1,0),V(0,-1,0))).toBeNull()
})
it('keeps the surviving arm material when the first arm has zero length',()=>{
  const geometry=miterCylinderGeometry([[0,0,0],[0,0,0],[0,5,0]],1,[],true)
  expect(geometry.groups.map(g=>g.materialIndex)).toEqual([1,1,1])
  expect(geometry.groups.reduce((n,g)=>n+g.count,0)).toBe(geometry.index.count)
  expect([...geometry.attributes.position.array].every(Number.isFinite)).toBe(true)
  geometry.dispose()
})
const links=['FORWARD','REVERSE'].map((direction,i)=>({id:`operation:seam:${i}`,three_prime_helix_id:'a',three_prime_bp:9,
  three_prime_direction:direction,five_prime_helix_id:'b',five_prime_bp:0,five_prime_direction:direction}))
it('requires both explicit duplex rails and never treats an ordinary ligation as a corner',()=>{
  expect(cornerDuplexPairs({forced_ligations:links})).toHaveLength(1)
  expect(cornerDuplexPairs({forced_ligations:links.slice(0,1)})).toHaveLength(0)
  expect(cornerDuplexPairs({forced_ligations:links.map(l=>({...l,id:'ordinary'}))})).toHaveLength(0)
})
it('switches joined surfaces with cylinder representation and visibility, following live axes',()=>{
  const root=new THREE.Group(),a=new THREE.Mesh(new THREE.CylinderGeometry(1,1,4)),b=a.clone()
  a.position.set(-3,0,0);a.rotation.z=-Math.PI/2
  b.position.set(0,3,0)
  const axes=[{helixId:'a',segments:[{mesh:a,bp_lo:0,bp_hi:9,adjLen:4}]},{helixId:'b',segments:[{mesh:b,bp_lo:0,bp_hi:9,adjLen:4}]}]
  let rep='full',visible=true
  const display=createCornerCylinders({root,axes,design:{forced_ligations:links},columnRep:()=>rep,colorFor:()=>0x29b6f6,visible:()=>visible})
  const mesh=display.entries[0].mesh
  expect(mesh.material.opacity).toBe(0)
  rep='cylinders';display.refresh()
  expect(mesh.material.opacity).toBe(1)
  expect(mesh.userData.cornerPath[1]).toEqual(expect.arrayContaining([0]))
  visible=false;display.refresh();expect(mesh.material.opacity).toBe(0)
})
