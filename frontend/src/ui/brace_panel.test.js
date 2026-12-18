import { expect, it, vi } from 'vitest'
import { braceFootprint } from './brace_panel.js'
import { joinFaceSteps } from './join_end_side_options.js'

const fixture = (a, b) => {
  const groups = [a, b].map((pattern, i) => pattern.map((grid_pos, k) => ({ id: i + '-' + k, grid_pos })))
  return {
    helices: groups.flat(),
    cluster_transforms: groups.map((axes, i) => ({ id: String(i), helix_ids: axes.map((h) => h.id) })),
  }
}
const sites = [{ cluster_id: '0' }, { cluster_id: '1' }]

it('uses the smaller occupied section including holes and preserves lattice parity', () => {
  const pattern = [
    [11, -5],
    [11, -4],
    [13, -5],
    [13, -3],
  ]
  const d = fixture(
    [
      [0, 1],
      [0, 2],
      [0, 3],
      [1, 1],
      [1, 3],
    ],
    pattern
  )
  const result = braceFootprint(d, sites)
  expect(result.source).toBe(1)
  expect(result.cells).toEqual([
    [-1, -1],
    [-1, 0],
    [1, -1],
    [1, 1],
  ])
  expect(d.helices.at(-1).grid_pos).toEqual([13, -3])
  expect(braceFootprint(d, [...sites].reverse()).cells).toEqual(result.cells)
})
it('uses the first selected face to break ties and rejects missing cells', () => {
  const d = fixture(
    [
      [1, 1],
      [1, 2],
    ],
    [
      [2, 3],
      [3, 3],
    ]
  )
  expect(braceFootprint(d, sites).source).toBe(0)
  d.helices[0].grid_pos = null
  expect(() => braceFootprint(d, sites)).toThrow(/lattice/)
})
it('shares the Join selection stages with two lateral faces', () => {
  const el = document.createElement('div')
  el.innerHTML = joinFaceSteps(true)
  expect([...el.querySelectorAll('[data-stage]')].map((b) => b.dataset.stage)).toEqual([
    'side-cluster',
    'side-face',
    'end-cluster',
    'end-face',
  ])
  expect(el.textContent.match(/Side face/g)).toHaveLength(2)
  expect(joinFaceSteps()).toContain('End face')
})

