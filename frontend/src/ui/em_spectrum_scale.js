/** Plot transformations only. Fits retain their original wavelengths. */
const labels={
  raw:'Cross section (nm²)', particle:'Per NP (nm²)', peak:'Normalized (a.u.)', relative:'Relative OD (a.u.)'
}
export function scaleSpectrum(result, reference, mode, count) {
  const axis=labels[mode]
  const max=(rows,k)=>rows.reduce((m,r)=>Math.max(m,r[k+'_nm2']),0)||1
  const relative=mode==='relative'
  if(relative && !reference)return null
  const anchor=relative?max(reference.samples,'extinction'):1
  function scale(item,n){
    if(!item || mode==='raw')return item
    const divisor=k=>mode==='peak'?max(item.samples,k):n*anchor
    const divisorCache=Object.fromEntries(['extinction','absorption','scattering'].map(k=>[k,divisor(k)]))
    const ext=divisorCache.extinction
    const fit=item.peak_fit
    const samples=item.samples.map(row=>{
      const copy={wavelength_nm:row.wavelength_nm}
      for(const k of ['extinction','absorption','scattering'])
        copy[k+'_nm2']=row[k+'_nm2']/divisorCache[k]
      return copy
    })
    return {...item,samples,peak_fit:fit && {...fit,height_nm2:fit.height_nm2/ext,curvature:fit.curvature/ext}}
  }
  return {main:scale(result,count),reference:scale(reference,1),axis}
}

export function scaleNote(mode,count,reference){
  const notes={
    raw:'Whole design ('+count+' NP'+(count===1?'':'s')+')'+(reference?' vs one isolated sphere':''),
    particle:'Design ÷ '+count+' · equal total NP concentration',
    peak:'Each curve divided by its own sampled maximum · shape only',
    relative:'Extinction only. Equal total NP concentration and path length in dilute transmission. The isolated extinction peak is scaled to 1.'
  }
  return notes[mode]
}
