// @vitest-environment jsdom
import { expect, it, vi } from 'vitest'
import { fitTorsionalStiffness, initOxdnaTorque, initTorqueMetrics } from './oxdna_torsion.js'
import { downloadText, openMetricExportModal } from './metric_export_modal.js'
vi.mock('./metric_export_modal.js', () => ({ downloadHref: vi.fn(), downloadText: vi.fn(), openMetricExportModal: vi.fn() }))
import { torqueSelectionCenter } from '../scene/torque_selection_center.js'

it('edits the selected job with synchronized numerical and viewport axis controls', () => {
  document.body.innerHTML = '<details id="torque" open></details>'
  const mount = document.querySelector('#torque')
  const gizmo = { show: vi.fn(), select: vi.fn(), setPose: vi.fn(), setOnChange: vi.fn() }
  const onChange = vi.fn()
  const panel = initOxdnaTorque({ mount, gizmo, onChange,
    getDefaultCenter: () => [1, 2, 3], getSelectionCenter: () => [4, 5, 6],
  })
  panel.apply({ job_id: 'queued', run_config: {} }, true)
  mount.querySelector('[type=checkbox]').click()
  const x = mount.querySelector('[aria-label="Axis position X"]')
  expect(x.valueAsNumber).toBe(1)
  x.value = '9'
  x.dispatchEvent(new Event('input'))
  expect(gizmo.setPose).toHaveBeenLastCalledWith({
    kind: 'pose', position_nm: [9, 2, 3], rotation_deg: [0, 0, 0],
  })
  gizmo.setOnChange.mock.calls[0][0]({ kind: 'pose', position_nm: [7, 8, 9], rotation_deg: [23, 0, 0] })
  expect(x.valueAsNumber).toBe(7)
  expect(mount.querySelector('[aria-label="Axis rotation X"]').valueAsNumber).toBe(23)
  ;[...mount.querySelectorAll('button')].find(node => node.textContent === 'Center on Selection').click()
  expect(panel.settings()).toMatchObject({ drive: [], axis: { position_nm: [4, 5, 6], rotation_deg: [23, 0, 0] } })
  expect(onChange).toHaveBeenCalledTimes(4)
  expect(mount.querySelector('.oxdna-torsion-coordinates').open).toBe(false)
  expect(mount.textContent).not.toMatch(/Queue test|Fixed grip|Measure torque/)
})

it('centers a selected domain on the helical axis rather than on the backbone', () => {
  const state = { selection: { items: [{ kind: 'domain', strandId: 'strand', domainIndex: 0 }] },
    currentGeometry: [0, 4].map(z => ({ strand_id: 'strand', domain_index: 0, helix_id: 'helix',
      backbone_position: [2, 1, z], helical_site: { axis_point: [1, 1, z] } })),
  }
  expect(torqueSelectionCenter(state)).toEqual([1, 1, 2])
  state.currentGeometry = [[0, 0, 0], [1, 1, 0], [2, 0, 0]].map((point, i) => ({
    strand_id: 'strand', domain_index: 0, helix_id: 'helix', bp_index: i,
    backbone_position: [2, 1, i], helical_site: { axis_point: point },
  }))
  expect(torqueSelectionCenter(state)).toEqual([1, 1, 0])
})

