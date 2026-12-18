import { Euler, MathUtils, Matrix3, Matrix4, Vector3 } from 'three'
import { createSweepPreview } from '../scene/sweep_preview.js'
import { initSweepPoints } from './sweep_points.js'

/** The two terminal frames belong to Brace. Only interior controls are authored. */
export function createBraceSweep(root, scene, controls, changed) {
  root.innerHTML = `<button type="button" class="def-btn" aria-expanded="false">Modify sweep path</button>
    <fieldset class="tool-section" hidden><legend>Define sweep path</legend>
    <p class="tool-help">Offsets in nm from the first fixed section. Z follows the first join direction. Tab toggles move and rotate.</p>
    <div data-points></div>
    <div class="def-btn-row"><button class="def-btn" type="button">Discard</button>
      <button class="def-btn primary" type="button">Done</button></div></fieldset>`
  const [modify, discard, done] = root.querySelectorAll('button')
  const panel = root.querySelector('fieldset')
  let frame, path = [], before, preview
  const container = document.createElement('div')
  const editor = initSweepPoints(container, () => {
    const angles = editor.getOrientations()
    path = editor.getPoints().slice(1, -1).map((xyz, i) => ({ xyz, angles: angles[i + 1] }))
    if (valid()) {
      if (path.length + 2 !== count) draw()
      else preview?.updateDraft(editor.getPoints(), orientations(), editor.getSelected())
    }
    changed()
  }, i => preview?.select(i), i => preview?.getOrientation(i), { fixedEnds: true })
  const valid = () => path.every(p => p.xyz.every(Number.isFinite))
  const endpoint = () => frame.endpoint_nm ?? [0,0,frame.chord_nm]
  function orientations() {
    let end = [0,0,0]
    if (frame.end_rotation) {
      const matrix = new Matrix4().setFromMatrix3(new Matrix3().set(...frame.end_rotation.flat()))
      const { x, y, z } = new Euler().setFromRotationMatrix(matrix, 'YXZ')
      end = [x, y, z].map(MathUtils.radToDeg)
    }
    return [[0,0,0], ...path.map(p => p.angles), end]
  }
  let count = 0
  function draw() {
    if (!preview || !frame || !valid()) return
    const points = [[0,0,0], ...path.map(p => p.xyz), endpoint()]
    count = points.length
    const rotation = new Matrix3().set(...frame.point_rotation.flat())
    const origin = new Vector3(...frame.origin_nm)
    const world = points.map(p => new Vector3(...p).applyMatrix3(rotation).add(origin).toArray())
    const angles = orientations()
    preview.update({ ...frame, orientation_basis: frame.point_rotation, points_nm: world,
      path_nm: world, point_bases: points.map(() => frame.point_rotation) }, { orientations_deg: angles, fixed_join_ends: true })
    preview.updateDraft(points, angles, editor.getSelected())
  }
  function load() {
    editor.setPoints([[0,0,0], ...path.map(p => p.xyz), endpoint()])
    editor.setOrientations([null, ...path.map(p => p.angles), null])
    draw()
  }
  function hide() {
    preview?.dispose()
    preview = null
    container.remove()
    panel.hidden = true
    modify.hidden = false
    modify.setAttribute('aria-expanded', 'false')
  }
  modify.onclick = () => {
    if (!frame) return
    before = path
    modify.hidden = true
    modify.setAttribute('aria-expanded', 'true')
    root.querySelector('[data-points]').append(container)
    panel.hidden = false
    preview = createSweepPreview(scene, { ...controls,
      canMove: i => !panel.disabled && editor.canMove(i),
      canOrient: i => !panel.disabled && editor.canOrient(i),
      onMove: editor.move, onOrient: editor.orient, onSelect: editor.select })
    load()
  }
  done.onclick = hide
  discard.onclick = () => { path = before; hide(); changed() }
  return {
    valid,
    reset(value) { hide(); frame = null; modify.disabled = true; path = value ?? [] },
    show(visible, busy) {
      root.hidden = !visible
      if (!visible) hide()
      panel.disabled = busy
      modify.disabled = busy || !(frame?.chord_nm > 0)
    },
    fitted(value) {
      if (!value) return
      const resized = value.chord_nm !== frame?.chord_nm ||
        value.endpoint_nm?.some((v, i) => v !== frame?.endpoint_nm?.[i])
      frame = value
      modify.disabled = !(frame.chord_nm > 0)
      if (preview) resized ? load() : draw()
    },
    parameters: () => path.length ? { sweep_path: path } : {},
  }
}
