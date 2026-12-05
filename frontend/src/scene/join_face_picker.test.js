import { expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { createJoinFacePicker } from './join_face_picker.js'

it('raycasts native hulls and restricts lateral/end selection with disposable highlights', () => {
  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(45,1,.1,100)
  camera.position.set(0,0,30); camera.lookAt(0,0,0); camera.updateMatrixWorld()
  const canvas = document.createElement('canvas'); canvas.getBoundingClientRect = () => ({left:0,top:0,width:600,height:600})
  const state = {currentDesign:{cluster_transforms:[{id:'A',helix_ids:['a','b','c','d']}]},currentHelixAxes:{}}
  for (const [id,x,y] of [['a',-1,-1],['b',1,-1],['c',-1,1],['d',1,1]]) state.currentHelixAxes[id] = {start:[x,y,-5],end:[x,y,5]}
  const entries = [{cluster_id:'A',eligible:true,faces:[{id:'end',kind:'end',normal:[0,0,1]},{id:'row-',kind:'side',normal:[0,-1,0]}]}]
  const pick = vi.fn(), picker = createJoinFacePicker({scene,canvas,getCamera:()=>camera,getState:()=>state,onPick:pick})
  picker.configure(entries,'side-cluster')
  const hull = scene.getObjectByName('join-face-selector').children[0]
  expect(hull.geometry.groups.every(g => hull.material[g.materialIndex].opacity === 0)).toBe(true)
  picker.hover({clientX:300,clientY:300})
  expect(hull.geometry.groups.every(g => hull.material[g.materialIndex].opacity === 0)).toBe(true)
  expect(picker.pick({clientX:300,clientY:300})).toBe(true)
  expect(pick).toHaveBeenLastCalledWith('A',undefined)
  picker.configure(entries,'side-face','A')
  expect(scene.getObjectByName('join-face-selector').children[0].geometry.groups.every(g => g.materialIndex !== 2)).toBe(true)
  expect(picker.pick({clientX:300,clientY:300})).toBe(false)
  picker.configure(entries,'end-face','A')
  expect(picker.hover({clientX:300,clientY:300})).toBe(true)
  expect(picker.pick({clientX:300,clientY:300})).toBe(true)
  expect(pick).toHaveBeenLastCalledWith('A','end')
  camera.position.set(0,-30,0); camera.up.set(0,0,1); camera.lookAt(0,0,0); camera.updateMatrixWorld()
  picker.configure(entries,'side-face','A')
  expect(picker.pick({clientX:300,clientY:300})).toBe(true)
  expect(pick).toHaveBeenLastCalledWith('A','row-')
  picker.dispose(); expect(scene.children).toHaveLength(0)
})
