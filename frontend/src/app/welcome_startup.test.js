// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../shared/prepared_part.js', () => ({ prepareLibraryPart: vi.fn(async () => ({ design: { id: 'prepared' }, nucleotides: [] })) }))
vi.mock('../ui/library_panel.js', () => ({ initLibraryPanel: vi.fn(() => ({ refresh: vi.fn() })) }))
vi.mock('./startup_presentation.js', () => ({ prepareWelcomePresentation: vi.fn(), finishWelcomePresentation: vi.fn() }))
vi.mock('../shared/doc_id.js', () => ({ docHeaders: () => ({ 'X-NADOC-Doc': 'test' }) }))

afterEach(async () => {
  (await import('./welcome_startup.js')).finishWelcomeStartup()
  ;(await import('../ui/file_load_dialog.js')).initFileLoadDialog().hide()
})

beforeEach(() => {
  vi.resetModules(); vi.clearAllMocks()
  document.body.innerHTML = '<div id="file-load-progress"></div>'
})

describe('lightweight welcome startup', () => {
  it('leaves direct editor launches on the editor path', async () => {
    const { isDirectEditorStart } = await import('../shared/startup_route.js')
    for (const query of ['?open=a.nadoc', '?new=part', '?part-instance=one', '?shared=token']) {
      expect(isDirectEditorStart(query)).toBe(true)
    }
    expect(isDirectEditorStart('?doc=existing')).toBe(false)
    expect(isDirectEditorStart('')).toBe(false)
  })

  it('reads files without loading the editor, but routes mutations through its client', async () => {
    const { createWelcomeAPI } = await import('./welcome_startup.js')
    const fullAPI = { renameLibrary: vi.fn().mockResolvedValue({ new_path: 'b.nadoc' }) }
    let boundAPI
    const loadEditor = vi.fn(async () => { boundAPI = fullAPI })
    const fetchJSON = vi.fn().mockResolvedValue([{ path: 'a.nadoc' }])
    const api = createWelcomeAPI({ loadEditor, getAPI: () => boundAPI, fetchJSON })
    expect(await api.listLibraryFiles()).toEqual([{ path: 'a.nadoc' }])
    expect(fetchJSON).toHaveBeenCalledWith('/library/files')
    expect(loadEditor).not.toHaveBeenCalled()
    await api.renameLibrary('a.nadoc', 'b.nadoc')
    expect(loadEditor).toHaveBeenCalledOnce()
    expect(fullAPI.renameLibrary).toHaveBeenCalledWith('a.nadoc', 'b.nadoc')
  })

  it('retains an early click until editor readiness and adopts the existing panel', async () => {
    const { startWelcome, attachWelcomePanel } = await import('./welcome_startup.js')
    const { initLibraryPanel } = await import('../ui/library_panel.js')
    let ready
    const loaded = new Promise(resolve => { ready = resolve })
    startWelcome(() => loaded)
    const early = initLibraryPanel.mock.calls[0][0]
    const clicked = early.onOpenPart('chosen.nadoc', 'Chosen')
    const onOpenPart = vi.fn()
    const panel = attachWelcomePanel({ api: {}, onOpenPart })
    expect(panel).toBe(initLibraryPanel.mock.results[0].value)
    expect(initLibraryPanel).toHaveBeenCalledOnce()
    expect(onOpenPart).not.toHaveBeenCalled()
    ready()
    await clicked
    expect(onOpenPart).toHaveBeenCalledExactlyOnceWith('chosen.nadoc', 'Chosen', expect.any(Promise))
    expect(await onOpenPart.mock.calls[0][2]).toEqual({ design: { id: 'prepared' }, nucleotides: [] })
  })

  it('replays an early menu action once after its listener is installed', async () => {
    const { startWelcome } = await import('./welcome_startup.js')
    document.body.innerHTML = '<div id="menu-bar"><button class="dropdown-item">New</button></div>'
    let ready
    startWelcome(() => new Promise(resolve => { ready = resolve }))
    const button = document.querySelector('button')
    button.click()
    button.click()
    const open = vi.fn()
    button.addEventListener('click', open)
    expect(open).not.toHaveBeenCalled()
    ready()
    await vi.waitFor(() => expect(open).toHaveBeenCalledOnce())
    button.click()
    expect(open).toHaveBeenCalledTimes(2)
  })

  it('retains a keyboard command until the editor registers its shortcut', async () => {
    const { startWelcome } = await import('./welcome_startup.js')
    let ready
    startWelcome(() => new Promise(resolve => { ready = resolve }))
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'k', ctrlKey: true, bubbles: true }))
    const open = vi.fn()
    document.addEventListener('keydown', open, { once: true })
    expect(open).not.toHaveBeenCalled()
    ready()
    await vi.waitFor(() => expect(open).toHaveBeenCalledOnce())
    expect(open.mock.calls[0][0]).toMatchObject({ key: 'k', ctrlKey: true })
  })
})


it('keeps a pending early part exclusive after editor readiness until preparation completes', async () => {
  const { startWelcome, attachWelcomePanel, finishWelcomeStartup } = await import('./welcome_startup.js')
  const { initLibraryPanel } = await import('../ui/library_panel.js')
  const { prepareLibraryPart } = await import('../shared/prepared_part.js')
  let prepared
  prepareLibraryPart.mockReturnValueOnce(new Promise(resolve => { prepared = resolve }))
  document.body.innerHTML = '<div id="menu-bar"><button class="dropdown-item">New</button></div><div id="file-load-progress"><span id="flp-status"></span></div>'
  let ready
  startWelcome(() => new Promise(resolve => { ready = resolve }))
  const early = initLibraryPanel.mock.calls[0][0]
  const clicked = early.onOpenPart('chosen.nadoc', 'Chosen')
  expect(document.getElementById('file-load-progress').classList.contains('visible')).toBe(true)
  expect(document.getElementById('flp-status').textContent).toContain('Starting editor')
  await vi.waitFor(() => expect(prepareLibraryPart).toHaveBeenCalledOnce())
  const onOpenPart = vi.fn(async (_path, _name, result) => await result)
  attachWelcomePanel({ api: {}, onOpenPart })
  ready(); finishWelcomeStartup()
  const menu = vi.fn()
  document.querySelector('button').addEventListener('click', menu)
  document.querySelector('button').click()
  await early.onOpenPart('other.nadoc', 'Other')
  expect(onOpenPart).toHaveBeenCalledOnce() // handed off before geometry settles
  expect(menu).not.toHaveBeenCalled()
  expect(prepareLibraryPart).toHaveBeenCalledOnce()
  prepared({ design: { id: 'chosen' }, nucleotides: [] })
  await clicked
  expect(onOpenPart).toHaveBeenCalledOnce()
  document.querySelector('button').click()
  expect(menu).toHaveBeenCalledOnce()
})
