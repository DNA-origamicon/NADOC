/** Screen-space dimension lanes, ordered by measured (not projected) length. */
export const DIMENSION_LABEL_WIDTH = 112
export const DIMENSION_LABEL_HEIGHT = 28
export const DIMENSION_LANE_HEIGHT = 48

export function dimensionLayout(items, width, height, textScale = 1) {
  if (!items.length || width <= 0 || height <= 0) return []
  const labelWidth = DIMENSION_LABEL_WIDTH * textScale, labelHeight = DIMENSION_LABEL_HEIGHT * textScale
  const laneHeight = labelHeight + 20
  const sorted = [...items].sort((a, b) => b.distance - a.distance || String(a.id).localeCompare(String(b.id)))
  const top = Math.min(...items.flatMap(item => [item.a.y, item.b.y])) - items.length * laneHeight
  return sorted.map((item, index) => {
    const y = top + index * laneHeight
    const half = labelWidth / 2
    const x = (item.a.x + item.b.x) / 2
    // Even an end-on measurement has a readable rail, with leaders to its bases.
    const left = Math.min(item.a.x, item.b.x, x - half)
    const right = Math.max(item.a.x, item.b.x, x + half)
    const forward = item.a.x <= item.b.x
    return { ...item, labelWidth, labelHeight, label: { x, y }, railY: y + labelHeight / 2 + 5,
      railA: forward ? left : right, railB: forward ? right : left }
  })
}
