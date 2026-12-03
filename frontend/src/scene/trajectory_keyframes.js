import {trajectoryEMService} from './trajectory_em_registry.js'
import { initKeyframeSmoothing } from './keyframe_smoothing.js'
import { initTrajectoryPreparationQueue } from './trajectory_preparation_queue.js'

/**
 * Trajectory keyframes — the animation player's view of a simulation trajectory.
 *
 * There used to be a SECOND trajectory pipeline inside animation_player.js: it fetched
 * /trajectory, /frames-atomistic and /frames-surface itself into private Maps that it
 * threw away on every stop. It was a bad copy of ui/oxdna_display.js —
 *
 *   - no cache across plays (every Play re-downloaded the whole trajectory and re-ran
 *     every all-atom rebuild),
 *   - fixed 40 / 20-frame caps instead of a memory budget derived from free RAM,
 *   - no topology-once fetch, so a NAMD frame shipped whole atom OBJECTS (~72 MB/frame
 *     against ~5.4 MB of coordinates) and rebuilt the atom meshes per frame,
 *   - no serialised fetch queue, so it raced the jobs panel for the same backend slot —
 *     and `md_analysis_runner` supersedes by KILLING the loser,
 *   - job coordinates applied onto the ACTIVE design's atom buffer, which mis-maps every
 *     serial if the design was edited after the job ran.
 *
 * So this module owns no fetching and no caching. It drives the same display controllers
 * the jobs panels drive (`oxdnaDisplay` for oxDNA/LAMMPS, `mdViz` for NAMD), which is
 * what makes an animation and a panel scrub share one cache, one budget, one fetch queue
 * and one job-topology rebuild.
 *
 * Each controller displays one job at a time. Its off-screen preparation cache retains
 * the active animation's jobs and adopts their completed frame buffers on a segment
 * switch. Downloads and heavy reconstruction are shared with foreground playback.
 *
 * Display-only, like everything else on this path: the controllers write bead/atom
 * positions and never touch topology (Three-Layer Law).
 */

/**
 * Pure: the composite RESOLUTION one trajectory keyframe addresses its frame indices in.
 *
 * The two engines say this differently and neither is optional detail — a frame index
 * only means the same thing within one resolution:
 *
 *   oxDNA/LAMMPS  `scope`  'job'     = this job's own stages, EVERY frame oxDNA wrote.
 *                          'lineage' = the whole ancestor chain strided to ~200 frames.
 *   NAMD          `stride` N >= 1    = every Nth frame of each written segment.
 *                          undefined = the backend's legacy 200-frame budget.
 *
 * A keyframe saved before these fields existed carries neither, and must keep resolving
 * to the old sparse view or its saved start/end would address other frames.
 */
export function keyframeTrajSpec(kf) {
  const engine = kf?.trajectory_engine || 'oxdna'
  const range = {}
  if (Number.isInteger(kf?.trajectory_frame_start)) range.frameStart = Math.max(0, kf.trajectory_frame_start)
  if (Number.isInteger(kf?.trajectory_frame_end)) range.frameEnd = Math.max(0, kf.trajectory_frame_end)
  if (range.frameStart != null && range.frameEnd != null && range.frameStart > range.frameEnd) {
    [range.frameStart, range.frameEnd] = [range.frameEnd, range.frameStart]
  }
  if (engine === 'namd') {
    const s = Math.floor(Number(kf?.trajectory_stride))
    // MD has no lineage/job scope; the adapter drops it. Pinned to 'lineage' only so
    // the spec compares equal against a controller the MD panel loaded.
    return { engine, scope: 'lineage', stride: s >= 1 ? s : undefined, ...range }
  }
  return { engine, scope: kf?.trajectory_scope === 'job' ? 'job' : 'lineage', stride: undefined, ...range }
}

/** Pure: which trajectory jobs an animation references, in keyframe order, and at what
 *  resolution. `Map<jobId, {engine, scope, stride}>` — the FIRST keyframe naming a job
 *  wins, since one controller holds one resolution of one job at a time. */
export function trajectoryJobs(animation) {
  const out = new Map()
  for (const kf of animation?.keyframes ?? []) {
    if (kf?.trajectory_job_id && !out.has(kf.trajectory_job_id)) {
      out.set(kf.trajectory_job_id, keyframeTrajSpec(kf))
    }
  }
  return out
}