it('shows saved torque settings read-only and restores editability when switching jobs', () => {
  document.body.innerHTML = '<details id="torque" open></details>'
  const mount = document.querySelector('#torque')
  const gizmo = { show: vi.fn(), select: vi.fn(), setPose: vi.fn(), setOnChange: vi.fn(), setSize: vi.fn(), setEditable: vi.fn() }
  const onChange = vi.fn()
  const panel = initOxdnaTorque({ mount, gizmo, onChange })
  const torsion = { mode: 'tangential', target: 3000, drive_stiffness: 7,
    axis: { kind: 'pose', position_nm: [1, 2, 3], rotation_deg: [-90, 0, 0] },
    drive: [{ kind: 'cluster', id: 'rim' }],
  }
  const job = { job_id: 'finished', status: 'completed', run_config: { torsion, torque_arrow_size: 175 } }
  panel.apply(job, false)
  const setup = mount.querySelector('.oxdna-torsion-setup')
  expect(setup.hidden).toBe(false)
  expect(mount.querySelector('select').value).toBe('tangential')
  expect(mount.querySelector('[aria-label="Axis position X"]').valueAsNumber).toBe(1)
  expect(mount.querySelector('[aria-label="Axis rotation X"]').valueAsNumber).toBe(-90)
  expect(panel.settings()).toEqual(torsion)
  expect(panel.arrowSize()).toBe(175)
  expect([...setup.querySelectorAll('input:not([type=range]):not(#oxdna-torque-drive-glow), select, button:not([data-protocol-editor])')].every(control => control.disabled)).toBe(true)
  expect(mount.querySelector('.oxdna-driven-sites-list').textContent).toContain('rim')
  expect(gizmo.show).toHaveBeenLastCalledWith(true)
  expect(gizmo.setEditable).toHaveBeenLastCalledWith(false)
  const slider = setup.querySelector('input[type=range]')
  expect(slider.disabled).toBe(false)
  slider.value = '250'
  slider.dispatchEvent(new Event('input'))
  expect(gizmo.setSize).toHaveBeenLastCalledWith(250)
  expect(gizmo.select).not.toHaveBeenCalled()
  expect(panel.settings()).toEqual(torsion)
  expect(job.run_config.torque_arrow_size).toBe(175)
  expect(onChange).not.toHaveBeenCalled()

  panel.apply({ ...job, job_id: 'queued', status: 'queued' }, true)
  expect([...setup.querySelectorAll('input, select, button')].every(control => !control.disabled)).toBe(true)
  panel.refresh({ ...job, job_id: 'queued', status: 'running' }, false)
  expect(setup.hidden).toBe(false)
  expect([...setup.querySelectorAll('input:not([type=range]):not(#oxdna-torque-drive-glow), select, button:not([data-protocol-editor])')].every(control => control.disabled)).toBe(true)
  panel.apply({ job_id: 'relax', run_config: {} }, false)
  expect(setup.hidden).toBe(true)
  expect(panel.settings()).toBeNull()
  panel.apply(job, false)
  expect(setup.hidden).toBe(false)
  expect(panel.settings()).toEqual(torsion)
  expect(panel.arrowSize()).toBe(250)
})

it('restores arrow size and keeps the axis visible while another open sidebar has focus', () => {
  document.body.innerHTML = '<details id="torque" open></details>'
  const mount = document.querySelector('#torque')
  const gizmo = { show: vi.fn(), select: vi.fn(), setPose: vi.fn(), setOnChange: vi.fn(), setSize: vi.fn() }
  const onChange = vi.fn()
  const panel = initOxdnaTorque({ mount, gizmo, onChange })
  const torsion = { axis: { kind: 'pose', position_nm: [1, 2, 3], rotation_deg: [0, 0, 0] } }
  panel.apply({ job_id: 'queued', run_config: { torsion, torque_arrow_size: 150 } }, true)
  const slider = mount.querySelector('input[type=range]')
  expect(slider.valueAsNumber).toBe(150)
  expect(gizmo.setSize).toHaveBeenLastCalledWith(150)
  slider.value = '210'
  slider.dispatchEvent(new Event('input'))
  expect(gizmo.setSize).toHaveBeenLastCalledWith(210)
  expect(gizmo.select).toHaveBeenCalled()
  expect(panel.arrowSize()).toBe(210)
  expect(onChange).toHaveBeenCalledOnce()
  const navigate = openPanels => window.dispatchEvent(new CustomEvent('nadoc:left-tab-change', {
    detail: { activeTab: 'scene', openPanels, navigationOnly: true },
  }))
  navigate(['scene', 'dynamics'])
  expect(gizmo.show).toHaveBeenLastCalledWith(true)
  navigate(['scene'])
  expect(gizmo.show).toHaveBeenLastCalledWith(false)
})

it('gives each helix equal weight when centering on a bundle', () => {
  const helixIds = ['h0', 'h1', 'h2', 'h3', 'h4', 'h5']
  const geometry = helixIds.flatMap((helix_id, i) => Array.from({ length: i + 1 }, () => ({
    helix_id, backbone_position: [i, 2, 0], helical_site: { axis_point: [i, 0, 0] },
  })))
  expect(torqueSelectionCenter({
    selection: { items: [{ kind: 'cluster', id: 'shaft' }] },
    currentDesign: { cluster_transforms: [{ id: 'shaft', helix_ids: helixIds }] },
    currentGeometry: geometry,
  })).toEqual([2.5, 0, 0])
})

