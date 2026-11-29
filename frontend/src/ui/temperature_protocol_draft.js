import { el } from './primitives/dom.js'
import { createButton } from './primitives/button.js'
import { openProtocolEditor } from './simulation_protocol_editor.js'
import { protocolSteps } from './simulation_protocol_model.js'

export function temperatureDraft(config) {
  if (config.protocol_draft) return config.protocol_draft
  const {start_c, end_c, step_c, block_steps} = config
  const count = Math.ceil(Math.abs(end_c-start_c)/step_c-1e-10)+1
  if (!Number.isFinite(count) || count < 1 || count > 101) return {version:1,channel:'temperature',segments:[{kind:'hold',value:25,steps:100000}]}
  return {version:1,channel:'temperature',segments:Array.from({length:count},(_,i)=>({kind:'hold',steps:block_steps,
    value:start_c+Math.sign(end_c-start_c)*Math.min(i*step_c,Math.abs(end_c-start_c))}))}
}

export function temperatureProtocolControl(config, onChange, {readOnly=false}={}) {
  let modal = null
  const button=createButton({label:'Protocol editor',size:'sm',onClick:()=>{
    modal?.close()
    modal=openProtocolEditor({protocol:temperatureDraft(config),channel:'temperature',unit:'°C',readOnly,saved:!!config.protocol_draft,
      onApply:protocol=>onChange?.({...config,protocol_draft:protocol}),onClose:()=>{modal=null},
      note:readOnly?'':'Save changes in the simulation wizard to store this protocol on the job.',
    })
  }})
  button.dataset.protocolEditor='temperature'
  const summary=config.protocol_draft
    ? `${config.protocol_draft.segments.length} segments · ${protocolSteps(config.protocol_draft).toLocaleString()} steps. ${config.protocol_draft.enabled ? 'Used by this simulation.' : 'Inactive draft.'}`
    : 'Define a temperature schedule for this simulation.'
  return el('div',{className:'temperature-protocol-draft',children:[button,el('p',{className:'protocol-editor__note',text:summary})]})
}
