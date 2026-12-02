// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { describeCut, describeSaveSelectionRefusal, describeSaveSelectionResult, initSaveSelectionAsPart,
  showCutRequiredDialog } from './save_selection_part.js'

const refs = [{ kind: 'cluster', id: 'c2' }, { kind: 'strand', id: 's9' }]
const result = { name: 'Only B', helix_count: 2, strand_count: 4, retained: [{}, {}], excluded: [{}],
  notes: ["Cluster 'Cluster 2' is named 'Cluster 1' in the new part"] }

const DESIGN = { id: 'p', metadata: { name: 'two' },
  helices: [{ id: 'h_XY_0_0' }, { id: 'h_XY_0_1', label: 7 }],
  strands: [{ id: 'scaf', strand_type: 'scaffold' }, { id: 'stp', strand_type: 'staple' }] }

function setup({ state = {}, dest = { path: 'parts/Only B.nadoc', name: 'Only B' }, save = async () => result,
  preview = async () => ({ status: 'separable' }), original = 'parts/two.nadoc' } = {}) {
  const api = { saveSelectionAsPart: vi.fn(save), previewSelectionAsPart: vi.fn(preview) }
  const store = { getState: () => ({ currentDesign: DESIGN, assemblyActive: false,
    selection: { context: 'design', level: 'default', items: refs, primary: refs[1] }, ...state }) }
  const deps = { api, store, showToast: vi.fn(), openFileBrowser: vi.fn(async () => dest),
    getWorkspacePath: () => original, refreshLibrary: vi.fn(), showCutDialog: vi.fn(async () => false), button: null }
  return { ...deps, owner: initSaveSelectionAsPart(deps) }
}

describe('save selection as new part', () => {
  it('sends the canonical selection to a new non-overwriting path and reports the receipt', async () => {
    const f = setup()
    expect(await f.owner.run()).toBe(result)
    expect(f.api.previewSelectionAsPart).toHaveBeenCalledWith({ selection: refs })
    expect(f.openFileBrowser.mock.calls[0][0]).toMatchObject({ mode: 'save', fileType: 'part',
      suggestedName: 'two (selection)', suggestedExt: '.nadoc', noOverwrite: true })
    expect(f.api.saveSelectionAsPart).toHaveBeenCalledWith({ path: 'parts/Only B.nadoc', selection: refs })
    expect(f.showToast.mock.calls[0][0]).toContain('Features carried over: 2; left behind: 1')
    expect(f.refreshLibrary).toHaveBeenCalledOnce()
  })

  it('refuses without a part, without a selection, in assembly mode, or onto the open file', async () => {
    for (const f of [setup({ state: { currentDesign: null } }), setup({ state: { assemblyActive: true } }),
      setup({ state: { selection: { items: [] } } }), setup({ dest: { path: 'parts/two.nadoc', name: 'two' } })]) {
      expect(await f.owner.run()).toBe(null)
      expect(f.api.saveSelectionAsPart).not.toHaveBeenCalled()
      expect(f.showToast.mock.calls[0][1]).toEqual({ severity: 'error' })
    }
  })

  it('shows the structured refusal and writes nothing else', async () => {
    const error = Object.assign(new Error('x'), { detail: { code: 'selection_feature_overlap',
      detail: 'Retained features also create entities outside the selection.',
      features: [{ id: 'row-A', label: 'Bundle A' }], entities: ['h_XY_0_1'] } })
    const f = setup({ save: async () => { throw error } })
    expect(await f.owner.run()).toBe(null)
    expect(f.showToast.mock.calls[0][0]).toContain('Features: Bundle A.')
    expect(f.showToast.mock.calls[0][0]).toContain('Helix 7')
    expect(f.showToast.mock.calls[0][0]).not.toContain('h_XY_0_1')
    expect(f.refreshLibrary).not.toHaveBeenCalled()
  })

  it('a selection that needs a cut opens the cut dialog before any file is chosen', async () => {
    const issue = { code: 'selection_needs_cut', cut_count: 1, cuts: [{ kind: 'strand_junction', strand_id: 'stp',
      from: { helix_id: 'h_XY_0_0', bp: 20 }, to: { helix_id: 'h_XY_0_1', bp: 20 }, leaves_selection: true }] }
    const f = setup({ preview: async () => { throw Object.assign(new Error('x'), { detail: issue }) } })
    expect(await f.owner.run()).toBe(null)
    expect(f.showCutDialog).toHaveBeenCalledWith({ design: DESIGN, issue })
    expect(f.openFileBrowser).not.toHaveBeenCalled()
    expect(f.api.saveSelectionAsPart).not.toHaveBeenCalled()
    expect(f.showToast).not.toHaveBeenCalled()
  })

  it('other preview refusals are reported without opening the file browser', async () => {
    const f = setup({ preview: async () => { throw Object.assign(new Error('x'), { detail: {
      code: 'unsupported_root', detail: 'Imported snapshot' } }) } })
    expect(await f.owner.run()).toBe(null)
    expect(f.showCutDialog).not.toHaveBeenCalled()
    expect(f.openFileBrowser).not.toHaveBeenCalled()
    expect(f.showToast.mock.calls[0][0]).toContain('Imported snapshot')
  })

  it('the cut dialog names visible labels, keeps Continue disabled, and Cancel resolves false', async () => {
    const cuts = [{ kind: 'strand_junction', strand_id: 'stp', from: { helix_id: 'h_XY_0_0', bp: 20 },
      to: { helix_id: 'h_XY_0_1', bp: 20 } }, { kind: 'cluster', id: 'c', name: 'Moved' }]
    expect(describeCut(DESIGN, cuts[0])).toBe('Strand S1: Helix 0 bp 20 → Helix 7 bp 20')
    const pending = showCutRequiredDialog({ design: DESIGN, issue: { cuts, cut_count: 3 } })
    const modal = document.body
    expect(modal.textContent).toContain('needs to be nicked/cut to move to its own file')
    expect(modal.textContent).toContain('Posed cluster "Moved"')
    expect(modal.textContent).toContain('…and 1 more')
    expect(modal.textContent).not.toContain('h_XY')
    const buttons = [...modal.querySelectorAll('button')]
    const proceed = buttons.find(b => b.textContent.includes('Continue'))
    expect(proceed.disabled).toBe(true)
    expect(proceed.title).toMatch(/not supported yet/)
    proceed.click()
    buttons.find(b => b.textContent.includes('Cancel')).click()
    expect(await pending).toBe(false)
    expect(document.body.textContent).not.toContain('needs to be nicked')
  })

  it('formats receipts and plain errors', () => {
    expect(describeSaveSelectionResult(result)).toContain('Note: Cluster')
    expect(describeSaveSelectionRefusal(new Error('offline'))).toBe('offline')
  })
})