it('makes the generated torque export available in Graphs and Metrics', async () => {
  document.body.innerHTML = '<div id="metrics"><button data-torque-generate>Generate</button><button data-torque-display>Display</button><button data-torque-export>Export</button><p role="status"></p><div data-torque-output></div></div>'
  const mount = document.querySelector('#metrics')
  let job = { job_id: 'j', status: 'completed', run_config: { torsion: {} } }
  const result = vi.fn(async () => ({ rows: [{}] }))
  const panel = initTorqueMetrics({ mount, getJob: () => job, result })
  const exportButton = mount.querySelector('[data-torque-export]')
  expect(exportButton.disabled).toBe(true)
  mount.querySelector('[data-torque-generate]').click()
  await vi.waitFor(() => expect(exportButton.disabled).toBe(false))
  expect(result).toHaveBeenCalledWith('j')
  job = { job_id: 'other' }
  panel.refresh()
  expect(mount.hidden).toBe(true)
})

it('fits the specimen reaction in pN nm per radian over the selected twist interval', () => {
  const points = [0, 1, 2, 3].map(twist_deg => ({ twist_deg, clamp_reaction_pn_nm: 6 + twist_deg * Math.PI / 180 * 120 }))
  points.push({ twist_deg: 5, clamp_reaction_pn_nm: 99 })
  const fit = fitTorsionalStiffness(points, 0, 3)
  expect(fit.slope).toBeCloseTo(120)
  expect(fit.r2).toBeCloseTo(1)
  expect(fitTorsionalStiffness(points, 1, 2)).toBeNull()
})

it('opens torque results in one dismissible popup and closes stale results on job changes', async () => {
  document.body.innerHTML = '<div id="metrics"><button data-torque-generate>Generate</button><button data-torque-display>Display</button><button data-torque-export>Export</button><p role="status"></p></div>'
  const canvas = vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null)
  const mount = document.querySelector('#metrics')
  let job = { job_id: 'torque-one', status: 'completed', run_config: { torsion: {} } }
  const data = { rows: [{ twist_deg: 3 }], fixture: { clamp_particles: 2 }, pairing_loss: [] }
  const panel = initTorqueMetrics({ mount, getJob: () => job, result: async () => data })
  const display = mount.querySelector('[data-torque-display]')
  mount.querySelector('[data-torque-generate]').click()
  await vi.waitFor(() => expect(display.disabled).toBe(false))
  display.click()
  display.click()
  expect(document.querySelectorAll('[role=dialog]')).toHaveLength(1)
  expect(document.querySelector('[role=dialog]').getAttribute('aria-label')).toContain('torque-one')
  expect(document.querySelector('[role=dialog]').textContent).toContain('Failure indicators')
  expect(document.querySelector('[role=dialog]').textContent).toContain('Fit torsional stiffness')
  expect(mount.querySelector('canvas')).toBeNull()
  expect(document.querySelector('[role=dialog] canvas').width).toBe(760)
  window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
  expect(document.querySelector('[role=dialog]')).toBeNull()
  expect(document.activeElement).toBe(display)
  display.click()
  job = { job_id: 'torque-two', status: 'completed', run_config: { torsion: {} } }
  panel.refresh()
  expect(document.querySelector('[role=dialog]')).toBeNull()
  expect(display.disabled).toBe(true)
  job.job_id = 'torque-one'
  panel.refresh()
  display.click()
  document.querySelector('[role=dialog] [aria-label=Close]').click()
  expect(document.querySelector('[role=dialog]')).toBeNull()
  canvas.mockRestore()
})


