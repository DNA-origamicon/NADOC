/** Protocol annotations are display-only and use the metric's recorded schedule. */
import { el } from './primitives/dom.js'
import { protocolPieces } from './simulation_protocol_model.js'
import '../styles/torque_protocol_plot.css'

const colors=['#b7a5ff','#74d9a1','#f2be75','#ee95bd','#86baf6','#cbd676']
const num=v=>Number(v).toLocaleString(undefined,{maximumFractionDigits:3})
const finite=v=>typeof v==='number' && Number.isFinite(v)
const traces={applied:['applied_torque_pn_nm','#5cc8e6'],reaction:['clamp_reaction_pn_nm','#e8ae68']}
export function protocolSegments(result) {
  if (!result.protocol?.enabled) return []
  let start=0
  return result.protocol.segments.map((row,index)=>{
    const end=start+row.steps, unit=result.protocol.channel==='rotation'?'°':'pN·nm'
    const description=row.kind==='hold'?`Hold ${num(row.value)} ${unit}`:row.kind==='ramp'?`Ramp ${num(row.from)} → ${num(row.to)} ${unit}`
      :`Sine ${num(row.offset)} ± ${num(row.amplitude)} ${unit}, ${num(row.cycles)} cycles`
    const samples=result.rows.filter(r=>Number.isInteger(r.protocol_segment)?r.protocol_segment===index
      :r.step>=start && (r.step<end || index===result.protocol.segments.length-1 && r.step===end))
    const segment={index,start,end,label:`S${index+1}`,description,kind:row.kind,color:colors[index%colors.length],samples}
    start=end
    return segment
  })
}
export function annotatedTorqueRows(result) {
  const segments=protocolSegments(result)
  if (!segments.length) return result.rows
  const owner=new Map()
  for(const segment of segments)for(const row of segment.samples)owner.set(row,segment)
  return result.rows.map(row=>{
    const segment=owner.get(row)
    return {...row,protocol_label:segment?.label??'',protocol_kind:segment?.kind??'',
      protocol_start_step:segment?.start??'',protocol_end_step:segment?.end??'',
      command_unit:result.protocol.channel==='rotation'?'deg':'pN nm'}
  })
}
/** Piecewise native commands, clipped to the measured time range (no future run implied). */
export function commandPoints(result, from, to) {
  if (!result.protocol?.enabled || !finite(from) || !finite(to)) return []
  if (from===to) return result.rows.filter(r=>r.step===from&&finite(r.command)).slice(-1).map(r=>[r.step,r.command])
  const pieces=result.protocol_stages || protocolPieces(result.protocol)
  return pieces.flatMap(p=>{
    const a=Math.max(from,p.start_step),b=Math.min(to,p.start_step+p.steps)
    if (a>=b) return []
    const value=t=>p.start+(p.end-p.start)*(t-p.start_step)/p.steps
    return [[a,value(a)],[b,value(b)]]
  })
}

