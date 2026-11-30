import { it, expect } from 'vitest'
import { PerspectiveCamera, OrthographicCamera, Vector3 } from 'three'
import { nativeFrameTiles, stitchNativeTile } from './path_trace_native_tiles.js'

it.each(['perspective', 'orthographic'])('preserves %s rays, including existing view offsets', kind => {
  const camera = kind === 'perspective' ? new PerspectiveCamera(43, 2560 / 1440, .1, 100) : new OrthographicCamera(-4, 4, 3, -3, .1, 100)
  camera.setViewOffset(3000, 2000, 80, 90, 2560, 1440)
  const before = camera.projectionMatrix.clone()
  const tiles = nativeFrameTiles(camera, 2560, 1440)
  expect(tiles.map(t => [t.width, t.height])).toEqual([[2048, 1440], [512, 1440]])
  for (const tile of tiles) for (const [u, v] of [[0, 0], [.3, .7], [1, 1]]) {
    const full = new Vector3(2 * (tile.x + u * tile.width) / 2560 - 1, 1 - 2 * (tile.y + v * tile.height) / 1440, .5).unproject(camera)
    const cropped = new Vector3(2 * u - 1, 1 - 2 * v, .5).unproject(tile.camera)
    expect(full.distanceTo(cropped)).toBeLessThan(1e-10)
  }
  expect(camera.projectionMatrix.equals(before)).toBe(true)
})

it('stitches uneven tiles into bottom-up rows without flipping or missing pixels', () => {
  const output = new Float32Array(5 * 3 * 4)
  for (const tile of nativeFrameTiles(new PerspectiveCamera(), 5, 3, 2)) {
    const pixels = new Float32Array(tile.width * tile.height * 4)
    for (let y = 0; y < tile.height; y++) for (let x = 0; x < tile.width; x++) {
      pixels[(y * tile.width + x) * 4] = (3 - tile.y - tile.height + y) * 5 + tile.x + x + 1
    }
    stitchNativeTile(output, pixels, tile, 5, 3)
  }
  expect(Array.from(output).filter((_, i) => i % 4 === 0)).toEqual(Array.from({ length: 15 }, (_, i) => i + 1))
})