it('exports the captured job even if selection changes while choosing export options', async () => {
  document.body.innerHTML = '<div id="metrics"><button data-torque-generate>Generate</button><button data-torque-display>Display</button><button data-torque-export>Export</button><p role="status"></p></div>'
  const mount = document.querySelector('#metrics')
  let job = { job_id: 'original', status: 'completed', run_config: { torsion: {} } }
  let choose
  openMetricExportModal.mockImplementationOnce(() => new Promise(resolve => { choose = resolve }))
  const panel = initTorqueMetrics({ mount, getJob: () => job, result: async () => ({ rows: [{ step: 100, twist_deg: 3 }] }) })
  mount.querySelector('[data-torque-generate]').click()
  const button = mount.querySelector('[data-torque-export]')
  await vi.waitFor(() => expect(button.disabled).toBe(false))
  button.click()
  job = { job_id: 'different' }
  panel.refresh()
  choose({ data: true })
  await vi.waitFor(() => expect(downloadText).toHaveBeenCalledWith('nadoc-torque.csv', 'step,twist_deg\n100,3'))
})

it('activates a loading protocol and reopens them read-only', () => {
  document.body.innerHTML = '<details id="torque" open></details>'
  const mount=document.querySelector('#torque'),change=vi.fn()
  const panel=initOxdnaTorque({mount,onChange:change})
  const config={mode:'tangential',target:300,axis:{kind:'pose',position_nm:[0,0,0],rotation_deg:[0,0,0]},drive:[],drive_stiffness:5}
  panel.apply({job_id:'a',run_config:{torsion:config,steps:2000}},true)
  mount.querySelector('[data-protocol-editor]').click()
  const input=document.querySelector('[aria-label="Segment 1 Value (pN·nm)"]');input.value='-100';input.dispatchEvent(new Event('input'))
  ;[...document.querySelectorAll('button')].find(b=>b.textContent==='Save protocol').click()
  expect(panel.settings()).toMatchObject({...config,protocol_draft:{enabled:true,channel:'torque',segments:[{kind:'hold',value:-100,steps:2000}]}})
  expect(change).toHaveBeenCalledTimes(1)
  const saved=panel.settings()
  panel.apply({job_id:'a',status:'completed',run_config:{torsion:saved}},false)
  mount.querySelector('[data-protocol-editor]').click()
  expect(document.querySelector('.protocol-editor input').disabled).toBe(true)
  panel.apply({job_id:'b',run_config:{}},true)
  expect(document.querySelector('.protocol-editor')).toBeNull()
})

it('saving a draft preserves a legacy axis definition verbatim',()=>{
  document.body.innerHTML='<details id="torque" open></details>'
  const mount=document.querySelector('#torque'),panel=initOxdnaTorque({mount})
  const original={mode:'rotation',target:10,axis:'auto',drive:[],drive_stiffness:5}
  panel.apply({job_id:'legacy',run_config:{torsion:original}},true)
  mount.querySelector('[data-protocol-editor]').click()
  ;[...document.querySelectorAll('button')].find(b=>b.textContent==='Save protocol').click()
  expect(panel.settings()).toMatchObject(original)
  expect(panel.settings().protocol_draft.channel).toBe('rotation')
})

it('persists Maintain torque, restores legacy defaults and disables editing on finished jobs', () => {
  document.body.innerHTML = '<details id="torque" open></details>'
  const mount=document.querySelector('#torque'),onChange=vi.fn()
  const panel=initOxdnaTorque({mount,onChange})
  const torsion={mode:'tangential',target:5,axis:{kind:'pose',position_nm:[0,0,0],rotation_deg:[0,0,0]},drive:[]}
  panel.apply({job_id:'a',run_config:{torsion}},true)
  const checkbox=mount.querySelector('[aria-label="Maintain torque"]')
  expect(checkbox.checked).toBe(false)
  checkbox.click()
  expect(panel.settings().redistribute).toBe(true)
  expect(onChange).toHaveBeenCalledTimes(1)
  panel.apply({job_id:'a',status:'completed',run_config:{torsion:{...torsion,redistribute:true}}},false)
  expect(checkbox.checked).toBe(true)
  expect(checkbox.disabled).toBe(true)
  panel.apply({job_id:'b',run_config:{torsion}},true)
  expect(checkbox.checked).toBe(false)
  expect(panel.settings()).not.toHaveProperty('redistribute')
})

