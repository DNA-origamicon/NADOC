import { expectPartResponse } from '../shared/part_sync.js'
import { getDocId } from '../shared/doc_id.js'
import { joinAngles, phaseAngleRange, validPhaseAngle } from '../ui/join_angle.js'
import { joinDepthLimit, phaseDepthLimit } from '../ui/join_solve_display.js'
import { createJoinArrangements } from './join_arrangements.js'
import { helixDisplayLabel } from '../ui/design_display_labels.js'
/** Native cluster Join: backend-owned ports, pose preview and atomic scaffold splice. */
import * as THREE from 'three'
import { createJoinFacePicker } from './join_face_picker.js'
import { createCornerPreview } from './corner_preview.js'
import { phaseJoinDrag } from './phase_join_drag.js'
import { endSidePreview } from './end_side_preview.js'
import { createCornerAnchor } from './corner_anchor.js'
import { endSideLayout, endSidePose, joinPivot } from './end_side_layout.js'
import { joinDirectionCompatibility } from './join_direction_compatibility.js'
import { joinAxisPaths } from './join_axis_paths.js'
import { createJoinMovement } from './cluster_join_movement.js'
import { createClusterJoinPanel } from '../ui/cluster_join_panel.js'
import { clusterJoinNativeSignature as nativeSignature } from './cluster_join_document.js'

const OTHER_TOOLS = ['forceXoverActive', 'sweepActive', 'deformToolActive', 'translateRotateActive', 'nucleotideTransformActive']
const finitePoint = point => Array.isArray(point) && point.length === 3 && point.every(Number.isFinite)
const siteKey = site => `${site.cluster_id}/${site.id}`
const describe = value => typeof value === 'string' ? value : value?.message || value?.detail || JSON.stringify(value)
function disposeLayer(group) {
  group.traverse(object => {
    object.geometry?.dispose()
    for (const material of Array.isArray(object.material) ? object.material : [object.material]) material?.dispose()
  })
  group.clear()
}
function polylineTube(points, color, radius = 0.24, opacity = 1) {
  const vertices = points.filter(finitePoint).map(point => new THREE.Vector3(...point))
  if (vertices.length < 2) return null
  const path = new THREE.CurvePath()
  for (let i = 1; i < vertices.length; i++) if (vertices[i].distanceToSquared(vertices[i - 1]) > 1e-12) path.add(new THREE.LineCurve3(vertices[i - 1], vertices[i]))
  if (!path.curves.length) return null
  return new THREE.Mesh(new THREE.TubeGeometry(path, Math.min(2048, Math.max(16, vertices.length * 3)), radius, 8, false),
    new THREE.MeshBasicMaterial({ color, transparent: opacity < 1, opacity, depthWrite: opacity === 1 }))
}

/** Project native attachment positions, excluding hidden, clipped and rear-facing camera space. */
export function nearbyJoinSites(sites, { camera, rect, clientX, clientY, isVisible = () => true, radius = 70, limit = 24 } = {}) {
  if (!camera || !rect?.width || !rect?.height) return []
  camera.updateMatrixWorld?.()
  const forward = camera.getWorldDirection(new THREE.Vector3())
  return sites.flatMap(site => {
    if (!finitePoint(site.position) || !isVisible(site)) return []
    const world = new THREE.Vector3(...site.position)
    if (world.clone().sub(camera.position).dot(forward) <= 0) return []
    const ndc = world.clone().project(camera)
    if (ndc.z < -1 || ndc.z > 1 || Math.abs(ndc.x) > 1 || Math.abs(ndc.y) > 1) return []
    const x = rect.left + (ndc.x + 1) * rect.width / 2, y = rect.top + (1 - ndc.y) * rect.height / 2
    const distance = Math.hypot(x - clientX, y - clientY)
    return distance <= radius ? [{ site, distance, depth: ndc.z, x, y }] : []
  }).sort((a, b) => a.distance - b.distance || a.depth - b.depth).slice(0, limit)
}

