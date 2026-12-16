import {createModal} from './primitives/modal.js'
import {trajectoryEMFrames} from './em_simulation.js'
import {renderStrain, strainCSV} from './em_strain_plot.js'
import './em_strain.css'

/** Read only selected saved frames. Endpoints are indices in the trajectory keys. */
export async function strainFrames(data,particles,{first,last,stride,a,b},live) {
  if (a===b) throw new Error('Choose two different gauge endpoints.')
  if (![first,last,stride,a,b].every(Number.isInteger) || first<1 || last>data.frames.length || first>last || stride<1)
    throw new Error('Invalid frame range or gauge selection.')
  const frames=[]
  for(let i=first-1; i<last; i=Math.min(i+stride,last-1)) {
    if (!live()) throw new Error('Trajectory changed or analysis cancelled.')
    const frame=data.frames[i]??await data.readFrame?.(i)
    if (!frame?.length) throw new Error('Missing trajectory frame '+(i+1))
    const width=frame.length/data.keys.length
    const vector=[0,1,2].map(j=>frame[b*width+j]-frame[a*width+j])
    if (!vector.every(Number.isFinite) || !Math.hypot(...vector)) throw new Error('Invalid gauge separation in frame '+(i+1))
    const frameStart=(data.frameStart??0)+i*(data.frameStep??1)
    const [entry]=trajectoryEMFrames({...data,frames:[frame],frameStart},particles)
    frames.push({...entry,gauge_vector_nm:vector})
    if(i===last-1) break
  }
  return frames
}

function separation(data,frame,a,b){
  const width=frame.length/data.keys.length
  return Math.hypot(...[0,1,2].map(j=>frame[b*width+j]-frame[a*width+j]))
}

const controls=`<p data-source></p>
  <form><fieldset>
    <label>First frame<input name="first" type="number" required min="1" value="1"></label>
    <label>Last frame<input name="last" type="number" required min="1"></label>
    <label>Frame stride<input name="stride" type="number" required min="1"></label>
    <label>Bin width (%)<input name="bin" type="number" min="0.0001" step="any" required value="1"></label>
    <label class="wide">Gauge start<input name="a" list="em-gauge-keys" required></label>
    <label class="wide">Gauge end<input name="b" list="em-gauge-keys" required></label>
    <datalist id="em-gauge-keys"></datalist>
    <label class="wide">Reference length (nm)<input name="reference" type="number" min="0.000001" step="any" placeholder="First selected frame"></label>
    <label class="wide">Illumination<select name="orientation"><option value="longitudinal">Along gauge</option><option value="transverse">Across gauge</option><option value="average">Orientation average · 12 solves</option><option value="compare">Compare all · 14 solves</option></select></label>
    <label>Start (nm)<input name="start" type="number" min="187.9" max="1937" step="0.1" required value="460"></label>
    <label>End (nm)<input name="stop" type="number" min="187.9" max="1937" step="0.1" required value="700"></label>
    <label>Step (nm)<input name="step" type="number" min="0.1" step="0.1" required value="5"></label>
    <label>Coating<select name="coating"><option value="current">Sidebar setting</option><option value="none">Bare spheres</option></select></label>
    <label>Ratio λ₁ (nm)<input name="lambda1" type="number" required step="any" value="550"></label>
    <label>Ratio λ₂ (nm)<input name="lambda2" type="number" required step="any" value="520"></label>
    <p class="wide" data-cost></p>
  </fieldset>
  <div class="strain-tools"><button type="button" data-defaults>Restore suggested values</button><span data-auto></span></div>
  <p>Frames are numbered within the loaded selection. The last frame is always included. NP center spacing is a strain proxy. Choose DNA sites for a molecular gauge. Use unwrapped trajectories.</p>
  <div class="strain-tools"><button type="submit">Calculate strain spectra</button>
  <button type="button" data-cancel disabled>Cancel</button><button type="button" data-csv disabled>CSV</button>
  <button type="button" data-json disabled>Full JSON</button></div></form>
  <progress hidden></progress><p role="status"></p><div data-output></div>`

