import { hexSections } from './join_honeycomb_limits.js'

// The physical span includes empty rows inside an irregular footprint.
export function phaseDepthLimit(catalog, first, second, params) {
  const host = catalog.find(c=>c.cluster_id === first?.cluster_id)
  const stem = catalog.find(c=>c.cluster_id === second?.cluster_id)
  const normal = host?.faces.find(f=>f.id === first?.face_id)?.normal
  if (!stem?.display_frame || (!host?.phase_surface && (!normal || !host.display_frame))) return null
  if (host.lattice_type === 'HONEYCOMB')
    return Math.max(0,...hexSections(host,stem,first,params).map(s=>s.depth))
  const cross = ([a,b,c],[x,y,z]) => [b*z-c*y,c*x-a*z,a*y-b*x]
  const span = (axes, direction) => {
    let min=Infinity, max=-Infinity
    for (const {start} of axes) {
      const projection = start.reduce((s,x,i)=>s+x*direction[i],0)
      min=Math.min(min,projection); max=Math.max(max,projection)
    }
    return Math.round((max-min)/2.25)+1
  }
  const spans = host.phase_surface?.spans
  const radial = first?.face_id?.startsWith('column') ? 0 : 1
  const height = spans ? spans[radial] : span(host.display_frame.axes,normal)
  const width = spans ? spans[1-radial] : span(host.display_frame.axes,cross(normal,host.display_frame.axis))
  const {axes,axis,row} = stem.display_frame
  const sizes = [span(axes,row),span(axes,cross(axis,row))]
  const choices = params.autoRoll ? [0,1] : [params.quarter_turns % 2]
  const fitting = choices.filter(i=>sizes[1-i]<=width && sizes[i]%2===0)
  return Math.max(0,...(fitting.length ? fitting : choices).map(i=>
    sizes[i] <= 2*height ? Math.floor(sizes[i]/2) : height-1))
}

/** Geometry-only depth bound; the server retains final routing validation. */
export function joinDepthLimit(catalog, first, second, turns = 0, rotationDeg = null) {
  const host = catalog.find(c=>c.cluster_id===first?.cluster_id)
  const stem = catalog.find(c=>c.cluster_id===second?.cluster_id)
  const normal = host?.faces.find(f=>f.id===first?.face_id)?.normal
  if (!normal || !host.display_frame || !stem?.display_frame) return null
  const count = (axes, direction) => {
    const values = axes.map(a=>a.start.reduce((s,x,i)=>s+x*direction[i],0)).sort((a,b)=>a-b)
    let layers = 0, previous = -Infinity
    for (const value of values) if (value-previous > .05) { layers++; previous = value }
    return layers
  }
  const {row,axis} = stem.display_frame
  const cross = [axis[1]*row[2]-axis[2]*row[1],axis[2]*row[0]-axis[0]*row[2],axis[0]*row[1]-axis[1]*row[0]]
  const angle = (rotationDeg ?? turns*90)*Math.PI/180
  const direction = row.map((v,i)=>v*Math.cos(angle)-cross[i]*Math.sin(angle))
  const sideLayers = count(host.display_frame.axes,normal), endLayers = count(stem.display_frame.axes,direction)
  const maximum = Math.min(sideLayers,Math.floor(endLayers/2))
  const slices = endLayers > 2*maximum && maximum === sideLayers ? maximum-1 : maximum
  return Math.max(0, Math.min(32, slices*(host.depth_step ?? 1)))
}

export function updateJoinHelp(panel, {loading, applying, previewLoading, preview, status}) {
  const tips = new Map()
  for (const help of panel.querySelectorAll('.tool-help, .tool-picking-hint')) {
    if (help.matches('[data-join-status]')) continue
    let target = help.previousElementSibling
    while (target?.matches('.tool-help, .tool-picking-hint')) target = target.previousElementSibling
    target ||= help.parentElement
    tips.set(target, [...(tips.get(target) || []), help.textContent.trim()])
    help.hidden = true
  }
  // Section help follows its descendants in DOM order. Apply it first so a
  // field's own guidance takes precedence over a generic enclosing hint.
  for (const [target, texts] of [...tips].reverse()) {
    target.title = texts.filter(Boolean).join(' · ')
    for (const control of target.querySelectorAll('input, select, button')) control.title = target.title
  }
  let box = panel.querySelector('[data-join-progress]')
  if (!box) {
    box = document.createElement('div'); box.dataset.joinProgress = ''
    box.innerHTML = '<label></label><progress max="3" aria-label="Join solution progress"></progress>'
    panel.querySelector('[data-join-status]').before(box)
  }
  const busy = loading || applying || previewLoading
  box.hidden = !busy && !preview?.valid
  const label = applying ? 'Applying checked solution…' : loading ? 'Loading cluster faces…' : preview?.valid ? 'Solution ready' : 'Checking attachments and geometry…'
  box.querySelector('label').textContent = label
  const bar = box.querySelector('progress')
  if (busy) bar.removeAttribute('value'); else bar.value = 3
  box.title = status
  const message = panel.querySelector('[data-join-status]')
  message.title = status
  message.hidden = true
  let info = panel.querySelector('[data-join-help]')
  if (!info) {
    info = document.createElement('button'); info.type = 'button'; info.className = 'def-btn'
    info.dataset.joinHelp = ''; info.textContent = 'ⓘ'; info.setAttribute('aria-label', 'Join details')
    message.before(info)
  }
  info.title = [status, panel.querySelector('[data-join-report]')?.textContent].filter(Boolean).join(' · ')
  info.setAttribute('aria-description', info.title)
}
