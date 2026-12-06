import * as THREE from 'three'

const matrix = values => new THREE.Matrix4().fromArray(values).transpose()
const parts = m => {
  const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3()
  m.decompose(p, q, s)
  return { p, q, s }
}
const ease = (t, curve) => curve === 'linear' ? t : curve === 'ease-in' ? t * t
  : curve === 'ease-out' ? t * (2 - t) : t < .5 ? 2 * t * t : -1 + (4 - 2 * t) * t

/** Saved assembly poses are a display channel, never per-frame API mutations.
 * Legacy part-internal overrides cannot be represented by whole-instance poses;
 * refuse those transitions explicitly rather than silently exporting wrong parts.
 */
export function createAssemblyConfigurationPlayback({ getAssembly, getRenderer, getJointRenderer }) {
  let source = null, base = new Map(), segments = []
  function clear() {
    if (source && getAssembly?.() === source) {
      for (const [id, transform] of base) {
        getRenderer().setLiveTransform(id, transform)
        getJointRenderer?.()?.setLiveJointTransform(id, transform, source)
      }
    }
    source = null; base = new Map(); segments = []
  }
  function start(animation) {
    clear()
    if (!animation.keyframes.some(k => k.configuration_id)) return
    const assembly = getAssembly?.(), renderer = getRenderer?.()
    if (!assembly || !renderer) throw new Error('Assembly configuration playback requires an active assembly')
    const configs = new Map((assembly.configurations ?? []).map(c => [c.id, c]))
    const original = new Map((assembly.instances ?? []).map(i => {
      const live = renderer.getLiveTransform(i.id)
      if (!live && i.visible !== false) throw new Error('Assembly sources are still loading; retry animation when loading finishes')
      return [i.id, live?.clone() ?? matrix(i.transform.values)]
    }))
    let previous = new Map(original), cursor = 0
    const jointValues = new Map((assembly.joints ?? []).map(j => [j.id, j.current_value]))
    const prepared = []
    for (const kf of animation.keyframes) {
      const next = new Map(previous)
      if (kf.configuration_id) {
        const cfg = configs.get(kf.configuration_id)
        if (!cfg) throw new Error(`Animation configuration is missing: ${kf.configuration_id}`)
        // Keyframe creation automatically captures current joint values. A named
        // configuration owns the pose, so those incidental values must not
        // override it (or make every jointed assembly impossible to animate).
        for (const joint of cfg.joint_states ?? []) jointValues.set(joint.joint_id, joint.current_value)
        for (const state of cfg.instance_states ?? []) {
          const instance = assembly.instances.find(i => i.id === state.instance_id)
          if (!instance) continue // snapshots may predate additions/deletions
          for (const key of ['cluster_transform_overrides', 'joint_states']) {
            const empty = key === 'joint_states' ? {} : []
            if (JSON.stringify(state[key] ?? empty) !== JSON.stringify(instance[key] ?? empty))
              throw new Error('Configuration changes part-internal state; whole-instance animation cannot replay it')
          }
          if (state.transform?.values) next.set(instance.id, matrix(state.transform.values))
        }
      } else if (Object.entries(kf.joint_values ?? {}).some(([id, value]) => jointValues.get(id) !== value)) {
        throw new Error('Configuration playback cannot be combined with separate joint-only pose changes; capture a configuration for that keyframe')
      }
      const transition = Math.max(0, kf.transition_duration_s ?? 1)
      const end = cursor + transition + Math.max(0, kf.hold_duration_s ?? 0)
      prepared.push({ start: cursor, transition, end, easing: kf.easing,
        items: [...next].map(([id, m]) => ({ id, from: parts(previous.get(id)), to: parts(m) })) })
      previous = next; cursor = end
    }
    source = assembly; base = original; segments = prepared
  }
  function apply(time) {
    if (!segments.length) return
    if (getAssembly?.() !== source) throw new Error('Assembly changed during playback; prepare the animation again')
    const seg = segments.find(s => time <= s.end) ?? segments.at(-1)
    const t = ease(seg.transition ? Math.max(0, Math.min(1, (time - seg.start) / seg.transition)) : 1, seg.easing)
    for (const { id, from, to } of seg.items) {
      const transform = new THREE.Matrix4().compose(from.p.clone().lerp(to.p, t), from.q.clone().slerp(to.q, t), from.s.clone().lerp(to.s, t))
      getRenderer().setLiveTransform(id, transform)
      getJointRenderer?.()?.setLiveJointTransform(id, transform, source)
    }
  }
  return { start, apply, clear }
}
