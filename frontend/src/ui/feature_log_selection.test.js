// @vitest-environment jsdom
import { describe, it, expect, vi } from 'vitest'
import { featureFootprints, selectFeatureRows, createFeatureLogSelection } from './feature_log_selection.js'

describe('feature row selection', () => {
  it('replaces, toggles, and extends a stable Excel range anchor', () => {
    const order = ['1', '2', '2.0', '3', '4']
    let state = selectFeatureRows(new Set(), null, '2', order, {})
    state = selectFeatureRows(state.selected, state.anchor, '4', order, { ctrlKey: true })
    expect([...state.selected]).toEqual(['2', '4'])
    state = selectFeatureRows(state.selected, state.anchor, '4', order, { ctrlKey: true })
    expect([...state.selected]).toEqual(['2'])
    state = selectFeatureRows(state.selected, state.anchor, '2.0', order, { shiftKey: true })
    expect([...state.selected]).toEqual(['2.0', '3', '4'])
    expect(state.anchor).toBe('4')
  })
  it('resolves live inputs and lattice outputs without recovering a snapshot', () => {
    const refs = featureFootprints({ strands: [{ id: 's', domains: [{ helix_id: 'h_XY_0_1' }] }],
      feature_log: [{ params: { cells: [[0, 1]] }, post_state_gz_b64: 'never decode' },
        { children: [{ params: { strand_id: 's' } }] }, { params: { strand_id: 'deleted' } }] })
    expect(refs.get('1')).toEqual([{ kind: 'domain', strandId: 's', domainIndex: 0 }])
    expect(refs.get('2.0')).toEqual([{ kind: 'strand', id: 's' }])
    expect(refs.get('3')).toEqual([])
  })
  it('highlights synchronously, ignores action buttons and deletes the entire selection once', async () => {
    const list = document.createElement('div')
    list.innerHTML = '<div data-fl-row="1">One<button>edit</button><span data-fl-action="expand">Expand</span></div><div data-fl-row="2">Two</div>'
    document.body.append(list)
    const highlight = vi.fn(), remove = vi.fn().mockResolvedValue({})
    const controller = createFeatureLogSelection({ list, getContext: () => ({}), onHighlight: highlight, onDelete: remove })
    controller.refresh({ strands: [{ id: 's', domains: [] }], feature_log: [{ params: { strand_id: 's' } }, {}] })
    list.children[0].click()
    expect(highlight).toHaveBeenLastCalledWith([{ kind: 'strand', id: 's' }], { featureKeys: ['1'] })
    list.querySelector('button').click()
    const expand = vi.fn()
    list.querySelector('span').addEventListener('click', expand)
    list.querySelector('span').click()
    expect(expand).toHaveBeenCalledOnce()
    expect(highlight).toHaveBeenCalledTimes(1)
    list.children[1].dispatchEvent(new MouseEvent('click', { bubbles: true, ctrlKey: true }))
    list.children[1].dispatchEvent(new KeyboardEvent('keydown', { key: 'Delete', bubbles: true }))
    await Promise.resolve()
    expect(remove).toHaveBeenCalledExactlyOnceWith([{ index: 0 }, { index: 1 }], {})
    expect(list.querySelectorAll('[aria-selected="true"]')).toHaveLength(2)
    controller.dispose()
    list.remove()
  })
  it('clears rows, highlights and the range anchor on outside or blank-area clicks', () => {
    const list = document.createElement('div'), canvas = document.createElement('canvas')
    list.innerHTML = '<div data-fl-row="1">One</div><div data-fl-row="2">Two</div><div data-fl-row="3">Three</div>'
    document.body.append(list, canvas)
    const highlight = vi.fn(), remove = vi.fn()
    const controller = createFeatureLogSelection({ list, getContext: () => ({}), onHighlight: highlight, onDelete: remove })
    list.style.cssText = 'position: relative'
    controller.refresh({ feature_log: [{}, {}, {}] })
    expect(list.style.userSelect).toBe('none')
    try {
      list.children[0].click()
      list.children[2].dispatchEvent(new MouseEvent('click', { bubbles: true, shiftKey: true }))
      expect(controller.selected.size).toBe(3)
      // Viewport tools commonly stop propagation; capture still clears selection.
      canvas.addEventListener('pointerdown', event => event.stopPropagation())
      canvas.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true, button: 0 }))
      expect(controller.selected.size).toBe(0)
      expect(list.querySelectorAll('[aria-selected="true"]')).toHaveLength(0)
      expect(highlight).toHaveBeenLastCalledWith([], {})
      list.children[1].dispatchEvent(new KeyboardEvent('keydown', { key: 'Delete', bubbles: true }))
      expect(remove).not.toHaveBeenCalled()
      list.children[2].dispatchEvent(new MouseEvent('click', { bubbles: true, shiftKey: true }))
      expect([...controller.selected]).toEqual(['3'])
      list.click()
      expect(controller.selected.size).toBe(0)
      list.children[0].click()
      canvas.click()
      expect(controller.selected.size).toBe(0)
    } finally { controller.dispose(); list.remove(); canvas.remove() }
    highlight.mockClear()
    canvas.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true }))
    document.body.click()
    expect(highlight).not.toHaveBeenCalled()
  })

})