export function initStrain({source,api,capture,shell,peak=()=>null}) {
  let modal=null, controller=null, identity=null, saved=null, timer=null
  const body=document.createElement('div')
  body.className='em-strain'
  body.innerHTML=controls
  const get=s=>body.querySelector(s)
  const form=get('form'), f=form.elements, status=get('[role=status]'), output=get('[data-output]')
  const num=k=>f[k].valueAsNumber
  let endpoints=new Map()
  function state() {
    const display=source(), data=display?.emTrajectory?.()
    if(!display?.isActive?.() || !data?.frames?.length) return null
    const particles=capture()
    return {display,data,particles,key:JSON.stringify([display.activeJobId?.(),display.alignment?.(),data.key,
      data.frameStart,data.frameStep,data.frames.length,particles.map(p=>[p.id,p.diameter_nm]),shell()])}
  }
  function busy(value) {
    get('fieldset').disabled=value
    get('[type=submit]').disabled=value || !identity
    get('[data-defaults]').disabled=value || !identity
    get('[data-cancel]').disabled=!value
    get('progress').hidden=!value
    for(const key of ['csv','json']) get('[data-'+key+']').disabled=!saved
  }
  function clear(message='') {
    clearInterval(timer)
    controller?.abort()
    controller=null
    saved=null
    output.replaceChildren()
    status.textContent=message
    busy(false)
  }
  function check() {
    if(!identity || !modal?.isOpen())return
    try {if(state()?.key===identity)return} catch { /* unloaded */ }
    identity=null
    clear('Trajectory or optical inputs changed. Reopen strain spectroscopy.')
  }
  let revision=0
  const edited=new Set()
  function suggestWaves(){
    const lo=num('start'),hi=num('stop')
    if(!(hi>lo))return
    const center=peak()
    const inRange=w=>w>=lo && w<=hi
    const suggest=(key,value)=>{if(!edited.has(key))f[key].value=+value.toFixed(4)}
    suggest('step',Math.max(.1,Math.round(Math.min(5,(hi-lo)/40)*10)/10))
    const base=inRange(520)?520:lo+(hi-lo)*.25
    suggest('lambda2',base)
    suggest('lambda1',inRange(center) && Math.abs(center-base)>=num('step')?Math.round(center*10)/10:
      inRange(550) && base!==550?550:lo+(hi-lo)*.75)
  }
  async function suggestFrames(){
    const ticket=++revision
    const first=num('first')-1,last=num('last')-1
    const a=endpoints.get(f.a.value),b=endpoints.get(f.b.value)
    const data=source()?.emTrajectory?.()
    const note=get('[data-auto]')
    if(!edited.has('reference'))f.reference.value=''
    note.textContent=''
    if(!data || ![first,last].every(Number.isInteger)||first<0||last<first||last>=data.frames.length)return
    if(!edited.has('stride'))f.stride.value=Math.max(1,Math.ceil((last-first)/10))
    cost()
    if(a==null||b==null||a===b){note.textContent='Select two different gauge sites.';return}
    const current=()=>ticket===revision && !!identity && !controller
    try {
      note.textContent='Reading gauge length…'
      const frame=data.frames[first]??await data.readFrame?.(first)
      if(!current())return
      const length=separation(data,frame,a,b)
      if(!(length>0 && Number.isFinite(length)))throw Error()
      if(!edited.has('reference'))f.reference.value=+length.toFixed(6)
      note.textContent=edited.has('reference')?'Custom reference length':'Reference from frame '+(first+1)
      if(edited.has('bin'))return
      const end=first===last?frame:data.frames[last]??await data.readFrame?.(last)
      if(!current() || edited.has('bin'))return
      const span=100*Math.abs(separation(data,end,a,b)-length)/(num('reference')||length)
      // Approximately ten bins across the endpoint change, rounded to 1, 2 or 5.
      const target=span/10
      const unit=10**Math.floor(Math.log10(target))
      f.bin.value=target>0 && Number.isFinite(target)?
        Math.max(.0001,+([1,2,5,10].find(n=>n*unit>=target)*unit).toPrecision(6)):1
    } catch {
      if(current())note.textContent='Gauge preview unavailable. Check the selected frames.'
    }
  }
  function defaults(){
    edited.clear()
    f.first.value=1
    f.last.value=f.last.max
    f.bin.value=1
    const center=peak()
    f.start.value=Math.max(188,Math.min(460,Math.floor(center?center-60:460)))
    f.stop.value=Math.min(1937,Math.max(700,Math.ceil(center?center+80:700)))
    suggestWaves()
    void suggestFrames()
  }
  get('[data-defaults]').onclick=()=>{clear();defaults()}
  function setup(current) {
    revision++
    form.hidden=true
    identity=current?.key??null
    clear()
    if (!current || !current.data.keys.some(k=>k[0]==='__gold__')) {
      identity=null
      get('[data-source]').textContent='Load an oxDNA trajectory with mobile gold cores in the simulation display, then reopen this tool.'
      busy(false)
      return
    }
    const {data,display,particles}=current
    const count=data.frames.length
    get('[data-source]').textContent=`Job ${display.activeJobId?.()??''} · ${count} frames · ${particles.length} spheres · sidebar coating: ${shell().model}`
    f.first.max=f.last.max=String(count)
    form.hidden=false
    endpoints=new Map()
    const gold=[]
    data.keys.forEach(([kind,id,dir,copy],i)=>{
      if(kind==='__gold__') gold[id]=i
      else if(!['__protein_transform__','__torque_axis__','__torque_force__'].includes(kind))
        endpoints.set('DNA '+kind+' / '+id+' / '+(dir??'')+' / '+(copy??0)+' #'+(i+1),i)
    })
    const labels=gold.map((i,index)=>'NP '+(index+1)+' · '+String(particles[index]?.id).slice(0,12))
    labels.forEach((name,i)=>endpoints.set(name,gold[i]))
    f.a.value=labels[0]
    f.b.value=labels.length>1?labels.at(-1):[...endpoints.keys()].find(name=>name.startsWith('DNA '))??''
    const choices=get('datalist')
    function suggest(input) {
      const q=input.value.toLowerCase()
      const options=labels.filter(Boolean)
      for(const name of endpoints.keys()){
        if(options.length>=100)break
        if(name.startsWith('DNA ') && name.toLowerCase().includes(q)) options.push(name)
      }
      choices.replaceChildren(...options.map(name=>new Option(name,name)))
    }
    for(const input of [f.a,f.b]) input.oninput=input.onfocus=()=>suggest(input)
    suggest(f.a)
    defaults()
  }
  function cost(){
    const n=Math.ceil((num('last')-num('first'))/num('stride'))+1
    const waves=Math.ceil((num('stop')-num('start'))/num('step'))+1
    const dirs=({average:12,compare:14})[f.orientation.value]??1
    get('[data-cost]').textContent=n>0 && waves>1 && Number.isFinite(n*waves)
      ? `${n} frames · ${waves} wavelengths · ${(n*waves*dirs).toLocaleString()} optical samples` : 'Check the sweep settings.'
  }
  function open(){
    if (!modal) modal=createModal({title:'Strain spectroscopy',size:'xl',body,dismissOnBackdrop:false,
      onClose:()=>{if(controller)clear('Calculation cancelled.')}})
    try {
      const current=state()
      if(!identity || identity!==current?.key) setup(current)
    } catch(error){identity=null; clear(error.message)}
    modal.open()
  }
  get('[data-cancel]').onclick=()=>clear('Calculation cancelled.')
  form.oninput=event=>{
    if(saved)clear()
    const key=event.target.name
    if(key==='reference' && !f.reference.value)edited.delete(key)
    else edited.add(key)
    if(['first','last','a','b'].includes(key))void suggestFrames()
    if(key==='reference')get('[data-auto]').textContent=f.reference.value?'Custom reference length':'First selected frame'
    if(['start','stop'].includes(key))suggestWaves()
    cost()
  }
  form.onsubmit=async event=>{
    event.preventDefault()
    check()
    if(!identity || controller)return
    clear('Reading saved trajectory frames…')
    const token=controller=new AbortController()
    const live=()=>controller===token
    const bar=get('progress')
    bar.removeAttribute('value')
    busy(true)
    try {
      const {data,particles,display}=state()
      const first=num('first'),last=num('last'),stride=num('stride')
      if(!endpoints.has(f.a.value)||!endpoints.has(f.b.value))throw new Error('Select both endpoints from the list.')
      const frames=await strainFrames(data,particles,{first,last,stride,a:endpoints.get(f.a.value),b:endpoints.get(f.b.value)},live)
      check()
      if(!live())return
      revision++
      if(!edited.has('reference'))f.reference.value=+Math.hypot(...frames[0].gauge_vector_nm).toFixed(6)
      const payload={frames, shell:f.coating.value==='none'?{model:'none'}:shell(), reference_nm:edited.has('reference')?num('reference'):null,
        bin_pct:num('bin'),orientation:f.orientation.value,start_nm:num('start'),stop_nm:num('stop'),
        step_nm:num('step'),ratio_nm:[num('lambda1'),num('lambda2')]}
      if(payload.stop_nm<=payload.start_nm || payload.ratio_nm.some(w=>w<payload.start_nm||w>payload.stop_nm) || payload.ratio_nm[0]===payload.ratio_nm[1])
        throw new Error('Use an increasing sweep and two distinct ratio wavelengths within it.')
      const path='/em-analysis/strain/'+crypto.randomUUID()
      const options={signal:token.signal,suppressBusy:true,protectedRetry:false}
      status.textContent='Calculating strain spectra…'
      let polling=false, failure
      timer=setInterval(async()=>{
        if(polling||!live())return
        check()
        if(!live())return
        polling=true
        try{
          const p=await api._request('GET',path,undefined,{...options,onError:()=>{}})
          if(p?.total && live()){
            bar.max=p.total;bar.value=p.done
            status.textContent=`${p.done}/${p.total} spectra · source frame ${p.frame+1} · ${p.mode}`
          }
        }catch { /* POST owns solver errors */ } finally {polling=false}
      },1200)
      const result=await api._request('POST',path,payload,{...options,timeoutMs:2147483647,
        onError:(_,detail)=>{failure=api.errorDetailToMessage?.(detail) || (typeof detail==='string'?detail:detail?.message)}})
      check()
      if(!live())return
      if(!result?.modes)throw new Error(failure||'Strain spectroscopy failed.')
      renderStrain(output,result,payload.bin_pct)
      saved={job:display.activeJobId?.(),trajectory:data.key,endpoints:[f.a.value,f.b.value],input:payload,result}
      status.textContent=`${frames.length} frames averaged by strain · L₀ ${result.reference_nm.toFixed(3)} nm · ratio Cext(${payload.ratio_nm.join(') / Cext(')})`+
        (result.gap_warning?'\nGaps below 2 nm. Classical estimates exclude nonlocal screening, tunneling and charge transfer.':'')
    } catch(error){if(live())status.textContent=error.message}
    finally{if(live()){clearInterval(timer);controller=null;busy(false)}}
  }
  for(const ext of ['csv','json']) get('[data-'+ext+']').onclick=()=>{
    check()
    if(!saved)return
    const content=ext==='csv'?strainCSV(saved.result):JSON.stringify(saved)
    const link=document.createElement('a')
    link.href=URL.createObjectURL(new Blob([content],{type:ext==='csv'?'text/csv':'application/json'}))
    link.download='strain-spectra.'+ext
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),1000)
  }
  return {open,check,dispose(){modal?.close();identity=null;clear()}}
}
