import { createTrajectoryMarker } from './trajectory_temperature_marker.js'
/**
 * oxDNA trajectory player — play/pause + scrub-slider controller for the
 * composite trajectory (relaxation + all production runs).
 *
 * Owns ONLY the playback UI behaviour (play loop, slider sync, stage markers,
 * frame counter).  The frame DATA + applying a frame to the model live in
 * oxdna_display.js; this module calls back via `onSeek(frameIndex)`.
 *
 * Factory: initOxdnaTrajectoryPlayer({ playBtn, slider, markersEl, label, onSeek,
 *   onBeforePlay, onPlayStateChange, fps })
 *
 * `prepare()` joins onBeforePlay and the first interpolation neighbourhood during
 * initial loading. Play reuses that result while the trajectory/display settings
 * match. Preparation shows a disabled spinner; pause/stop cancel pending starts.
 * `onPlayStateChange(playing)` fires when the loop actually starts / stops.
 *
 * `setPreparing({done, total} | null)` — tell the player that frames are being prepared in
 * the BACKGROUND, before any click. The button then shows a spinner instead of ▶ and
 * refuses the click.
 *
 * That last one is a deliberate honesty fix. A heavy trajectory cannot play until every
 * coarse cell is in memory (at 8 fps the loop cannot stop for a ~2 s fetch per frame), but
 * the button showed a ready ▶ throughout — so the user pressed it expecting instant
 * playback and got a multi-second hourglass instead. Scrubbing works fine during that
 * window, which makes the button look broken rather than busy: scrubbing needs only the
 * one cell you stop on, and the background prebuild has usually already fetched it.
 * Measured on a 200-frame job: 32 of 200 cells present 3 s after switching to atomistic,
 * all 200 present ~25 s later, after which play starts in ~1.2 s. Show the wait up front.
 */

import { initFrameSteppers } from './frame_steppers.js'
import { initTrajectoryInterpolationClock } from './trajectory_interpolation_clock.js'
import { interpolationNeighbors } from '../scene/trajectory_interpolation.js'

/**
 * Pure: place stage-transition markers along the slider track.
 * Returns [{frame, label, kind, pct}] with pct ∈ [0,100] (frame / (n-1)).
 */
export function markerPositions(markers, nFrames) {
  if (!Array.isArray(markers) || !nFrames) return []
  if (nFrames === 1) return markers.filter(m => (Number.isFinite(m.temperature_c) || m.protocol) && m.frame === 0).map(m => ({ ...m, pct: 0 }))
  return markers.map((m) => ({
    ...m,
    pct: Math.max(0, Math.min(100, (m.frame / (nFrames - 1)) * 100)),
  }))
}

/**
 * Pure: which composite-trajectory stage a frame index falls in.  `stages` is the
 * `[{name, kind, n_frames, field}]` list from the /trajectory payload (each stage's
 * frames are contiguous, in order).  Returns the stage object, or null if `stages`
 * is empty.  Past-the-end indices clamp to the last stage.
 */
export function stageAtFrame(stages, frameIndex) {
  if (!Array.isArray(stages) || stages.length === 0) return null
  let start = 0
  for (const s of stages) {
    const n = Math.max(0, s.n_frames | 0)
    if (frameIndex < start + n) return s
    start += n
  }
  return stages[stages.length - 1]
}

/**
 * Pure: the E-field descriptor ({dir, field_pN}) active at a composite-trajectory
 * frame, or null when that frame's stage ran no field (relaxation / plain run).
 */
export function fieldAtFrame(stages, frameIndex) {
  return stageAtFrame(stages, frameIndex)?.field ?? null
}

const _MARKER_COLOR ={ production: '#3fb950', equil: '#4a9eff', md_relax: '#e0a800', mc: '#8a8a8a' }

