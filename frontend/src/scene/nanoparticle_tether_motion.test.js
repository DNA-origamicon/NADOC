import { expect, it } from 'vitest'
import { Vector3, Quaternion } from 'three'
import { createNanoparticleTetherMotion } from './nanoparticle_tether_motion.js'

function model(count) {
  const bodies={host:{center:[0,0,0],radius:1,size:100},np:{center:[6,0,0],radius:2,size:80}}
  const edges=[],links=[]
  for(let i=0;i<count;i++) {
    const id=`link${i}`,y=i-1
    bodies[id]={center:[3,y,0],radius:1,size:2}
    edges.push({a:'host',b:id,pa:[0,y,0],pb:[2,y,0],contour:2},
      {a:id,b:'np',pa:[4,y,0],pb:[6,y,0],contour:2})
    links.push({id,origin:[3,y,0],overhangId:`oh${i}`})
  }
  return {bodies,edges,links,rods:[],driver:'np',fixed:'host'}
}
it.each([1,2,4])('moves %i rigid duplexes through two separate flexible joints and reverses',count=>{
  const m=model(count),motion=createNanoparticleTetherMotion(m)
  const result=motion.solve(new Vector3(6,1,0),new Quaternion())
  expect(result.position.y).toBeGreaterThan(.5)
  for(const link of result.links) expect(link.pose.pos[1]-link.origin[1]).toBeGreaterThan(.01)
  expect(motion.moves()).toHaveLength(count)
  const poses={host:{pos:[0,0,0],quat:[0,0,0,1]},np:{pos:result.position.toArray(),quat:result.rotation.toArray()},
    ...Object.fromEntries(result.links.map(l=>[l.id,l.pose]))}
  for(const e of m.edges) {
    const world=(p,id)=>new Vector3(...p).sub(new Vector3(...m.bodies[id].center))
      .applyQuaternion(new Quaternion(...poses[id].quat)).add(new Vector3(...poses[id].pos))
    expect(world(e.pa,e.a).distanceTo(world(e.pb,e.b))).toBeLessThanOrEqual(e.contour+.001)
  }
  expect(motion.solve(new Vector3(6,-1,0),new Quaternion()).position.y).toBeLessThan(-.5)
  motion.reset()
  const reset=motion.solve(new Vector3(6,0,0),new Quaternion())
  expect(reset.position.toArray()).toEqual([6,0,0])
  expect(reset.links.map(l=>l.pose.pos)).toEqual(m.links.map(l=>l.origin))
})

it('restores pre-existing stretched junctions exactly on Reset',()=>{
  const m=model(2)
  m.edges.forEach(e=>{e.contour=.1})
  const motion=createNanoparticleTetherMotion(m)
  motion.solve(new Vector3(6,1,0),new Quaternion())
  motion.reset()
  const restored=motion.solve(new Vector3(6,0,0),new Quaternion())
  expect(restored.position.toArray()).toEqual([6,0,0])
  expect(restored.links.map(l=>l.pose.pos)).toEqual(m.links.map(l=>l.origin))
})

it.each([1,2,4])('preserves rigid native roots and graft joints for %i attachments', count=>{
  const m=model(count)
  m.edges=[]
  for(let i=0;i<count;i++) {
    const id=`link${i}`,y=i-1
    m.edges.push(
      {a:'host',b:id,pa:[0,y,0],pb:[4,y,0],contour:4,rigid:true,tolerance_nm:1e-7},
      {a:'host',b:id,pa:[0,y,0],pb:[.2,y,0],contour:.2,rigid:true,tolerance_nm:1e-7},
      {a:'np',b:id,pa:[4,y,0],pb:[4,y,0],contour:0,rigid:true,tolerance_nm:1e-7})
  }
  const motion=createNanoparticleTetherMotion(m)
  motion.setEnabled(false)
  const result=motion.solve(new Vector3(6,.2,0),new Quaternion())
  expect(result.position.y).toBeGreaterThan(.001)
  const poses={host:{pos:[0,0,0],quat:[0,0,0,1]},np:{pos:result.position.toArray(),quat:result.rotation.toArray()},
    ...Object.fromEntries(result.links.map(l=>[l.id,l.pose]))}
  const world=(p,id)=>new Vector3(...p).sub(new Vector3(...m.bodies[id].center))
    .applyQuaternion(new Quaternion(...poses[id].quat)).add(new Vector3(...poses[id].pos))
  for(const e of m.edges)
    expect(Math.abs(world(e.pa,e.a).distanceTo(world(e.pb,e.b))-e.contour)).toBeLessThanOrEqual(1e-7)
})