it('previews immediately, edits in the popup and discards a late fit after closing', async () => {
  const { initBraceTool } = await import('./brace_panel.js')
  const THREE = await import('three')
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera()
  const canvas = document.createElement('canvas')
  canvas.id = 'canvas'
  document.body.append(canvas)
  const host = new THREE.Group()
  const controls = { target: new THREE.Vector3(), enableRotate: true, update: vi.fn() }
  const design = {
    id: 'part',
    lattice_type: 'SQUARE',
    ...fixture(
      [
        [0, 0],
        [1, 0],
        [0, 1],
        [1, 1],
      ],
      [
        [0, 0],
        [0, 1],
      ]
    ),
  }
  const state = { currentDesign: design }
  const ctx = new Proxy({ measureText: () => ({ width: 8 }) }, { get: (obj, key) => obj[key] ?? (() => {}) })
  const graphics = vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(ctx)
  const clusters = sites.map((site) => ({
    ...site,
    eligible: true,
    midpoint_bp: 80,
    brace_min_bp: 24,
    brace_max_bp: 136,
    min_bp: 0,
    max_bp: 160,
    lattice_type: 'SQUARE',
    faces: [
      { id: 'row+', kind: 'side', normal: [0, 1, 0] },
      { id: 'row-', kind: 'side', normal: [0, -1, 0] },
    ],
    selection_hull: {
      start: [
        [0, 0, 0],
        [1, 0, 0],
        [0, 1, 0],
      ],
      end: [
        [0, 0, 1],
        [1, 0, 1],
        [0, 1, 1],
      ],
    },
  }))
  let finish,
    revision = 2
  const api = {
    currentRevisionWatermark: () => revision,
    getClusterJoinFaces: async () => ({ design_id: design.id, revision, clusters }),
    previewClusterJoin: vi.fn((request) =>
      request.drag_preview
        ? Promise.resolve({
            valid: true,
            provisional: true,
            design_id: design.id,
            revision,
            stock_bp: 120,
            stock_matrix: new THREE.Matrix4().toArray(),
            cylinders: [[0, [0, 0, 0], [0, 0, 1]], ...request.cells.map(([x, y]) => [1, [x, y, 0], [x, y, 1]])],
            backbones: [],
            rotations: [
              { allowed: [0, 2], direction: [1, 3], selected: 0 },
              { allowed: [1, 3], direction: [0, 2], selected: 3 },
            ],
          })
        : new Promise((resolve) => {
            finish = resolve
          })
    ),
  }
  const previewToolCluster = vi.fn(() => '0')
  const clearToolClusterPreview = vi.fn()
  const helixCtrl = { setTemporaryCylinderHelices: vi.fn() }
  const tool = initBraceTool({
    scene,
    canvas,
    api,
    getLiveRoot: () => host,
    getHelixCtrl: () => helixCtrl,
    store: { subscribe: vi.fn(), getState: () => state, setState: (patch) => Object.assign(state, patch) },
    getCamera: () => camera,
    getControls: () => controls,
    prepare: vi.fn(),
    getDocId: () => 'doc',
    showToast: vi.fn(),
    selectionManager: {
      previewToolCluster,
      clearToolClusterPreview,
      setSelectionLevel: vi.fn(),
      getSelectionLevel: () => 'default',
    },
  })
  const q = (selector) => document.querySelector(selector)
  try {
    await tool.open()
    const button = q('#brace-next')
    canvas.dispatchEvent(new MouseEvent('pointermove', { clientX: 23, clientY: 56 }))
    expect(previewToolCluster).toHaveBeenCalledWith(23, 56, ['0', '1'])
    canvas.dispatchEvent(new MouseEvent('pointerdown', { clientX: 23, clientY: 56 }))
    expect(helixCtrl.setTemporaryCylinderHelices).toHaveBeenLastCalledWith(design.cluster_transforms[0].helix_ids)
    for (const value of ['row+', '1', 'row-']) {
      q('#brace-choice').value = value
      q('#brace-choice').dispatchEvent(new Event('change'))
      if (value === 'row+') {
        canvas.dispatchEvent(new MouseEvent('pointermove', { clientX: 16, clientY: 50 }))
        expect(previewToolCluster).toHaveBeenLastCalledWith(16, 50, ['1'])
      }
    }
    expect(api.previewClusterJoin.mock.calls[0][0].drag_preview).toBe(true)
    expect(button.textContent).toBe('Apply Brace')
    expect(q('[data-section]').hidden).toBe(true)
    await vi.waitFor(() => expect(finish).toBeDefined())
    const first = api.previewClusterJoin.mock.calls.at(-1)
    expect(first[0].cells).toEqual([
      [0, 0],
      [0, 1],
    ])
    expect(q('#brace-roll-0 option[value="1"]').disabled).toBe(true)
    expect(q('#brace-roll-1 option[value="0"]').disabled).toBe(true)
    const fixed = q('#brace-bp-0')
    const moving = q('#brace-bp-1')
    for (const value of ['', '23', '24.5', '137']) {
      moving.value = value
      moving.dispatchEvent(new Event('input'))
      expect(moving.getAttribute('aria-invalid')).toBe('true')
      expect(fixed.getAttribute('aria-invalid')).toBe('false')
      expect(button.disabled).toBe(true)
      expect(q('#brace-status').textContent).toContain('24 to 136 bp')
    }
    q('[data-center="1"]').click()
    expect(moving.getAttribute('aria-invalid')).toBe('false')
    const depth = q('#brace-depth-0')
    expect(depth.placeholder).toBe('Auto')
    expect(depth.value).toBe('')
    expect(depth.step).toBe('1')
    depth.value = '0'
    expect(depth.validity.valid).toBe(true)
    depth.value = '0.5'
    depth.dispatchEvent(new Event('input'))
    expect(first[1].signal.aborted).toBe(true)
    expect(button.disabled).toBe(true)
    expect(q('#brace-status').textContent).toContain('whole layers')
    for (const [i, t] of [2, 1].entries()) {
      const sel = q('#brace-roll-' + i)
      sel.value = String(t)
      sel.dispatchEvent(new Event('change'))
    }
    expect(first[1].signal.aborted).toBe(true)
    finish = undefined
    for (const [id, value] of [
      ['brace-slider-0', '75'],
      ['brace-angle-1', '110'],
      ['brace-length', '172'],
      ['brace-depth-0', '1'],
      ['brace-depth-1', '2'],
      ['brace-depth-1', ''],
    ]) {
      const input = q('#' + id)
      input.value = value
      input.dispatchEvent(new Event('input'))
    }
    expect(q('#brace-angle-0').value).toBe('75')
    q('[data-edit-section]').click()
    expect(button.textContent).toBe('Done')
    expect(helixCtrl.setTemporaryCylinderHelices).toHaveBeenLastCalledWith([])
    expect(controls.enableRotate).toBe(true)
    expect(host.visible).toBe(false)
    const grid = q('#brace-panel canvas')
    expect(grid).toBe(document.activeElement)
    expect(q('#brace-status').textContent).toContain('2 occupied')
    q('#brace-panel [data-clear]').click()
    expect(button.disabled).toBe(true)
    grid.dispatchEvent(new MouseEvent('pointerdown', { clientX: 112, clientY: 115 }))
    grid.dispatchEvent(new MouseEvent('pointerup', { clientX: 112, clientY: 115 }))
    expect(button.disabled).toBe(false)
    expect(scene.getObjectByName('phase-join-drag').children[1].count).toBe(1)
    q('#brace-panel [data-back]').click()
    expect(button.textContent).toBe('Apply Brace')
    q('[data-edit-section]').click()
    expect(q('#brace-status').textContent).toContain('2 occupied')
    q('#brace-panel [data-restore]').click()
    revision++
    button.click()
    await vi.waitFor(() => expect(finish).toBeDefined())
    const [request, { signal }] = api.previewClusterJoin.mock.calls.at(-1)
    expect(request.sites.map((s) => s.quarter_turns)).toEqual([2, 1])
    expect(request.sites.map((s) => s.corner_depth)).toEqual([1, null])
    expect(request.length_bp).toBe(172)
    expect(request.sites.map((s) => s.angle_deg)).toEqual([75, 110])
    expect(request.expected_revision).toBe(3)
    expect(request.cells).toEqual([
      [0, 0],
      [0, 1],
    ])
    expect(button.disabled).toBe(true)
    q('#brace-keep-fixed').click()
    expect(q('[data-geometry]').hidden).toBe(true)
    expect(q('[data-sweep] fieldset').hidden).toBe(true)
    await vi.waitFor(() => expect(api.previewClusterJoin.mock.calls.at(-1)[0].keep_clusters_fixed).toBe(true))
    const auto = api.previewClusterJoin.mock.calls.at(-1)[0]
    expect(auto.length_bp).toBeUndefined()
    expect(auto.sites.every(s => s.angle_deg == null && s.quarter_turns == null)).toBe(true)
    q('#brace-keep-fixed').click()
    expect(q('[data-geometry]').hidden).toBe(false)
    await vi.waitFor(() => expect(api.previewClusterJoin.mock.calls.at(-1)[0].length_bp).toBe(172))
    tool.close()
    expect(host.visible).toBe(true)
    expect(signal.aborted).toBe(true)
    finish({ valid: false, errors: ['obsolete fit'] })
    await Promise.resolve()
    expect(q('#brace-status').textContent).not.toContain('obsolete')
    expect(state.braceActive).toBe(false)
  } finally {
    tool.close()
    graphics.mockRestore()
    document.body.replaceChildren()
  }
})
