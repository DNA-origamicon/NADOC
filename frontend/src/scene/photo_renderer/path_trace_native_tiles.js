import { Matrix4 } from 'three'

// Match the native API's per-request bound without downscaling the viewport.
export function nativeFrameTiles(camera, width, height, limit = 2048) {
  const tiles = []
  for (let y = 0; y < height; y += limit) for (let x = 0; x < width; x += limit) {
    const w = Math.min(limit, width - x), h = Math.min(limit, height - y)
    const view = camera.clone()
    // Crop the existing projection, preserving lens shift and export view offsets.
    const crop = new Matrix4().set(
      width / w, 0, 0, (width - 2 * x - w) / w,
      0, height / h, 0, (2 * y + h - height) / h,
      0, 0, 1, 0,
      0, 0, 0, 1,
    )
    view.projectionMatrix.premultiply(crop)
    view.projectionMatrixInverse.copy(view.projectionMatrix).invert()
    tiles.push({ x, y, width: w, height: h, camera: view })
  }
  return tiles
}

/** Native float images have bottom-up rows; tile offsets are top-down. */
export function stitchNativeTile(output, pixels, tile, width, height) {
  const rowSize = tile.width * 4
  for (let row = 0; row < tile.height; row++) {
    output.set(pixels.subarray(row * rowSize, (row + 1) * rowSize),
      ((height - tile.y - tile.height + row) * width + tile.x) * 4)
  }
}