export function initOxdnaTrajectoryPlayer({
  playBtn, slider, markersEl, label, onSeek, prevBtn = null, nextBtn = null,
  loadProgressEl = null, onBeforePlay = null, onBeforeSeek = null, onPlayStateChange = null, fps = 8,
  interpolationToggle = null, onInterpolate = null, onBeforeInterpolate = null,
  previewReady = () => false, onPreview = null, onExactSeek = null,
  preparationKey = () => '', frameDuration = () => 1000 / fps,
} = {}) {
  let _n = 0          // frame count
  let _i = 0          // current frame
  let _markers = []
  let _timer = null
  let _preparing = false   // awaiting onBeforePlay (pre-building heavy frames)
  let _prepToken = 0       // bumped to cancel an in-flight prepare (user clicked again)
  let _bgPrep = null       // {done,total} while frames are prepared in the BACKGROUND
  let _seekToken = 0
  let _scrubTarget = null
  let _waitingForFrame = false
  const _loadPhases = new Map() // phase → latest progress; completed rows stay visible
  let _previewShown = false, _settleTimer = null, _exactError = false
  let _smooth = false
  let _preparePromise = null, _readyKey = null
  const readyKey = () => `${preparationKey()}|${!!interpolationToggle?.checked}|${_i}`
  const neighbors = (from, to) => interpolationNeighbors(from, to, _n, _markers)
  const interpolation = initTrajectoryInterpolationClock({
    current: () => _i, count: () => _n, fps, frameDuration,
    ensure: async (from, to, blend) => {
      if (blend && onBeforeInterpolate) return onBeforeInterpolate(from, to, neighbors(from, to))
      return onBeforeSeek?.(to) ?? true
    },
    draw: (from, to, t) => onInterpolate?.(from, to, t, neighbors(from, to)),
    commit: i => { seek(i, false); onSeek?.(i) },
    canBlend: (_from, to) => !_markers.some(m => m.frame === to),
    buffering: waiting => { _waitingForFrame = waiting; _setLabel() },
    failed: () => pause(),
  })

  /** Shared oxDNA/NAMD trajectory-build bar. The engines only supply counts; this
   * component owns identical bar/readout rendering for both. */
  function setLoading(progress) {
    if (!loadProgressEl) return
    if (!progress) {
      _loadPhases.clear()
      loadProgressEl.style.display = 'none'
      loadProgressEl.innerHTML = ''
      return
    }
    if (progress.reset) _loadPhases.clear()
    const phase = progress.phase || 'frames'
    _loadPhases.set(phase, {
      done: Math.max(0, Number(progress.done) || 0),
      total: Math.max(0, Number(progress.total) || 0),
      label: progress.label || '',
    })
    loadProgressEl.style.display = ''
    loadProgressEl.replaceChildren()
    for (const [key, p] of _loadPhases) {
      const row = document.createElement('div')
      row.dataset.trajectoryLoadPhase = key
      row.style.marginTop = loadProgressEl.childElementCount ? '4px' : '0'
      const track = document.createElement('div')
      track.style.cssText = 'height:4px;background:#21262d;border-radius:3px;overflow:hidden'
      const fill = document.createElement('div')
      fill.dataset.trajectoryLoadFill = ''
      fill.dataset.phase = key
      fill.style.cssText = 'height:100%;background:#4a9eff;transition:width .15s'
      track.appendChild(fill)
      const readout = document.createElement('div')
      readout.dataset.trajectoryLoadLabel = ''
      readout.style.cssText = 'margin-top:3px;color:#8b949e;font-size:10px'
      const pct = p.total ? Math.max(0, Math.min(100, (100 * p.done) / p.total)) : 0
      fill.style.width = `${pct}%`
      const count = p.total
        ? `${Math.min(p.done, p.total).toLocaleString()} of ${p.total.toLocaleString()}`
        : 'working…'
      const defaultLabel = key === 'preprocessing' ? 'Preprocessing trajectory'
        : key === 'packing' || key === 'pack' ? 'Packing frames'
        : key === 'transferring' || key === 'download' ? 'Transferring and decoding'
        : 'Aligning frames'
      readout.textContent = p.label
        ? `${p.label} · ${count}`
        : (p.total ? `${defaultLabel}… ${Math.round(pct)}%` : `${defaultLabel}…`)
      row.append(track, readout)
      loadProgressEl.appendChild(row)
    }
  }

  // ◂ / ▸ — step exactly one frame. Scrubbing a 200-frame slider moves several frames
  // per pixel, so these are the only way to land on a specific one.
  const _steppers = initFrameSteppers({
    prevBtn, nextBtn, count: () => _n, current: () => _i,
    onStep: (i) => { pause(); seek(i) },
  })

  function _setLabel() {
    if (label) label.textContent = _n ? `Frame ${(_scrubTarget ?? _i) + 1} / ${_n}${_previewShown ? (_exactError ? ' · preview · exact frame unavailable' : _waitingForFrame ? ' · preview · loading exact frame…' : ' · preview') : _waitingForFrame ? ' · buffering…' : ''}` : ''
  }

  /**
   * The play button has FOUR states and they must all be set in one place — the previous
   * scattered `playBtn.textContent = …` assignments are how it ended up advertising ▶
   * while the frames it needs were still downloading.
   *
   *   playing            ⏸
   *   preparing (either) spinner + disabled  — cannot play yet, and says so
   *   idle               ▶
   */
  function _renderPlayBtn() {
    if (!playBtn) return
    const busy = _preparing || !!_bgPrep
    playBtn.disabled = busy && !_timer
    if (_timer) {
      playBtn.replaceChildren('⏸')
      playBtn.title = 'Pause'
      playBtn.style.cursor = 'pointer'
      return
    }
    if (busy) {
      const s = document.createElement('span')
      s.className = 'nadoc-spinner'
      s.style.width = s.style.height = '11px'
      s.setAttribute('aria-hidden', 'true')
      playBtn.replaceChildren(s)
      const p = _bgPrep && _bgPrep.total
        ? ` (${_bgPrep.done}/${_bgPrep.total} frames)`
        : ''
      playBtn.title = `Preparing trajectory frames${p} — playback waits for the visible layers to be ready`
      playBtn.style.cursor = 'progress'
      return
    }
    playBtn.replaceChildren('▶')
    playBtn.title = 'Play / pause'
    playBtn.style.cursor = 'pointer'
  }

  /**
   * Frames are being prepared in the background (not by a click). Pass `{done, total}` to
   * show the spinner, `null` when everything the player needs is in memory.
   * No-op for CG, where the caller never has anything to prepare.
   */
  function setPreparing(progress) {
    if (progress) _readyKey = null
    _bgPrep = progress && progress.total ? { done: progress.done | 0, total: progress.total | 0 } : null
    _renderPlayBtn()
  }

  function _renderMarkers() {
    if (!markersEl) return
    markersEl.innerHTML = ''
    for (const m of markerPositions(_markers, _n)) {
      const tick = createTrajectoryMarker(m, _MARKER_COLOR[m.kind] || '#cdd9e5')
      markersEl.appendChild(tick)
    }
  }

  function seek(i, fire = true, { preview = false, dragging = false } = {}) {
    if (_n <= 0) return
    if (fire && _smooth) pause()
    const target = Math.max(0, Math.min(_n - 1, i | 0))
    const token = ++_seekToken
    clearTimeout(_settleTimer)
    const apply = () => {
      if (token !== _seekToken) return false
      _i = target
      _scrubTarget = null
      _previewShown = false; _exactError = false
      if (slider) slider.value = String(_i)
      _setLabel()
      _steppers.refresh()
      if (fire) onSeek?.(_i)
      return true
    }
    if (fire && preview && previewReady() && onPreview?.(target) !== false) {
      _i = target
      _previewShown = true; _exactError = false; _waitingForFrame = false
      if (slider) slider.value = String(_i)
      _setLabel(); _steppers.refresh()
      // Only release resolves the exact frame; a pause in pointer movement
      // must never trigger a read while the user is still dragging.
      if (!dragging && !_timer && onExactSeek) _settleTimer = setTimeout(async () => {
        if (token !== _seekToken) return
        _waitingForFrame = true; _setLabel()
        try {
          const ok = await onExactSeek(target, () => token === _seekToken)
          if (token === _seekToken) { _scrubTarget = null; _previewShown = ok === false; _exactError = ok === false }
        } catch { if (token === _seekToken) _exactError = true }
        finally { if (token === _seekToken) { _waitingForFrame = false; _setLabel() } }
      }, 0)
      return true
    }
    if (dragging) { _setLabel(); return true }
    const ready = fire ? onBeforeSeek?.(target) : true
    if (ready?.then) {
      _waitingForFrame = true
      _setLabel()
      // Keep the displayed frame number with the unchanged scene while buffering.
      if (slider && _scrubTarget === null) slider.value = String(_i)
      return Promise.resolve(ready).then(ok => {
        if (token !== _seekToken) return false
        if (ok === false) { pause(); return false }
        return apply()
      }, () => { if (token === _seekToken) pause(); return false })
        .finally(() => { if (token === _seekToken) { _waitingForFrame = false; _setLabel() } })
    }
    _waitingForFrame = false
    if (ready === false) return false
    return apply()
  }

  function _tick() {
    if (_waitingForFrame) return
    seek(_i + 1 >= _n ? 0 : _i + 1)   // loop continuously
  }

  /** Called during initial loading, not deferred until the user presses Play. */
  function prepare() {
    if (_preparePromise) return _preparePromise
    const key = readyKey()
    if (_readyKey === key) return Promise.resolve(true)
    const token = ++_prepToken
    _preparing = true
    _renderPlayBtn()
    _preparePromise = (async () => {
      try {
        if (await onBeforePlay?.() === false) return false
        if (token !== _prepToken) return false
        if (interpolationToggle?.checked && onBeforeInterpolate && _i + 1 < _n) {
          setLoading({ phase: 'interpolation', done: 0, total: 1, label: 'Prepare smooth playback' })
          if (await onBeforeInterpolate(_i, _i + 1, neighbors(_i, _i + 1)) === false) return false
          if (token !== _prepToken) return false
          setLoading({ phase: 'interpolation', done: 1, total: 1, label: 'Prepare smooth playback' })
        }
        if (token !== _prepToken || key !== readyKey()) return false
        _readyKey = key
        return true
      } catch { return false }
      finally {
        if (token === _prepToken) { _preparing = false; _preparePromise = null; _renderPlayBtn() }
      }
    })()
    return _preparePromise
  }

  async function play() {
    if (_n < 2 || _timer || _preparing || _bgPrep) return
    const needsPreparation = onBeforePlay || (interpolationToggle?.checked && onBeforeInterpolate)
    if (needsPreparation && _readyKey !== readyKey() && !await prepare()) return
    if (_timer) return
    clearTimeout(_settleTimer); const playToken = ++_seekToken
    // A scrub may still be showing an approximation at the starting index.
    if (_previewShown) {
      if (await onBeforeSeek?.(_i) === false || playToken !== _seekToken) return
      seek(_i, false); onSeek?.(_i)
    }
    _scrubTarget = null
    setLoading(null)
    _smooth = !!interpolationToggle?.checked && !!onInterpolate
    _timer = _smooth ? -1 : setInterval(_tick, Math.max(1, Math.round(1000 / fps)))
    _renderPlayBtn()
    onPlayStateChange?.(true)
    if (_smooth) interpolation.start()
  }
  function pause() {
    const restore = interpolation.stop()
    _seekToken++
    clearTimeout(_settleTimer)
    _waitingForFrame = false
    _setLabel()
    _prepToken++   // cancel any in-flight prepare so it won't start the loop on resolve
    _preparePromise = null
    const wasActive = !!_timer || _preparing
    _preparing = false
    if (_timer && !_smooth) clearInterval(_timer)
    _timer = null; _smooth = false
    // A pause always displays the last saved frame, including during buffering.
    if (restore) onSeek?.(_i)
    _renderPlayBtn()
    if (wasActive) onPlayStateChange?.(false)
  }
  function toggle() { (_timer || _preparing) ? pause() : play() }

  /** Load a new trajectory: set frame count + markers, reset to frame 0, paused. */
  function setTrajectory(nFrames, markers) {
    pause()
    clearTimeout(_settleTimer)
    _seekToken++
    _previewShown = false; _exactError = false
    _readyKey = null
    _scrubTarget = null
    _n = Math.max(0, nFrames | 0)
    _markers = markers || []
    _i = 0
    if (slider) { slider.max = String(Math.max(0, _n - 1)); slider.value = '0'; slider.disabled = _n < 2 }
    _renderMarkers()
    _setLabel()
    _steppers.refresh()
  }

  /** Clear everything (toggle off / job switch). */
  function stop() {
    pause()
    clearTimeout(_settleTimer)
    _seekToken++
    _previewShown = false; _exactError = false
    _readyKey = null
    _scrubTarget = null
    _n = 0; _i = 0; _markers = []
    // A job switch invalidates any prepare that was running for the OLD job; leaving the
    // spinner up would disable the button for a trajectory that has nothing pending.
    _bgPrep = null
    if (slider) { slider.value = '0'; slider.disabled = true }
    if (markersEl) markersEl.innerHTML = ''
    _setLabel()
    _steppers.refresh()
    _renderPlayBtn()
  }

  playBtn?.addEventListener('click', toggle)
  interpolationToggle?.addEventListener('change', async () => {
    const resume = !!_timer
    pause()
    if (_n < 2) return
    const ready = await prepare()
    setLoading(null)
    if (resume && ready) void play()
  })
  // Own the handle from pointer-down through release. A stationary drag is still
  // a drag: no debounce timer may start buffering before the user commits.
  slider?.addEventListener('pointerdown', () => {
    _scrubTarget = parseInt(slider.value, 10) || 0
    pause()
  })
  slider?.addEventListener('input', () => {
    const target = parseInt(slider.value, 10) || 0
    _scrubTarget = target
    pause()
    seek(target, true, { preview: true, dragging: true })
  })
  // Native range change covers mouse/touch release and keyboard commits.
  slider?.addEventListener('change', () => {
    const target = parseInt(slider.value, 10) || 0
    _scrubTarget = target
    pause()
    seek(target, true, { preview: true })
  })

  return {
    setTrajectory, play, pause, toggle, seek, stop, setPreparing, setLoading, prepare,
    isPlaying: () => !!_timer,
    isPreparing: () => _preparing || !!_bgPrep,
    current: () => _i,
    count: () => _n,
  }
}
