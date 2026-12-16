import {spectrumGraph} from './em_spectrum.js'

const fmt=(v,n=2)=>Number.isFinite(v)?v.toFixed(n):'—'
const names=['extinction','absorption','scattering']
const modes={longitudinal:'Along gauge', transverse:'Across gauge', average:'Orientation average'}

export function strainCSV(result) {
  const lines=['mode,scope,frame_1based,count,length_nm,strain_pct,minimum_gap_nm,peak_nm,shift_nm,fwhm_nm,peak_sd_nm,ratio,wavelength_nm,extinction_nm2,absorption_nm2,scattering_nm2,extinction_sd_nm2,absorption_sd_nm2,scattering_sd_nm2']
  for(const [mode,series] of Object.entries(result.modes)) {
    function append(scope,row,values) {
      values.forEach((v,i)=>lines.push([mode,scope,row.frame_index==null?'':row.frame_index+1,
        row.count??1,row.length_nm,row.strain_pct,row.gap_nm,row.peak_nm,row.shift_nm,row.fwhm_nm,
        row.peak_sd_nm,row.ratio,result.wavelengths_nm[i],...v,...(row.sd?.[i]??['','',''])].join(',')))
    }
    for(const row of series.frames) append('frame',row,row.values)
    for(const row of series.bins) append('bin',row,row.mean)
    append('ensemble',{count:series.frames.length},series.ensemble_mean)
  }
  return lines.join('\n')
}

function heatmap(canvas, bins, waves, width, q) {
  const ctx=canvas.getContext('2d')
  const lo=bins[0].center_pct-width/2, hi=bins.at(-1).center_pct+width/2
  const x=s=>72+600*(s-lo)/(hi-lo)
  const y=w=>188-168*(w-waves[0])/(waves.at(-1)-waves[0])
  let max=0
  for(const b of bins) for(const v of b.mean) max=Math.max(max,v[q])
  ctx.setTransform(2,0,0,2,0,0)
  ctx.clearRect(0,0,740,240)
  ctx.font='12px system-ui'
  const color=t=>'hsl('+(220-182*t)+' 79% '+(16+47*t)+'%)'
  for(const b of bins) {
    const start=x(b.center_pct-width/2)
    b.mean.forEach((v,i)=>{
      const bottom=y(i?(waves[i-1]+waves[i])/2:waves[0])
      const top=y(i+1<waves.length?(waves[i]+waves[i+1])/2:waves[i])
      ctx.fillStyle=color(v[q]/(max||1))
      ctx.fillRect(start,top,x(b.center_pct+width/2)-start,bottom-top+.4)
    })
    if(q===0 && b.peak_nm!=null){
      ctx.fillStyle='white'
      ctx.beginPath();ctx.arc(x(b.center_pct),y(b.peak_nm),3,0,2*Math.PI);ctx.fill()
    }
  }
  for(let i=0;i<168;i++){ctx.fillStyle=color(i/167);ctx.fillRect(685,187-i,10,1)}
  ctx.fillStyle='#cbd9ec'
  ctx.textAlign='right'
  ctx.fillText(fmt(max,1)+' nm²',732,14,124)
  ctx.textAlign='center'
  ctx.fillText('0',690,205)
  for(let i=0;i<=4;i++) {
    ctx.textAlign='right'
    ctx.fillText(fmt(waves[0]+(waves.at(-1)-waves[0])*i/4,1),63,192-i*42)
    ctx.textAlign='center'
    ctx.fillText(fmt(lo+(hi-lo)*i/4),72+i*150,206)
  }
  ctx.fillText('Gauge strain (%)',372,228)
  ctx.save();ctx.translate(14,104);ctx.rotate(-Math.PI/2);ctx.fillText('Wavelength (nm)',0,0);ctx.restore()
}

// Match line colors to actual gauge strain, regardless of playback order.
export function strainPalette(frames) {
  const lo=frames.reduce((m,f)=>Math.min(m,f.strain_pct),Infinity)
  const hi=frames.reduce((m,f)=>Math.max(m,f.strain_pct),-Infinity)
  const stops=[[78,165,255],[64,226,194],[255,221,100],[255,106,94]]
  function color(strain){
    const t=hi===lo?1:3*Math.max(0,Math.min(1,(strain-lo)/(hi-lo)))
    const i=Math.min(2,Math.floor(t))
    const channels=stops[i].map((v,k)=>Math.round(v+(stops[i+1][k]-v)*(t-i)))
    return 'rgb('+channels.join(',')+')'
  }
  const gradient=hi===lo?color(lo):'linear-gradient(to right,'+stops.map(c=>'rgb('+c.join(',')+')').join(',')+')'
  return {lo,hi,color,gradient}
}

