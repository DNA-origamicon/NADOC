import { describe, it, expect, vi } from 'vitest'
import { createMockStore } from '../test-helpers/mock_store.js'
import { initNanoparticleAttach } from './nanoparticle_attach.js'

function setup() {
  const filters = { scaffold: true, staples: true, strands: true, overhangs: false }
  const store = createMockStore({ currentDesign: { id: 'd', overhangs: [{ id: 'o', sequence: 'ACGT' }],
    nanoparticle_conjugations: [{ nanoparticle_id: 'np', sequence: 'ACGT', surface_strands: [{ strand_id: 'handle' }] }] },
    selectableTypes: filters, toolFilters: { overhangLocations: false }, selection: { items: [] } })
  const api = { attachNanoparticleToOverhang: vi.fn().mockResolvedValue({}), patchOverhang: vi.fn().mockResolvedValue({}) }
  const confirm = vi.fn().mockResolvedValue(true)
  const selectionController = { clear: () => store.setState({ selection: { items: [] } }), select: vi.fn() }
  const notify = vi.fn()
  return { store, api, filters, notify, selectionController, confirm,
    tool: initNanoparticleAttach({ store, api, selectionController, notify, confirm }) }
}

describe('Attach nanoparticle picker', () => {
  it.each([true, false])('asks before overriding sequence: consent=%s', async yes => {
    const t = setup()
    t.confirm.mockResolvedValue(yes)
    t.store.getState().currentDesign.overhangs[0].sequence = 'AAAA'
    t.tool.begin('np')
    t.store.setState({ selection: { items: [{ kind: 'overhang', id: 'o' }] } })
    await vi.waitFor(() => expect(t.confirm).toHaveBeenCalledWith(expect.objectContaining({ confirmLabel: 'Yes', cancelLabel: 'No' })))
    if (yes) {
      await vi.waitFor(() => expect(t.api.attachNanoparticleToOverhang).toHaveBeenCalled())
      expect(t.api.patchOverhang).toHaveBeenCalledExactlyOnceWith('o', { sequence: 'ACGT' })
      expect(t.api.patchOverhang.mock.invocationCallOrder[0]).toBeLessThan(t.api.attachNanoparticleToOverhang.mock.invocationCallOrder[0])
    } else {
      expect(t.api.patchOverhang).not.toHaveBeenCalled()
      expect(t.api.attachNanoparticleToOverhang).not.toHaveBeenCalled()
    }
    t.tool.dispose()
  })
  it('keeps picking when an already attached overhang is selected', () => {
    const t = setup()
    t.store.getState().currentDesign.nanoparticle_connection_versions = [{ nanoparticle_id: 'np', overhang_id: 'o', applied: true }]
    t.tool.begin('np')
    t.store.setState({ selection: { items: [{ kind: 'overhang', id: 'o' }] } })
    expect(t.api.attachNanoparticleToOverhang).not.toHaveBeenCalled()
    expect(t.store.getState().selection.items).toEqual([])
    t.tool.dispose()
  })
  it('does not attach when saving the sequence fails', async () => {
    const t = setup()
    t.store.getState().currentDesign.overhangs[0].sequence = 'AAAA'
    t.api.patchOverhang.mockResolvedValue(null)
    t.tool.begin('np')
    t.store.setState({ selection: { items: [{ kind: 'overhang', id: 'o' }] } })
    await vi.waitFor(() => expect(t.notify).toHaveBeenCalledWith(expect.stringContaining('could not be saved'), expect.any(Object)))
    expect(t.api.attachNanoparticleToOverhang).not.toHaveBeenCalled()
    t.tool.dispose()
  })
  it('rejects consent prepared against an older document state', async () => {
    const t = setup()
    let answer
    t.confirm.mockImplementation(() => new Promise(resolve => { answer = resolve }))
    t.store.getState().currentDesign.overhangs[0].sequence = 'AAAA'
    t.tool.begin('np')
    t.store.setState({ selection: { items: [{ kind: 'overhang', id: 'o' }] } })
    t.store.setState({ currentDesign: { ...t.store.getState().currentDesign } })
    answer(true)
    await vi.waitFor(() => expect(t.notify).toHaveBeenCalledWith(expect.stringContaining('Design changed'), expect.any(Object)))
    expect(t.api.patchOverhang).not.toHaveBeenCalled()
    expect(t.api.attachNanoparticleToOverhang).not.toHaveBeenCalled()
    t.tool.dispose()
  })
  it('accepts only an overhang and restores filters after a single submission', async () => {
    const t = setup()
    t.tool.begin('np')
    expect(t.store.getState().selectableTypes.strands).toBe(false)
    expect(t.store.getState().selectableTypes.overhangs).toBe(true)
    t.store.setState({ selection: { items: [{ kind: 'strand', id: 's' }] } })
    expect(t.api.attachNanoparticleToOverhang).not.toHaveBeenCalled()
    t.store.setState({ selection: { items: [{ kind: 'overhang', id: 'o' }] } })
    await vi.waitFor(() => expect(t.selectionController.select).toHaveBeenCalledWith({ kind: 'nanoparticle', id: 'np' }))
    expect(t.api.attachNanoparticleToOverhang).toHaveBeenCalledExactlyOnceWith('np', 'o')
    expect(t.store.getState().selectableTypes).toEqual(t.filters)
    t.tool.dispose()
  })
  it('cancels on Escape and document change without binding', () => {
    const t = setup()
    t.tool.begin('np')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(t.store.getState().selectableTypes).toEqual(t.filters)
    t.tool.begin('np')
    t.store.setState({ currentDesign: { id: 'other' } })
    expect(t.store.getState().selectableTypes).toEqual(t.filters)
    expect(t.api.attachNanoparticleToOverhang).not.toHaveBeenCalled()
    t.tool.dispose()
  })
  it('restores selection tools and reports an infeasible attachment', async () => {
    const t = setup()
    t.api.attachNanoparticleToOverhang.mockRejectedValue(new Error('Occupied overhang'))
    t.tool.begin('np')
    t.store.setState({ selection: { items: [{ kind: 'overhang', id: 'o' }] } })
    await vi.waitFor(() => expect(t.notify).toHaveBeenCalledWith('Occupied overhang', expect.objectContaining({ severity: 'error' })))
    expect(t.store.getState().selectableTypes).toEqual(t.filters)
    t.tool.dispose()
  })
})
