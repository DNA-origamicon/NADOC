import {loadEMSettings} from './em_settings.js'
export function createTrajectoryEMControl(keyframe, design, patch) {
 const label=document.createElement('label');label.className='trajectory-em-option'
 label.style.cssText='display:flex;align-items:center;gap:4px;font-size:var(--text-xs)'
 const input=document.createElement('input');input.type='checkbox';input.dataset.role='trajectory-include-em'
 input.checked=!!keyframe.trajectory_include_em
 input.disabled=!(design?.nanoparticles?.length)
 label.title=input.title=input.disabled?'EM analysis requires nanoparticles in this model. Add nanoparticles to enable this option.':'Calculate EM for this trajectory using the current EM analysis settings. Preparation may take several minutes.'
 input.addEventListener('change',async()=>{
  const update={trajectory_include_em:input.checked,...(input.checked?{trajectory_em_settings:loadEMSettings()}:{})}
  Object.assign(keyframe,update);await patch(update)
 })
 label.append(input,document.createTextNode('Include EM analysis'))
 const status=document.createElement('small');status.dataset.trajectoryEmStatus=keyframe.id;status.setAttribute('role','status');status.style.cssText='display:block;color:var(--color-text-secondary);overflow-wrap:anywhere'
 const row=document.createElement('div');row.append(label,status);return row
}