export function renderStrain(output,result,width) {
  output.innerHTML=`<div class="strain-tools"><select aria-label="Orientation" data-mode></select>
    <select aria-label="Cross section" data-quantity><option>Extinction</option><option>Absorption</option><option>Scattering</option></select>
    <strong data-slope></strong></div>
    <canvas width="1480" height="480" aria-label="Mean cross section by strain and wavelength"></canvas>
    <p data-note></p>
    <div class="strain-results"><div><select data-bin aria-label="Spectra view"></select>
    <div data-strain-key hidden><span></span><i></i><span></span></div>
    <svg viewBox="0 0 444 222" aria-label="Mean spectrum"></svg></div>
    <div class="strain-scroll"><table><thead><tr><th>Strain %</th><th>n</th><th>Peak</th><th>Δλ</th><th>SD</th><th>FWHM</th><th>Ratio</th></tr></thead><tbody></tbody></table></div></div>
    <p>Wavelengths in nm. Δλ uses the bin containing the first selected frame. SD is the sample spread of resolved frame peaks. A dash means unavailable.</p>`
  const get=s=>output.querySelector(s)
  const mode=get('[data-mode]'), bin=get('[data-bin]'), quantity=get('[data-quantity]')
  for(const key of Object.keys(result.modes)) mode.append(new Option(modes[key],key))
  const key=get('[data-strain-key]'), svg=get('svg')
  function curve(){
    const data=result.modes[mode.value]
    const q=quantity.selectedIndex
    const frames=bin.value==='frames'
    const rows=frames||bin.value==='all'?data.ensemble_mean:data.bins[+bin.value].mean
    key.hidden=!frames
    get('.strain-results').classList.toggle('show-frames',frames)
    svg.setAttribute('aria-label',bin.selectedOptions[0].textContent+' · '+names[q])
    let traces
    if(frames){
      const {lo,hi,color,gradient}=strainPalette(data.frames)
      key.firstElementChild.textContent=fmt(lo)+'%'
      key.lastElementChild.textContent=hi===lo?'':fmt(hi)+'%'
      key.querySelector('i').style.background=gradient
      traces=data.frames.map(row=>({frame:row.frame_index+1,strain:row.strain_pct,
        color:color(row.strain_pct),values:row.values.map(v=>v[q])}))
    }
    svg.innerHTML=spectrumGraph(rows.map((v,i)=>({wavelength_nm:result.wavelengths_nm[i],[names[q]+'_nm2']:v[q]})),
      {x:4,y:4,labels:true,grid:'both',traces},[names[q]])
  }
  function update(){
    const series=result.modes[mode.value]
    get('[data-slope]').textContent='Peak sensitivity · '+fmt(series.slope_nm_per_pct,3)+' nm / 1% strain'
    const unresolved=series.bins.filter(b=>b.peak_nm==null).length
    get('[data-note]').textContent=(quantity.selectedIndex===0?'White dots mark fitted extinction peaks. ':'')+
      'Blank bands have no sampled frames.'+
      (unresolved?' Unresolved peaks in '+unresolved+' of '+series.bins.length+' bins. Try widening the sweep or reducing the step.':'')
    heatmap(get('canvas'),series.bins,result.wavelengths_nm,width,quantity.selectedIndex)
    curve()
  }
  function table(){
    const series=result.modes[mode.value]
    const previous=bin.value
    bin.replaceChildren(new Option('All frames · mean','all'),new Option('All spectra · by strain','frames'))
    get('tbody').replaceChildren()
    series.bins.forEach((b,i)=>{
      bin.append(new Option(fmt(b.strain_pct)+'% · '+b.count+' frames',i))
      const row=get('tbody').insertRow()
      for(const value of [fmt(b.strain_pct),b.count,fmt(b.peak_nm),fmt(b.shift_nm),fmt(b.peak_sd_nm),fmt(b.fwhm_nm),fmt(b.ratio,3)])
        row.insertCell().textContent=value
      row.title=b.resolved+' fitted frame peaks. Click to inspect the mean spectrum.'
      row.onclick=()=>{bin.value=String(i);curve()}
    })
    if(previous)bin.value=previous
    update()
  }
  bin.onchange=curve
  mode.onchange=table
  quantity.onchange=update
  table()
}
