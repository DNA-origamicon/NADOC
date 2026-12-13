import { beforeEach, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { createMockStore } from '../test-helpers/mock_store.js'

let callbacks
vi.mock('./protein_gizmo.js', () => ({ initProteinGizmo: vi.fn((store, controls, hooks) => {
  callbacks = hooks
  let id = null
  return { attach: vi.fn(next => { id = next }), getAttachmentId: () => id,
    isAttached: () => id !== null, commit: vi.fn(), reset: vi.fn(), cancel: vi.fn(), detach: vi.fn(() => { id = null }) }
}) }))
vi.mock('../api/client.js', () => ({ patchNanoparticle: vi.fn(), deleteNanoparticle: vi.fn(), getNanoparticleMotionConstraints: vi.fn().mockResolvedValue([]) }))
import { initNanoparticleSubsystem } from './nanoparticle_subsystem.js'

beforeEach(() => { document.body.innerHTML = '<button id="mr-apply-btn"></button>' })
function setup(bound = false) {
  const particle = { id: 'np', kind: 'gold_nanosphere', visible: true, diameter_nm: 10,
    pose: { values: [1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1] } }
  const records = [{ strand_id: 'free', helix_id: 'free-h', site_local: [1,0,0] }]
  if (bound) records.push({ strand_id: 'bound', helix_id: 'duplex-h', site_local: [0,1,0],
    bound_overhang_id: 'oh', backbone_attachment_local_nm: [0,5.7,0] })
  const state = { translateRotateActive: true, selection: { items: [{kind:'nanoparticle',id:'np'}], primary: {kind:'nanoparticle',id:'np'} },
    currentDesign: { nanoparticles: [particle], nanoparticle_conjugations: [{ nanoparticle_id:'np', attach_end:'5p', scheme:'direct_thiol', spacer_nm:.7, surface_strands:records }],
      nanoparticle_connection_versions: bound ? [{nanoparticle_id:'np',applied:true,overhang_id:'oh',strand_id:'bound',constraint_root_nm:[0,0,0],constraint_radius_nm:5.7}] : [],
      cluster_transforms: bound ? [{overhang_duplex_driver_id:'oh',helix_ids:['duplex-h'],domain_ids:[{strand_id:'bound',domain_index:0},{strand_id:'host',domain_index:1}]}] : [] },
    currentGeometry: [{ strand_id:'free',helix_id:'free-h',is_five_prime:true,backbone_position:[5.7,0,0] },
      {strand_id:'bound',helix_id:'duplex-h',is_five_prime:true,backbone_position:[0,5.7,0]},
      {strand_id:'host',helix_id:'duplex-h',overhang_id:'oh',bp_index:0,is_three_prime:true,backbone_position:[0,0,0]}] }
  const store = createMockStore(state)
  const ctrl = { captureClusterBase: vi.fn(), applyClusterTransform: vi.fn() }
  const renderer = { captureClusterBase: vi.fn(), applyClusterTransform: vi.fn(), getHelixCtrl:()=>ctrl }
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(), canvas = document.createElement('canvas')
  const selectionController = { replace: vi.fn(), clear: vi.fn() }
  const sub = initNanoparticleSubsystem({scene,store,controls:{},camera,canvas,selectionController,designRenderer:renderer})
  return {sub,ctrl,renderer,scene,store,camera,canvas,selectionController}
}

it('identifies the right-clicked nanoparticle by saved order, including hidden particles', () => {
  const {store,scene,camera,canvas,selectionController} = setup()
  const original = store.getState().currentDesign, particle = original.nanoparticles[0]
  store.setState({ currentDesign: { ...original, nanoparticles: [
    { ...particle, id: 'hidden', visible: false }, particle,
  ] } })
  camera.position.set(0, 0, 40); camera.lookAt(0, 0, 0); camera.updateMatrixWorld()
  scene.updateMatrixWorld(true)
  canvas.getBoundingClientRect = () => ({ left: 0, top: 0, width: 100, height: 100 })
  const open = () => canvas.dispatchEvent(new MouseEvent('contextmenu', { clientX: 50, clientY: 50, button: 2 }))
  open()
  const heading = document.querySelector('.nanoparticle-context-heading')
  expect(heading.textContent).toBe('Nanoparticle 2')
  expect(heading.title).toBe('Persistent ID: np')
  expect(selectionController.replace).toHaveBeenCalledWith([{ kind: 'nanoparticle', id: 'np' }])
  expect(document.querySelector('.nanoparticle-context-menu').textContent).toContain('Attach to overhang')
  expect(heading.tagName).toBe('DIV')
  // Deletion changes the ordinal, never the persistent identity or action target.
  store.setState({ currentDesign: original })
  open()
  expect(document.querySelector('.nanoparticle-context-heading').textContent).toBe('Nanoparticle 1')
  expect(document.querySelector('.nanoparticle-context-heading').title).toBe('Persistent ID: np')
})
it('moves the free corona and its surface connectors with the particle in preview', () => {
  const {sub,renderer} = setup()
  callbacks.onLiveStart('np')
  const pivot = new THREE.Vector3(), position = new THREE.Vector3(2,3,4), rotation = new THREE.Quaternion()
  callbacks.onLive(new THREE.Matrix4().makeTranslation(2,3,4), {pivot,position,rotation})
  expect(renderer.captureClusterBase).toHaveBeenCalledWith(['free-h'])
  expect(renderer.applyClusterTransform).toHaveBeenCalledWith(['free-h'],pivot,position,rotation)
  expect(sub.meshes.get('np').getWorldPosition(new THREE.Vector3()).toArray()).toEqual([2,3,4])
  expect(sub.connectorRoot.children[0].matrix.elements.slice(12,15)).toEqual([2,3,4])
  // Apply belongs to the shared session; no competing direct commit listener.
  document.getElementById('mr-apply-btn').click()
  expect(sub.gizmo.commit).not.toHaveBeenCalled()
})
it('appends the bound duplex snapshot without erasing the free corona snapshot', () => {
  const {ctrl,renderer} = setup(true)
  callbacks.onLiveStart('np')
  expect(renderer.captureClusterBase).toHaveBeenCalledWith(['free-h'])
  expect(ctrl.captureClusterBase).toHaveBeenCalledWith(['duplex-h'], expect.any(Array), true)
})
it('reports the actual constrained transform back to the numeric panel', () => {
  const {sub} = setup()
  const panel = {setTransformValues:vi.fn()}
  sub.setMoveRotatePanel(panel)
  callbacks.onTransform([1,2,3], [0,0,Math.sin(Math.PI/4),Math.cos(Math.PI/4)])
  expect(panel.setTransformValues.mock.lastCall.slice(0,3)).toEqual([1,2,3])
  expect(panel.setTransformValues.mock.lastCall[5]).toBeCloseTo(90)
})

it('retains unchanged nanoparticle resources and updates the moved native sphere and connector', () => {
  const { sub, store } = setup()
  const first = store.getState(), np = first.currentDesign.nanoparticles[0]
  const other = { ...np, id: 'other' }
  store.setState({ currentDesign: { ...first.currentDesign, nanoparticles: [np, other] } })
  const movingMesh = sub.meshes.get('np'), keepMesh = sub.meshes.get('other')
  const keepGeometry = keepMesh.geometry, movingGeometry = movingMesh.geometry
  const oldConnector = sub.connectorRoot.children[0], disposed = vi.spyOn(oldConnector.geometry, 'dispose')
  const live = store.getState(), values = [...np.pose.values]; values[3] = 2
  store.setState({ currentDesign: { ...live.currentDesign,
    nanoparticles: [{ ...np, pose: { values } }, other] },
  currentGeometry: live.currentGeometry.map(n => n.strand_id === 'free'
    ? { ...n, backbone_position: [7.7, 0, 0] } : n) })
  expect(sub.meshes.get('np')).toBe(movingMesh)
  expect(movingMesh.geometry).toBe(movingGeometry)
  expect(movingMesh.getWorldPosition(new THREE.Vector3()).toArray()).toEqual([2, 0, 0])
  expect(sub.meshes.get('other')).toBe(keepMesh)
  expect(keepMesh.geometry).toBe(keepGeometry)
  expect(disposed).toHaveBeenCalledOnce()
  expect(sub.connectorRoot.children).toHaveLength(1)
  expect(sub.connectorRoot.children[0].userData.backbonePosition).toEqual([7.7, 0, 0])
})

it('uses compact recorded gold centers and restores native positions without changing the document', () => {
  const {sub} = setup()
  sub.applyOxdnaCoreFrame([['__gold__',0]], new Float32Array([10,20,30,1,0,0]))
  expect(sub.getQuenchingParticles()[0].pos.toArray()).toEqual([10,20,30])
  expect(sub.getQuenchingParticles()[0].pose.values.slice(0,4)).toEqual([1,0,0,0])
  sub.clearOxdnaPoses()
  expect(sub.getQuenchingParticles()[0].pos.toArray()).toEqual([0,0,0])
})

it('does not replace the Appearance studio gold when selection or fluorescence refreshes the particle', () => {
  const {sub,scene} = setup()
  let mesh=null;scene.traverse(o=>{if(o.userData?.nanoparticleId==='np'&&o.isMesh&&!mesh)mesh=o})
  expect(mesh).toBeTruthy()
  const studio = new THREE.MeshPhysicalMaterial({ metalness: 1, roughness: .16 })
  mesh.material = studio
  const restored = []
  mesh.userData.setPhotoEditorMaterial = m => restored.push(m)
  sub.setFluorescence(false)
  expect(mesh.material).toBe(studio)
  expect(restored.at(-1).emissiveIntensity).toBeCloseTo(.35)   // selected editor material queued for exit
  delete mesh.userData.setPhotoEditorMaterial
  sub.setFluorescence(false)
  expect(mesh.material).not.toBe(studio)                       // outside Appearance: editor material applies
})