it('transports a completed job axis with the display and restores authored pose without saving', () => {
 document.body.innerHTML='<details id="torque" open></details>'
 const gizmo={show:vi.fn(),setPose:vi.fn(),setOnChange:vi.fn(),setSize:vi.fn()}
 const onChange=vi.fn(), mount=document.querySelector('#torque')
 const panel=initOxdnaTorque({mount,gizmo,onChange})
 const axis={kind:'pose',position_nm:[1,2,3],rotation_deg:[0,0,0]}
 panel.apply({job_id:'axis-complete',run_config:{torsion:{axis}}},false)
 window.dispatchEvent(new CustomEvent('nadoc:torque-display-axis',{detail:{jobId:'axis-complete',value:{position_nm:[9,8,7],direction:[0,1,0]}}}))
 expect(gizmo.setPose.mock.lastCall[0].position_nm).toEqual([9,8,7])
 expect(panel.settings().axis).toEqual(axis)
 const size=mount.querySelector('[aria-label="Arrow size"]');size.value='230';size.dispatchEvent(new Event('input'))
 expect(gizmo.setSize).toHaveBeenLastCalledWith(230)
 expect(onChange).not.toHaveBeenCalled()
 window.dispatchEvent(new CustomEvent('nadoc:torque-display-axis',{detail:{jobId:null,value:null}}))
 expect(gizmo.setPose).toHaveBeenLastCalledWith(axis)
})

it('centers and edits in displayed coordinates while persisting canonical pose and preserving direction',()=>{
 document.body.innerHTML='<details id="torque" open></details>'
 const mount=document.querySelector('#torque'),onChange=vi.fn()
 const gizmo={show:vi.fn(),setPose:vi.fn(),setOnChange:vi.fn(),setEditable:vi.fn(),select:vi.fn()}
 const panel=initOxdnaTorque({mount,gizmo,onChange,getSelectionCenter:()=>[16,32,44]})
 panel.apply({job_id:'queued-frame',run_config:{torsion:{axis:{kind:'pose',position_nm:[2,3,4],rotation_deg:[0,90,0]}}}},true)
 const frame={rotation:[[0,-1,0],[1,0,0],[0,0,1]],translation_nm:[20,30,40]}
 window.dispatchEvent(new CustomEvent('nadoc:torque-display-axis',{detail:{jobId:'queued-frame',editFrame:frame,value:{position_nm:[17,32,44],direction:[0,1,0]}}}))
 expect(mount.querySelector('[aria-label="Axis position X"]').valueAsNumber).toBe(17)
 ;[...mount.querySelectorAll('button')].find(b=>b.textContent==='Center on Selection').click()
 expect(panel.settings().axis.position_nm).toEqual([2,4,4])
 expect(gizmo.setPose.mock.lastCall[0].position_nm).toEqual([16,32,44])
 const saved=panel.settings().axis
 expect(saved.rotation_deg[1]).toBeCloseTo(90)
 const x=mount.querySelector('[aria-label="Axis position X"]');x.value='15';x.dispatchEvent(new Event('input'))
 expect(panel.settings().axis.position_nm).toEqual([2,5,4])
 gizmo.setOnChange.mock.calls[0][0]({...gizmo.setPose.mock.lastCall[0],position_nm:[14,32,44]})
 expect(panel.settings().axis.position_nm).toEqual([2,6,4])
 window.dispatchEvent(new CustomEvent('nadoc:torque-display-axis',{detail:{jobId:'queued-frame',value:null}}))
 expect(x.disabled).toBe(true)
 expect(onChange).toHaveBeenCalledTimes(3)
 window.dispatchEvent(new CustomEvent('nadoc:torque-display-axis',{detail:{jobId:null,value:null}}))
 expect(x.disabled).toBe(false);expect(x.valueAsNumber).toBe(2)
})


