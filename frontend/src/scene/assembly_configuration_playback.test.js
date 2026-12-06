import { it, expect, vi } from 'vitest'
import * as THREE from 'three'
import { initAnimationPlayer } from './animation_player.js'
import { createAssemblyConfigurationPlayback } from './assembly_configuration_playback.js'

const transform = x => ({ values: new THREE.Matrix4().makeTranslation(x, 0, 0).transpose().toArray() })
function harness() {
  const assembly = { instances: [{ id: 'part', transform: transform(2) }], configurations: [
    { id: 'open', instance_states: [{ instance_id: 'part', transform: transform(10) }] },
  ] }
  let live = new THREE.Matrix4().makeTranslation(2, 0, 0)
  const renderer = { getLiveTransform: () => live, setLiveTransform: (_, m) => { live = m.clone() } }
  const deps = { getAssembly: () => assembly, getRenderer: () => renderer }
  const animation = { keyframes: [{ id: 'k1', configuration_id: 'open', transition_duration_s: 1, hold_duration_s: 1, easing: 'linear' },
    { id: 'k2', transition_duration_s: 1, hold_duration_s: 1, easing: 'linear' }] }
  return { assembly, renderer, deps, animation, x: () => live.elements[12] }
}
it('seeks forward/backward, carries poses through unconfigured keyframes and restores the live pose', () => {
  const h = harness(), before = JSON.stringify(h.assembly)
  const playback = createAssemblyConfigurationPlayback(h.deps)
  playback.start(h.animation)
  playback.apply(.5); expect(h.x()).toBe(6)
  playback.apply(3); expect(h.x()).toBe(10)
  playback.apply(.25); expect(h.x()).toBe(4)
  playback.clear(); expect(h.x()).toBe(2)
  expect(JSON.stringify(h.assembly)).toBe(before)
})
it('real player applies configuration poses on export seeks and restores them on stop', async () => {
  const h = harness(), onJointUpdate = vi.fn()
  const player = initAnimationPlayer({
    camera: new THREE.PerspectiveCamera(), controls: { target: new THREE.Vector3(), update() {} },
    getDesign: () => null, getPresentationDocument: () => h.assembly,
    getCameraPoses: () => [], getClusterTransforms: () => [], getHelixCtrl: () => null,
    getAssembly: h.deps.getAssembly, getAssemblyRenderer: () => h.renderer,
  })
  await player.play(h.animation, { onJointUpdate, liveJointValues: { joint: 3 } })
  player.pause()
  player.seekTo(.5)
  expect(await player.settleFrame()).toBe(true)
  expect(h.x()).toBe(6)
  player.stop()
  expect(h.x()).toBe(2)
  expect(onJointUpdate).not.toHaveBeenCalled()
})
it('refuses missing configurations and legacy internal overrides before changing display', () => {
  const h = harness(), playback = createAssemblyConfigurationPlayback(h.deps)
  h.animation.keyframes[0].configuration_id = 'deleted'
  expect(() => playback.start(h.animation)).toThrow('missing')
  expect(h.x()).toBe(2)
  h.animation.keyframes[0].configuration_id = 'open'
  h.assembly.configurations[0].instance_states[0].cluster_transform_overrides = [{ cluster_id: 'legacy' }]
  expect(() => playback.start(h.animation)).toThrow('part-internal')
  expect(h.x()).toBe(2)
})
it('does not restore an old document pose into a replacement assembly', () => {
  const h = harness()
  let current = h.assembly
  const playback = createAssemblyConfigurationPlayback({ ...h.deps, getAssembly: () => current })
  playback.start(h.animation); playback.apply(1)
  current = { ...h.assembly }
  expect(() => playback.apply(0)).toThrow('Assembly changed')
  playback.clear()
  expect(h.x()).toBe(10)
})

it('refuses export until visible instance sources are loaded', () => {
  const h = harness()
  h.renderer.getLiveTransform = () => null
  expect(() => createAssemblyConfigurationPlayback(h.deps).start(h.animation)).toThrow('still loading')
})

it('refuses mixed configuration/joint edits without issuing backend joint restoration', async () => {
  const h = harness(), onJointUpdate = vi.fn()
  h.animation.keyframes[1].joint_values = { joint: 4 }
  const player = initAnimationPlayer({ camera: new THREE.PerspectiveCamera(),
    controls: { target: new THREE.Vector3(), update() {} }, getDesign: () => null,
    getPresentationDocument: () => h.assembly, getCameraPoses: () => [],
    getClusterTransforms: () => [], getHelixCtrl: () => null,
    getAssembly: h.deps.getAssembly, getAssemblyRenderer: () => h.renderer })
  await expect(player.play(h.animation, { onJointUpdate, liveJointValues: { joint: 0 } })).rejects.toThrow('cannot be combined')
  expect(onJointUpdate).not.toHaveBeenCalled()
  expect(h.x()).toBe(2)
})

it('configuration poses take precedence over automatically captured joint values', () => {
  const h = harness()
  h.assembly.joints = [{ id: 'joint', current_value: 0 }]
  h.assembly.configurations[0].joint_states = [{ joint_id: 'joint', current_value: 30 }]
  h.animation.keyframes[0].joint_values = { joint: 0 }
  h.animation.keyframes[1].joint_values = { joint: 30 }
  const before = JSON.stringify(h.assembly)
  const playback = createAssemblyConfigurationPlayback(h.deps)
  playback.start(h.animation); playback.apply(1); expect(h.x()).toBe(10)
  playback.apply(3); expect(h.x()).toBe(10)
  playback.clear(); expect(h.x()).toBe(2)
  expect(JSON.stringify(h.assembly)).toBe(before)
})
