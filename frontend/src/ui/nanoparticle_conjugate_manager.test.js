// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
vi.mock('three', async original => ({...await original(), WebGLRenderer:class {
  setPixelRatio() {} setSize() {} render() {} dispose() {}
}}))
vi.mock('three/addons/controls/OrbitControls.js',()=>({OrbitControls:class {
  target={set(){}};update(){}dispose(){}
}}))
vi.mock('../api/overhang_endpoints.js',()=>({generateRandomSequence:vi.fn(async n=>'A'.repeat(n))}))
import { generateRandomSequence } from '../api/overhang_endpoints.js'
import { initNanoparticleConjugateManager } from './nanoparticle_conjugate_manager.js'
import { createMockStore } from '../test-helpers/mock_store.js'
let manager
const click=id=>document.querySelector(id).click()
afterEach(()=>{manager?.close();document.body.innerHTML='';vi.restoreAllMocks();vi.unstubAllGlobals()})
async function setup() {
  vi.stubGlobal('requestAnimationFrame',()=>1);vi.stubGlobal('cancelAnimationFrame',()=>{})
  const target={id:'oh',label:'OH1',sequence:null,sub_domains:[{length_bp:10}]}
  const design={id:'d',overhangs:[target],nanoparticles:[{id:'np',kind:'gold_nanosphere',diameter_nm:30}]}
  const api={getNanoparticleConjugation:vi.fn(async()=>({conjugations:[]})),
    estimateNanoparticleConjugation:vi.fn(async()=>({estimated_capacity:283,surface_area_nm2:2827})),
    patchOverhang:vi.fn(async(_id,patch)=>{Object.assign(target,patch);return {design}}),
    putNanoparticleConjugation:vi.fn(async()=>({strand_ids:['dna']})),
    attachNanoparticleToOverhang:vi.fn(async()=>({design}))}
  manager=initNanoparticleConjugateManager({api,store:createMockStore({currentDesign:design})})
  await manager.open('np');return {api,target}
}
it('keeps the unsequenced target through Generate/Create/Apply and binds exactly one handle',async()=>{
  const {api,target}=await setup()
  click('.ohc-list-row')
  expect(document.querySelector('#np-conj-length').value).toBe('10')
  click('#np-conj-generate')
  await vi.waitFor(()=>expect(document.querySelector('#np-conj-sequence').value).toBe('A'.repeat(10)))
  expect(document.querySelector('.ohc-list-row').classList.contains('is-selected')).toBe(true)
  click('#np-conj-create-handle');click('#np-conj-apply')
  await vi.waitFor(()=>expect(api.attachNanoparticleToOverhang).toHaveBeenCalledWith('np','oh',{strand_id:'dna'}))
  expect(target.sequence).toBe('T'.repeat(10))
  expect(api.putNanoparticleConjugation).toHaveBeenCalledWith('np',expect.objectContaining({count:1,sequence:'A'.repeat(10)}))
  expect(manager.isOpen()).toBe(false)
})
it('ignores generated responses after the user deselects the overhang',async()=>{
  await setup();let resolve
  vi.mocked(generateRandomSequence).mockImplementationOnce(()=>new Promise(r=>{resolve=r}))
  click('.ohc-list-row');click('#np-conj-generate');click('.ohc-list-row')
  resolve('A'.repeat(10));await Promise.resolve();await Promise.resolve()
  expect(document.querySelector('#np-conj-sequence').value).toBe('')
  expect(document.querySelector('#np-conj-apply').disabled).toBe(true)
})
