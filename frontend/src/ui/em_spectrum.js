import { icon } from './primitives/icon.js'
import './em_spectrum.css'
import {scaleSpectrum,scaleNote} from './em_spectrum_scale.js'

const curves = {extinction:'#63d9ff', absorption:'#ffb15e', scattering:'#a4e681'}
const names = Object.keys(curves)
const label = name => name[0].toUpperCase() + name.slice(1)

/** SVG in fixed viewBox units. Keep the shorter final wavelength interval proportional. */
export function spectrumGraph(samples, settings, visible) {
  const lo = samples[0].wavelength_nm, hi = samples.at(-1).wavelength_nm
  const series = visible.length ? visible : names
  const maximum = rows => rows.reduce((max,row)=>Math.max(max,...series.map(k=>row[k+'_nm2'])),0)
  const fits = visible.includes('extinction') && settings.showFit
    ? [settings.fit, settings.reference?.peak_fit] : []
  const traces=settings.traces
  const traceMax=traces?.reduce((max,t)=>t.values.reduce((m,v)=>Math.max(m,v),max),0)??0
  const peak = Math.max(traceMax,maximum(samples), maximum(settings.reference?.samples ?? []),
    ...fits.map(f=>f?.height_nm2 ?? 0)) || 1
  const top = peak * 1.06
  const x = w => 66 + 350*(w-lo)/(hi-lo)
  const y = value => 174 - 159*value/top
  let svg = '<path d="M66 15V174H416" stroke="currentColor" fill="none"/>'
  for (let i=0; i<=settings.x; i++) {
    const w = lo + (hi-lo)*i/settings.x
    if (['both','vertical'].includes(settings.grid)) svg += `<path class="grid" d="M${x(w)} 15V174"/>`
    svg += `<path stroke="currentColor" d="M${x(w)} 174v4"/><text x="${x(w)}" y="191">${+w.toFixed(2)}</text>`
  }
  for (let i=0; i<=settings.y; i++) {
    const value = top*i/settings.y
    if (['both','horizontal'].includes(settings.grid)) svg += `<path class="grid" d="M66 ${y(value)}H416"/>`
    svg += `<path stroke="currentColor" d="M62 ${y(value)}h4"/><text text-anchor="end" x="58" y="${y(value)+4}">${+value.toPrecision(3)}</text>`
  }
  if (settings.labels) svg += '<text x="241" y="213">Wavelength (nm)</text><text data-y-label transform="translate(12 94) rotate(-90)">'+(settings.axis??'Cross section (nm²)')+'</text>'
  if(traces){
    for(const trace of traces){
      const points=trace.values.map((value,i)=>x(samples[i].wavelength_nm)+','+y(value)).join(' ')
      svg += `<polyline data-frame="${trace.frame}" points="${points}" stroke="${trace.color}" fill="none" stroke-width="1.7"><title>Frame ${trace.frame} · ${trace.strain.toFixed(3)}% strain</title></polyline>`
    }
    return svg
  }
  for (const k of visible) {
    const points = samples.map(row=>x(row.wavelength_nm)+','+y(row[k+'_nm2'])).join(' ')
    svg += `<polyline points="${points}" stroke="var(--${k})" fill="none" stroke-width="2" ${k==='absorption'?'stroke-dasharray="6 4"':''}/>`
  }
  for (const k of visible) {
    if (!settings.reference) break
    const points = settings.reference.samples.map(row=>x(row.wavelength_nm)+','+y(row[k+'_nm2'])).join(' ')
    svg += `<polyline data-isolated points="${points}" stroke="var(--${k})" fill="none" stroke-width="2" stroke-dasharray="2 4"/>`
  }
  fits.forEach((fit,i)=>{
    if (!fit) return
    const color = i ? '#df9cff' : '#ffffff'
    const points = Array.from({length:41},(_,j)=>{
      const w = fit.start_nm + j*(fit.stop_nm-fit.start_nm)/40
      return x(w)+','+y(fit.height_nm2+fit.curvature*(w-fit.center_nm)**2)
    }).join(' ')
    const cx = x(fit.center_nm), cy = y(fit.height_nm2)
    svg += `<g data-fit stroke="${color}" fill="none">
      <path d="M${cx} ${cy}V174" stroke-dasharray="3 4" opacity=".7"/>
      <polyline points="${points}" stroke-width="2"/>
      <circle cx="${cx}" cy="${cy}" r="3.5" fill="#101a29" stroke-width="2"/></g>`
  })
  return svg
}