export function initClusterJoinTool({
  store, scene, canvas, camera, getCamera, controls, getControls, api, selectionManager,
  addFrameCallback, removeFrameCallback,
  getLiveRoot = () => null, getHelixCtrl = () => null, onActivate, onApplied, onDeactivate, deferSceneDraws, showToast = () => {},
  getDocumentToken = () => store.getState().currentDesign?.id,
  isSiteVisible = () => true,
  panelFactory = createClusterJoinPanel,
  previewDelay = 120,
  movementFactory = createJoinMovement,
} = {}) {
  const root = new THREE.Group(); root.name = 'cluster-join-preview'; root.visible = false
  const markers = new THREE.Group(); markers.name = 'cluster-join-markers'
  const ghost = new THREE.Group(); ghost.name = 'cluster-join-ghost'
  const bridges = new THREE.Group(); bridges.name = 'cluster-join-bridges'
  root.add(markers, ghost, bridges); scene.add(root)
  const savedJoins = new THREE.Group(); savedJoins.name = 'cluster-join-constraints'; scene.add(savedJoins)
  const savedJoinLines = []
  function refreshSavedVisibility(state) {
    const hidden = new Set(state.currentDesign?.visibility_state?.hidden_cluster_ids ?? [])
    for (const { line, site, firstClusterId, secondClusterId } of savedJoinLines) {
      line.visible = !state.assemblyActive && !hidden.has(firstClusterId) && !hidden.has(secondClusterId) && isSiteVisible(site)
    }
  }
  function refreshSavedJoins(state) {
    disposeLayer(savedJoins)
    savedJoinLines.length = 0
    if (state.assemblyActive) return
    const constraints = state.currentDesign?.cluster_join_constraints ?? []
    if (!constraints.length) return
    const key = e => `${e.helix_id}:${e.bp_index}:${e.direction}`
    const positions = new Map((state.currentGeometry ?? []).map(n => [key(n), n.backbone_position]))
    for (const c of constraints) {
      for (const [a, b] of [[c.first.source, c.second.target], [c.second.source, c.first.target]]) {
        const points = [positions.get(key(a)), positions.get(key(b))]
        if (points.every(finitePoint)) {
          const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(points.map(p => new THREE.Vector3(...p))),
            new THREE.LineDashedMaterial({ color: 0xffc35a, dashSize: 0.45, gapSize: 0.2 }))
          line.computeLineDistances(); savedJoins.add(line)
          savedJoinLines.push({ line, site: { from: a, to: b }, firstClusterId: c.first.cluster_id, secondClusterId: c.second.cluster_id })
        }
      }
    }
    refreshSavedVisibility(state)
  }
  refreshSavedJoins(store.getState())
  const markerGeometry = new THREE.SphereGeometry(0.55, 12, 8)
  const sideGeometry = new THREE.OctahedronGeometry(0.65)
  const markerMaterials = Object.fromEntries(Object.entries({ normal: 0x55cfff, hover: 0xffd36f, fixed: 0x59e38f, moving: 0xcc9fff }).map(([key, color]) => [key, new THREE.MeshBasicMaterial({ color, depthTest: false, transparent: true, opacity: 0.95, wireframe: key === 'fixed' || key === 'moving' })]))
  let active = false, opening = false, applying = false, loading = false, previewLoading = false, syncing = false, disposed = false, needsResync = false
  let settleTimer = null, dragFlight = null
  let lifecycle = 0, sitesEpoch = 0, previewEpoch = 0, timer = null, siteAbort = null, previewAbort = null
  let bound = null, resyncPin = null, clusters = [], sites = [], first = null, second = null, preview = null, previewBody = null
  let status = '', lastPointer = null, visible = [], hovered = null, pendingPick = null, consumedPointer = null, listenedControls = null
  const arrangementSession = createJoinArrangements(api)
  let directionRules = null, compatibility = null
  let faceCatalog = [], faceStage = 'side-cluster', previousSelectionLevel = null
  let styledCtrl = null
  function selectedHelices() {
    const ids = new Set([first?.cluster_id, second?.cluster_id].filter(Boolean))
    return (store.getState().currentDesign?.cluster_transforms ?? []).filter(c => ids.has(c.id)).flatMap(c => c.helix_ids ?? [])
  }
  function syncSelectedDisplay() {
    const ctrl = getHelixCtrl()
    if (styledCtrl && styledCtrl !== ctrl) styledCtrl.setTemporaryCylinderHelices?.([])
    styledCtrl = ctrl
    ctrl?.setTemporaryCylinderHelices?.(active && method === 'end_to_side' ? selectedHelices() : [])
  }
  const nativePreview = createCornerPreview({ scene, getLiveRoot })
  const facePicker = createJoinFacePicker({ scene, canvas, getCamera: () => getCamera?.() ?? camera, getState: () => store.getState(), onPick: pickFace })
  let phaseJoinAvailable = false, previousDepth = 1
  let method = 'standard'
  let freeMovement = false, selectionTarget = 'second', hintCount = 0
  let freePose = { world_translation: [0, 0, 0], world_rotation: [0, 0, 0, 1] }
  let params = { gap_nm: 0.8, roll_deg: 0, tilt_deg: 0, reach_nm: 3, min_bridge_nt: 0, max_bridge_nt: 8, method: 'corner', max_trim_bp: 8, max_extend_bp: 8, outward_nm: 0.2, preserve_scaffold_caps: false, corner_depth: 1, attachment_bp: null, quarter_turns: 0 }
  const panel = panelFactory({ helixLabel: id => helixDisplayLabel(store.getState().currentDesign, id), onApply: apply, onReset: reset, onCancel: deactivate, onParameters: updateParameters, onRefresh: refreshSites, onClearSelection: clearSelection, onFreeMovement: toggleFreeMovement, onMovementMode: setMovementMode, onSelectField: selectField, onMethod: setMethod, onCornerSelection: setCornerSelection, onFacePick: pickFace, onFaceStage: selectFaceStage })
  const liveCamera = () => getCamera?.() ?? camera
  const pivot = addFrameCallback && removeFrameCallback && createCornerAnchor({
    canvas, getRenderCamera: liveCamera, addFrameCallback, removeFrameCallback,
    labelText: (bp, guide) => `Beam pivot · ${bp} bp · ${guide.angle}°`,
    avoid: () => panel.root,
  })
  function showPivot(shift = 0) {
    const host = faceCatalog.find(c => c.cluster_id === first?.cluster_id)
    const face = host?.faces.find(f => f.id === first.face_id)
    const bp = params.attachment_bp
    if (!pivot || !host?.display_frame || !finitePoint(face?.center) || bp < host.min_bp || bp > host.max_bp) return
    const origin = joinPivot(host, face, bp)
    if (shift) origin.addScaledVector(new THREE.Vector3().fromArray(face.normal)
      .cross(new THREE.Vector3().fromArray(host.display_frame.axis)), (host.lattice_type === 'HONEYCOMB' ? 1 : 2.25) * shift)
    const directionError = compatibility?.state === 'incompatible' && compatibility.kind === 'direction'
    pivot.show({ anchor_nm: origin.toArray(), center_nm: face.center, directionError,
      angle: params.intersection_angle_deg }, bp)
  }
  const movement = movementFactory({ scene, canvas, getCamera: liveCamera, getControls: () => getControls?.() ?? controls,
    getAxes: () => store.getState().currentHelixAxes ?? {}, getClusters: () => clusters,
    getHelices: () => store.getState().currentDesign?.helices ?? [],
    getSites: () => sites.filter(isSiteVisible), onChange: pose => {
      if (!active || !freeMovement || applying) return
      freePose = pose; schedulePreview()
    } })
  const documentMatches = pin => !!pin && getDocumentToken() === pin.token && store.getState().currentDesign === pin.design
  const revisionCurrent = pin => {
    const watermark = api.currentRevisionWatermark?.()
    return !Number.isSafeInteger(watermark) || !Number.isSafeInteger(pin?.revision) || watermark <= pin.revision
  }
  const eligibleSites = () => ['corner', 'corner_t', 'end_to_side'].includes(method) ? [] : sites.filter(site => (!first || site.cluster_id !== first.cluster_id) && isSiteVisible(site))
  function renderPanel() {
    movement.setEnabled(!applying && !loading && !needsResync)
    const arrangementCatalog = method === 'end_to_side' && !params.phaseAware && first?.face_id && second?.face_id && bound ? arrangementSession.peek(requestBody()) : null
    panel.render({ phaseDrag: !!dragFlight, phaseJoinAvailable, compatibility: documentMatches(bound) && revisionCurrent(bound) ? compatibility : null, arrangementSearch: {ready:!!arrangementCatalog?.arrangements?.length,truncated:!!arrangementCatalog?.truncated}, arrangements: method === 'end_to_side' && !params.phaseAware && first?.face_id && second?.face_id && bound ? arrangementSession.options(requestBody()) : [], faceCatalog: selectableFaces(), faceStage, method, cornerClusters: (bound?.design?.cluster_transforms ?? []).filter(c => c.helix_ids?.length), first, second, clusters, loading, applying, previewLoading, status, params, preview, needsResync, freeMovement, selectionTarget, hintCount, movementMode: movement.getMode(),
      canApply: !!preview?.valid && !!preview.preview_token && !!previewBody && documentMatches(bound) && revisionCurrent(bound) })
  }
  function clearPreview() {
    pivot?.clear()
    nativePreview.clear()
    preview = null; previewBody = null
    disposeLayer(ghost); ghost.matrix.identity(); ghost.matrixAutoUpdate = true
    disposeLayer(bridges)
  }
  function cancelPreviewRequest() {
    pivot?.clear()
    compatibility = null
    clearTimeout(settleTimer); settleTimer = null; dragFlight = null
    previewEpoch++; clearTimeout(timer); timer = null
    previewAbort?.abort(); previewAbort = null; previewLoading = false
  }
  function refreshMarkers() {
    markers.clear()
    const picked = new Map(visible.map(item => [siteKey(item.site), item.site]))
    if (first?.position && isSiteVisible(first)) picked.set(siteKey(first), first)
    if (second?.position && isSiteVisible(second)) picked.set(siteKey(second), second)
    for (const site of picked.values()) {
      const role = first && siteKey(first) === siteKey(site) ? 'fixed' : second && siteKey(second) === siteKey(site) ? 'moving' : hovered && siteKey(hovered) === siteKey(site) ? 'hover' : 'normal'
      const point = new THREE.Vector3(...site.position)
      if (role === 'moving' && preview?.valid && preview.donor_world_delta?.length === 16) point.applyMatrix4(new THREE.Matrix4().fromArray(preview.donor_world_delta))
      const mesh = new THREE.Mesh(site.kind === 'side' ? sideGeometry : markerGeometry, markerMaterials[role])
      mesh.position.copy(point)
      if (role !== 'normal') mesh.scale.setScalar(1.35)
      mesh.renderOrder = 1001
      mesh.userData = { joinSiteId: site.id, clusterId: site.cluster_id, kind: site.kind, role }
      markers.add(mesh)
    }
  }
  function updateHover(event = lastPointer) {
    if (!active || !event || applying || loading) return
    if (method === 'end_to_side') {
      if (faceStage.endsWith('cluster')) canvas.style.cursor = snapCluster(event) ? 'crosshair' : ''
      else facePicker.hover(event)
      return
    }
    if (freeMovement) { movement.syncCamera(); return }
    if (!needsResync && !revisionCurrent(bound)) { void refreshSites({ preserveSelection: true }); return }
    lastPointer = { clientX: event.clientX, clientY: event.clientY }
    visible = nearbyJoinSites(eligibleSites(), { camera: liveCamera(), rect: canvas.getBoundingClientRect(), ...lastPointer, isVisible: isSiteVisible })
    hovered = visible[0]?.distance <= 18 ? visible[0].site : null
    canvas.style.cursor = hovered ? 'crosshair' : ''
    refreshMarkers()
  }
  function drawPreview(result) {
    disposeLayer(ghost); disposeLayer(bridges)
    if (!result.valid || result.donor_world_delta?.length !== 16 || !result.donor_world_delta.every(Number.isFinite)) return
    if (result.native_preview) { facePicker.clear(); nativePreview.full(result.native_preview, { colorRegions: !!params.phaseAware, joinBridges: result.bridges }); return }
    const donor = clusters.find(cluster => cluster.cluster_id === second?.cluster_id)
    const native = store.getState().currentDesign?.cluster_transforms?.find(cluster => cluster.id === second?.cluster_id)
    const ids = result.donor_helix_ids ?? donor?.helix_ids ?? native?.helix_ids ?? []
    const axes = store.getState().currentHelixAxes ?? {}
    for (const id of freeMovement ? [] : ids) {
      const axis = axes[id]
      if (!axis) continue
      const helix = store.getState().currentDesign?.helices?.find(h => h.id === id)
      for (const points of joinAxisPaths(axis, helix)) {
        const mesh = polylineTube(points, 0x60d7ff, 1.04, 0.35)
        if (!mesh) continue
        mesh.userData = { helixId: id, joinGhost: true }
        ghost.add(mesh)
      }
    }
    ghost.matrix.fromArray(result.donor_world_delta); ghost.matrixAutoUpdate = false
    for (const range of result.trimmed_ranges ?? []) {
      const mesh = polylineTube(range.points, 0xff7799, 1.12, 0.6)
      if (mesh) { mesh.userData.joinRemovedMaterial = range.helix_id; bridges.add(mesh) }
    }
    for (const change of result.terminal_adjustments ?? []) {
      if (!change.delta_bp) continue
      const mesh = polylineTube(change.points, change.delta_bp > 0 ? 0xa4f078 : 0xff7799, 1.12, 0.6)
      if (mesh) { mesh.userData.joinTerminalAdjustment = change.helix_id; bridges.add(mesh) }
    }
    for (const [index, bridge] of (result.bridges ?? []).entries()) {
      const points = bridge.points ?? [bridge.from?.position ?? bridge.from, bridge.to?.position ?? bridge.to]
      const color = bridge.strand_kind === 'staple' ? 0xd69aff : index % 2 ? 0x72edb6 : 0xffc66b
      const mesh = polylineTube(points, color, 0.28)
      if (!mesh) continue
      mesh.userData = { joinBridge: index, from: bridge.from, to: bridge.to }
      bridges.add(mesh)
      const a = points[Math.max(0, Math.floor(points.length / 2) - 1)], b = points[Math.floor(points.length / 2)]
      if (finitePoint(a) && finitePoint(b)) {
        const direction = new THREE.Vector3(...b).sub(new THREE.Vector3(...a)).normalize()
        if (direction.lengthSq()) {
          const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.38, 0.8, 12), new THREE.MeshBasicMaterial({ color }))
          arrow.position.set(...b); arrow.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), direction)
          arrow.userData.joinBridgeDirection = index
          bridges.add(arrow)
        }
      }
    }
  }
  async function refreshSites({ preserveSelection = false } = {}) {
    if (!active || applying) return false
    if (needsResync) {
      const token = getDocumentToken()
      loading = true; status = 'Reloading the design to confirm the previous join result…'; renderPanel()
      try {
        if (!api.getDesign || !await api.getDesign()) throw new Error('The design could not be reloaded. Reconnect, then refresh again.')
        if (getDocumentToken() !== token) return false
        needsResync = false; resyncPin = null
        if (active) deactivate(true)
        showToast('Design refreshed. Reopen Join to choose current attachment sites.')
        return true
      } catch (error) {
        if (active) { status = describe(error); loading = false; renderPanel() }
        return false
      }
    }
    const current = store.getState().currentDesign
    if (!current || getDocumentToken() !== bound?.token || current !== bound.design) { deactivate(true); return false }
    const selectedFirst = preserveSelection ? first : null, selectedSecond = preserveSelection ? second : null
    cancelPreviewRequest(); clearPreview()
    first = selectedFirst; second = selectedSecond
    if (!preserveSelection) { faceStage = 'side-cluster'; params.attachment_bp = null; sites = []; visible = []; hovered = null; pendingPick = null }
    loading = true; status = 'Finding native scaffold attachment sites…'; renderPanel(); refreshMarkers()
    const version = ++sitesEpoch, session = lifecycle, pin = bound
    let loaded = false
    siteAbort?.abort(); siteAbort = new AbortController()
    try {
      const [response, faces] = await Promise.all([
        api.getClusterJoinSites({ signal: siteAbort.signal }),
        api.getClusterJoinFaces?.({ signal: siteAbort.signal }),
      ])
      if (!active || session !== lifecycle || version !== sitesEpoch || !documentMatches(pin)) return false
      if (!response) throw new Error(store.getState().lastError?.message || 'Attachment sites could not be loaded.')
      if (response.design_id !== pin.design.id || !Number.isSafeInteger(response.revision)) throw new Error('Attachment sites belong to another document revision. Refresh the design and try again.')
      if (faces && (faces.design_id !== response.design_id || faces.revision !== response.revision)) throw new Error('Design changed while loading faces. Refresh sites.')
      arrangementSession.clear()
      phaseJoinAvailable = faces?.phase_join === true
      faceCatalog = faces?.clusters ?? []
      directionRules = faces?.direction_rules ?? null
      bound.revision = response.revision
      clusters = response.clusters ?? []
      sites = (response.sites ?? clusters.filter(cluster => cluster.eligible).flatMap(cluster => cluster.ports ?? [])).filter(site => finitePoint(site.position))
      if (!revisionCurrent(bound)) throw new Error('The design changed while sites were loading. Refresh sites.')
      // Rebind the current intent, not the request-start snapshot: Reset or
      // Escape may have cancelled either pick while this read was in flight.
      const rebind = value => !value ? null : ['corner', 'corner_t', 'end_to_side'].includes(method) ? bound.design.cluster_transforms.some(c => c.id === value.cluster_id) ? value : null : freeMovement
        ? clusters.some(c => c.cluster_id === value.cluster_id && c.eligible) ? value : null
        : sites.find(site => siteKey(site) === siteKey(value) && isSiteVisible(site)) ?? null
      first = rebind(first); second = rebind(second)
      if (freeMovement && !second) movement.detach()
      const count = new Set(sites.map(site => site.cluster_id)).size
      status = first ? 'Fixed point selected. Choose an attachment on a different cluster.' : count >= 2 ? `${sites.length} attachment sites in ${count} clusters. Hover near a cluster, then click a marker.` : 'Join needs two eligible clusters with available attachment sites. See cluster eligibility below.'
      if (method === 'end_to_side') syncFacePicker()
      loaded = true
      return true
    } catch (error) {
      if (active && session === lifecycle && version === sitesEpoch) { pendingPick = null; status = error?.name === 'AbortError' ? 'Site lookup cancelled.' : describe(error) }
      return false
    } finally {
      if (active && session === lifecycle && version === sitesEpoch) {
        loading = false; renderPanel(); refreshMarkers()
        if (loaded && (first || freeMovement) && second) schedulePreview()
        if (loaded && pendingPick) { const intent = pendingPick; pendingPick = null; pickSite(intent.id, intent.cluster_id) }
        if (loaded && lastPointer) updateHover()
      }
    }
  }
  function setMethod(value) {
    // Both end-to-side solvers share the same staged face picker.
    const phaseAware = value === 'phase_join'
    if (phaseAware && !phaseJoinAvailable) return false
    if (phaseAware) value = 'end_to_side'
    if (!active || applying || loading || needsResync || !['standard', 'corner', 'corner_t', 'end_to_side'].includes(value)) return false
    const priorLevel = previousSelectionLevel ?? selectionManager?.getSelectionLevel?.() ?? 'default'
    reset(); method = value
    if (phaseAware && !params.phaseAware) previousDepth = params.corner_depth
    if (params.phaseAware && !phaseAware) params.corner_depth = previousDepth
    params.phaseAware = phaseAware
    params.autoRoll = phaseAware
    params.autoDepth = phaseAware
    if (phaseAware) params.corner_depth = 4
    if (value === 'end_to_side') previousSelectionLevel = priorLevel
    freeMovement = false; movement.detach()
    if (['corner_t', 'end_to_side'].includes(value)) params.max_bridge_nt = 8
    faceStage = 'side-cluster'; params.attachment_bp = null; params.quarter_turns = 0; params.rotation_deg = null; params.intersection_angle_deg = 90; syncFacePicker()
    if (value !== 'end_to_side') params.corner_depth = Math.max(1, Math.ceil(params.corner_depth))
    status = value === 'end_to_side' ? 'Select the side cluster, its lateral face, then the moving cluster and end.' : value === 'corner_t' ? 'Choose a face-aligned crossbar and perpendicular stem, then set corner depth.' : value === 'corner' ? 'Choose the existing routed crossbar and shaft.' : 'Choose a fixed attachment point.'
    renderPanel(); refreshMarkers(); return true
  }
  function setCornerSelection(which, id) {
    if (!active || !['corner', 'corner_t'].includes(method) || applying || loading || needsResync || !['first', 'second'].includes(which)) return false
    if (!id) return clearSelection(which)
    if (!(bound?.design.cluster_transforms ?? []).some(c => c.id === id && c.helix_ids?.length)) return false
    if (id === (which === 'first' ? second : first)?.cluster_id) return false
    if (which === 'first') first = { cluster_id: id }; else second = { cluster_id: id }
    schedulePreview(); return true
  }
  function restoreSelectionLevel() {
    selectionManager?.clearToolClusterPreview?.()
    if (previousSelectionLevel == null) return
    const level = previousSelectionLevel; previousSelectionLevel = null
    selectionManager?.setSelectionLevel(level)
  }
  function selectableFaces() {
    return params.phaseAware ? faceCatalog : faceCatalog.filter(c => !c.phase_only)
  }
  function syncFacePicker() {
    selectionManager?.clearToolClusterPreview?.()
    if (faceStage !== 'review') params.arrangement_id = null
    syncSelectedDisplay()
    if (method === 'end_to_side') {
      const level = faceStage.endsWith('cluster') ? 'cluster' : 'default'
      if (selectionManager?.getSelectionLevel?.() !== level) selectionManager?.setSelectionLevel(level)
    } else restoreSelectionLevel()
    facePicker.configure(method === 'end_to_side' ? selectableFaces() : [], faceStage,
      faceStage === 'side-face' ? first?.cluster_id : faceStage === 'end-face' ? second?.cluster_id : null,
      faceStage.startsWith('end-') ? first?.cluster_id : null)
    if (method !== 'end_to_side') facePicker.clear()
  }
  function selectFaceStage(stage) {
    if (!active || applying || loading || needsResync || method !== 'end_to_side') return false
    if (stage === 'side-cluster') { first = null; second = null; params.attachment_bp = null }
    else if (stage === 'side-face' && first) { first = { cluster_id: first.cluster_id }; second = null }
    else if (stage === 'end-cluster' && first?.face_id) second = null
    else if (stage === 'end-face' && second) second = { cluster_id: second.cluster_id }
    else return false
    faceStage = stage; cancelPreviewRequest(); clearPreview(); syncFacePicker(); renderPanel(); return true
  }
  function pickFace(clusterId, faceId = null) {
    if (!active || applying || loading || needsResync || method !== 'end_to_side' || !documentMatches(bound)) return false
    const entry = selectableFaces().find(c => c.cluster_id === clusterId && c.eligible)
    if (!entry) return false
    if (faceStage === 'side-cluster') {
      first = { cluster_id: clusterId }; second = null; params.attachment_bp = entry.midpoint_bp; faceStage = 'side-face'
    } else if (faceStage === 'end-cluster' && clusterId !== first?.cluster_id) {
      second = { cluster_id: clusterId }; faceStage = 'end-face'
    } else {
      const face = entry.faces.find(f => f.id === faceId)
      if (faceStage === 'side-face' && clusterId === first?.cluster_id && face?.kind === 'side') {
        first = { ...first, face_id: faceId }; faceStage = 'end-cluster'
      } else if (faceStage === 'end-face' && clusterId === second?.cluster_id && face?.kind === 'end') {
        second = { ...second, face_id: faceId }; faceStage = 'review'
        adjustPhaseDepth()
      } else return false
    }
    syncFacePicker(); schedulePreview(); return true
  }
  function adjustPhaseDepth() {
    if (!params.phaseAware || !second?.face_id) return
    const limit = phaseDepthLimit(faceCatalog, first, second, params)
    if (limit > 0 && (params.autoDepth || params.corner_depth > limit)) params.corner_depth = limit
  }
  function requestBody() {
    if (params.phaseAware) return { method: 'phase_join', fixed_cluster_id: first.cluster_id,
      moving_cluster_id: second.cluster_id, side_face: first.face_id, end_face: second.face_id,
      attachment_bp: params.attachment_bp, corner_depth: params.corner_depth, intersection_angle_deg: params.intersection_angle_deg,
      ...(params.autoRoll ? {} : {quarter_turns:params.quarter_turns}),
      expected_design_id: bound.design.id, expected_revision: bound.revision }
    if (method === 'end_to_side') return { method, fixed_cluster_id: first.cluster_id, moving_cluster_id: second.cluster_id,
      algorithm_version: bound.design.lattice_type === 'HONEYCOMB' ? 6 : 5, ...(params.rotation_deg != null ? {rotation_deg:params.rotation_deg} : {}), intersection_angle_deg: params.intersection_angle_deg ?? 90, arrangement_id: params.arrangement_id ?? null, side_face: first.face_id, end_face: second.face_id, attachment_bp: params.attachment_bp, quarter_turns: params.quarter_turns,
      corner_depth: params.corner_depth, max_bridge_nt: params.max_bridge_nt, expected_design_id: bound.design.id, expected_revision: bound.revision }

    if (method === 'corner_t') return { method, fixed_cluster_id: first.cluster_id, moving_cluster_id: second.cluster_id, corner_depth: params.corner_depth, max_bridge_nt: params.max_bridge_nt, expected_design_id: bound.design.id, expected_revision: bound.revision }
    if (method === 'corner') return { method, fixed_cluster_id: first.cluster_id, moving_cluster_id: second.cluster_id, outward_nm: params.outward_nm, preserve_scaffold_caps: Boolean(params.preserve_scaffold_caps), expected_design_id: bound.design.id, expected_revision: bound.revision }
    const bounds = { method: params.method, max_trim_bp: params.max_trim_bp, max_extend_bp: params.max_extend_bp, min_bridge_nt: params.min_bridge_nt, max_bridge_nt: params.max_bridge_nt }
    if (freeMovement) return { mode: 'free', moving_cluster_id: second.cluster_id, fixed_cluster_id: first?.cluster_id ?? null, ...freePose, ...bounds, reach_nm: params.reach_nm, expected_design_id: bound.design.id, expected_revision: bound.revision }
    return { first: { cluster_id: first.cluster_id, port_id: first.id }, second: { cluster_id: second.cluster_id, port_id: second.id }, gap_nm: params.gap_nm, roll_deg: params.roll_deg, tilt_deg: params.tilt_deg,
      ...bounds, expected_design_id: bound.design.id, expected_revision: bound.revision }
  }
  function validParameters() {
    const layerScale = bound?.design.lattice_type === 'HONEYCOMB' ? 2 : 1
    if (params.phaseAware) return validPhaseAngle(params.intersection_angle_deg, phaseAngleRange(faceCatalog, second, params, first)) && Number.isInteger(params.attachment_bp) && Number.isInteger(params.corner_depth * layerScale) && params.corner_depth * layerScale >= 1 &&
      (params.autoRoll || (Number.isInteger(params.quarter_turns) && params.quarter_turns >= 0 && params.quarter_turns < 4))
    const honeycomb = method === 'end_to_side' && bound?.design.lattice_type === 'HONEYCOMB'
    const rotation = params.rotation_deg ?? params.quarter_turns*90
    if (method === 'end_to_side' && (!Number.isInteger(rotation) || rotation < 0 || rotation >= 360 || rotation % (honeycomb ? 30 : 90))) return false
    if (method === 'end_to_side' && !joinAngles.includes(params.intersection_angle_deg ?? 90)) return false
    if (method === 'end_to_side' && (!Number.isInteger(params.attachment_bp) || !Number.isInteger(params.quarter_turns) || params.quarter_turns < 0 || params.quarter_turns > 3)) return false
    if (['corner_t', 'end_to_side'].includes(method)) return Number.isInteger(params.corner_depth*(honeycomb ? 2 : 1)) && params.corner_depth >= (honeycomb ? .5 : 1) && params.corner_depth <= 32 && Number.isInteger(params.max_bridge_nt) && params.max_bridge_nt >= 1 && params.max_bridge_nt <= 16
    if (method === 'corner') return Number.isFinite(params.outward_nm) && params.outward_nm >= 0 && params.outward_nm <= 1
    if (!['flexible', 'end_to_end', 'corner'].includes(params.method) || ![params.max_trim_bp, params.max_extend_bp].every(v => Number.isInteger(v) && v >= 0 && v <= 32)) return false
    if (!Number.isInteger(params.min_bridge_nt) || !Number.isInteger(params.max_bridge_nt) || params.min_bridge_nt < 0 || params.max_bridge_nt > 64 || params.min_bridge_nt > params.max_bridge_nt) return false
    if (freeMovement) return Number.isFinite(params.reach_nm) && params.reach_nm >= 0.3 && params.reach_nm <= 10
    return Number.isFinite(params.gap_nm) && params.gap_nm >= 0.3 && params.gap_nm <= 10 && Number.isFinite(params.roll_deg) && Math.abs(params.roll_deg) <= 180 && Number.isFinite(params.tilt_deg) && Math.abs(params.tilt_deg) <= 60
  }
  function showEndSideLayout() {
    const state = store.getState(), catalog = arrangementSession.peek(requestBody())
    const arrangement = catalog?.arrangements.find(a=>a.id === params.arrangement_id)
    const layout = endSideLayout({catalog:faceCatalog, first, second, params, arrangement})
    compatibility = joinDirectionCompatibility(layout, directionRules)
    showPivot()
    if (compatibility.state === 'checking' && arrangement) compatibility = {state:'compatible', reason:'Native directed pairing passed. Geometry checks follow.', pairs:[]}
    // Render the verdict before building display meshes; it never waits for the solve timer.
    renderPanel()
    const display = endSidePreview({catalog:faceCatalog, first, second, params, arrangement, layout, design:state.currentDesign, axes:state.currentHelixAxes})
    const rejected = new Set(compatibility.pairs.flatMap(p=>[p.host,p.stem]))
    display?.traverse(mesh=>{
      if (!mesh.userData.helixIds?.some(id=>rejected.has(id))) return
      for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
        if (material) { material.color?.setHex(0xffb347); material.opacity = .7 }
      }
    })
    if (display) { display.userData.provisional = !preview?.valid; facePicker.clear(); nativePreview.installDisplay(display) }
    return !['incompatible','unavailable'].includes(compatibility.state)
  }
  function useArrangementCatalog(catalog) {
    if (!catalog.arrangements.length) {
      compatibility = {state:'incompatible', kind:'direction', reason:catalog.reason || 'No polarity-compatible arrangements found.', pairs:[]}
      throw new Error(compatibility.reason)
    }
    if (!params.arrangement_id) params.arrangement_id = catalog.arrangements[0].id
    if (!catalog.arrangements.some(a=>a.id === params.arrangement_id)) throw new Error('This arrangement is unavailable. Choose another arrangement.')
  }
  function showRejectedEndSideLayout(pose = params) {
    const state = store.getState()
    const display = endSidePreview({catalog:faceCatalog, first, second, params:pose,
      design:state.currentDesign, axes:state.currentHelixAxes, rejectedAlignment:true})
    if (display) { facePicker.clear(); nativePreview.installDisplay(display) }
    else nativePreview.clear()
  }
  function showPhaseMotion() {
    // Give immediate axis feedback even when the server is processing an older angle.
    // Sparse sections may require the exact registered paths from the server.
    const state = store.getState()
    const pose = {...params, rotation_deg: dragFlight.roll, lateralShift: dragFlight.shift}
    const input = {catalog:faceCatalog, first, second, params:pose}
    showPivot(dragFlight.shift)
    try {
      const display = endSidePreview({...input, design:state.currentDesign, axes:state.currentHelixAxes})
      if (display) nativePreview.installDisplay(display)
    } catch {
      // A valid phase registration can have unequal row widths. Keep moving
      // the selected axes until the server returns the exact retained ends.
      const layout = endSidePose(input)
      if (!layout) return nativePreview.clear()
      const cylinders = [layout.hs, layout.ss].flatMap((axes, k) =>
        axes.map(a => [k, a.start.toArray(), a.end.toArray()]))
      nativePreview.installDisplay(phaseJoinDrag({cylinders, backbones:[]}))
    }
  }
  function schedulePreview(mode) {
    const roll = preview?.roll_deg ?? dragFlight?.roll ?? params.quarter_turns * 90
    const shift = preview?.lateral_shift ?? dragFlight?.shift ?? 0
    cancelPreviewRequest()
    if (method === 'end_to_side' && (!params.phaseAware || mode) && faceStage === 'review') { preview = null; previewBody = null }
    else clearPreview()
    refreshMarkers()
    if (method === 'end_to_side' && faceStage !== 'review') { renderPanel(); return }
    if (!active || (!first && !freeMovement) || !second || applying) { renderPanel(); return }
    if (needsResync) { status = 'The previous join result is unknown. Refresh the design before continuing.'; renderPanel(); return }
    if (freeMovement) hintCount = movement.showHints(params.reach_nm, first?.cluster_id)
    const depthLimit = params.phaseAware ? phaseDepthLimit(faceCatalog, first, second, params) : method === 'end_to_side' ? joinDepthLimit(faceCatalog, first, second, params.quarter_turns, params.rotation_deg) : null
    if (depthLimit != null && params.corner_depth > depthLimit) { status = `Maximum corner depth for these faces is ${depthLimit}.`; compatibility = {state:'incompatible',kind:'alignment',reason:status,pairs:[]}; renderPanel(); showRejectedEndSideLayout(); return }
    if (!validParameters()) { nativePreview.clear(); movement.clearHints(); status = params.phaseAware ? 'Choose a supported beam angle, a whole-number attachment bp and a supported layer depth.' : method === 'end_to_side' ? `Enter a whole-number attachment bp, ${bound?.design.lattice_type === 'HONEYCOMB' ? 'depth from 0.5–32 in 0.5 steps and rotation in 30° steps' : 'whole-layer depth from 1–32 and rotation in 90° steps'}, and seam limit from 1–16 nt.` : 'Enter whole-number bridge lengths from 3–64 nt, with minimum ≤ maximum. ' + (freeMovement ? 'Connection reach must be 0.3–10 nm.' : 'Gap must be 0.3–10 nm, roll −180–180°, and tilt −60–60°.'); renderPanel(); return }
    if (!documentMatches(bound)) { status = 'The design changed. Refresh attachment sites before joining.'; renderPanel(); return }
    if (!revisionCurrent(bound)) { void refreshSites({ preserveSelection: true }); return }
    if (method === 'end_to_side') showPivot()
    if (params.phaseAware) {
      facePicker.clear()
      if (bound.design.lattice_type && !['SQUARE', 'HONEYCOMB'].includes(bound.design.lattice_type)) {
        status = 'Phase-Aware Join requires two matching square or honeycomb bundles.'
        renderPanel()
        return
      }
    } else if (method === 'end_to_side') {
      try {
        const catalog = arrangementSession.peek(requestBody())
        if (catalog) useArrangementCatalog(catalog)
        if (!showEndSideLayout()) { status = compatibility.reason; renderPanel(); return }
      } catch (error) {
        status = describe(error)
        compatibility ??= {state:'incompatible',kind:'alignment',reason:status,pairs:[]}
        showPivot(); renderPanel(); showRejectedEndSideLayout(); return
      }
    }
    previewLoading = true; status = params.phaseAware ? `Fitting the join at depth ${params.corner_depth}…` : method === 'end_to_side' ? (arrangementSession.peek(requestBody()) ? 'Polarity-compatible layout. Checking native cuts and routing…' : 'Provisional layout. Finding polarity-compatible arrangements…') : 'Checking all nearby attachments and clearance…'; renderPanel()
    const version = previewEpoch
    if (mode === 'drag') {
      // At most one drag fit in flight. Reuse the resolved auto-roll during motion.
      const flight = dragFlight = { pending: false, roll, shift }
      showPhaseMotion()
      renderPanel()
      async function next() {
        flight.pending = false
        await fetchPreview(version, true)
        if (dragFlight === flight && flight.pending) void next()
        else flight.idle = true
      }
      void next()
      settleTimer = setTimeout(settleAngle, 180)
    } else {
      timer = setTimeout(() => fetchPreview(version), mode === 'release' ? 0 : previewDelay)
    }
  }
  function settleAngle() {
    if (dragFlight && active && params.phaseAware) schedulePreview('release')
  }
  async function fetchPreview(version, dragging = false) {
    const pin = bound, session = lifecycle
    let request = requestBody()
    if (dragging) request.drag_preview = true
    previewAbort = new AbortController()
    try {
      if (method === 'end_to_side' && !params.phaseAware && api.getClusterJoinArrangements) {
        const catalog = await arrangementSession.load(request,previewAbort.signal)
        if (!active || version !== previewEpoch || session !== lifecycle || !documentMatches(pin)) return
        useArrangementCatalog(catalog)
        request = requestBody()
        if (!showEndSideLayout()) { status = compatibility.reason; return }
        status = 'Polarity-compatible arrangement. Checking native corners and short connections…' + (catalog.truncated ? ' Showing a bounded set of arrangements.' : '')
        renderPanel()
      }
      const result = await api.previewClusterJoin(request, { signal: previewAbort.signal })
      if (!active || version !== previewEpoch || session !== lifecycle || !documentMatches(pin)) return
      if (!result) throw new Error(store.getState().lastError?.message || 'Join preview failed.')
      if (result.design_id !== pin.design.id || result.revision !== pin.revision) throw new Error('The preview is stale. Refresh attachment sites.')
      if (!revisionCurrent(pin)) { void refreshSites({ preserveSelection: true }); return }
      if (method === 'end_to_side' && !params.phaseAware) arrangementSession.record(request,result)
      if (dragging) {
        // Bypass Apply even if an older server returns a token for this request.
        if (dragFlight.pending) return
        if (result.valid && result.cylinders && result.backbones) {
          dragFlight.roll = result.roll_deg ?? dragFlight.roll
          dragFlight.shift = result.lateral_shift ?? dragFlight.shift
          showPivot(dragFlight.shift)
          nativePreview.installDisplay(phaseJoinDrag(result))
        }
        else if (result.valid) drawPreview(result)
        else nativePreview.clear()
        return
      }
      if (params.phaseAware) {
        if (!result.valid) nativePreview.clear()
        compatibility = result.compatibility ?? null
        const shift = result.lateral_shift ?? compatibility?.lateral_shift ?? 0
        showPivot(shift)
        if (compatibility?.state === 'incompatible') {
          showRejectedEndSideLayout({...params, rotation_deg:compatibility.roll_deg, lateralShift:shift})
        }
      }
      preview = result
      previewBody = result.valid && result.preview_token ? request : null
      if (result.valid) {
        drawPreview(result)
        if (freeMovement) movement.clearHints()
        status = params.phaseAware ? 'Both corners fitted. Check contacts with the viewport toggle after Apply.' : ['corner', 'corner_t', 'end_to_side'].includes(method) ? 'Corner atoms checked. Apply records the pose, miter cuts and directed scaffold/staple seams in one undoable feature.' : ['end_to_end', 'corner'].includes(result.method) ? 'Green terminal overlays show extension; pink shows trimming. Amber/green bridges join scaffolds; purple bridges join staples. Review the per-helix changes before Apply.' : freeMovement ? `${result.connection_count ?? 1} compatible connections. Apply commits this pose and all colored bridges in one undoable edit.` : 'Cyan shows the moved cluster. Amber and green arrows show the two scaffold bridges. Apply joins them in one undoable edit.'
      } else status = (result.errors ?? []).map(describe).join(' · ') || 'These attachment points cannot be joined. Choose another point or adjust placement.'
      refreshMarkers()
    } catch (error) {
      if (active && version === previewEpoch && session === lifecycle) {
        if (params.phaseAware) nativePreview.clear()
        preview = null; previewBody = null
        if (method !== 'end_to_side') clearPreview()
        else if (compatibility?.kind === 'direction') showPivot()
        status = describe(error); refreshMarkers()
      }
    } finally {
      if (!dragging && active && version === previewEpoch && session === lifecycle) { previewLoading = false; renderPanel() }
    }
  }
  function pickSite(id, clusterId = null) {
    if (!active || ['corner', 'corner_t', 'end_to_side'].includes(method) || applying || loading || freeMovement || !documentMatches(bound)) return false
    const site = typeof id === 'object' ? sites.find(item => siteKey(item) === siteKey(id)) : sites.find(item => item.id === id && (!clusterId || item.cluster_id === clusterId))
    if (!site || !isSiteVisible(site)) return false
    if (!first) {
      if (site.cluster_id === second?.cluster_id) return false
      first = site; status = 'Fixed point selected. Choose an attachment on a different cluster.'
      visible = []; hovered = null; refreshMarkers(); renderPanel(); if (second) schedulePreview(); return true
    }
    if (site.cluster_id === first.cluster_id) return false
    second = site; visible = []; hovered = null; schedulePreview(); return true
  }
  function selectField(which) {
    if (!active || applying || !['first', 'second'].includes(which)) return
    if (freeMovement) { selectionTarget = which; status = `Click the ${which === 'first' ? 'fixed' : 'moving'} cluster.`; renderPanel() }
    else clearSelection(which)
  }
  function setMovementMode(mode) { if (active && freeMovement && !applying) { movement.setMode(mode); renderPanel() } }
  function toggleFreeMovement() {
    if (['corner', 'corner_t', 'end_to_side'].includes(method)) return false
    if (!active || applying || loading || needsResync) return false
    cancelPreviewRequest(); clearPreview(); movement.detach(); hintCount = 0
    freeMovement = !freeMovement; selectionTarget = 'second'; visible = []; hovered = null; pendingPick = null
    first = freeMovement && first ? { cluster_id: first.cluster_id } : null
    second = freeMovement && second ? { cluster_id: second.cluster_id } : null
    if (second && !movement.attach(second.cluster_id)) second = null
    status = freeMovement ? 'Choose the moving cluster. Clear Fixed to search all nearby clusters.' : 'Choose a fixed attachment point.'
    renderPanel(); refreshMarkers(); return true
  }
  function pickCluster(id) {
    if (!active || !freeMovement || applying || loading || needsResync || !documentMatches(bound)) return false
    const selected = clusters.find(c => c.cluster_id === id && c.eligible)
    if (!selected || !sites.some(s => s.cluster_id === id && isSiteVisible(s))) return false
    if (selectionTarget === 'first') {
      if (id === second?.cluster_id) return false
      first = { cluster_id: id }; selectionTarget = 'second'; schedulePreview()
    } else {
      if (id === first?.cluster_id) return false
      second = { cluster_id: id }
      if (!movement.attach(id)) { second = null; status = 'Cluster geometry is unavailable.'; renderPanel(); return false }
    }
    renderPanel(); return true
  }
  function updateParameters(next, mode) {
    if (!active || applying) return
    if (mode === 'release' && next.intersection_angle_deg === params.intersection_angle_deg) {
      settleAngle()
      return
    }
    if ('corner_depth' in next || 'quarter_turns' in next || 'rotation_deg' in next || 'intersection_angle_deg' in next) params.arrangement_id = null
    if (params.phaseAware && 'corner_depth' in next) params.autoDepth = false
    if (params.phaseAware && 'quarter_turns' in next) params.autoRoll = false
    params = { ...params, ...next }
    if ('quarter_turns' in next || 'autoRoll' in next) adjustPhaseDepth()
    if (mode === 'drag' && dragFlight && !dragFlight.idle && validParameters() && documentMatches(bound) && revisionCurrent(bound)) {
      dragFlight.pending = true
      clearTimeout(settleTimer)
      settleTimer = setTimeout(settleAngle, 180)
      showPhaseMotion()
      renderPanel()
      return
    }
    schedulePreview(mode)
  }
  function clearSelection(which) {
    if (!active || applying || !['first', 'second'].includes(which)) return false
    cancelPreviewRequest(); clearPreview(); pendingPick = null
    if (method === 'end_to_side') return selectFaceStage(which === 'first' ? 'side-cluster' : 'end-cluster')
    if (which === 'first') first = null
    else { second = null; if (freeMovement) movement.detach() }
    hintCount = 0; movement.clearHints()
    visible = []; hovered = null
    status = which === 'first' ? 'Choose a fixed attachment point.' : 'Choose a moving attachment point.'
    if (freeMovement && second) schedulePreview()
    renderPanel(); refreshMarkers(); return true
  }
  function reset() {
    if (!active || applying) return false
    cancelPreviewRequest(); clearPreview(); first = null; second = null; pendingPick = null; visible = []; hovered = null
    if (params.phaseAware) params.autoDepth = params.autoRoll = true
    faceStage = 'side-cluster'; syncFacePicker()
    movement.detach(); hintCount = 0; selectionTarget = 'second'
    status = freeMovement ? 'Choose a moving cluster.' : 'Hover near a cluster and choose a fixed attachment point.'
    renderPanel(); refreshMarkers(); return true
  }
  async function apply() {
    if (applying || loading || previewLoading || !active || !preview?.valid || !preview.preview_token || !previewBody) return false
    if (!documentMatches(bound)) { clearPreview(); status = 'The preview is stale. Refresh attachment sites.'; renderPanel(); return false }
    if (!revisionCurrent(bound)) { void refreshSites({ preserveSelection: true }); return false }
    applying = true; const pin = bound, request = { ...previewBody, preview_token: preview.preview_token }
    status = 'Applying all previewed joins…'; renderPanel()
    let committed = false, unknownOutcome = false
    // The server announces the new revision before encoding the Full geometry.
    // Keep the preview until the matching design and coordinates arrive together.
    const finishResponse = request.method === 'phase_join'
      ? expectPartResponse(getDocId(), request.expected_design_id, request.expected_revision + 1)
      : null
    let releaseDraws
    try {
      releaseDraws = deferSceneDraws?.()
      let response
      try { response = await api.applyClusterJoin(request) }
      catch (error) { unknownOutcome = true; throw error }
      if (!documentMatches(pin)) return false
      if (!response) {
        unknownOutcome = !store.getState().lastError?.status
        throw new Error(store.getState().lastError?.message || 'Join did not return a result.')
      }
      committed = true; syncing = true
      const accepted = await onApplied?.(response)
      if (accepted === false || accepted === null) throw new Error('Join completed, but the editor could not refresh. Reload the current design.')
      applying = false; syncing = false; deactivate(true)
      showToast('Clusters joined. Undo restores the previous pose and routing.')
      return true
    } catch (error) {
      if (active && documentMatches(pin)) {
        status = describe(error)
        if (committed || unknownOutcome) {
          needsResync = true; resyncPin = pin; clearPreview(); refreshMarkers()
          status += ' Refresh the design to confirm the join result before continuing.'
        }
        renderPanel()
      }
      return false
    } finally {
      finishResponse?.()
      releaseDraws?.()
      applying = false; syncing = false
      if (active) renderPanel()
    }
  }
  function snapCluster(event) {
    const ids = faceCatalog.filter(c => c.eligible &&
      !(faceStage === 'end-cluster' && c.cluster_id === first?.cluster_id) &&
      !(store.getState().currentDesign?.visibility_state?.hidden_cluster_ids ?? []).includes(c.cluster_id)).map(c => c.cluster_id)
    return selectionManager?.previewToolCluster?.(event.clientX,event.clientY,ids)
  }
  function onMove(event) { if (!event.buttons) updateHover(event) }
  function onDown(event) {
    if (method === 'end_to_side') {
      if (!active || event.button !== 0 || applying || loading || needsResync) return
      const clusterStage = faceStage.endsWith('cluster')
      const clusterId = clusterStage ? snapCluster(event) : null
      const picked = clusterStage ? !!clusterId && pickFace(clusterId) : facePicker.pick(event)
      if (picked) { event.preventDefault(); event.stopImmediatePropagation(); consumedPointer = event.pointerId; canvas.setPointerCapture?.(event.pointerId) }
      return
    }
    if (['corner', 'corner_t', 'end_to_side'].includes(method)) return
    if (!active || event.button !== 0 || applying || needsResync) return
    if (freeMovement) {
      movement.syncCamera()
      if (movement.ownsPointer()) return
      const id = movement.pickCluster(event)
      if (id) { event.preventDefault(); event.stopImmediatePropagation(); consumedPointer = event.pointerId; canvas.setPointerCapture?.(event.pointerId); pickCluster(id) }
      return
    }
    const hit = nearbyJoinSites(eligibleSites(), { camera: liveCamera(), rect: canvas.getBoundingClientRect(), clientX: event.clientX, clientY: event.clientY, isVisible: isSiteVisible, radius: 18, limit: 1 })[0]?.site
    if (!hit) return
    event.preventDefault(); event.stopImmediatePropagation(); consumedPointer = event.pointerId
    canvas.setPointerCapture?.(event.pointerId)
    lastPointer = { clientX: event.clientX, clientY: event.clientY }
    // A save acknowledgement may advance the revision between hover and press.
    // Keep the user's intent, but resolve it only against the refreshed catalog.
    if (loading || !revisionCurrent(bound)) {
      pendingPick ??= { id: hit.id, cluster_id: hit.cluster_id }
      if (!loading) void refreshSites({ preserveSelection: true })
      return
    }
    pickSite(hit)
  }
  function onUp(event) {
    if (consumedPointer == null || event.pointerId !== consumedPointer) return
    event.stopImmediatePropagation(); consumedPointer = null
    if (canvas.hasPointerCapture?.(event.pointerId)) canvas.releasePointerCapture(event.pointerId)
  }
  function onLeave() { selectionManager?.clearToolClusterPreview?.(); if (consumedPointer == null) { lastPointer = null; visible = []; hovered = null; canvas.style.cursor = ''; refreshMarkers() } }
  function onKey(event) {
    if (active && freeMovement && event.key === 'Tab' && !/INPUT|TEXTAREA|SELECT/.test(event.target?.tagName)) { event.preventDefault(); event.stopImmediatePropagation(); setMovementMode(movement.getMode() === 'translate' ? 'rotate' : 'translate'); return }
    if (!active || event.key !== 'Escape') return
    event.preventDefault(); event.stopImmediatePropagation()
    if (applying) return
    pendingPick = null
    if (method === 'end_to_side') { if (faceStage === 'review') selectFaceStage('end-face'); else if (faceStage === 'end-face') selectFaceStage('end-cluster'); else if (faceStage === 'end-cluster') selectFaceStage('side-face'); else if (faceStage === 'side-face') selectFaceStage('side-cluster'); else deactivate(); return }
    if (second) { movement.detach(); hintCount = 0; cancelPreviewRequest(); clearPreview(); second = null; status = 'Choose another moving attachment point.'; renderPanel(); refreshMarkers() }
    else if (first) reset()
    else deactivate()
  }
  function onControlsChange() { if (active) movement.syncCamera(); if (active && lastPointer) updateHover() }
  async function activate() {
    if (disposed || active || opening || applying) return active
    const initial = store.getState()
    if (!initial.currentDesign || initial.assemblyActive) { showToast('Open a part with two clusters to join.'); return false }
    opening = true; const version = ++lifecycle, token = getDocumentToken()
    try {
      const allowed = await onActivate?.()
      if (allowed === false || disposed || version !== lifecycle || token !== getDocumentToken()) return false
      const design = store.getState().currentDesign
      if (!design || store.getState().assemblyActive) return false
      needsResync = !!resyncPin && documentMatches(resyncPin)
      if (!needsResync) resyncPin = null
      bound = { token: getDocumentToken(), design, signature: nativeSignature(design), revision: null }
      active = true; root.visible = true; first = null; second = null; sites = []; clusters = []; params = { gap_nm: 0.8, roll_deg: 0, tilt_deg: 0, reach_nm: 3, min_bridge_nt: 0, max_bridge_nt: 8, method: 'corner', max_trim_bp: 8, max_extend_bp: 8, outward_nm: 0.2, preserve_scaffold_caps: false, corner_depth: 1, attachment_bp: null, quarter_turns: 0 }; method = 'standard'; freeMovement = false; selectionTarget = 'second'; hintCount = 0
      store.setState({ joinActive: true })
      canvas.addEventListener('pointermove', onMove, true)
      canvas.addEventListener('pointerdown', onDown, true)
      canvas.addEventListener('pointerup', onUp, true)
      canvas.addEventListener('pointercancel', onUp, true)
      canvas.addEventListener('pointerleave', onLeave)
      window.addEventListener('keydown', onKey, true)
      listenedControls = getControls?.() ?? controls
      listenedControls?.addEventListener?.('change', onControlsChange)
      panel.show(); await refreshSites(); return active
    } finally { if (version === lifecycle) opening = false }
  }
  function deactivate(force = false) {
    if (applying && force !== true) return false
    lifecycle++; opening = false; siteAbort?.abort(); siteAbort = null; sitesEpoch++
    cancelPreviewRequest(); clearPreview(); movement.detach()
    facePicker.clear(); nativePreview.clear()
    const wasActive = active; active = false; loading = false; first = null; second = null; pendingPick = null; visible = []; hovered = null; lastPointer = null
    restoreSelectionLevel()
    syncSelectedDisplay()
    root.visible = false; markers.clear(); panel.hide(); canvas.style.cursor = ''
    canvas.removeEventListener('pointermove', onMove, true); canvas.removeEventListener('pointerdown', onDown, true)
    canvas.removeEventListener('pointerup', onUp, true); canvas.removeEventListener('pointercancel', onUp, true); canvas.removeEventListener('pointerleave', onLeave)
    window.removeEventListener('keydown', onKey, true)
    listenedControls?.removeEventListener?.('change', onControlsChange); listenedControls = null
    if (consumedPointer != null && canvas.hasPointerCapture?.(consumedPointer)) canvas.releasePointerCapture(consumedPointer)
    consumedPointer = null
    if (store.getState().joinActive) store.setState({ joinActive: false })
    if (wasActive) onDeactivate?.()
    return true
  }
  const unsubscribe = store.subscribe((next, previous) => {
    if (next.currentDesign !== previous.currentDesign || next.currentGeometry !== previous.currentGeometry || next.assemblyActive !== previous.assemblyActive) refreshSavedJoins(next)
    if (!active) return
    if (method === 'end_to_side' && (next.currentGeometry !== previous.currentGeometry || next.currentHelixAxes !== previous.currentHelixAxes)) syncFacePicker()
    if (next.assemblyActive || !next.currentDesign || getDocumentToken() !== bound?.token) { deactivate(true); return }
    if (next.joinActive === false || OTHER_TOOLS.some(key => next[key] && !previous[key])) { deactivate(true); return }
    if (!syncing && next.currentDesign !== bound.design) {
      const signature = nativeSignature(next.currentDesign)
      if (next.currentDesign.id !== bound.design.id || signature !== bound.signature) { deactivate(true); return }
      // Keep an in-flight Apply bound to its original pin; harmless metadata
      // must not discard the eventual native mutation response.
      bound.design = next.currentDesign
      if (resyncPin) resyncPin.design = next.currentDesign
      if (!applying && !needsResync) { void refreshSites({ preserveSelection: true }); return }
    }
    if (!applying && !loading && !needsResync && !revisionCurrent(bound)) void refreshSites({ preserveSelection: true })
  })
  const getSiteScreenPositions = () => {
    if (!active) return []
    const rect = canvas.getBoundingClientRect()
    return nearbyJoinSites(eligibleSites(), { camera: liveCamera(), rect,
      clientX: rect.left + rect.width / 2, clientY: rect.top + rect.height / 2,
      isVisible: isSiteVisible, radius: Infinity, limit: Infinity,
    }).map(item => ({ ...item.site, x: item.x, y: item.y, z: item.depth }))
  }
  const getState = () => ({ compatibility, arrangements: method === 'end_to_side' && !params.phaseAware && first?.face_id && second?.face_id && bound ? arrangementSession.options(requestBody()) : [], faceCatalog, faceStage, method: params.phaseAware ? 'phase_join' : method, active, opening, busy: applying, loading, previewLoading, needsResync, freeMovement, freePose, hintCount, movementMode: movement.getMode(), sites, clusters, first, second, preview, status, params: { ...params }, visibleSiteIds: visible.map(item => item.site.id), hoveredSiteId: hovered?.id ?? null, revision: bound?.revision })
  const refreshVisibility = () => { if (!disposed) refreshSavedVisibility(store.getState()) }
  return {
    activate, deactivate, reset, apply, refreshSites, refreshVisibility, updateParameters, getState,
    isActive: () => active, isBusy: () => applying,
    testApi: { projectWorld(point) {
      const rect = canvas.getBoundingClientRect(), p = new THREE.Vector3(...point).project(liveCamera())
      return { x: rect.left + (p.x + 1) * rect.width / 2, y: rect.top + (1 - p.y) * rect.height / 2 }
    }, getState, getSiteScreenPositions, setMethod, pickFace, selectFaceStage, setCornerSelection, pickSite, updateParameters, refreshSites, apply, reset, clearSelection, toggleFreeMovement, pickCluster, setMovementMode, setFreePose: movement.setPose },
    dispose() {
      if (disposed) return
      facePicker.dispose(); nativePreview.dispose()
      disposed = true; deactivate(true); unsubscribe?.(); panel.dispose(); movement.dispose()
      markerGeometry.dispose(); sideGeometry.dispose(); Object.values(markerMaterials).forEach(material => material.dispose()); root.removeFromParent(); disposeLayer(savedJoins); savedJoins.removeFromParent()
      savedJoinLines.length = 0
    },
  }
}
