import {expect,it} from 'vitest'
import {updateJoinCompatibility} from './join_compatibility_display.js'
import {updateJoinHelp} from './join_solve_display.js'

it('keeps a rejection visible after solve progress ends, with visible helix labels',()=>{
  const panel=document.createElement('div')
  panel.innerHTML='<div class="join-panel-body"><p data-join-status></p></div>'
  const values={method:'end_to_side',faceStage:'review',compatibility:{state:'incompatible',kind:'direction',reason:'Scaffold would meet staple.',pairs:[{host:'id-a',stem:'id-b'}]},helixLabel:id=>id==='id-a'?'12':'24'}
  updateJoinCompatibility(panel,values)
  updateJoinHelp(panel,{arrangementSearch:{},status:'Scaffold would meet staple.'})
  const box=panel.querySelector('[data-join-compatibility]')
  expect(box.hidden).toBe(false)
  expect(box.textContent).toContain('Direction incompatible')
  expect(box.textContent).toContain('12 ↔ 24')
  expect(box.textContent).not.toContain('id-a')
  expect(panel.querySelector('.join-panel-body').firstElementChild).toBe(box)
  updateJoinCompatibility(panel,{...values,compatibility:{state:'checking',reason:'Current selection pending.',pairs:[]}})
  expect(box.textContent).not.toContain('12 ↔ 24')
  expect(box.dataset.state).toBe('checking')
  updateJoinCompatibility(panel,{...values,faceStage:'end-face'})
  expect(box.hidden).toBe(true)
})

it('distinguishes direction success, missing evidence and alignment rejection',()=>{
  const panel=document.createElement('div');panel.innerHTML='<p data-join-status></p>'
  for(const [state,kind,label] of [['compatible','direction','Direction compatible'],['unavailable','direction','Direction unavailable'],['incompatible','alignment','Attachment alignment incompatible']]) {
    updateJoinCompatibility(panel,{method:'end_to_side',faceStage:'review',compatibility:{state,kind,reason:'detail'}})
    expect(panel.querySelector('strong').textContent).toBe(label)
  }
  updateJoinCompatibility(panel,{method:'standard',faceStage:'review',compatibility:null})
  expect(panel.querySelector('[data-join-compatibility]').hidden).toBe(true)
})
