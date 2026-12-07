import { expect, it } from 'vitest'
import { classifyViewport } from './viewport_evidence.js'
it('distinguishes absence, missing meshes, framing, occlusion and missing screenshot pixels', () => {
  const evidence = { modelPoints: 100, renderedInstances: 100, projectedPoints: 50, unobscuredPoints: 50, supportedPixels: 100 }
  expect(classifyViewport(evidence)).toBe('visible')
  expect(classifyViewport({ ...evidence, modelPoints: 0 })).toBe('empty-model')
  expect(classifyViewport({ ...evidence, renderedInstances: 0 })).toBe('missing-render-geometry')
  expect(classifyViewport({ ...evidence, projectedPoints: 0 })).toBe('out-of-view')
  expect(classifyViewport({ ...evidence, unobscuredPoints: 0 })).toBe('occluded')
  expect(classifyViewport({ ...evidence, supportedPixels: 0 })).toBe('not-visibly-rendered')
})
