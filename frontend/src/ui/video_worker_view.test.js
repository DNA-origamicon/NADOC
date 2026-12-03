import { describe, it, expect, vi } from 'vitest'
import { prepareVideoView, videoRepresentationSelected } from './video_worker_view.js'

describe('background video representation', () => {
  function fixture() {
    let load = { ready: false }, design = null
    const options = {
      getLoad: () => load, getDesign: () => design,
      setRepresentation: vi.fn(), settleGeometry: vi.fn(), setColoring: vi.fn(), selected: vi.fn(() => true),
      delay: vi.fn(async () => { load = { ready: true }; design = { id: 'part' } }),
    }
    return options
  }
  const spec = { document: { id: 'part' }, representation: 'surface-detail' }
  it('waits for document loading before selecting the detailed surface', async () => {
    const options = fixture()
    options.delay.mockImplementationOnce(async () => {
      expect(options.setRepresentation).not.toHaveBeenCalled()
    })
    // The first poll must yield; the normal completion supplies both document and ready state.
    await prepareVideoView(spec, options)
    expect(options.delay).toHaveBeenCalled()
    expect(options.setRepresentation).toHaveBeenCalledWith('surface-detail')
    expect(options.settleGeometry).toHaveBeenCalled()
    expect(options.selected).toHaveBeenCalledWith('surface-detail')
  })
  it('refuses a cancelled switch instead of exporting Full', async () => {
    const options = fixture(); options.setRepresentation.mockResolvedValue(false)
    await expect(prepareVideoView(spec, options)).rejects.toThrow('was cancelled')
  })
  it('refuses a representation that changed during geometry preparation', async () => {
    const options = fixture(); options.selected.mockReturnValue(false)
    await expect(prepareVideoView(spec, options)).rejects.toThrow('is not active')
  })
  it('fails on document load errors', async () => {
    const options = fixture(); options.getLoad = () => ({ status: 'Failed' })
    await expect(prepareVideoView(spec, options)).rejects.toThrow('load failed')
    expect(options.setRepresentation).not.toHaveBeenCalled()
  })
  it('bounds the wait for a document that never finishes loading', async () => {
    const options = fixture()
    let elapsed = 0
    options.now = () => elapsed
    options.timeout = 100
    options.delay = async () => { elapsed += 101 }
    await expect(prepareVideoView(spec, options)).rejects.toThrow('did not finish loading')
    expect(options.setRepresentation).not.toHaveBeenCalled()
  })
  it('distinguishes the high-detail menu selection from quick surface', () => {
    const doc = { getElementById: id => ({ classList: { contains: () => id === 'menu-view-surface-detail' } }) }
    expect(videoRepresentationSelected('surface-detail', doc)).toBe(true)
    expect(videoRepresentationSelected('surface', doc)).toBe(false)
    expect(videoRepresentationSelected('full', doc)).toBe(false)
  })
})
