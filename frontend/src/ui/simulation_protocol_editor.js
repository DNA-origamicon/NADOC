import '../styles/simulation_protocol_editor.css'
import { el } from './primitives/dom.js'
import { createButton } from './primitives/button.js'
import { createModal } from './primitives/modal.js'
import { defaultSegment, protocolError, protocolPoints, protocolSteps, protocolPieces, segmentValue } from './simulation_protocol_model.js'

/** Transactional popup: edits stay local until Apply; Cancel never mutates a job. */
export function openProtocolEditor({ protocol, channel = 'torque', unit = 'pN·nm', readOnly = false, onApply, onClose, note = '', saved = true }) {
  let draft = JSON.parse(JSON.stringify(protocol)), modal, observer
  if (!readOnly && draft.enabled == null) draft.enabled = !saved
  const opener = document.activeElement
  const rows = el('div', {className:'protocol-editor__rows'})
  const chart = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  chart.setAttribute('viewBox', '0 0 760 200')
  chart.setAttribute('role', 'img')
  chart.setAttribute('aria-label', `${channel === 'temperature' ? 'Temperature' : 'Loading'} protocol preview`)
  const status = el('p', {attrs:{role:'status'}})
  const duration = el('p', {className:'protocol-editor__duration'})
  const apply = createButton({label:'Save protocol',variant:'primary',onClick:()=>{
    if (protocolError(draft,channel)) return
    onApply?.(JSON.parse(JSON.stringify(draft)));modal.close()
  }})
  function preview() {
    const error = protocolError(draft,channel)
    status.textContent = error || note
    status.className = error ? 'protocol-editor__error' : 'protocol-editor__note'
    apply.disabled = !!error
    duration.textContent = `${draft.segments.length} segments · ${protocolSteps(draft).toLocaleString()} simulation steps · ${error ? '—' : protocolPieces(draft).length} native stages`
    chart.replaceChildren()
    if (error) return
    const pts=protocolPoints(draft), maxX=protocolSteps(draft), ys=pts.map(p=>p[1]), minY=Math.min(...ys), maxY=Math.max(...ys)
    const yspan=maxY-minY||1, x=v=>50+690*v/maxX, y=v=>160-130*(v-minY)/yspan
    const svg=(tag,attrs,text)=>{const n=document.createElementNS(chart.namespaceURI,tag);for(const[k,v]of Object.entries(attrs))n.setAttribute(k,v);if(text!=null)n.textContent=text;chart.append(n);return n}
    svg('path',{d:'M50 20V160H740',fill:'none',stroke:'currentColor',opacity:'.4'})
    svg('polyline',{points:pts.map(([a,b])=>`${x(a)},${y(b)}`).join(' '),fill:'none',stroke:'var(--color-accent, #58a6ff)','stroke-width':2})
    for(const [v,py] of [[maxY,30],[minY,160]])svg('text',{x:2,y:py,fill:'currentColor','font-size':11},Number(v.toPrecision(4)))
    svg('text',{x:50,y:190,fill:'currentColor','font-size':12},unit)
    svg('text',{x:740,y:190,fill:'currentColor','font-size':12,'text-anchor':'end'},`${maxX.toLocaleString()} steps`)
  }
  const enabled=el('input',{className:'checkbox',attrs:{type:'checkbox','aria-label':'Use protocol for simulation'}})
  enabled.checked=!!draft.enabled;enabled.disabled=readOnly
  enabled.addEventListener('change',()=>{draft.enabled=enabled.checked;preview()})
  const interval=el('input',{className:'input input--sm',attrs:{type:'number',min:1,step:1,value:draft.update_steps??100000,'aria-label':'Maximum update interval (steps)'}})
  interval.disabled=readOnly
  interval.addEventListener('input',()=>{draft.update_steps=interval.value===''?NaN:Number(interval.value);preview()})
  const execution=el('div',{className:'protocol-editor__execution',children:[el('label',{children:[enabled,el('span',{text:'Use protocol for simulation'})]}),
    el('label',{children:[el('span',{text:'Maximum update interval (steps)'}),interval]}),
    el('p',{className:'protocol-editor__note',text:'Preview shows executed stages. Holds and linear loading ramps are exact. Sine loads use at least 32 linear intervals per cycle; temperature ramps use constant-temperature steps including both endpoints. Coordinates and velocities continue between stages; thermostat state restarts. Reduce the interval and compare results to assess discretization error.'})]})
  function render() {
    rows.replaceChildren(...draft.segments.map((row,index)=>{
      const kind=el('select',{className:'select select--sm',attrs:{'aria-label':`Segment ${index+1} pattern`},children:
        [['hold','Hold'],['ramp','Linear ramp'],...(channel==='temperature'?[]:[['sine','Sinusoidal']])].map(([value,text])=>el('option',{text,attrs:{value}}))})
      kind.value=row.kind;kind.disabled=readOnly
      kind.addEventListener('change',()=>{draft.segments[index]=defaultSegment(kind.value,segmentValue(row,1),row.steps);render()})
      const fields=row.kind==='hold'?[['value',`Value (${unit})`]]:row.kind==='ramp'?[['from',`From (${unit})`],['to',`To (${unit})`]]:[['offset',`Mean (${unit})`],['amplitude',`Amplitude (${unit})`],['cycles','Cycles']]
      fields.push(['steps','Duration (steps)'])
      const inputs=fields.map(([key,label])=>{
        const input=el('input',{className:'input input--sm',attrs:{type:'number',step:key==='steps'?1:'any',value:row[key],'aria-label':`Segment ${index+1} ${label}`}})
        input.disabled=readOnly
        input.addEventListener('input',()=>{row[key]=input.value===''?NaN:Number(input.value);preview()})
        return el('label',{children:[el('span',{text:label}),input]})
      })
      const move=delta=>{const j=index+delta;[draft.segments[index],draft.segments[j]]=[draft.segments[j],draft.segments[index]];render()}
      const up=createButton({label:'↑',size:'sm',onClick:()=>move(-1)}),down=createButton({label:'↓',size:'sm',onClick:()=>move(1)}),remove=createButton({label:'Remove',size:'sm',onClick:()=>{draft.segments.splice(index,1);render()}})
      up.setAttribute('aria-label',`Move segment ${index+1} up`);down.setAttribute('aria-label',`Move segment ${index+1} down`)
      up.disabled=readOnly||index===0;down.disabled=readOnly||index===draft.segments.length-1;remove.disabled=readOnly||draft.segments.length===1
      return el('fieldset',{className:'protocol-editor__segment',children:[el('legend',{text:`Segment ${index+1}`}),kind,...inputs,el('div',{className:'protocol-editor__actions',children:[up,down,remove]})]})
    }))
    preview()
  }
  const add=createButton({label:'Add segment',size:'sm',onClick:()=>{if(draft.segments.length>=101)return;const last=draft.segments.at(-1);draft.segments.push(defaultSegment('hold',segmentValue(last,1),last.steps));render()}})
  add.disabled=readOnly
  modal=createModal({title:channel==='temperature'?'Temperature protocol':'Loading protocol',size:'xl',className:'protocol-editor',
    body:el('div',{children:[el('p',{text:readOnly?(saved?(draft.enabled?'Recorded simulation protocol (read-only).':'Saved draft (read-only). This draft was not executed by the job.'):'Preview of recorded settings. No protocol was saved.'):'Enable to use this schedule instead of the single target or regular temperature series. Save job settings, then use Run when ready.'}),execution,chart,duration,rows,...(readOnly?[]:[add]),status]}),
    actions:readOnly?[createButton({label:'Close',onClick:()=>modal.close()})]:[createButton({label:'Cancel',onClick:()=>modal.close()}),apply],
    onClose:()=>{observer?.disconnect();onClose?.();if(opener?.isConnected)opener.focus()},
  })
  // Only the top popup handles Escape when opened from the simulation wizard.
  modal.overlay.addEventListener('keydown',event=>{if(event.key==='Escape'){event.stopPropagation();modal.close()}})
  render();modal.open();modal.root.querySelector('button')?.focus()
  if (opener?.isConnected && opener !== document.body) {
    observer = new MutationObserver(() => { if (!opener.isConnected) modal.close() })
    observer.observe(document.body, {childList:true,subtree:true})
  }
  return modal
}
