/** Choose the destination during the click gesture, before animation preparation.
 * Keep the file transaction open until capture succeeds: muxer cancellation also
 * closes its stream, which must not commit a truncated file over an existing one.
 */
export async function withVideoDestination(args, capture, { photo = false } = {}) {
  args.signal?.throwIfAborted()
  if (args.videoDestination || args.onArtifact) return capture(args)
  const format = args.options?.format ?? 'webm'
  if (!['webm', 'mp4'].includes(format) || typeof globalThis.showSaveFilePicker !== 'function') return capture(args)
  const handle = await globalThis.showSaveFilePicker({
    suggestedName: `${args.animation?.name || 'animation'}${photo ? '-photo' : ''}.${format}`,
    types: [{ description: format === 'mp4' ? 'MP4 video' : 'WebM video', accept: { [`video/${format}`]: [`.${format}`] } }],
  })
  args.signal?.throwIfAborted()
  const file = await handle.createWritable()
  try {
    const writable = new WritableStream({ write: chunk => file.write(chunk) })
    const result = await capture({ ...args, videoDestination: writable })
    args.signal?.throwIfAborted()
    await file.close()
    return result
  } catch (error) {
    await file.abort().catch(() => {})
    throw error
  }
}
