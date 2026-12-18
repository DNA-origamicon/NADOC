import { beforeEach, describe, expect, it, vi } from 'vitest'
import { initSpreadsheetPanel } from './spreadsheet_panel.js'
import { spreadsheetColumns } from './spreadsheet_schema.js'
import { initSpreadsheetSort, readSpreadsheetSortOrder } from './spreadsheet_sort.js'

describe('shared spreadsheet structure', () => {
  beforeEach(() => {
    document.body.innerHTML = ''
    localStorage.clear()
  })

  it('uses one column schema, with Show as the only viewer-only column', () => {
    const editorKeys = spreadsheetColumns().map(column => column.key)
    const viewerKeys = spreadsheetColumns({ includeViewerOnly: true }).map(column => column.key)

    expect(viewerKeys.filter(key => key !== 'show')).toEqual(editorKeys)
    expect(viewerKeys).toContain('show')
  })

  it('builds and persists the shared compact sort controls', () => {
    const toolbar = document.createElement('div')
    const anchor = document.createElement('div')
    toolbar.appendChild(anchor)
    document.body.appendChild(toolbar)
    const onChange = vi.fn()

    const { order, element } = initSpreadsheetSort({
      toolbar,
      before: anchor,
      storageKey: 'test_sheet_sort',
      onChange,
    })

    expect(order).toEqual(['group', 'color', 'length'])
    expect(element.querySelectorAll('.sheet-sort-select')).toHaveLength(3)
    const first = element.querySelector('.sheet-sort-select')
    first.value = 'length'
    first.dispatchEvent(new Event('change', { bubbles: true }))
    expect(readSpreadsheetSortOrder('test_sheet_sort')).toEqual(['length', 'color', 'length'])
    expect(onChange).toHaveBeenCalled()
  })
})

describe('shared spreadsheet splitter', () => {
  it.each(['pointerup', 'lostpointercapture', 'pointercancel'])('stops resizing on %s and remembers the last height', end => {
    document.body.innerHTML = '<div id="sheet-edge"><button id="sheet-toggle"></button></div><div id="spreadsheet-panel"></div>'
    const edge = document.getElementById('sheet-edge')
    const panel = document.getElementById('spreadsheet-panel')
    const button = document.getElementById('sheet-toggle')
    edge.setPointerCapture = vi.fn()
    localStorage.setItem('test_sheet_open', 'true')
    localStorage.setItem('test_sheet_height', '180')
    const onOpen = vi.fn()
    initSpreadsheetPanel(panel, { storageKey: 'test_sheet', reservedHeight: 160, onOpen })
    const pointer = (target, type, y, id = 1) =>
      target.dispatchEvent(new PointerEvent(type, { bubbles: true, clientY: y, pointerId: id, button: 0 }))
    pointer(button.querySelector('svg'), 'pointerdown', 300)
    expect(edge.setPointerCapture).not.toHaveBeenCalled()
    pointer(edge, 'pointerdown', 300)
    pointer(edge, 'pointermove', 150, 2)
    expect(panel.style.height).toBe('180px')
    pointer(edge, 'pointermove', 240)
    pointer(edge, end, 240)
    pointer(edge, 'pointermove', 330)
    expect(document.body.style.cursor).toBe('')
    expect(panel.style.height).toBe('240px')
    button.click()
    expect(panel.style.height).toBe('0px')
    expect(localStorage.getItem('test_sheet_open')).toBe('false')
    button.click()
    expect(panel.style.height).toBe('240px')
    expect(onOpen).toHaveBeenCalledOnce()
  })
})