export function createTorqueProtocolPlot(result, state={}) {
  const segments=protocolSegments(result), hasProtocol=segments.length>0
  const relative=!!result.fixture.clamp_particles && result.rows.some(r=>finite(r.twist_deg))
  const angle=relative?'twist_deg':'drive_rotation_deg', angleLabel=relative?'Relative twist (°)':'Drive rotation (°)'
  const choose=(label,entries,value,change)=>{
    const input=el('select',{attrs:{'aria-label':label},children:Object.entries(entries).map(([value,text])=>el('option',{attrs:{value},text}))})
    input.value=value;input.addEventListener('change',()=>{change(input.value);paint()})
    return el('label',{children:[el('span',{text:label}),input]})
  }
  state.axis??=hasProtocol?'step':angle
  state.trace??=result.fixture.clamp_particles?'both':'applied'
  state.boundaries??=true;state.labels??=true;state.command??=true
  const canvas=el('canvas',{attrs:{width:760,height:340,role:'img','aria-label':'Torque response with protocol annotations'}})
  const note=el('p',{className:'torque-protocol-note'})
  const toggle=(label,key)=>{
    const input=el('input',{className:'checkbox',attrs:{type:'checkbox','aria-label':label}})
    input.checked=state[key];input.addEventListener('change',()=>{state[key]=input.checked;paint()})
    return el('label',{children:[input,el('span',{text:label})]})
  }
  const controls=el('div',{className:'torque-protocol-controls',children:[
    choose('Horizontal axis',{step:'Simulation step',[angle]:angleLabel},state.axis,value=>{state.axis=value}),
    choose('Torque traces',result.fixture.clamp_particles?{both:'Applied and reaction',applied:'Applied torque',reaction:'Clamp reaction'}:{applied:'Applied torque'},state.trace,value=>{state.trace=value}),
  ]})
  const options=el('details',{attrs:{open:true},children:[el('summary',{text:'Protocol annotations'}),
    ...(hasProtocol?[el('div',{className:'torque-protocol-toggles',children:[toggle('Segment boundaries','boundaries'),toggle('Segment labels','labels'),toggle('Command timeline','command')]})]
      :[el('p',{text:'No executed protocol was recorded for these metrics. Saved inactive drafts are not annotations.'})]),
  ]})
  const key=el('details',{children:[el('summary',{text:'Protocol segment key'}),el('table',{children:[
    el('thead',{children:[el('tr',{children:['Segment','Steps','Command','Measured samples'].map(text=>el('th',{text}))})]}),
    el('tbody',{children:segments.map(s=>el('tr',{children:[el('td',{text:s.label,attrs:{style:`color:${s.color}`}}),el('td',{text:`${num(s.start)}–${num(s.end)}`}),el('td',{text:s.description}),el('td',{text:s.samples.length?String(s.samples.length):'Not sampled'})]}))}),
  ]})]})
  const root=el('div',{className:'torque-protocol-plot',children:[controls,options,canvas,note,...(hasProtocol?[key]:[])]})
  function paint() {
    const timeline=hasProtocol && state.command
    const baseHeight=timeline?530:340
    canvas.height=baseHeight+(hasProtocol&&state.labels?segments.length*18+20:0)
    canvas.setAttribute('aria-label',`Torque versus ${state.axis==='step'?'simulation step':angleLabel}; ${hasProtocol?'recorded protocol annotations':'no recorded protocol'}`)
    note.textContent=hasProtocol?(state.axis==='step'
      ? 'S labels identify editor segments, not native sub-stages. The command timeline shows the recorded setpoint, not measured torque.'
      : 'S markers identify each segment’s first sampled point on the rotation curve. The command timeline uses simulation steps; sparse frames may miss a transition.'):'Applied torque is cyan; clamp reaction is amber.'
    const ctx=canvas.getContext('2d');if(!ctx)return
    ctx.fillStyle='#0d1117';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.font='11px system-ui'
    const rows=result.rows, valid=rows.filter(r=>finite(r[state.axis]))
    if(!valid.length){ctx.fillStyle='#a3afbd';ctx.fillText('No samples for this horizontal axis.',55,40);return}
    const series=(state.trace==='both'?Object.values(traces):[traces[state.trace]])
    const extent=(values,zero=false)=>values.reduce(([lo,hi],v)=>finite(v)?[Math.min(lo,v),Math.max(hi,v)]:[lo,hi],zero?[0,0]:[Infinity,-Infinity])
    const bounds=values=>extent(values,true)
    const xs=valid.map(r=>r[state.axis])
    const [xmin,xmax]=state.axis==='step'?extent(xs):bounds(xs)
    const [ymin,ymax]=bounds(valid.flatMap(r=>series.map(([key])=>r[key])))
    const x=v=>55+680*(v-xmin)/(xmax-xmin||1),y=v=>290-240*(v-ymin)/(ymax-ymin||1)
    function axes(top,bottom,xlabel,ylabel,lo,hi,min,max) {
      ctx.strokeStyle='#475467';ctx.lineWidth=1;ctx.setLineDash([]);ctx.beginPath();ctx.moveTo(55,top);ctx.lineTo(55,bottom);ctx.lineTo(735,bottom);ctx.stroke()
      ctx.fillStyle='#c9d1d9';ctx.fillText(ylabel,3,top-12);ctx.fillText(num(hi),3,top+5);ctx.fillText(num(lo),3,bottom)
      ctx.fillText(num(min),55,bottom+15);ctx.fillText(num(max),735-ctx.measureText(num(max)).width,bottom+15)
      ctx.fillText(xlabel,735-ctx.measureText(xlabel).width,bottom+32)
    }
    axes(50,290,state.axis==='step'?'Simulation step':angleLabel,'Torque (pN·nm)',ymin,ymax,xmin,xmax)
    function boundary(px,top,bottom,color,label) {
      if(state.boundaries){ctx.strokeStyle=color;ctx.setLineDash([3,4]);ctx.beginPath();ctx.moveTo(px,top);ctx.lineTo(px,bottom);ctx.stroke();ctx.setLineDash([])}
      if(state.labels){ctx.fillStyle=color;ctx.fillText(label,Math.min(712,px+3),top-5)}
    }
    if(hasProtocol && state.axis==='step')for(const s of segments)if(s.start>=xmin && s.start<=xmax)boundary(x(s.start),50,290,s.color,s.label)
    for(const [key,color] of series){
      ctx.strokeStyle=color;ctx.lineWidth=1.6;ctx.beginPath();let started=false
      for(const row of valid){if(!finite(row[key])){started=false;continue}if(started)ctx.lineTo(x(row[state.axis]),y(row[key]));else ctx.moveTo(x(row[state.axis]),y(row[key]));started=true}
      ctx.stroke()
      if(valid.length===1 && finite(valid[0][key])){ctx.fillStyle=color;ctx.fillRect(x(valid[0][state.axis])-2,y(valid[0][key])-2,4,4)}
      if(hasProtocol && state.axis!=='step')for(const s of segments){const row=s.samples.find(r=>finite(r[state.axis])&&finite(r[key]));if(!row)continue
        const px=x(row[state.axis]),py=y(row[key]);ctx.fillStyle=s.color
        if(state.boundaries){ctx.beginPath();ctx.arc(px,py,3,0,2*Math.PI);ctx.fill()}
        if(state.labels)ctx.fillText(s.label,Math.min(px+5,712),py-5)
      }
    }
    ctx.fillStyle=traces.applied[1];if(state.trace!=='reaction')ctx.fillText('Applied',55,20)
    ctx.fillStyle=traces.reaction[1];if(state.trace!=='applied')ctx.fillText('Clamp reaction',125,20)
    if(timeline){
      const steps=rows.map(r=>r.step).filter(finite),[from,to]=extent(steps)
      const points=commandPoints(result,from,to),[lo,hi]=bounds(points.map(p=>p[1]))
      const tx=v=>55+680*(v-from)/(to-from||1),ty=v=>485-105*(v-lo)/(hi-lo||1)
      axes(380,485,'Simulation step',`Command (${result.protocol.channel==='rotation'?'°':'pN·nm'})`,lo,hi,from,to)
      for(const s of segments)if(s.start>=from&&s.start<=to)boundary(tx(s.start),380,485,s.color,s.label)
      ctx.strokeStyle='#cfb9ff';ctx.lineWidth=1.6;ctx.beginPath();points.forEach(([t,v],i)=>i?ctx.lineTo(tx(t),ty(v)):ctx.moveTo(tx(t),ty(v)));ctx.stroke()
    }
    if(hasProtocol&&state.labels)segments.forEach((s,i)=>{ctx.fillStyle=s.color;ctx.fillText(`${s.label} · ${s.description} · steps ${num(s.start)}–${num(s.end)}${s.samples.length?'':' · not sampled'}`,55,baseHeight+15+i*18)})
  }
  paint()
  return {root,canvas}
}
