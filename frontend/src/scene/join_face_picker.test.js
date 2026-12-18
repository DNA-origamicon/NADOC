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

it('picks a native honeycomb 30° supporting face with the same catalog normals',async()=>{
  const {catalogPrismGeometry}=await import('./join_face_picker.js')
  const start=Array.from({length:12},(_,i)=>{const t=(i*30+15)*Math.PI/180;return [4*Math.cos(t),4*Math.sin(t),-5]})
  const hull={start,end:start.map(([x,y])=>[x,y,5])}
  const geometry=catalogPrismGeometry(hull)
  const normals=geometry.getAttribute('normal')
  const normal=new THREE.Vector3(Math.cos(Math.PI/6),Math.sin(Math.PI/6),0)
  expect(Array.from({length:normals.count},(_,i)=>new THREE.Vector3().fromBufferAttribute(normals,i).dot(normal)).some(d=>d>.999)).toBe(true)
  geometry.dispose()
  const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(45,1,.1,100)
  camera.position.copy(normal.clone().multiplyScalar(30));camera.up.set(0,0,1);camera.lookAt(0,0,0);camera.updateMatrixWorld()
  const canvas=document.createElement('canvas');canvas.getBoundingClientRect=()=>({left:0,top:0,width:600,height:600})
  const pick=vi.fn(),picker=createJoinFacePicker({scene,canvas,getCamera:()=>camera,
    getState:()=>({currentDesign:{cluster_transforms:[{id:'A'}]}}),onPick:pick})
  const entries=[{cluster_id:'A',eligible:true,selection_hull:hull,faces:[{id:'hc-1',kind:'side',normal:normal.toArray()}]}]
  picker.configure(entries,'side-face','A')
  expect(picker.hover({clientX:300,clientY:300})).toBe(true)
  expect(picker.pick({clientX:300,clientY:300})).toBe(true)
  expect(pick).toHaveBeenCalledWith('A','hc-1')
  picker.dispose();expect(scene.children).toHaveLength(0)
})

it('picks the side and station on a curved Brace host without a straight hull', async () => {
  const { braceCatalog } = await import('../ui/brace_styles.js')
  const surface = {
    sides: ['row-', 'column+', 'row+', 'column-'],
    stations: [0, 4, 8],
    sections: [-2, 0, 2].map((z) => [[-1,-1,z], [1,-1,z], [1,1,z], [-1,1,z]]),
  }
  const entries = braceCatalog([{ cluster_id: 'ring', eligible: false, brace_surface: surface }])
  const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100)
  camera.position.set(10,0,1)
  camera.lookAt(0,0,1)
  camera.updateMatrixWorld()
  const pick = vi.fn()
  const picker = createJoinFacePicker({
    scene: new THREE.Scene(), getCamera: () => camera, includePoint: true,
    getState: () => ({ currentDesign: { cluster_transforms: [{ id: 'ring' }] } }),
    canvas: { getBoundingClientRect: () => ({ left: 0, top: 0, width: 100, height: 100 }) },
    onPick: pick,
  })
  picker.configure(entries, 'side-face', 'ring')
  expect(picker.pick({clientX:50,clientY:50})).toBe(true)
  expect(pick).toHaveBeenCalledWith('ring', 'column+', expect.any(Array), 6)
  picker.dispose()
})
