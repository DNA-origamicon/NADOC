// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import { createMockStore } from '../test-helpers/mock_store.js'
import { initEditorHost, initEditorSession } from './editor_session.js'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

it('retires both launch paths on part loss, preserving editors across ordinary edits', () => {
  const store = createMockStore({ currentDesign: { id: 'one' }, assemblyActive: false })
  const broadcast = { tabId: 'viewport', emit: vi.fn() }
  const host = initEditorHost({ store, broadcast, getDocId: () => 'doc1' })
  const open = vi.spyOn(window, 'open').mockImplementation(() => {})
  host.open()
  host.open(true)
  const params = open.mock.calls.map(([url]) => new URL(url, location.href).searchParams)
  const session = params[0].get('parent')
  expect(params[1].get('parent')).toBe(session)
  expect(params[1].get('doc')).toBe('doc1')
  store.setState({ currentDesign: { id: 'one', revision: 2 } })
  expect(broadcast.emit).not.toHaveBeenCalled()
  store.setState({ currentDesign: null })
  expect(broadcast.emit).toHaveBeenCalledWith('editor-session-ended', { session })
  host.open()
  expect(window.nadocEditorSession).not.toBe(session)
  window.dispatchEvent(new Event('pagehide'))
  expect(broadcast.emit).toHaveBeenCalledTimes(2)
  host.dispose()
})

it('matches the opening session and detects a missed refresh on focus', () => {
  vi.stubGlobal('opener', { closed: false, nadocEditorSession: 'original' })
  let receive
  const broadcast = { onMessage: fn => { receive = fn; return vi.fn() } }
  const onEnd = vi.fn()
  const editor = initEditorSession({ broadcast, parent: 'original', onEnd })
  expect(editor.check()).toBe(true)
  receive({ type: 'editor-session-ended', session: 'other' })
  expect(onEnd).not.toHaveBeenCalled()
  window.opener.nadocEditorSession = 'replacement'
  window.dispatchEvent(new Event('focus'))
  expect(editor.check()).toBe(false)
  expect(onEnd).toHaveBeenCalledOnce()
})

it('rejects restored orphan tabs before startup and leaves standalone tabs alone', () => {
  vi.stubGlobal('opener', null)
  const deps = { broadcast: { onMessage: vi.fn() }, onEnd: vi.fn() }
  expect(initEditorSession({ ...deps, parent: 'lost' }).check()).toBe(false)
  const standalone = initEditorSession({ ...deps, parent: null })
  expect(standalone.check()).toBe(true)
  expect(standalone.end()).toBe(false)
  expect(deps.onEnd).toHaveBeenCalledOnce()
})

it('ends only the attached editors on reset, replacement and assembly handoff', () => {
  const store = createMockStore({ currentDesign: { id: 'one' }, assemblyActive: false })
  const broadcast = { tabId: 'viewport', emit: vi.fn() }
  const host = initEditorHost({ store, broadcast, getDocId: () => 'doc1' })
  vi.spyOn(window, 'open').mockImplementation(() => {})
  host.open()
  window.dispatchEvent(new Event('nadoc:document-reset'))
  host.open()
  store.setState({ currentDesign: { id: 'two' } })
  host.open()
  store.setState({ assemblyActive: true })
  expect(broadcast.emit).toHaveBeenCalledTimes(3)
  host.dispose()
})

it('handles the matching broadcast once even if restart recovery follows', () => {
  let receive
  const broadcast = { onMessage: fn => { receive = fn; return vi.fn() } }
  const onEnd = vi.fn()
  const editor = initEditorSession({ broadcast, parent: 'viewport', onEnd })
  receive({ type: 'editor-session-ended', session: 'viewport' })
  expect(onEnd).toHaveBeenCalledOnce()
  expect(editor.end()).toBe(true)
  expect(onEnd).toHaveBeenCalledOnce()
})
