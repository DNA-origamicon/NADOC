import { it, expect } from 'vitest'
import * as THREE from 'three'
import { initLoopSkipHighlight } from './loop_skip_highlight.js'

it('reveals only exact feature marks when hidden and restores the display preference', () => {
  const scene = new THREE.Scene(), overlay = initLoopSkipHighlight(scene)
  const design = { helices: [{ id: 'h', bp_start: 0, length_bp: 30,
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 10.2 },
    loop_skips: [{ bp_index: 8, delta: -1 }, { bp_index: 15, delta: 1 }] }] }
  const before = JSON.stringify(design)
  overlay.rebuild(design, [], {})
  const group = scene.getObjectByName('loop-skip-highlights')
  expect(group.visible).toBe(false)
  overlay.setFeatureHighlights([{ kind: 'feature-loop-skip', helixId: 'h', bpIndex: 8, delta: -1 }])
  expect(group.visible).toBe(true)
  expect(group.children.map(m => m.visible)).toEqual([true, false])
  expect(group.children[0].material.color.getHex()).toBe(0xffdd55)
  overlay.setVisible(true)
  expect(group.children.every(m => m.visible)).toBe(true)
  overlay.setFeatureHighlights([])
  expect(group.children[0].material.color.getHex()).toBe(0xff2222)
  overlay.setVisible(false)
  expect(group.visible).toBe(false)
  expect(JSON.stringify(design)).toBe(before)
  overlay.dispose()
  expect(scene.children).toHaveLength(0)
})

it('shows removed historical marks without making them pickable or changing topology', () => {
  const scene = new THREE.Scene(), overlay = initLoopSkipHighlight(scene)
  const design = { helices: [{ id: 'h', bp_start: 0, length_bp: 30,
    axis_start: { x: 0, y: 0, z: 0 }, axis_end: { x: 0, y: 0, z: 10.2 }, loop_skips: [] }] }
  overlay.rebuild(design, [], { h: { start: [10, 0, 0], end: [10, 0, 10.2] } })
  overlay.setFeatureHighlights([{ kind: 'feature-loop-skip', helixId: 'h', bpIndex: 15, delta: 2 }])
  const group = scene.getObjectByName('loop-skip-highlights')
  expect(group.children).toHaveLength(1)
  expect(group.children[0].position.x).toBe(10)
  expect(overlay.getEntries()).toEqual([])
  expect(design.helices[0].loop_skips).toEqual([])
  overlay.setFeatureHighlights([])
  expect(group.visible).toBe(false)
  expect(group.children).toHaveLength(0)
  overlay.dispose()
})
