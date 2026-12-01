// @vitest-environment jsdom
import {it,expect,vi} from 'vitest'
import {createTrajectoryEMControl} from './trajectory_em_control.js'
it('disables EM without nanoparticles and explains on both label and checkbox',()=>{
 const row=createTrajectoryEMControl({id:'k'}, {nanoparticles:[]},vi.fn())
 expect(row.querySelector('input').disabled).toBe(true)
 expect(row.querySelector('label').title).toMatch(/requires nanoparticles/)
 expect(row.querySelector('input').title).toMatch(/requires nanoparticles/)
})
it('persists inclusion and the current optical settings, with no calculation on toggle',async()=>{
 localStorage.setItem('nadoc.em.settings.v1',JSON.stringify({wavelength:520,mode:'volume'}))
 const keyframe={id:'k'},patch=vi.fn(),row=createTrajectoryEMControl(keyframe,{nanoparticles:[{id:'gold'}]},patch)
 const input=row.querySelector('input');input.checked=true;input.dispatchEvent(new Event('change'))
 await Promise.resolve()
 expect(patch).toHaveBeenCalledWith(expect.objectContaining({trajectory_include_em:true,trajectory_em_settings:expect.objectContaining({wavelength:520})}))
 input.checked=false;input.dispatchEvent(new Event('change'));await Promise.resolve();expect(patch).toHaveBeenLastCalledWith({trajectory_include_em:false})
 localStorage.clear()
})
