/** Read-only native-operation comparison; never writes the active document. */
import { createAttachmentReviewViewer } from './geometry_review_viewer.js'
import { auditStrandColorMap, auditDefectRows, copyAuditCameraState } from './molecular_placement_audit.js'

export function mountGeometryReview(host, evidence) {
  host.innerHTML = `<h2>Gold attachment — maximum anchor distance</h2>
    <p class="gr-notice">Current: automatic Attach to Overhang. Candidate: Move/Rotate to a fully extended center, then Attach to Overhang with that center fixed. Isolated proposal; production placement is unchanged.</p>
    <p>The gold center should move farther from the covalent root while preserving attachment closure and both viewer/export root bonds. Cyan is Current; magenta is Candidate. Gold spheres show the complete cores.</p>
    <div class="gr-toolbar" data-ref="focus-tools" style="display:none"><button data-ref="focus">Focus attachments</button><button data-ref="fit">Fit full design</button><span>Yellow circles mark covalent roots; colored lines mark the attached duplexes.</span></div><div class="gr-grid"></div><h2>Attachment measurements (nm)</h2><div data-ref="metrics"></div>
    <h2>Exact atom diagnostics</h2><div data-ref="diagnostics"></div><ul data-ref="defects"></ul>
    <h2>Construction sequence</h2><ol data-ref="construction"></ol><h2>Limits</h2><ul data-ref="limits"></ul>`
  if (evidence.multi_anchor) {
    host.querySelector('h2').textContent = evidence.label
    host.querySelector('.gr-notice').textContent = evidence.notice
    host.querySelector('.gr-notice').nextElementSibling.textContent += ' Displacement arrows are sampled for readability; the atom overlays remain complete.'
  }
  const ref = name => host.querySelector(`[data-ref="${name}"]`)
  const bundle = { ...evidence, show_nanoparticles: true, max_displacement_vectors: evidence.multi_anchor ? 128 : undefined,
    strand_colors: auditStrandColorMap({ ...evidence, nucleotides: evidence.current.nucleotides }) }
  const viewers = []
  let synchronizing = false, disposed = false
  const sync = source => {
    if (synchronizing) return
    synchronizing = true
    try { for (const target of viewers) if (target !== source) { copyAuditCameraState(source, target); target.controls.update() } }
    finally { synchronizing = false }
  }
  const dispose = () => { if (disposed) return; disposed = true; for (const v of viewers) v.dispose(); host.replaceChildren() }
  try {
    for (const [id, title] of [['current','Current'],['candidate','Candidate — not approved'],['difference','Displacement overlay'],['defects','Exact defects']]) {
      const panel = document.createElement('section'); panel.className = 'gr-panel'
      panel.innerHTML = `<div class="gr-bar"><h2></h2><select aria-label="${id} representation"><option value="full">Full</option><option value="ballstick">Ball and Stick</option></select></div><div class="gr-view"></div>`
      panel.querySelector('h2').textContent = title
      host.querySelector('.gr-grid').append(panel)
      const v = createAttachmentReviewViewer(panel.querySelector('.gr-view'), id, bundle, 'full')
      viewers.push(v)
      v.controls.addEventListener('change', () => sync(v))
      panel.querySelector('select').onchange = e => v.setRepresentation(e.target.value)
    }
    sync(viewers[0])
    if (evidence.multi_anchor) {
      ref('focus-tools').style.display = 'flex'
      ref('focus').onclick = () => { viewers[0].focusAttachments(); sync(viewers[0]) }
      ref('fit').onclick = () => { viewers[0].fit(); sync(viewers[0]) }
    }
    const table = (name, rows) => {
      const t = document.createElement('table')
      for (const fields of rows) { const row = t.insertRow(); for (const v of fields) row.insertCell().textContent = String(v) }
      ref(name).append(t)
    }
    const m = evidence.measurements
    const keys = ['anchor_distance_nm','upper_bound_nm','core_clearance_nm','duplex_clearance_nm','joint_error_nm']
    const labels = ['Root → center','Geometric maximum','Gold core clearance','Duplex clearance','Graft closure error']
    if (evidence.multi_anchor) {
      const rows = [['Measurement','Current','Candidate','Change']]
      const add = (label,a,b) => rows.push([label,a.toFixed(9),b.toFixed(9),(b-a).toFixed(9)])
      add('Nearest anchor → center',m.current.nearest_anchor_nm,m.candidate.nearest_anchor_nm)
      add('Gold core clearance',m.current.core_clearance_nm,m.candidate.core_clearance_nm)
      for (let i=0; i<m.current.anchors.length; i++) {
        const a=m.current.anchors[i], b=m.candidate.anchors[i]
        add(`Attachment ${i+1}: root → center`,a.distance_nm,b.distance_nm)
        add(`Attachment ${i+1}: closure error`,a.closure_nm,b.closure_nm)
        add(`Attachment ${i+1}: duplex clearance`,a.duplex_clearance_nm,b.duplex_clearance_nm)
        for (const builder of ['viewer','export']) add(`Attachment ${i+1}: ${builder} root bond`,a.roots_nm[builder],b.roots_nm[builder])
      }
      table('metrics',rows)
    } else {
    table('metrics', [['Measurement','Current','Candidate','Change'], ...keys.map((k,i) => [labels[i], m.current[k].toFixed(6),m.candidate[k].toFixed(6),(m.candidate[k]-m.current[k]).toFixed(6)]),
      ...['viewer','export'].map(k => [`${k} root bond`,m.current.roots_nm[k].toFixed(9),m.candidate.roots_nm[k].toFixed(9),(m.candidate.roots_nm[k]-m.current.roots_nm[k]).toFixed(9)])])
    }
    table('diagnostics', [['Measurement','Current','Candidate'],
      ['Heavy-atom clashes',evidence.current.diagnostics.n_clashes,evidence.candidate.diagnostics.n_clashes],
      ['Ring piercings',evidence.current.diagnostics.piercing.n_pierced,evidence.candidate.diagnostics.piercing.n_pierced],
      ['Moved atoms',0,evidence.displacement.n_displaced],['Maximum atom displacement (nm)',0,evidence.displacement.max_nm.toFixed(6)]])
    for (const [name, rows] of [['construction',evidence.construction],['limits',evidence.limitations],['defects',auditDefectRows(bundle).map(r=>r.text)]]) {
      for (const text of rows) { const li = document.createElement('li'); li.textContent = text; ref(name).append(li) }
    }
  } catch (error) { dispose(); throw error }
  return { dispose, isRendered: () => !disposed && viewers.length === 4 && viewers.every(v=>v.isRendered()) }
}