export function initSpectrum({toggle,api,fingerprint,input,onGap=()=>{}}) {
  const host = document.getElementById('canvas-area') ?? document.body
  const root = document.createElement('section')
  root.id='em-spectrum'
  root.hidden=true
  root.setAttribute('aria-label','EM spectra')
  root.innerHTML = `<header><strong>Optical spectra</strong>
    <button data-csv disabled>CSV</button><button data-refresh>Recalculate</button>
    <button data-gear title="Spectra settings" aria-label="Spectra settings" aria-expanded="false"></button>
    <button data-close aria-label="Close spectra">×</button></header>
    <div class="series" title="Cross sections per assembly. Transmission absorbance also depends on concentration and path length.">${names.map(k=>`<label style="color:var(--${k})"><input type="checkbox" checked name="${k}">${label(k)}</label>`).join('')}</div>
    <svg data-graph viewBox="0 0 444 222" role="img" aria-label="Optical cross sections in square nanometers by wavelength in nanometers"></svg>
    <div data-reference hidden><label>··· Isolated sphere <select data-sizes></select></label></div>
    <div data-peaks></div>
    <p role="status"></p>
    <form hidden>
      <div class="options">
        <label>Start (nm)<input name="start_nm" type="number" min="187.9" max="1937" step="0.1" value="400" required></label>
        <label>End (nm)<input name="stop_nm" type="number" min="187.9" max="1937" step="0.1" value="800" required></label>
        <label>Step (nm)<input name="step_nm" type="number" min="0.1" step="0.1" value="5" required></label>
        ${names.map(k=>`<label>${label(k)}<input name="${k}" type="color" value="${curves[k]}"></label>`).join('')}
        <label>X intervals<select name="x">${[2,3,4,5,6].map(n=>`<option ${n===4?'selected':''}>${n}</option>`).join('')}</select></label>
        <label>Y intervals<select name="y">${[2,3,4,5,6,8,10].map(n=>`<option ${n===4?'selected':''}>${n}</option>`).join('')}</select></label>
        <label>Grid<select name="grid"><option value="both">Both</option><option value="horizontal">Horizontal</option><option value="vertical">Vertical</option><option value="off">Off</option></select></label>
      </div>
      <label class="scale">Y scale<select name="scale">
        <option value="raw">Cross section · whole design</option>
        <option value="particle">Cross section · per nanoparticle</option>
        <option value="peak">Normalized · each curve peaks at 1</option>
        <option value="relative">Relative OD · isolated peak = 1</option>
      </select></label>
      <div class="overlays">
        <label title="Five-point quadratic fit to the extinction maximum"><input name="peakFit" type="checkbox">Plasmon peak fit</label>
        <label title="Dotted curves for one sphere with the same coating and medium"><input name="compare" type="checkbox">Compare isolated particles</label>
      </div>
      <footer><label><input name="labels" type="checkbox" checked> Axis labels</label>
      <button type="submit">Apply</button></footer>
    </form>`
  host.append(root)
  const get = selector => root.querySelector(selector)
  const form = get('form'), fields = form.elements, gear = get('[data-gear]')
  gear.append(icon('settings'))
  const graph = get('[data-graph]'), status = get('p'), refresh = get('[data-refresh]')
  let result=null, controller=null, signature=null, drag=null
  const range = () => Object.fromEntries(['start_nm','stop_nm','step_nm'].map(k=>[k,fields[k].valueAsNumber]))
  let applied = range()
  const sizes=get('[data-sizes]')
  const relative=()=>fields.scale.value==='relative'
  const compare=()=>relative() || fields.compare.checked
  let count=1
  const selected=()=>compare() ? result?.isolated?.[+sizes.value] : null
  sizes.onchange=draw
  function showPeaks(reference,visible) {
    const output=get('[data-peaks]')
    output.replaceChildren()
    if (!fields.peakFit.checked || !result) return
    if (!visible.includes('extinction')) {
      output.textContent='Enable Extinction to see the peak fit.'
      return
    }
    const main=result.peak_fit, isolated=reference?.peak_fit
    const format=fit=>fit ? fit.center_nm.toFixed(1)+' nm' : 'unresolved'
    const primary=document.createElement('span')
    primary.textContent='Extinction fit · '+format(main)
    output.append(primary)
    if (reference) {
      const secondary=document.createElement('span')
      secondary.textContent='Isolated · '+format(isolated)
      output.append(secondary)
      if (main && isolated) {
        const delta=main.center_nm-isolated.center_nm
        output.append('Δλ '+(delta>=0?'+':'')+delta.toFixed(1)+' nm')
      }
    }
    if (!main || (reference && !isolated)) output.append('Widen the sweep or reduce the step to resolve the peak.')
  }
  function settings(open) {
    form.hidden=!open
    fields.stop_nm.setCustomValidity('')
    gear.setAttribute('aria-expanded',String(open))
    if (open) for (const [k,v] of Object.entries(applied)) fields[k].value=v
  }
  function draw() {
    for (const k of names) root.style.setProperty('--'+k,fields[k].value)
    fields.compare.disabled=relative()
    if(relative())fields.compare.checked=true
    get('.series').hidden=relative()
    const visible = relative()?['extinction']:names.filter(k=>get('.series [name='+k+']').checked)
    const reference=selected()
    get('[data-reference]').hidden=!reference
    showPeaks(reference,visible)
    const view=result && scaleSpectrum(result,reference,fields.scale.value,count)
    const note=scaleNote(fields.scale.value,count,reference)
    get('.scale').title=fields.scale.title=note
    fields.scale.setAttribute('aria-description',note)
    get('.series').title=note
    graph.setAttribute('aria-label',(view?.axis??'Optical response')+' by wavelength in nanometers')
    graph.innerHTML = view ? spectrumGraph(view.main.samples, {
      axis:view.axis,reference:view.reference,fit:view.main.peak_fit,showFit:fields.peakFit.checked,
      x:+fields.x.value,y:+fields.y.value,grid:fields.grid.value,labels:fields.labels.checked
    },visible) : ''
    const axis=graph.querySelector('[data-y-label]')
    if(axis){
      const title=document.createElementNS(graph.namespaceURI,'title')
      title.textContent=note
      axis.prepend(title)
    }
    get('[data-csv]').disabled=!view
    refresh.textContent=controller?'Cancel':'Recalculate'
  }
  function reset(message='') {
    controller?.abort()
    controller=null
    signature=null
    result=null
    onGap(null)
    sizes.replaceChildren()
    status.textContent=message
    draw()
  }
  function check() {
    if (signature===null) return
    try { if (fingerprint()===signature) return } catch { /* detached scene */ }
    reset('Particle positions or optical settings changed. Recalculate for the current snapshot.')
  }
  async function solve(payload,request) {
    let failure
    const next=await api._request('POST','/em-analysis/spectrum',payload,{
      signal:request.signal, suppressBusy:true, protectedRetry:false, timeoutMs:2147483647,
      onError:(_,detail)=>{failure=api.errorDetailToMessage?.(detail) || (typeof detail==='string'?detail:detail?.message)}
    })
    check()
    if (!next) throw new Error(failure || 'Spectrum calculation failed.')
    return next
  }
  function summary() {
    const peak=result.samples.reduce((a,b)=>a.extinction_nm2>b.extinction_nm2?a:b)
    return `Sampled extinction maximum · ${+peak.wavelength_nm.toFixed(3)} nm`
  }
  async function calculate(onlyReferences=false) {
    if (!onlyReferences) reset('Calculating classical cross sections…')
    const request = new AbortController()
    controller=request
    draw()
    try {
      const payload={...input(), ...applied}
      count=payload.particles?.length||1
      signature=fingerprint()
      if (!onlyReferences) {
        const next=await solve(payload,request)
        if (request.signal.aborted) return
        if (!next.samples?.length) throw new Error('Spectrum calculation failed.')
        result=next
        onGap(next.gap_warning)
      }
      if (compare()) {
        status.textContent=summary()+'\nCalculating isolated spectra…'
        draw()
        const {isolated}=await solve({...payload,isolated_only:true},request)
        if (request.signal.aborted) return
        if (!isolated?.length) throw new Error('No isolated spectra returned.')
        result.isolated=isolated
        sizes.replaceChildren(...isolated.map((g,i)=>new Option(`${g.diameter_nm} nm (${g.count} in design)`,i)))
      }
      status.textContent=summary()
    } catch(error) {
      if (request.signal.aborted) return
      if (result) status.textContent=summary()+'\nIsolated comparison failed. '+error.message
      else reset(error.message)
    } finally {
      if (controller===request) { controller=null; draw() }
    }
  }
  function closeSettings() {
    settings(false)
    check()
    if (compare() && result && !result.isolated && !controller) void calculate(true)
  }
  function place(left=root.offsetLeft,top=root.offsetTop) {
    if (root.hidden) return
    root.style.left=Math.max(0,Math.min(left,host.clientWidth-root.offsetWidth))+'px'
    root.style.top=Math.max(0,Math.min(top,host.clientHeight-root.offsetHeight))+'px'
  }
  const observer=typeof ResizeObserver==='undefined'?null:new ResizeObserver(()=>place())
  observer?.observe(host)
  observer?.observe(root)
  root.onpointerdown=e=>{
    e.stopPropagation()
    if (e.button!==0 || (e.target!==root && !e.target.closest('header')) || e.target.closest('button')) return
    e.preventDefault()
    drag={id:e.pointerId,x:e.clientX-root.offsetLeft,y:e.clientY-root.offsetTop}
    root.setPointerCapture(e.pointerId)
  }
  root.onpointermove=e=>{
    if (drag && e.pointerId===drag.id) place(e.clientX-drag.x,e.clientY-drag.y)
  }
  root.onlostpointercapture=()=>{drag=null}
  root.onkeydown=e=>{e.stopPropagation(); if (e.key==='Escape' && !form.hidden) closeSettings()}
  root.onwheel=e=>e.stopPropagation()
  gear.onclick=()=>form.hidden?settings(true):closeSettings()
  get('.series').onchange=draw
  form.oninput=()=>{fields.stop_nm.setCustomValidity('');draw()}
  form.onsubmit=e=>{
    e.preventDefault()
    const next=range()
    if (next.stop_nm<=next.start_nm) {
      fields.stop_nm.setCustomValidity('End wavelength must exceed start.')
      fields.stop_nm.reportValidity()
      return
    }
    if (JSON.stringify(next)!==JSON.stringify(applied)) {
      settings(false)
      applied=next
      void calculate()
    } else closeSettings()
  }
  refresh.onclick=()=>controller?reset('Calculation cancelled.'):calculate()
  get('[data-csv]').onclick=()=>{
    check()
    if (!result) return
    const keys=Object.keys(result.samples[0])
    const reference=selected()
    const columns=reference ? names.map(k=>'isolated_'+reference.diameter_nm+'nm_'+k+'_nm2') : []
    const mode=fields.scale.value
    const view=scaleSpectrum(result,reference,mode,count)
    if(!view)return
    const display=mode==='raw'?[]:relative()?['extinction']:names
    const scaled=[view.main,view.reference].filter(Boolean)
    const headers=scaled.flatMap((_,i)=>display.map(k=>(i?'isolated_':'design_')+k+'_'+({particle:'per_np_nm2',peak:'normalized',relative:'relative_od'})[mode]))
    const csv=[[...keys,...columns,...headers].join(','),...result.samples.map((row,i)=>[
      ...keys.map(k=>row[k]),...(reference?names.map(k=>reference.samples[i][k+'_nm2']):[]),
      ...scaled.flatMap(item=>display.map(k=>item.samples[i][k+'_nm2']))
    ].join(','))].join('\n')
    const link=document.createElement('a')
    link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}))
    link.download='em-spectrum.csv'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),1000)
  }
  function hide() {
    toggle.checked=false
    root.hidden=true
    settings(false)
    reset()
  }
  get('[data-close]').onclick=hide
  toggle.onchange=()=>{
    if (!toggle.checked) return hide()
    root.hidden=false
    place()
    void calculate()
  }
  return {check,hide,peak(){check();return result?.peak_fit?.center_nm},dispose(){observer?.disconnect();toggle.onchange=null;hide();root.remove()}}
}
