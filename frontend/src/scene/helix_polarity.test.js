// @vitest-environment node
import { expect, it } from 'vitest'
import * as THREE from 'three'
import { scaffoldPolarityLookup } from './helix_polarity.js'
import { buildHelixObjects } from './helix_renderer.js'

it('uses recorded scaffold traversal, detects mixed/unknown, and ignores staples', () => {
  const lookup = scaffoldPolarityLookup({ helices: [{ id: 'h', direction: 'REVERSE' }, { id: 'r', direction: 'REVERSE' }],
    strands: [{ strand_type: 'staple', domains: [{helix_id:'r',start_bp:0,end_bp:5,direction:'FORWARD'}] },
      { strand_type: 'scaffold', domains: [{helix_id:'h',start_bp:0,end_bp:4,direction:'FORWARD'},
        {helix_id:'h',start_bp:9,end_bp:5,direction:'REVERSE'}] }] })
  expect(lookup('h',0,4)).toBe('FORWARD')
  expect(lookup('h',5,9)).toBe('REVERSE')
  expect(lookup('h',0,9)).toBe('unknown')
  expect(lookup('h',10,11)).toBe('unknown')
  expect(lookup('r')).toBe('REVERSE')
  expect(lookup('missing')).toBe('unknown')
})

it('temporarily shows curved cylinders without recoloring and restores authored overrides', () => {
  const h = {id:'h',bp_start:0,length_bp:8,direction:'REVERSE',axis_start:{x:0,y:0,z:0},axis_end:{x:0,y:0,z:2.672}}
  const points=Array.from({length:8},(_,bp)=>[bp*bp*.02,0,bp*.334])
  const design={helices:[h],strands:[{id:'s',strand_type:'staple',domains:[{helix_id:'h',start_bp:0,end_bp:7,direction:'FORWARD'}]}]}
  const geometry=points.map((p,bp)=>({helix_id:'h',bp_index:bp,direction:'FORWARD',strand_id:'s',strand_type:'staple',domain_index:0,copy_k:0,
    placement_source:'native-full-o5-v1',backbone_position:p,base_position:p,slab_position:p,slab_quaternion:[0,0,0,1],base_normal:[1,0,0],axis_tangent:[0,0,1]}))
  const ctrl=buildHelixObjects(geometry,design,new THREE.Scene(),{},[],{h:{start:points[0],end:points.at(-1),samples:points}})
  ctrl.applyColoring('strand',design,{s:0x123456})
  ctrl.applyRepOverrides(new Map([['h:0','cylinders']]))
  ctrl.applyColoring('overhang-only',design,{s:0x123456})
  ctrl.setTemporaryCylinderHelices(['h'])
  expect(ctrl.columnRepAt('h',4)).toBe('cylinders')
  const tube=ctrl.root.getObjectByName('curvedCylGroup').children[0]
  expect(tube.material.color.getHex()).toBe(0xbbbbbb)
  ctrl.applyColoring('strand',design,{s:0x123456})
  ctrl.setTemporaryCylinderHelices([])
  expect(ctrl.columnRepAt('h',4)).toBe('full')
  expect(ctrl.columnRepAt('h',0)).toBe('cylinders')
  expect(tube.material.color.getHex()).toBe(0x123456)
  expect(ctrl.cylinderColorForHelix('h')).toBe(0x123456)
})