/**
 * @param {object}   opts
 * @param {function(string): object|null} opts.getController  engine → display controller
 * @param {function(object): Promise<object|null>} [opts.planPrebuild]  controller → memory plan
 * @param {function(string,string): Promise<object|null>} [opts.pollLoadProgress]
 *   `(jobId, engine) → {active, done, total}` — server-side frames-processed for an
 *   in-flight trajectory build. The download is otherwise ONE opaque await (minutes on
 *   a 1 GB trajectory) that reports nothing until it lands; polling this is what keeps
 *   the bake bar moving through it. Optional: without it the load phase still reports
 *   its start and end, just no interior detail.
 * @param {{set:function,clear:function}} [opts.timer]  setInterval/clearInterval, injectable
 * @param {number} [opts.pollMs]
 */
export function initTrajectoryKeyframes({
  getController, getCompanion = null, planPrebuild = null, pollLoadProgress = null,
  timer = { set: (fn, ms) => setInterval(fn, ms), clear: (h) => clearInterval(h) },
  pollMs = 400,
} = {}) {
  // jobId → frame count of its loaded composite trajectory (0 = failed / not loaded).
  const smoothing = initKeyframeSmoothing()
  const _frames  = new Map()
  const _variantFrames = new Map()
  const variantKey = (jobId, spec) => JSON.stringify([jobId, spec.engine, spec.scope, spec.stride ?? null, spec.frameStart ?? null, spec.frameEnd ?? null])
  // jobId → the {engine, scope, stride} resolution it was asked for, so a mid-playback
  // swap and a preview scrub reload at the SAME resolution the frame indices assume.
  const _specs   = new Map()
  // jobId → {frames, capped, total} from the last heavy prebuild, so a caller can warn
  // when the heavy rep will show fewer distinct frames than the trajectory has.
  const _bakes   = new Map()
  // controller → the jobId it currently holds FOR US.
  const _loaded  = new Map()
  // controller → its state before we touched it, so release() can put it back.
  const metadataFrames = new Map()
  const recordMetadata = (jobId, spec, count) => { if (count > 0) metadataFrames.set(variantKey(jobId, spec), count) }
  const preparationQueue = initTrajectoryPreparationQueue()
  const schedulePreparation = (jobId, spec) => run => preparationQueue.enqueue(variantKey(jobId, spec), run)
  const _prev    = new Map()
  // Last (job, frame) actually pushed to a controller — the frame-change guard. The old
  // player re-applied the same frame on every rAF: a full framesToUpdates rebuild plus an
  // applyFemPositions scene sweep, 60× a second, for a frame that had not moved.
  let _lastJob   = null
  let _lastFrame = -1
  let _swapping  = null
  let _requested = null
  let _generation = 0
  let _emRequest = null
  let _playing = false
  let _companionSetup = null
  let _companionJob = null

  function _remember(ctrl) {
    if (_prev.has(ctrl)) return
    _prev.set(ctrl, {
      active: !!ctrl.isActive?.(),
      jobId:  ctrl.activeJobId?.() ?? null,
      mode:   ctrl.mode?.() ?? null,
      // trajectoryInfo().frame is 1-based for display; showFrame takes a 0-based index.
      frame:  Math.max(0, (Number(ctrl.trajectoryInfo?.()?.frame) || 1) - 1),
    })
  }

  /**
   * Poll the backend's in-flight trajectory-build counter for the duration of one
   * download, forwarding it as `{phase:'load', done, total}`. Returns the stop fn.
   *
   * Monotonic and edge-triggered: the counter goes `{active:false}` again the instant
   * the build finishes server-side, while the response body is still transferring.
   * Letting the phase fall back to 0/0 there — or re-announcing the same frozen
   * number — is exactly the "did it die?" moment this whole change exists to remove,
   * so a reading is forwarded only when it has actually advanced and the consumer's
   * own stall timer narrates the rest.
   */
  function _pollLoad(jobId, engine, onProgress) {
    if (!pollLoadProgress || !onProgress) return () => {}
    let live = true
    let best = { done: 0, total: 0 }
    let inFlight = false
    const handle = timer.set(async () => {
      if (!live || inFlight) return
      inFlight = true
      try {
        const p = await Promise.resolve(pollLoadProgress(jobId, engine)).catch(() => null)
        if (!live) return
        if (!(p?.active && Number(p.total) > 0 && Number(p.done) > best.done)) return
        // Only forward a reading that MOVED. Re-emitting the same numbers looks like
        // progress to the consumer, which resets its stall clock — so the "still
        // working, 0:12 elapsed" tail kept restarting at zero while the response body
        // transferred, which is the one stretch that tail exists to narrate.
        best = { done: Number(p.done), total: Number(p.total) }
        onProgress({ phase: 'load', jobId, engine, done: best.done, total: best.total })
      } finally { inFlight = false }
    }, pollMs)
    return () => { live = false; timer.clear(handle) }
  }

  /** Load `jobId` into `ctrl` at `spec`'s resolution (skipped when it already holds that
   *  job AT THAT RESOLUTION — the whole point of sharing the panel's controller) and
   *  prebuild its heavy frames within budget. */
  async function _loadInto(ctrl, jobId, spec, onProgress) {
    const generation = _generation
    const { engine, scope, stride } = spec
    _remember(ctrl)
    _specs.set(jobId, spec)
    const held = ctrl.activeJobId?.() === jobId && ctrl.mode?.() === 'trajectory'
      && (ctrl.trajSpecMatches?.(spec) ?? true) && Number(ctrl.trajectoryInfo?.()?.total) > 0
    if (ctrl.prepareTrajectory && !held) {
      const stop = _pollLoad(jobId, engine, p => onProgress?.({ ...spec, ...p }))
      try {
        await ctrl.prepareTrajectory(jobId, spec, {
          planPrebuild, schedule: schedulePreparation(jobId, spec),
          onProgress: p => onProgress?.({ ...spec, ...p, jobId, engine }),
        })
      } finally { stop() }
      if (generation !== _generation) return false
    }
    // Reusing a held trajectory is only sound at the SAME resolution: the caller's frame
    // indices are composite indices, and 'job'/stride=1 is a different frame space from
    // the sparse lineage view. A mismatch falls through to a real load.
    const sameSpec = ctrl.trajSpecMatches ? ctrl.trajSpecMatches(spec) : true
    // Three ways in, cheapest first: the panel (or a previous play) already has this job
    // showing; a previous play suspended it but the controller still holds every frame;
    // or it genuinely has to be downloaded.
    const showing  = sameSpec && ctrl.activeJobId?.() === jobId && ctrl.mode?.() === 'trajectory'
                     && ctrl.isActive?.()
    const resumed  = !showing && ctrl.resumeTrajectory?.(jobId, spec) === true
    if (showing || resumed) {
      const n = Number(ctrl.trajectoryInfo?.()?.total) || 0
      // Report the phase even though it is instant. An export bar that leaps its
      // download slice with nothing written next to it is its own kind of confusing
      // — and this branch is reached exactly when the user was already scrubbing
      // the job, which is the case they are most likely to try.
      onProgress?.({ ...spec, phase: 'load', jobId, engine, done: n, total: n, reused: true })
      _frames.set(jobId, n)
    } else {
      onProgress?.({ ...spec, phase: 'load', jobId, engine, done: 0, total: 0 })
      // The download is a single await that returns only once the whole composite
      // trajectory has been parsed, aligned and shipped — on VoltronCoreScad's run 17
      // that is a 1 GB .dat and minutes of silence. Poll the backend's own
      // frames-processed counter alongside it so the phase reports real interior
      // progress instead of a dead bar.
      const stop = _pollLoad(jobId, engine, p => onProgress?.({ ...spec, ...p }))
      let r = null
      try {
        r = await Promise.resolve(
          ctrl.loadTrajectory?.(jobId, true, scope, stride, null, spec)).catch(() => null)
      } finally { stop() }
      if (generation !== _generation) return false
      if (!r?.ok) { _frames.set(jobId, 0); return false }
      const n = Number(r.n_frames) || 0
      // Close the phase at 100% — the poller stops reporting the moment the build
      // finishes server-side, but the JSON body is still in transfer after that.
      onProgress?.({ ...spec, phase: 'load', jobId, engine, done: n, total: n })
      _frames.set(jobId, n)
    }
    _variantFrames.set(variantKey(jobId, spec), _frames.get(jobId))
    _loaded.set(ctrl, jobId)
    ctrl.setPlaying?.(_playing)
    _lastJob = null; _lastFrame = -1   // the model just moved under us
    _companionJob = null              // the same job may now hold a different range

    ctrl.adoptTrajectoryPreparation?.(jobId, spec)

    // Heavy reps only: prebuildHeavy is a no-op in a CG representation, so a bead-rep
    // animation pays nothing here.
    if (typeof ctrl.prebuildHeavy === 'function') {
      const plan = planPrebuild
        ? await Promise.resolve(planPrebuild(ctrl)).catch(() => null)
        : null
      const bake = await Promise.resolve(ctrl.prebuildHeavy(
        (done, total, detail) => onProgress?.({ ...spec, ...detail, phase: 'frames', jobId, engine, done, total }),
        { budgetBytes: plan?.budgetBytes ?? null },
      )).catch(() => null)
      // How many DISTINCT heavy frames the bake holds. A heavy rep snaps to the nearest
      // baked cell, so this — not the trajectory's frame count — is how many different
      // surfaces/atom sets an export can possibly show. Silent capping here is what made
      // a 501-frame trajectory render as 8 surfaces.
      if (generation !== _generation || !bake || bake.ok === false) return false
      if (bake) _bakes.set(jobId, { frames: bake.frames ?? bake.n ?? 0,
                                    capped: !!bake.capped, total: bake.trajFrames ?? 0 })
    }
    onProgress?.({ ...spec, jobId, phase: 'ready', trajectoryFrames: _frames.get(jobId),
      capped: !!_bakes.get(jobId)?.capped, ...ctrl.trajectoryReadiness?.() })
    return true
  }

  /** Evict obsolete preparation without starting a download on job selection. */
  function retain(animation) {
    const requests = new Map()
    // Include empty lists to evict downloads from an animation that was closed.
    for (const engine of ['oxdna', 'namd']) {
      const ctrl = getController?.(engine)
      if (ctrl) requests.set(ctrl, [])
    }
    for (const kf of animation?.keyframes ?? []) {
      if (!kf.trajectory_job_id) continue
      const spec = keyframeTrajSpec(kf)
      const ctrl = getController?.(spec.engine)
      if (!ctrl) continue
      if (!requests.has(ctrl)) requests.set(ctrl, [])
      requests.get(ctrl).push({ jobId: kf.trajectory_job_id, ...spec })
    }
    for (const [ctrl, list] of requests) {
      ctrl.retainTrajectoryDownloads?.(list)
      ctrl.retainPreparedTrajectories?.(list)
    }
  }

  /** Prepare coordinates and display frames without taking scene ownership. */
  async function prefetch(animation, { onProgress } = {}) {
    retain(animation)
    const ordered = new Map()
    for (const kf of animation?.keyframes ?? []) {
      if (!kf.trajectory_job_id) continue
      const spec = keyframeTrajSpec(kf), jobId = kf.trajectory_job_id
      const ctrl = getController?.(spec.engine)
      if (ctrl) ordered.set(variantKey(jobId, spec), { ctrl, jobId, spec })
    }
    for (const key of metadataFrames.keys()) if (!ordered.has(key)) metadataFrames.delete(key)
    preparationQueue.prioritize([...ordered.keys()])
    const tasks = []
    for (const { ctrl, jobId, spec } of ordered.values()) {
      let stop = () => {}, polling = false
      const progress = p => {
        if (p.phase === 'load' && !polling) {
          polling = true
          stop = _pollLoad(jobId, spec.engine, event => onProgress?.({ ...spec, ...event }))
        }
        if (['download', 'decode', 'frames', 'ready', 'error', 'cancelled'].includes(p.phase)) stop()
        onProgress?.({ ...spec, ...p, jobId })
      }
      const options = { planPrebuild, onProgress: progress, schedule: schedulePreparation(jobId, spec) }
      const request = ctrl.prepareTrajectory
        ? ctrl.prepareTrajectory(jobId, spec, options)
        : options.schedule(async () => {
          progress({ phase: 'load', done: 0, total: 0 })
          return ctrl.prefetchTrajectory?.(jobId, spec, options)
        })
      tasks.push(Promise.resolve(request).then(payload => {
        if ((ctrl.prepareTrajectory || ctrl.prefetchTrajectory) && (!(payload?.ready || payload?.ok) || !(payload.n_frames > 0 || payload.frames?.length))) {
          throw new Error(`No trajectory frames available for ${jobId}`)
        }
        return payload
      }).finally(() => stop()))
    }
    return Promise.all(tasks)
  }

  function cancelPreparation() {
    for (const engine of ['oxdna', 'namd']) {
      getController?.(engine)?.cancelTrajectoryPreparation?.()
      getCompanion?.(engine)?.cancelPreparation?.()
    }
  }

  /**
   * Load every job the animation needs (one per controller) and report progress.
   * Returns Map<jobId, nFrames> so the caller can clamp its authored frame ranges
   * against what the trajectory actually has.
   */
  async function prepare(animation, { onProgress, strict = false } = {}) {
    const generation = _generation
    _frames.clear()
    _specs.clear()
    _bakes.clear()
    _variantFrames.clear()
    const jobs = new Map()
    for (const kf of animation?.keyframes ?? []) {
      if (!kf.trajectory_job_id) continue
      const spec = keyframeTrajSpec(kf)
      jobs.set(variantKey(kf.trajectory_job_id, spec), { jobId: kf.trajectory_job_id, spec })
    }
    if (!jobs.size) return _frames
    const first = new Map()   // controller → the first job that lands on it
    for (const { jobId, spec } of jobs.values()) {
      const ctrl = getController?.(spec.engine)
      if (!ctrl) {
        if (strict) throw new Error(`Trajectory controller unavailable for ${spec.engine}`)
        _frames.set(jobId, 0); continue
      }
      _remember(ctrl)
      _specs.set(jobId, spec)
      if (!first.has(ctrl)) {
        first.set(ctrl, { jobId, spec })
        if (ctrl.prepareTrajectory) {
          const stop = _pollLoad(jobId, spec.engine, p => onProgress?.({ ...spec, ...p }))
          try { await ctrl.prepareTrajectory(jobId, spec, { planPrebuild, schedule: schedulePreparation(jobId, spec), onProgress: p => onProgress?.({ ...spec, ...p, jobId }) }) }
          finally { stop() }
        }
      }
      else if (metadataFrames.has(variantKey(jobId, spec))) {
        const count = metadataFrames.get(variantKey(jobId, spec))
        _frames.set(jobId, count); _variantFrames.set(variantKey(jobId, spec), count)
      } else if (ctrl.prefetchTrajectory || ctrl.prepareTrajectory) {
        const payload = ctrl.prepareTrajectory
          ? await ctrl.prepareTrajectory(jobId, spec, { planPrebuild, schedule: schedulePreparation(jobId, spec), onProgress: p => onProgress?.({ ...spec, ...p, jobId }) })
          : await ctrl.prefetchTrajectory(jobId, spec)
        if (generation !== _generation) throw new DOMException('cancelled', 'AbortError')
        const count = Number(payload?.total_n_frames ?? payload?.n_frames) || payload?.frames?.length || 0
        _frames.set(jobId, count)
        _variantFrames.set(variantKey(jobId, spec), count)
        if (strict && !count) throw new Error(`No trajectory frames available for ${jobId}`)
      } else if (strict) throw new Error(`Cannot prepare trajectory ${jobId}`)
    }
    for (const [ctrl, { jobId, spec }] of first) {
      if (generation !== _generation) throw new DOMException('cancelled', 'AbortError')
      const ok = await _loadInto(ctrl, jobId, spec, onProgress)
      const kf = animation.keyframes.find(k => k.trajectory_job_id === jobId && variantKey(jobId, keyframeTrajSpec(k)) === variantKey(jobId, spec))
      if (ok && (kf?.trajectory_show_ions || kf?.trajectory_show_box)) {
        await prepareCompanions(jobId, spec, { ions: !!kf.trajectory_show_ions, box: !!kf.trajectory_show_box }, { onProgress })
      }
      // A checked trajectory-EM keyframe promises a smooth live field, not just
      // green molecular-coordinate cells.  Finish its solver batch and buffer the
      // first interpolation pair during preparation so playback never begins with
      // one visible frame followed by a field-volume download stall.
      if (ok && kf?.trajectory_include_em) {
        const service = trajectoryEMService(ctrl)
        if (!service?.prepare) {
          if (strict) throw new Error('Trajectory EM analysis is unavailable. Open EM analysis and try again.')
        } else if (await service.prepare(ctrl, {
          settings: kf.trajectory_em_settings,
          start: kf.trajectory_frame_start,
          end: kf.trajectory_frame_end,
          keyframeId: kf.id,
        }) === false && strict) throw new Error('Trajectory EM preparation was cancelled.')
      }
      if (strict && (!ok || !frameCount(jobId))) throw new Error(`Could not load trajectory ${jobId}`)
    }
    return _frames
  }

  /** Frames in this job's loaded trajectory (0 = not loaded / no trajectory). */
  function frameCount(jobId, spec = null) {
    return spec ? (_variantFrames.get(variantKey(jobId, spec)) ?? 0) : (_frames.get(jobId) ?? 0)
  }

  /** Distinct HEAVY frames baked for this job, or null when no heavy rep was baked
   *  (a bead-rep animation, where every trajectory frame is exact). */
  function heavyBake(jobId) { return _bakes.get(jobId) ?? null }

  /** True when this animation touched any trajectory job. */
  function hasJobs() { return _prev.size > 0 }

  /** Swap a second same-engine job into its controller. Async and single-flighted: the
   *  frame loop is synchronous, so playback holds the current frame until it lands. */
  function _swap(ctrl, jobId, engine, requestedSpec = null) {
    if (_swapping) return
    const spec = requestedSpec ?? _specs.get(jobId) ?? { engine, scope: 'lineage', stride: undefined }
    const generation = _generation
    _swapping = _loadInto(ctrl, jobId, spec, null)
      .then(ok => {
        if (generation !== _generation) return
        if (!ok) throw new Error(`Could not load trajectory ${jobId}`)
      })
      .finally(() => { if (generation === _generation) _swapping = null })
    // The render loop / exporter awaits this promise through settle().
    _swapping.catch(() => {})
  }

  /**
   * Show frame `frameIdx` of `jobId`. No-op when that frame is already on screen —
   * the controller's showFrame does a full CG position sweep plus a heavy-rep apply,
   * which is not something to run per rAF for an unchanged frame.
   */
  function show(jobId, engine, frameIdx, companions = null, spec = null, sample = null) {
    smoothing.set(sample ? { ...sample, jobId, frame: frameIdx, companions } : null)
    const ctrl = getController?.(engine)
    if (!ctrl) return
    if (_loaded.get(ctrl) !== jobId
        || (ctrl.activeJobId && ctrl.activeJobId() !== jobId)
        || (ctrl.isActive && !ctrl.isActive())
        || (spec && ctrl.trajSpecMatches && !ctrl.trajSpecMatches(spec))) {
      _requested = { jobId, engine, frameIdx, companions, spec, sample }
      _swap(ctrl, jobId, engine, spec)
      return
    }
    _emRequest = {ctrl,options:companions?.em??null}
    const companion = getCompanion?.(engine)
    const companionSig = companions
      ? `${companions.ions ? 1 : 0}|${companions.box ? 1 : 0}` : '0|0'
    if (_lastJob === jobId && _lastFrame === frameIdx && show._companionSig === companionSig && show._smooth === !!sample) return
    show._smooth = !!sample
    const companionChanged = _companionJob !== jobId || show._companionSig !== companionSig
    if (!companion) show._companionSig = companionSig
    if (companion && companionChanged) {
      _companionJob = jobId
      show._companionSig = companionSig
      companion.setEnabled?.(true, 'traj')
      _companionSetup = Promise.resolve(companion.setJob?.(jobId, {
        stride: _specs.get(jobId)?.stride ?? null,
        frameStart: _specs.get(jobId)?.frameStart, frameEnd: _specs.get(jobId)?.frameEnd,
        keyframeOptions: { ions: !!companions?.ions, box: !!companions?.box },
        nFrames: _frames.get(jobId) ?? 0,
        frameIdx,
      })).then(() => {
        companion.setKeyframeOptions?.({ ions: !!companions?.ions, box: !!companions?.box })
        companion.showFrame?.(_lastFrame)
      }).finally(() => { _companionSetup = null })
    }
    _lastJob = jobId; _lastFrame = frameIdx
    ctrl.showFrame?.(frameIdx)
    if (companion && !companionChanged && !_companionSetup) companion.showFrame?.(frameIdx)
  }

  /** Drop the frame-change guard — something other than us moved the model, so the next
   *  show() must re-apply even if the index is unchanged. */
  function invalidate() {
    if(_emRequest)trajectoryEMService(_emRequest.ctrl)?.suspend(_emRequest.ctrl)
    _emRequest=null
    smoothing.clear()
    _lastJob = null; _lastFrame = -1; show._companionSig = null
    _companionJob = null; _companionSetup = null
  }

  /**
   * Step aside for a segment that is NOT a trajectory: hand the heavy rep back to the
   * design, keeping every cached frame so the next trajectory segment is still instant.
   *
   * Needed because the controller leaves the atomistic renderer holding the JOB's atom
   * set. A feature-log keyframe then writes DESIGN coordinates over it, and if the design
   * was edited after the job ran the two atom sets don't correspond — every serial lands
   * on the wrong atom. Edge-triggered, so the common all-trajectory and no-trajectory
   * animations never pay for it.
   */
  function suspend({ restoreDisplay = false } = {}) {
    // Preparation itself can paint the first saved frame before show(). Camera
    // segments without history pins have no geometry lerp to restore the design.
    if (_lastJob === null && _lastFrame < 0 &&
        !(restoreDisplay && [..._loaded.keys()].some(ctrl => ctrl.isActive?.()))) return
    invalidate()
    for (const ctrl of _loaded.keys()) {
      if (restoreDisplay && ctrl.suspendToDesign) ctrl.suspendToDesign()
      else ctrl.releaseHeavyToDesign?.()
    }
    getCompanion?.('namd')?.setEnabled?.(false, 'traj')
  }

  /** Tell the controllers playback is running: while it is, heavy reps are forced to the
   *  pre-built coarse grid (a per-frame exact rebuild would stall the loop). */
  function setPlaying(on) {
    _playing = !!on
    for (const ctrl of _prev.keys()) ctrl.setPlaying?.(!!on)
  }

  /** Abandon an in-flight prepare: aborts a trajectory download in transfer and stops a
   *  grinding prebuild. Leaves whatever landed in place — release() does the restoring. */
  function cancel() {
    if(_emRequest)trajectoryEMService(_emRequest.ctrl)?.suspend(_emRequest.ctrl)
    _emRequest=null
    _playing = false
    smoothing.clear()
    _generation++
    _requested = null
    _swapping = null
    for (const ctrl of _prev.keys()) {
      ctrl.setPlaying?.(false)      // bumps the controller's prebuild token
      ctrl.cancelPendingLoad?.({ preserveTrajectory: true }) // abort unfinished loads, retain playable streams
      ctrl.cancelTrajectoryPreparation?.()
    }
  }

  /** Put every controller back the way the animation found it. */
  function release() {
    cancel()
    for (const [ctrl, prev] of _prev) {
      ctrl.setPlaying?.(false)
      if (!prev.active) {
        // Nothing was displayed before → restore the design, but KEEP the loaded
        // trajectory and its frame bakes so pressing Play again is instant.
        // stopAndRestore() would drop them and re-download the lot next time.
        if (typeof ctrl.suspendToDesign === 'function') ctrl.suspendToDesign()
        else ctrl.stopAndRestore?.()
      } else if (prev.mode === 'trajectory' && prev.jobId
                 && prev.jobId === ctrl.activeJobId?.()) {
        // The panel was already scrubbing this job → put its frame back under it.
        ctrl.showFrame?.(prev.frame)
      } else {
        // We replaced whatever the panel was showing; restoring it would mean re-running
        // its fetch. Leave the plain design instead of a half-swapped view.
        ctrl.stopAndRestore?.()
      }
    }
    _variantFrames.clear()
    _prev.clear(); _loaded.clear(); _frames.clear(); _specs.clear(); _bakes.clear()
    getCompanion?.('namd')?.setEnabled?.(false, 'traj')
    invalidate()
  }

  // ── Authoring preview ────────────────────────────────────────────────────────
  // The animation panel's frame-range bar scrubs the model while you drag its playhead,
  // so you can SEE which frames you are bracketing instead of guessing at index numbers.
  // It goes through this module rather than touching a controller itself, so a preview
  // and a subsequent Play share the one download, the one budget and the one restore
  // path — the same reason the player does.

  /**
   * Load one keyframe's job for authoring preview. Same reuse rules as `prepare`
   * (already-showing → free; suspended-but-held → free; otherwise a real download at the
   * keyframe's own resolution). Returns the frame count, or 0 if it could not load.
   */
  async function previewLoad(jobId, spec, { onProgress, companions } = {}) {
    const ctrl = getController?.(spec?.engine)
    if (!ctrl || !jobId) return 0
    if (!await _loadInto(ctrl, jobId, spec, onProgress)) return 0
    if (companions) await prepareCompanions(jobId, spec, companions, { onProgress })
    return _frames.get(jobId) ?? 0
  }

  async function prepareCompanions(jobId, spec, options, { onProgress } = {}) {
    const companion = getCompanion?.(spec.engine)
    if (!companion) {
      if (options.ions || options.box) throw new Error('Trajectory ion / bounding-box renderer unavailable')
      return true
    }
    companion.setEnabled?.(true, 'traj')
    await companion.setJob?.(jobId, { stride: spec.stride ?? null,
      nFrames: frameCount(jobId, spec), frameStart: spec.frameStart, frameEnd: spec.frameEnd,
      frameIdx: spec.frameStart ?? 0, keyframeOptions: options })
    companion.setKeyframeOptions?.(options)
    const ok = await companion.prepareAll?.({ onProgress: p => onProgress?.({ ...spec, ...p, jobId, engine: spec.engine }) })
    if (ok === false) throw new Error('Could not load the selected ion / bounding-box frames')
    onProgress?.({ ...spec, jobId, phase: 'ready', trajectoryFrames: frameCount(jobId, spec) })
    return true
  }

  /** Scrub the preview to a composite frame index. Same frame-change guard as `show`. */
  function previewShow(jobId, engine, frameIdx, companions = null) {
    show(jobId, engine, frameIdx, companions)
  }

  async function settle({ exact = false } = {}) {
    const generation = _generation
    if (_swapping) await _swapping
    if (generation !== _generation) return false
    if (_requested) {
      const request = _requested
      _requested = null
      show(request.jobId, request.engine, request.frameIdx, request.companions, request.spec, request.sample)
      if (_swapping) return settle({ exact })
    }
    if (_companionSetup) await _companionSetup
    if (_lastJob == null || _lastFrame < 0) return true
    const companion = getCompanion?.(_specs.get(_lastJob)?.engine)
    if (await companion?.settleFrame?.(_lastFrame) === false) return false
    if (generation !== _generation) return false
    const ctrl = getController?.(_specs.get(_lastJob)?.engine)
    if (exact && !show._smooth) {
      const job = _lastJob, frame = _lastFrame
      const ready = await ctrl?.showFrameForExport?.(frame)
      if (ready === false || generation !== _generation || job !== _lastJob || frame !== _lastFrame) return false
    }
    if(await smoothing.settle(ctrl, companion, ctrl?.trajectoryMarkers?.() ?? [], { exact })===false)return false
    if(generation!==_generation)return false
    if(_emRequest){
      const service=trajectoryEMService(ctrl)
      if(_emRequest.options&&!service)throw new Error('Trajectory EM analysis is unavailable. Open EM analysis and try again.')
      if(service&&await service.settle(ctrl,_emRequest.options)===false)return false
    }
    return true
  }

  /** True when this module is holding a controller for preview (nothing is playing). */
  function isPreviewing() { return _prev.size > 0 }

  async function prefetchFrames(jobId, engine, indices, spec, {signal} = {}) {
    const ctrl = getController?.(engine)
    // Job switches belong to foreground playback, never speculative preparation.
    if (!ctrl || ctrl.activeJobId?.() !== jobId || ctrl.trajSpecMatches?.(spec) === false) return false
    const generation = _generation
    for (const index of indices) {
      if (signal?.aborted || generation !== _generation) return false
      if (await ctrl.prefetchRenderFrame?.(index, {signal}) === false) return false
    }
    return generation === _generation && !signal?.aborted
  }

  function readiness(animation) {
    const states = []
    for (const kf of animation?.keyframes ?? []) {
      const spec = keyframeTrajSpec(kf), ctrl = getController?.(spec.engine)
      if (!kf.trajectory_job_id || ctrl?.activeJobId?.() !== kf.trajectory_job_id || ctrl.trajSpecMatches?.(spec) === false) continue
      const state = ctrl.trajectoryReadiness?.()
      if (state) states.push({ ...spec, ...state, jobId: kf.trajectory_job_id })
    }
    return states
  }

  return { prefetchFrames, readiness, recordMetadata, markers: engine => getController?.(engine)?.trajectoryMarkers?.() ?? [],
    prepare, prefetch, retain, prepareCompanions, cancelPreparation, frameCount, heavyBake, show, invalidate, suspend, setPlaying, cancel, release,
    hasJobs, previewLoad, previewShow, isPreviewing, settle,
  }
}