it('allows copied protocol jobs to toggle torque and redistribution and change control mode',()=>{
 document.body.innerHTML='<details id="torque" open></details>'
 const mount=document.querySelector('#torque'),onChange=vi.fn()
 const panel=initOxdnaTorque({mount,onChange})
 const draft={version:1,enabled:true,channel:'torque',segments:[{kind:'ramp',from:0,to:500,steps:2000000}]}
 panel.apply({job_id:'copy',run_config:{torsion:{mode:'tangential',redistribute:true,target:5,drive_stiffness:5,axis:{kind:'pose',position_nm:[0,0,0],rotation_deg:[0,90,0]},protocol_draft:draft}}},true)
 const boxes=mount.querySelectorAll('input[type=checkbox]'),enable=boxes[0],maintain=boxes[1],mode=mount.querySelector('select')
 expect(enable.disabled).toBe(false);expect(maintain.disabled).toBe(false);expect(mode.disabled).toBe(false)
 maintain.checked=false;maintain.dispatchEvent(new Event('change'))
 expect(panel.settings().redistribute).toBeUndefined()
 expect(panel.settings().protocol_draft.enabled).toBe(true)
 mode.value='rotation';mode.dispatchEvent(new Event('change'))
 expect(panel.settings()).toMatchObject({mode:'rotation',protocol_draft:{...draft,enabled:false}})
 expect(draft.enabled).toBe(true)
 enable.checked=false;enable.dispatchEvent(new Event('change'));expect(panel.settings()).toBeNull()
 enable.checked=true;enable.dispatchEvent(new Event('change'));expect(panel.settings().mode).toBe('rotation')
 expect(onChange).toHaveBeenCalledTimes(4)
 panel.refresh({job_id:'copy'},false);expect(mode.disabled).toBe(true)
})


it('replaces the scalar control with an equivalent active legacy loading protocol',()=>{
 document.body.innerHTML='<details id="torque" open></details>'
 const mount=document.querySelector('#torque'),panel=initOxdnaTorque({mount})
 const original={mode:'tangential',target:37,drive_stiffness:5,axis:{kind:'pose',position_nm:[0,0,0],rotation_deg:[0,0,0]},drive:[]}
 panel.apply({job_id:'old-constant',run_config:{steps:42000,torsion:original}},true)
 expect(panel.settings().protocol_draft).toEqual({version:1,enabled:true,channel:'torque',segments:[{kind:'hold',value:37,steps:42000}]})
 expect(panel.valid()).toBe(true)
 expect(mount.querySelectorAll('.oxdna-torsion-setup > label input[type=number]')).toHaveLength(1) // stiffness only
 const maintain=mount.querySelector('[aria-label="Maintain torque"]')
 expect(maintain.parentElement.classList.contains('oxdna-torque-enable')).toBe(true)
 panel.apply({job_id:'completed',run_config:{steps:42000,torsion:original}},false)
 expect(panel.settings()).toEqual(original)
})

it('requires a matching active protocol and opens the new control mode in its own units',()=>{
 document.body.innerHTML='<details id="torque" open></details>'
 const mount=document.querySelector('#torque'),panel=initOxdnaTorque({mount})
 panel.apply({job_id:'editable',run_config:{steps:42000,torsion:{mode:'tangential',target:37,axis:'auto'}}},true)
 const mode=mount.querySelector('select');mode.value='rotation';mode.dispatchEvent(new Event('change'))
 expect(panel.valid()).toBe(false)
 expect(panel.settings().protocol_draft.channel).toBe('torque')
 mount.querySelector('[data-protocol-editor]').click()
 expect(document.querySelector('[aria-label="Segment 1 To (°)"]')).not.toBeNull()
 ;[...document.querySelectorAll('button')].find(b=>b.textContent==='Save protocol').click()
 expect(panel.valid()).toBe(true)
 expect(panel.settings().protocol_draft).toMatchObject({enabled:true,channel:'rotation',segments:[{kind:'ramp',from:0,to:10,steps:42000}]})
 expect(mount.querySelector('[role=status]').textContent).toBe('')
})


it('preserves unsaved popup edits through same-job autosave refreshes',()=>{
 document.body.innerHTML='<details id="torque" open></details>'
 const mount=document.querySelector('#torque'),panel=initOxdnaTorque({mount})
 const job={job_id:'autosave',run_config:{steps:42000,torsion:{mode:'tangential',target:37,axis:'auto'}}}
 panel.apply(job,true);mount.querySelector('[data-protocol-editor]').click()
 const input=document.querySelector('[aria-label="Segment 1 Value (pN·nm)"]')
 input.value='84';input.dispatchEvent(new Event('input'))
 panel.apply(job,true)
 expect(document.querySelector('[aria-label="Segment 1 Value (pN·nm)"]').value).toBe('84')
 ;[...document.querySelectorAll('button')].find(b=>b.textContent==='Save protocol').click()
 expect(panel.settings().protocol_draft.segments[0].value).toBe(84)
 mount.querySelector('[data-protocol-editor]').click();panel.apply({...job,job_id:'other'},true)
 expect(document.querySelector('.protocol-editor')).toBeNull()
})

