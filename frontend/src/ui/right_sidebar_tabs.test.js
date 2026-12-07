import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { JSDOM } from 'jsdom'
import { initRightSidebarTabs } from './right_sidebar_tabs.js'

describe('right sidebar tabs', () => {
  afterEach(() => { document.defaultView.__rightSidebar?.dispose(); document.defaultView.close() })
  beforeEach(() => {
    const dom = new JSDOM(`
      <div id="right-tab-strip">
        <button id="right-tab-toggle"></button>
        <button class="right-tab-btn" data-tab="assembly" hidden></button>
        <button class="right-tab-btn" data-tab="properties"></button>
        <button class="right-tab-btn" data-tab="visualization"></button>
        <button class="right-tab-btn" data-tab="clustering"></button>
        <button class="right-tab-btn" data-tab="overhangs"></button><button data-tab="em"></button>
      </div>
      <div id="right-panel">
        <div id="right-tab-content-assembly"></div>
        <div id="right-tab-content-properties"></div>
        <div id="right-tab-content-visualization"></div>
        <div id="right-tab-content-clustering"></div>
        <div id="right-tab-content-overhangs"></div><div id="right-tab-content-em"></div>
        <div class="panel-section" id="move-rotate-panel"></div>
        <div class="panel-section" id="properties-section"></div>
        <div class="panel-section" id="blunt-panel-actions" style="display:none"></div>
        <div class="panel-section" id="extrude-panel"></div>
        <div class="panel-section" id="deform-panel"></div>
        <div class="panel-section" id="strand-hist-section"></div>
        <div class="panel-section" id="groups-panel"></div>
        <div class="panel-section" id="repr-options-section"></div>
        <div class="panel-section" id="coloring-options-section"></div>
        <div class="panel-section" id="cluster-panel"></div>
        <div class="panel-section" id="cluster-folding-panel"></div>
        <div class="panel-section" id="joints-panel"></div>
        <div class="panel-section" id="overhang-panel"></div>
        <div class="panel-section" id="overhang-connections-section"></div>
        <div class="panel-section" id="strand-anim-panel"></div>
        <div class="panel-section" id="assembly-panel"></div>
        <div class="panel-section" id="assembly-overhang-panel"></div>
        <div class="panel-section" id="assembly-oconn-panel"></div>
        <button id="reset-btn"></button><button id="unhide-all-btn"></button>
      </div>
      <button id="menu-view-detail-full" class="is-checked"></button>
    `)
    globalThis.document = dom.window.document
    globalThis.MutationObserver = dom.window.MutationObserver
    globalThis.requestAnimationFrame = fn => setTimeout(fn, 16)
    globalThis.cancelAnimationFrame = clearTimeout
  })

  it('reveals requested properties in the current column when there is no room for another', () => {
    const tabs = initRightSidebarTabs({ document, storage: null, getAvailableWidth: () => 280 })
    expect(tabs.getOpenPanels()).toEqual(['visualization'])
    tabs.toggleCollapsed()
    expect(tabs.open('properties', { replaceIfFull: true })).toBe(true)
    expect(tabs.getOpenPanels()).toEqual(['properties'])
    expect(tabs.isCollapsed()).toBe(false)
    expect(document.getElementById('right-tab-content-properties').hidden).toBe(false)
    tabs.dispose()
  })

  it.each([false, true])('keeps EM contextual in assembly mode %s', assembly => {
    const storage = { getItem: () => JSON.stringify({ activeTab: 'em', instances: [
      { type: 'properties', width: 280 }, { type: 'em', width: 280 },
    ] }), setItem: vi.fn() }
    const tabs = initRightSidebarTabs({ document, storage, getAvailableWidth: () => 1600 })
    const button = document.querySelector('[data-tab="em"]')
    tabs.setAssemblyMode(assembly)
    expect(button.hidden).toBe(true)
    expect(tabs.getOpenPanels()).not.toContain('em')
    expect(tabs.open('em')).toBe(true)
    expect(button.hidden).toBe(false)
    button.click()
    const copies = tabs.getInstances().filter(item => item.type === 'em')
    expect(copies).toHaveLength(1)
    tabs.close(copies[0].id)
    expect(button.hidden).toBe(true)
    tabs.render()
    expect(button.hidden).toBe(true)
    expect(tabs.open('em')).toBe(true)
    expect(button.hidden).toBe(false)
  })

  it.each([false, true])('keeps the nanoparticle tab after closing in assembly mode %s', assembly => {
    const tabs = initRightSidebarTabs({ document, storage: null, getAvailableWidth: () => 1600 })
    tabs.setAssemblyMode(assembly)
    tabs.setEMAvailable(true)
    const button = document.querySelector('[data-tab="em"]')
    expect(button.hidden).toBe(false)
    button.click()
    tabs.close(tabs.getInstances().find(item => item.type === 'em').id)
    expect(button.hidden).toBe(false)
    button.click()
    tabs.setEMAvailable(false)
    expect(button.hidden).toBe(true)
    expect(tabs.getOpenPanels()).not.toContain('em')
  })

  it('preserves column identities and widths through context editing', () => {
    const tabs = initRightSidebarTabs({ document, storage: null, getAvailableWidth: () => 1600 })
    tabs.setAssemblyMode(true)
    const before = tabs.getInstances()
    tabs.setAssemblyMode(false, { contextual: true })
    expect(tabs.getInstances().map(({ id, width }) => ({ id, width }))).toEqual(before.map(({ id, width }) => ({ id, width })))
    expect(tabs.getOpenPanels()).not.toContain('assembly')
    tabs.setAssemblyMode(true, { contextual: true })
    expect(tabs.getInstances()).toEqual(before)
    tabs.dispose()
  })

  it('does not leave an EM tab when there is no room to open it', () => {
    const tabs = initRightSidebarTabs({ document, storage: null, getAvailableWidth: () => 280 })
    expect(tabs.open('em')).toBe(false)
    expect(document.querySelector('[data-tab="em"]').hidden).toBe(true)
  })

  it('groups the requested sections and switches panes', () => {
    const storage = { getItem: () => null, setItem: () => {} }
    const tabs = initRightSidebarTabs({ document, getAvailableWidth: () => 1600, storage })
    expect(document.getElementById('measurements-section')).toBeNull()
    expect(document.querySelector('#right-tab-content-properties #extrude-panel')).toBeNull()
    expect(document.querySelector('#right-tab-content-properties #deform-panel')).toBeNull()
    expect(document.querySelector('#right-tab-content-clustering #cluster-folding-panel')).toBeTruthy()
    expect(document.querySelector('#right-tab-content-properties #move-rotate-panel')).toBeNull()
    expect(document.querySelector('#right-tab-content-clustering #joints-panel')).toBeTruthy()
    expect(document.querySelector('#right-tab-content-overhangs #strand-anim-panel')).toBeTruthy()
    expect(document.querySelector('#right-tab-content-visualization #coloring-options-section')).toBeTruthy()
    expect(document.querySelector('#right-tab-content-visualization #right-view-actions #reset-btn')).toBeTruthy()
    expect(document.querySelector('#right-tab-content-visualization #right-multi-view-body')).toBeTruthy()
    expect(document.querySelector('#right-tab-content-visualization #right-multi-overlay-body')).toBeTruthy()
    tabs.select('visualization')
    expect(document.getElementById('right-tab-content-properties').hidden).toBe(true)
    expect(document.getElementById('right-tab-content-visualization').hidden).toBe(false)
    tabs.select('visualization')
    expect(tabs.getOpenPanels()).toEqual(['visualization'])
    document.getElementById('right-tab-toggle').click()
    expect(document.getElementById('right-panel').classList.contains('hidden')).toBe(true)
    document.getElementById('right-tab-toggle').click()
    expect(document.getElementById('right-panel').classList.contains('hidden')).toBe(false)
  })

  it('opens a requested tab without collapsing it when it is already active', () => {
    const tabs = initRightSidebarTabs({ document, getAvailableWidth: () => 1600, storage: null })
    tabs.open('properties')
    expect(tabs.getActiveTab()).toBe('properties')
    expect(tabs.isCollapsed()).toBe(false)
    tabs.open('properties')
    expect(tabs.isCollapsed()).toBe(false)
  })

  it('reveals domain-end actions in Properties after a ring pick', async () => {
    const tabs = initRightSidebarTabs({ document, getAvailableWidth: () => 1600, storage: null })
    tabs.open('visualization')
    document.getElementById('right-tab-toggle').click()
    const panel = document.getElementById('blunt-panel-actions')
    expect(panel.parentElement.id).toBe('right-tab-content-properties')
    panel.style.display = 'block'
    await new Promise(resolve => setTimeout(resolve, 0))
    expect(tabs.getActiveTab()).toBe('properties')
    expect(tabs.isCollapsed()).toBe(false)
  })

  it('notifies subscribers when the active right-sidebar tab changes', () => {
    const tabs = initRightSidebarTabs({ document, getAvailableWidth: () => 1600, storage: null })
    const listener = vi.fn()
    const unsubscribe = tabs.onChange(listener)
    tabs.open('visualization')
    expect(listener).toHaveBeenLastCalledWith({ activeTab: 'visualization', collapsed: false, openPanels: ['visualization'] })
    unsubscribe()
    tabs.open('properties')
    expect(listener).toHaveBeenCalledTimes(1)
  })

  it('does not restore the hidden assembly tab in a part frontend', () => {
    const storage = {
      getItem: () => JSON.stringify({ activeTab: 'assembly', collapsed: false }),
      setItem: () => {},
    }
    const tabs = initRightSidebarTabs({ document, getAvailableWidth: () => 1600, storage })
    expect(tabs.getActiveTab()).toBe('visualization')
    expect(document.querySelector('[data-tab="assembly"]').hidden).toBe(true)
    expect(document.getElementById('right-tab-content-assembly').hidden).toBe(true)
    expect(document.getElementById('right-tab-content-properties').hidden).toBe(true)
  })

  it('keeps the assembly overview separate from overhang-related sections', () => {
    const tabs = initRightSidebarTabs({ document, getAvailableWidth: () => 1600, storage: null })
    const button = document.querySelector('[data-tab="assembly"]')
    expect(button.hidden).toBe(true)
    expect(document.querySelector('#right-tab-content-assembly #assembly-panel')).toBeTruthy()
    expect(document.querySelector('#right-tab-content-assembly #assembly-overhang-panel')).toBeNull()
    expect(document.querySelector('#right-tab-content-assembly #assembly-oconn-panel')).toBeNull()
    expect(document.querySelector('#right-tab-content-overhangs #assembly-overhang-panel')).toBeTruthy()
    expect(document.querySelector('#right-tab-content-overhangs #assembly-oconn-panel')).toBeTruthy()

    tabs.setAssemblyMode(true)
    expect(button.hidden).toBe(false)
    expect(tabs.getActiveTab()).toBe('assembly')
    expect(document.getElementById('right-tab-content-assembly').hidden).toBe(false)

    tabs.setAssemblyMode(false)
    expect(button.hidden).toBe(true)
    expect(tabs.getActiveTab()).toBe('properties')
  })

  it('proxies representation buttons to the existing controls', () => {
    let clicks = 0
    document.getElementById('menu-view-detail-full').addEventListener('click', () => clicks++)
    initRightSidebarTabs({ document, getAvailableWidth: () => 1600, storage: null })
    const full = [...document.querySelectorAll('.right-repr-btn')].find(b => b.textContent === 'Full')
    expect([...document.querySelectorAll('.right-repr-btn')].map(b => b.textContent))
      .toEqual(expect.arrayContaining(['mrDNA Coarse', 'mrDNA Fine']))
    expect(full.classList.contains('active')).toBe(true)
    full.click()
    expect(clicks).toBe(1)
  })
  it('resizes and closes individual copies while refusing panels beyond capacity', () => {
    const tabs = initRightSidebarTabs({ document, storage: null, getAvailableWidth: () => 650 })
    tabs.select('properties')
    const handles = document.querySelectorAll('.sidebar-column-resize')
    for (let i = 0; i < 20; i++) handles[0].dispatchEvent(new document.defaultView.KeyboardEvent('keydown', { key: 'ArrowLeft' }))
    expect(tabs.getInstances().map(item => item.width)).toEqual([370, 280])
    expect(tabs.select('overhangs')).toBe(false)
    expect(document.querySelector('[role="status"]').textContent).toContain('No room')
    document.querySelector('.sidebar-close').click()
    expect(tabs.getOpenPanels()).toEqual(['visualization'])
    expect(tabs.getInstances()[0].width).toBe(280)
    expect(document.getElementById('properties-section')).toBeTruthy()
  })

  it('moves the existing right panel to the leftmost inward position', () => {
    const tabs = initRightSidebarTabs({ document, storage: null, getAvailableWidth: () => 1600 })
    tabs.open('properties')
    const viz = document.querySelector('[data-panel-type="visualization"]')
    const identity = tabs.getInstances().find(item => item.type === 'visualization')
    tabs.select('visualization')
    expect(tabs.getOpenPanels()).toEqual(['visualization', 'properties'])
    expect(document.querySelector('.sidebar-column')).toBe(viz)
    expect(tabs.getInstances()[0]).toEqual(identity)
    tabs.reset('visualization')
    expect(tabs.getOpenPanels()).toEqual(['visualization'])
  })

  it('starts with Visualization despite old duplicate saved panels', () => {
    const storage = { getItem: () => JSON.stringify({ activeTab: 'visualization', collapsed: false, instances: [
      { type: 'visualization', width: 220 }, { type: 'visualization', width: 340 },
    ] }), setItem: vi.fn() }
    const tabs = initRightSidebarTabs({ document, storage, getAvailableWidth: () => 1600 })
    expect(tabs.getInstances().map(item => item.width)).toEqual([280])
    tabs.open('visualization')
    expect(tabs.getOpenPanels()).toEqual(['visualization'])
    expect(document.querySelectorAll('#right-representation-modes')).toHaveLength(1)
  })

  it('puts quick and detail surfaces together on the final representation row', () => {
    initRightSidebarTabs({ document, storage: null })
    const buttons = [...document.querySelectorAll('#right-representation-modes button')]
    expect(buttons).toHaveLength(12)
    expect(buttons.slice(-2).map(button => [button.textContent, button.dataset.target])).toEqual([
      ['Quick Surface', 'menu-view-surface'], ['Detail Surface', 'menu-view-surface-detail'],
    ])
  })

})
