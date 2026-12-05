// ISSUE-279: mediabunny 1.61.3 omits BlockDuration for variable-rate video.
// Keep this narrow patch until the upstream muxer supports that contract.
// Fail on dependency drift instead of silently losing exact endpoint timing.
import { readFile, writeFile } from 'node:fs/promises'

const root = new URL('../node_modules/mediabunny/', import.meta.url)
const pkg = JSON.parse(await readFile(new URL('package.json', root), 'utf8'))
if (pkg.version !== '1.61.3') throw new Error('Review the WebM BlockDuration patch before upgrading mediabunny')
const old = "const needsBlockGroup = !!chunk.additions || trackData.type === 'subtitle';"
const fixed = "const needsBlockGroup = !!chunk.additions || trackData.type === 'subtitle' || (trackData.type === 'video' && trackData.track.metadata.frameRate === undefined);"
// NADOC imports the ESM entrypoint. Patch its source counterpart as well so the
// installed package's implementation remains inspectable and reproducible.
for (const name of ['src/matroska/matroska-muxer.ts', 'dist/modules/src/matroska/matroska-muxer.js']) {
  const file = new URL(name, root), text = await readFile(file, 'utf8')
  if (text.includes(fixed)) continue
  if (text.split(old).length !== 2) throw new Error(`Unexpected mediabunny muxer: ${name}`)
  await writeFile(file, text.replace(old, fixed))
}
