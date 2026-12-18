// @vitest-environment jsdom
import { expect, it, vi } from 'vitest'
import { sliceSelection } from './slice_selection.js'
import { initSliceview } from './sliceview.js'

it('projects exact selected elements and base ranges onto continued rows', () => {
  const rows = new Map([['a', { hids: ['a', 'arm'] }]])
  expect(sliceSelection(['line:a_-2_3_FORWARD', 'end:b_5_REVERSE'], null, rows))
    .toEqual(new Set(['a', 'arm', 'b']))
  expect(sliceSelection([], { ranges: [{ helix_id: 'b' }] }, rows)).toEqual(new Set(['b']))
  expect(sliceSelection([], null, rows)).toEqual(new Set())
})

it('keeps highlights across orientation changes and gates both mutations behind Edit', () => {
  vi.stubGlobal('svgPanZoom', () => ({}))
  vi.stubGlobal('requestAnimationFrame', () => 0)
  try {
    document.body.innerHTML = '<div><button aria-pressed="false">Edit</button><svg></svg></div>'
    const editButton = document.querySelector('button')
    const svg = document.querySelector('svg')
    const onAddHelix = vi.fn(), onRemoveHelix = vi.fn(), onHighlightHelix = vi.fn()
    const view = initSliceview(svg, svg.parentNode, { editButton, onAddHelix, onRemoveHelix, onHighlightHelix })
    view.update({ helices: [{ id: 'a', grid_pos: [0, 0] }], lattice_type: 'SQUARE' })
    const click = selector => svg.querySelector(selector).dispatchEvent(new MouseEvent('click'))
    click('.empty')
    click('.occupied')
    expect(onHighlightHelix).toHaveBeenCalledWith('a')
    expect(onAddHelix).not.toHaveBeenCalled()
    expect(onRemoveHelix).not.toHaveBeenCalled()
    view.setHighlightedHelices(new Set(['a']))
    view.setNativeOrientation(false)
    expect(svg.querySelector('.highlighted').dataset.helixId).toBe('a')
    view.setHighlightedHelices(new Set())
    expect(svg.querySelector('.highlighted')).toBeNull()
    editButton.click()
    click('.empty')
    click('.occupied')
    expect(onAddHelix).toHaveBeenCalledOnce()
    expect(onRemoveHelix).toHaveBeenCalledWith('a')
    editButton.click()
    click('.occupied')
    expect(onRemoveHelix).toHaveBeenCalledOnce()
    expect(onHighlightHelix).toHaveBeenCalledTimes(2)
  } finally {
    vi.unstubAllGlobals()
  }
})
