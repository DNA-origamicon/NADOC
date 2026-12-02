/** Headless video worker: per-stage progress (trajectory, EM analysis,
 *  graphics preparation) for the Appearance job card. Display only. */
import {beginExportSession, endExportSession, planExportPhases} from '../scene/export_progress.js'
import {trajectoryJobs} from '../scene/trajectory_keyframes.js'

const TRAJECTORY_PHASES = new Set(['traj_load', 'traj_frames'])
const clean = text => text.replace(/^Step \d+\/\d+ · /, '').replace(/ — the tab may stop responding.*$/, '')

/** `report(status, detail, partial, stage)`; `stage` is `{key, done, total}`. */
export function trackWorkerStages({animation, player, format, report}) {
  let frameText = null, frameFraction = 0, framesStartedAt = null, packaged = false, emSeen = false, framesSeen = false
  const publish = (extra, stage = null) => {
    if (packaged) return
    report('preparing', [frameText, extra].filter(Boolean).join(' · ') || 'Preparing graphics', {frameFraction, framesStartedAt}, stage)
  }
  const onEM = ({detail}) => { if (framesSeen || !(detail?.total > 0)) return; emSeen = true; publish(null, {key: 'em', done: detail.done, total: detail.total}) }
  window.addEventListener('nadoc:trajectory-em-progress', onEM)
  beginExportSession({header: 'Video', ui: {}, onCancel() {},
    phases: planExportPhases({hasTrajectory: trajectoryJobs(animation).size > 0, hasHeavyFrames: player.hasHeavyRep?.() ?? false, format}),
    onStatus: u => {
      if (packaged || !u?.text) return
      // Trajectory download/prebuild counts; EM ticks reuse the current phase key,
      // so trajectory updates stop once the solver reports.
      const stage = !emSeen && !framesSeen && TRAJECTORY_PHASES.has(u.key) && u.total > 0 ? {key: 'trajectory', done: u.done ?? 0, total: u.total} : null
      publish(frameText ? clean(u.text) : u.text, stage)
    }})
  return {
    frame(info) {
      framesSeen = true; framesStartedAt ??= Date.now() / 1000
      frameText = info.detail; frameFraction = info.total ? info.done / info.total : 0
      publish(null, {key: 'prepare', done: info.done, total: info.total})
    },
    finishPreparation() { frameFraction = 1; packaged = true },
    stop() { window.removeEventListener('nadoc:trajectory-em-progress', onEM); endExportSession() },
  }
}
