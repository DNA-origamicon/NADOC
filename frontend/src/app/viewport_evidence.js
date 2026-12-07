/** Classify viewport evidence without conflating an absent model with framing. */
export function classifyViewport({ modelPoints, renderedInstances, projectedPoints,
  unobscuredPoints, supportedPixels = 0 }) {
  if (!modelPoints) return 'empty-model'
  if (!renderedInstances) return 'missing-render-geometry'
  if (!projectedPoints) return 'out-of-view'
  if (!unobscuredPoints) return 'occluded'
  if (supportedPixels < 12) return 'not-visibly-rendered'
  return 'visible'
}
