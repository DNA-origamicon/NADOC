// @vitest-environment jsdom
import { expect, it } from 'vitest'
import { PerspectiveCamera, Scene } from 'three'
import { createCornerAnchor } from './corner_anchor.js'
import { createCornerPreview } from './corner_preview.js'
import { dnaComponent, dnaRecord } from '../test-helpers/part_dna_comparison.js'

it('tracks the hinge through Full, camera motion and clipping, and releases the overlay on invalidation', () => {
  const canvas = document.createElement('canvas'), parent = document.createElement('div')
  parent.append(canvas)
  const camera = new PerspectiveCamera(90, 2, 1, 100)
  camera.position.z = 10
  const frames = new Set()
  const anchor = createCornerAnchor({ canvas, getRenderCamera: () => camera,
    addFrameCallback: fn => frames.add(fn), removeFrameCallback: fn => frames.delete(fn) })
  const preview = createCornerPreview({ scene: new Scene(), getLiveRoot: () => null, anchor, getPositionBp: () => 50 })
  const guide = { center_nm: [0, 0, 0], plane_normal: [0, 0, 1], cuts: [] }
  preview.guide({ ...guide, anchor_nm: [4, 2, 0] })
  const layer = parent.querySelector('.corner-anchor')
  Object.defineProperties(layer, { clientWidth: { value: 800 }, clientHeight: { value: 400 } })
  const frame = () => frames.forEach(fn => fn())
  frame()
  const ring = layer.querySelector('circle')
  expect(layer.textContent).toContain('Miter anchor · 50 bp')
  expect(+ring.getAttribute('cx')).toBeCloseTo(480)
  expect(+ring.getAttribute('cy')).toBeCloseTo(160)
  preview.full({ ...dnaComponent(), component_kind: 'corner-preview-dna', component_version: 1,
    nucleotides: [dnaRecord(0), dnaRecord(1)] })
  expect(parent.querySelector('.corner-anchor')).toBe(layer)
  camera.position.x = 4
  frame()
  expect(+ring.getAttribute('cx')).toBeCloseTo(400)
  camera.position.z = -10
  frame()
  expect(layer.hidden).toBe(true)
  camera.position.set(0, 0, 10)
  preview.guide(guide) // Routed Corner rotates about the guide center.
  expect(layer.hidden).toBe(false)
  expect(+ring.getAttribute('cx')).toBeCloseTo(400)
  expect(+ring.getAttribute('cy')).toBeCloseTo(200)
  expect(frames.size).toBe(1)
  preview.pending()
  expect(parent.querySelector('.corner-anchor')).toBeNull()
  expect(frames.size).toBe(0)
  preview.guide(guide)
  preview.dispose()
  expect(parent.querySelector('.corner-anchor')).toBeNull()
  expect(frames.size).toBe(0)
})
