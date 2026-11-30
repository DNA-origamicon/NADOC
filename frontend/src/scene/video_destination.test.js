import { it, expect, vi, afterEach } from 'vitest'
import { withVideoDestination } from './video_destination.js'

afterEach(() => vi.unstubAllGlobals())
function setup() {
  const file = { write: vi.fn(async () => {}), close: vi.fn(async () => {}), abort: vi.fn(async () => {}) }
  const createWritable = vi.fn(async () => file), picker = vi.fn(async () => ({ createWritable }))
  vi.stubGlobal('showSaveFilePicker', picker)
  return { file, picker, createWritable }
}
it('chooses a file before preparation and commits only after successful capture', async () => {
  const { file, picker } = setup()
  await withVideoDestination({ animation: { name: 'demo' } }, async args => {
    expect(picker).toHaveBeenCalledOnce()
    const writer = args.videoDestination.getWriter()
    const chunk = { type: 'write', position: 0, data: new Uint8Array([1, 2]) }
    await writer.write(chunk); await writer.close()
    expect(file.write).toHaveBeenCalledWith(chunk)
    expect(file.close).not.toHaveBeenCalled()
  }, { photo: true })
  expect(picker.mock.calls[0][0].suggestedName).toBe('demo-photo.webm')
  expect(file.close).toHaveBeenCalledOnce(); expect(file.abort).not.toHaveBeenCalled()
})
it('aborts the file transaction when capture fails even if the muxer closed its stream', async () => {
  const { file } = setup()
  await expect(withVideoDestination({}, async args => {
    await args.videoDestination.getWriter().close()
    throw new Error('render failed')
  })).rejects.toThrow('render failed')
  expect(file.close).not.toHaveBeenCalled(); expect(file.abort).toHaveBeenCalledOnce()
})
it('does not prepare the animation after picker cancellation', async () => {
  const { picker, createWritable } = setup(), capture = vi.fn()
  picker.mockRejectedValue(new DOMException('Cancelled', 'AbortError'))
  await expect(withVideoDestination({}, capture)).rejects.toMatchObject({ name: 'AbortError' })
  expect(createWritable).not.toHaveBeenCalled(); expect(capture).not.toHaveBeenCalled()
})
it('retains blob downloads for browsers without the picker and for GIF', async () => {
  const args = {}, capture = vi.fn()
  vi.stubGlobal('showSaveFilePicker', undefined)
  await withVideoDestination(args, capture); expect(capture).toHaveBeenCalledWith(args)
  const { picker } = setup()
  await withVideoDestination({ options: { format: 'gif' } }, capture)
  expect(picker).not.toHaveBeenCalled()
})

it('uses an MP4 file name and MIME type for the selected container', async () => {
  const { picker, file } = setup()
  await withVideoDestination({ animation: { name: 'ppt' }, options: { format: 'mp4' } }, async () => {})
  expect(picker).toHaveBeenCalledWith({ suggestedName: 'ppt.mp4', types: [{ description: 'MP4 video', accept: { 'video/mp4': ['.mp4'] } }] })
  expect(file.close).toHaveBeenCalledOnce()
})
