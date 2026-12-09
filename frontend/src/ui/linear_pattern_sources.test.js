import { createMockStore } from '../test-helpers/mock_store.js'
import { createSelectionController } from '../scene/selection_controller.js'
import { afterEach, expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { linearSources, linearSourceParams, createLinearSourceControls } from './linear_pattern_sources.js'
import { createGeneralLinearPanel } from './linear_pattern_general_panel.js'

const state = { currentDesign: { strands: [{ id: 's', name: 'Oligo', domains: [{}, {}] }], overhangs: [{ id: 'o', label: 'Handle' }], nanoparticles: [{ id: 'p' }] }, selection: { context: 'design', items: [{ kind: 'strand', id: 's' }] } }
afterEach(() => { document.body.replaceChildren() })
const button = text => [...document.querySelectorAll('button')].find(b => b.textContent === text)
const settle = async () => { await Promise.resolve(); await Promise.resolve() }

it('enumerates domain references and submits explicit placement choices', () => {
  const rows = linearSources(state.currentDesign, 'domain')
  expect(rows.map(r => r.label)).toEqual(['Oligo · Domain 1', 'Oligo · Domain 2'])
  expect(linearSourceParams([rows[1].ref], 'existing')).toMatchObject({ domains: [{ strand_id: 's', domain_index: 1 }], dna_placement: 'existing', cluster_ids: [] })
})

it('accumulates scene picks, retains highlights and removes only through the list', () => {
  const store = createMockStore(state), controller = createSelectionController({ store })
  const change = vi.fn(), controls = createLinearSourceControls(state, change, store)
  document.body.append(controls.element)
  controller.replace([{ kind: 'nanoparticle', id: 'p' }])
  expect(controls.params()).toMatchObject({ strand_ids: ['s'], nanoparticle_ids: ['p'] })
  controller.clear()
  expect(store.getState().selection.items).toHaveLength(2)
  expect(document.querySelectorAll('tr[data-hl="1"]')).toHaveLength(2)
  document.querySelector('[aria-label="Remove Strand · Oligo"]').click()
  expect(store.getState().selection.items).toEqual([{ kind: 'nanoparticle', id: 'p' }])
  expect(controls.params().strand_ids).toEqual([])
  controls.dispose()
  expect(store.getState().selection.items).toEqual([])
  controller.replace([{ kind: 'strand', id: 's' }])
  expect(controls.count()).toBe(1)
})

it('requires validation, previews actual results, and invalidates on edits', async () => {
  const panel = document.createElement('div'); document.body.append(panel)
  const scene = new THREE.Scene(), validatePattern = vi.fn().mockResolvedValue({ cylinders: [{ start: [10, 0, 0], end: [10, 0, 4], radius: 1 }], reports: [], new_strands: 2, new_overhangs: 0, new_proteins: 0, new_nanoparticles: 0 }), commitPattern = vi.fn().mockResolvedValue({}), close = vi.fn()
  const dispose = createGeneralLinearPanel({ panel, state, scene, validatePattern, commitPattern, context: { designId: 'd' }, onClose: close, onBusy: vi.fn() })
  expect(button('Confirm').disabled).toBe(true)
  button('Validate positions').click(); await settle()
  expect(scene.children[0].children).toHaveLength(1)
  expect(button('Confirm').disabled).toBe(false)
  const spacing = document.querySelector('[aria-label="Spacing 1 (nm)"]')
  spacing.value = '12'; spacing.dispatchEvent(new Event('input'))
  expect(button('Confirm').disabled).toBe(true)
  expect(scene.children[0].children).toHaveLength(0)
  button('Validate positions').click(); await settle()
  button('Confirm').click(); await settle()
  expect(commitPattern).toHaveBeenCalledWith(expect.objectContaining({ strand_ids: ['s'], spacing: 12 }), { designId: 'd' })
  expect(close).toHaveBeenCalled()
  dispose(); expect(scene.children).toHaveLength(0)
})

it('ignores late validation after a selection edit or disposal', async () => {
  const panel = document.createElement('div'); document.body.append(panel)
  let finish
  const scene = new THREE.Scene()
  const dispose = createGeneralLinearPanel({ panel, state, scene, validatePattern: () => new Promise(resolve => { finish = resolve }), commitPattern: vi.fn(), onClose: vi.fn(), onBusy: vi.fn() })
  button('Validate positions').click()
  document.querySelector('[aria-label="Remove Strand · Oligo"]').click()
  finish({ points: [], reports: [] }); await settle()
  expect(button('Confirm').disabled).toBe(true)
  dispose(); expect(scene.children).toHaveLength(0)
})

it.each(['strand', 'domain', 'cluster', 'protein', 'nanoparticle', 'overhang'])('automatically previews %s selections', async kind => {
  vi.useFakeTimers()
  const design = { ...state.currentDesign, cluster_transforms: [{ id: 'c' }], protein_attachments: [{ id: 'r' }] }
  const ref = linearSources(design, kind)[0].ref
  const panel = document.createElement('div'); document.body.append(panel)
  const scene = new THREE.Scene(), validatePattern = vi.fn().mockResolvedValue({ cylinders: [{ start: [1, 2, 3], end: [1, 2, 7], radius: 1 }], reports: [] })
  const dispose = createGeneralLinearPanel({ panel, state: { currentDesign: design, selection: { context: 'design', items: [ref] } }, scene, validatePattern, onBusy: vi.fn() })
  await vi.advanceTimersByTimeAsync(200)
  expect(validatePattern).toHaveBeenCalledOnce()
  expect(scene.children[0].children[0].geometry.type).toBe('CylinderGeometry')
  expect(button('Confirm').disabled).toBe(false)
  dispose(); vi.useRealTimers()
})

it('updates rigid previews synchronously while validation is pending and ignores stale replies', async () => {
  vi.useFakeTimers()
  const design = { nanoparticles: [{ id: 'np', diameter_nm: 8, pose: { values: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1] } }] }
  const panel = document.createElement('div'); document.body.append(panel)
  const scene = new THREE.Scene(), finish = []
  const validatePattern = vi.fn(() => new Promise(resolve => finish.push(resolve)))
  const dispose = createGeneralLinearPanel({ panel, state: { currentDesign: design, selection: { context: 'design', items: [{ kind: 'nanoparticle', id: 'np' }] } }, scene, validatePattern, onBusy: vi.fn() })
  const mesh = scene.children[0].children[0]
  expect(mesh.count).toBe(2)
  expect(validatePattern).not.toHaveBeenCalled()
  await vi.advanceTimersByTimeAsync(180)
  const spacing = document.querySelector('[aria-label="Spacing 1 (nm)"]')
  spacing.value = '23'; spacing.dispatchEvent(new Event('input'))
  const matrix = new THREE.Matrix4(); mesh.getMatrixAt(0, matrix)
  expect(matrix.elements[12]).toBe(23)
  expect(scene.children[0].children[0]).toBe(mesh)
  expect(button('Confirm').disabled).toBe(true)
  finish[0]({ ellipsoids: [], reports: [] }); await settle()
  expect(mesh.count).toBe(2)
  expect(button('Confirm').disabled).toBe(true)
  dispose(); await vi.runAllTimersAsync()
  expect(scene.children).toHaveLength(0)
  expect(validatePattern).toHaveBeenCalledOnce()
  vi.useRealTimers()
})