it('clears every torque overlay on card close and deselection, including late trajectory events', async () => {
  const { initAnchorGlow } = await import('../scene/anchor_glow.js')
  const { initTorqueDriveGlow } = await import('../scene/torque_drive_glow.js')
  const { initTorqueForceArrows } = await import('../scene/torque_force_arrows.js')
  const { Scene } = await import('three')
  document.body.innerHTML = '<details id="torque" open></details>'
  const mount = document.querySelector('#torque')
  const emit = (name, detail) => window.dispatchEvent(new CustomEvent(name, { detail }))
  const base = { kind: 'base', helixId: 'h', bp: 0, direction: 'FORWARD' }
  const entries = [{ pos: { x: 2, y: 0, z: 0 }, nuc: { helix_id: 'h', bp_index: 0, direction: 'FORWARD' } }]
  const shown = { anchors: [], drive: [] }
  const renderer = { getBackboneEntries: () => entries,
    setAnchorGlow: e => { shown.anchors = e }, clearAnchorGlow: () => { shown.anchors = [] },
    setTorqueDriveGlow: e => { shown.drive = e }, clearTorqueDriveGlow: () => { shown.drive = [] } }
  let design = { id: 'first-document' }
  const subscribers = []
  const store = { getState: () => ({ currentDesign: design }), subscribe(fn) { subscribers.push(fn) } }
  const anchors = initAnchorGlow({ designRenderer: renderer, store, followTorqueVisibility: true })
  initTorqueDriveGlow({ designRenderer: renderer, store })
  const scene = new Scene()
  initTorqueForceArrows({ scene, designRenderer: renderer, store })
  const gizmo = { show: vi.fn(), setPose: vi.fn(), setOnChange: vi.fn() }
  const panel = initOxdnaTorque({ mount, gizmo })
  const job = { job_id: 'visibility', run_config: { torsion: { mode: 'tangential', target: 200,
    axis: { kind: 'pose', position_nm: [0, 0, 0], rotation_deg: [0, 0, 0] }, drive: [base] } } }
  panel.apply(job, false)
  anchors.setAnchors([base])
  emit('nadoc:anchors-change', { engine: 'oxdna-drive', anchors: [base], highlighted: [base] })
  const frame = () => emit('nadoc:torque-display-axis', { jobId: job.job_id, value: { position_nm: [0, 0, 0], direction: [0, 0, 1] }, forces: [{ position_nm: [2, 0, 0], force_pn: [0, 1, 0] }] })
  frame()
  expect(shown.anchors).toHaveLength(1)
  expect(shown.drive).toHaveLength(1)
  expect(scene.getObjectByName('torque-force-arrows').visible).toBe(true)
  mount.open = false; mount.dispatchEvent(new Event('toggle'))
  anchors.setAnchors([base]); emit('nadoc:display-rebuilt', {}); frame()
  expect(shown).toEqual({ anchors: [], drive: [] })
  expect(gizmo.show).toHaveBeenLastCalledWith(false)
  expect(scene.getObjectByName('torque-force-arrows').visible).toBe(false)
  mount.open = true; mount.dispatchEvent(new Event('toggle'))
  expect(shown.anchors).toHaveLength(1)
  expect(shown.drive).toHaveLength(1)
  // Poll refresh must clear old job state even before the shared run cards apply.
  panel.refresh(null, false); anchors.setAnchors([base]); frame()
  expect(panel.settings()).toBe(null)
  expect(shown).toEqual({ anchors: [], drive: [] })
  expect(gizmo.show).toHaveBeenLastCalledWith(false)
  expect(scene.getObjectByName('torque-force-arrows').visible).toBe(false)
  panel.apply(job, false); mount.open = false; mount.dispatchEvent(new Event('toggle'))
  emit('nadoc:simulation-engine', { engine: 'namd' }); anchors.setAnchors([base])
  expect(shown.anchors).toHaveLength(1)
  emit('nadoc:simulation-engine', { engine: 'oxdna' }); panel.refresh(null, false)
  design = { id: 'new-document' }; subscribers.forEach(fn => fn())
  anchors.setAnchors([base])
  expect(shown.anchors).toHaveLength(1) // New document's ordinary pre-job setup.
})
