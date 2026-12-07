import { expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { createAssemblyNanoparticles } from './assembly_nanoparticles.js'
import { nanoparticleSurfaceConnector } from './nanoparticle_display.js'
import { _createSharedInstancingRenderer } from './assembly_renderer_shared.js'

const pose = (x=0,y=0,z=0) => new THREE.Matrix4().makeTranslation(x,y,z).transpose().toArray()
const particle = { id:'gold', kind:'gold_nanosphere', visible:true, diameter_nm:10, pose:{values:pose(20,0,0)} }
const design = {helices:[],strands:[],crossovers:[],nanoparticles:[particle]}
const matrix = values => new THREE.Matrix4().fromArray(values).transpose()
it('composes source-local particles with rotated placements and preserves source records',()=>{
  const source=structuredClone(design), parent=new THREE.Group()
  const transform=new THREE.Matrix4().makeRotationZ(Math.PI/2).setPosition(3,4,5)
  const display=createAssemblyNanoparticles(parent,source,[],[{id:'a',transform:{values:transform.clone().transpose().toArray()}}],matrix)
  parent.updateMatrixWorld(true)
  const mesh=parent.getObjectByName('gold-nanosphere:gold')
  expect(mesh.getWorldPosition(new THREE.Vector3()).distanceTo(new THREE.Vector3(3,24,5))).toBeLessThan(1e-6)
  expect(display.localBox.min.x).toBeCloseTo(15)
  display.setTransform('a',new THREE.Matrix4().makeTranslation(5,0,0));parent.updateMatrixWorld(true)
  expect(mesh.getWorldPosition(new THREE.Vector3()).x).toBe(25)
  display.setVisible('a',false);expect(mesh.parent.visible).toBe(false)
  expect(source).toEqual(design)
  const disposed=vi.spyOn(mesh.geometry,'dispose');display.dispose()
  expect(disposed).toHaveBeenCalledOnce();expect(parent.children).toHaveLength(0)
})
it('uses the native attached backbone endpoint for the surface connector',()=>{
  const result=nanoparticleSurfaceConnector(particle,{attach_end:'5p',spacer_nm:1},{site_local:[1,0,0],strand_id:'s'},[
    {strand_id:'s',is_five_prime:true,backbone_position:[29,2,1]},
  ])
  expect(result.sulfur.toArray()).toEqual([25,0,0]);expect(result.dna.toArray()).toEqual([29,2,1])
})
it('renders gold and quantum dots, respecting source visibility',()=>{
  const parent=new THREE.Group(), d={...design,nanoparticles:[particle,{...particle,id:'hidden',visible:false},
    {...particle,id:'qd',kind:'quantum_dot',quantum_dot:{display_color:'#ff0000'}}]}
  const display=createAssemblyNanoparticles(parent,d,[],[{id:'a',transform:{values:pose()}}],matrix)
  expect(parent.getObjectByName('gold-nanosphere:hidden')).toBeUndefined()
  expect(parent.getObjectByName('quantum-dot:qd').material.color.getHexString()).toBe('ff0000')
  display.dispose()
})
it('keeps repeated particles in source reuse, representation, visibility, bounds and live motion',async()=>{
  let assembly={instances:['a','b'].map((id,i)=>({id,source:{type:'file',path:'part.nadoc'},geometrySourceKey:'f:/part.nadoc:1:',visible:true,representation:'full',transform:{values:pose(i*50)}}))}
  const scene=new THREE.Scene(), data={design,nucleotides:[],helix_axes:{}}
  const api={getAssemblyGeometry:vi.fn(async()=>({instances:{a:data,b:data}})),getInstanceGeometry:vi.fn(async()=>data),getInstanceProteinGeometry:vi.fn(async()=>({atoms:[]}))}
  const store={getState:()=>({currentAssembly:assembly}),subscribe:vi.fn()}
  const renderer=_createSharedInstancingRenderer({scene,store,api})
  await renderer.rebuild(assembly)
  const particles=()=>{const list=[];scene.traverse(o=>{if(o.userData.nanoparticleId)list.push(o)});return list}
  expect(particles()).toHaveLength(2)
  const first=particles()[0]
  expect([...renderer._sourcesForTest().values()][0].instBoundingBox.max.x).toBeGreaterThanOrEqual(25)
  renderer.setLiveTransform('a',new THREE.Matrix4().makeTranslation(8,0,0));scene.updateMatrixWorld(true)
  expect(first.getWorldPosition(new THREE.Vector3()).x).toBe(28)
  renderer.applyGroupVisibilityOverlay(new Set(['a']));expect(first.parent.visible).toBe(false)
  assembly={instances:assembly.instances.map(i=>({...i,representation:'cylinders'}))};await renderer.rebuild(assembly)
  expect(particles()[0]).toBe(first)
  renderer.applyGroupVisibilityOverlay(new Set());expect(first.parent.visible).toBe(true)
  renderer.setVisible(false);expect([...renderer._sourcesForTest().values()][0].group.visible).toBe(false)
  renderer.setVisible(true);renderer.dispose();expect(particles()).toHaveLength(0)
})
it('renders and disposes particles in the per-instance assembly renderer',async()=>{
  const {createAssemblyRenderer}=await import('./assembly_renderer.js')
  let assembly={instances:[{id:'a',source:{type:'file',path:'part.nadoc'},visible:true,representation:'cylinders',transform:{values:pose(7)}}]}
  const scene=new THREE.Scene(), data={design,nucleotides:[],helix_axes:{}}
  const store={getState:()=>({currentAssembly:assembly}),subscribe:vi.fn()}
  const api={getInstanceGeometry:vi.fn(async()=>data),getInstanceDesign:vi.fn(async()=>design),getInstanceProteinGeometry:vi.fn(async()=>({atoms:[]}))}
  const renderer=createAssemblyRenderer({scene,store,api,useShared:false})
  await renderer.rebuild(assembly);scene.updateMatrixWorld(true)
  const mesh=scene.getObjectByName('gold-nanosphere:gold')
  expect(mesh.getWorldPosition(new THREE.Vector3()).x).toBe(27)
  assembly={instances:assembly.instances.map(i=>({...i,transform:{values:pose(11)}}))}
  await renderer.rebuild(assembly);scene.updateMatrixWorld(true)
  expect(mesh.getWorldPosition(new THREE.Vector3()).x).toBe(31)
  const disposed=vi.spyOn(mesh.geometry,'dispose');renderer.dispose()
  expect(disposed).toHaveBeenCalledOnce();expect(scene.getObjectByName('gold-nanosphere:gold')).toBeUndefined()
})
