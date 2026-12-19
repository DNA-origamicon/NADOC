import { ROW_H } from './layout.js'

// These quadratic arcs have a shallow sideways bow. Projecting onto the
// endpoint axis gives a continuous fade without splitting strokes or dashes.
// Use world coordinates so zooming and the magnifier keep the same ramp.
export function strokeConnection(ctx, x0, y0, x1, y1, opacity = 1, selected = false) {
  const span = opacity < 1 && !selected ? Math.hypot(x1 - x0, y1 - y0) : 0
  if (span <= 2 * ROW_H) {
    ctx.stroke()
    return null
  }

  // Canvas normalizes opaque strand, heatmap and temperature colours to
  // #rrggbb. Preserve any pre-existing transparency on custom colours.
  const color = ctx.strokeStyle
  const middle = color.startsWith('#')
    ? color + Math.round(255 * opacity).toString(16).padStart(2, '0')
    : `color-mix(in srgb, ${color} ${opacity * 100}%, transparent)`
  const ramp = ROW_H / span
  const gradient = ctx.createLinearGradient(x0, y0, x1, y1)
  gradient.addColorStop(0, color)
  gradient.addColorStop(ramp, middle)
  gradient.addColorStop(1 - ramp, middle)
  gradient.addColorStop(1, color)
  ctx.strokeStyle = gradient
  ctx.stroke()
  ctx.strokeStyle = color
  return gradient
}
