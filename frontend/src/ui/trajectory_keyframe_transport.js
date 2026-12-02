/** Expanded and collapsed controls are views of the same keyframe playback. */
export function attachTrajectoryTransport({ row, keyframe, headerButton, timeline, preview }) {
  const { bar, element, transport, refresh, getFrameCount } = timeline
  const doc = row.ownerDocument, id = keyframe.id
  row.classList.add('has-trajectory-transport')
  headerButton.classList.add('trajectory-header-play')
  headerButton.dataset.role = 'trajectory-header-play'
  const button = (role, label, glyph, action) => {
    const el = doc.createElement('button')
    el.type = 'button'; el.className = 'btn btn--sm'; el.dataset.role = role
    el.title = label; el.setAttribute('aria-label', label); el.textContent = glyph
    el.addEventListener('click', () => { void action() }); transport.append(el); return el
  }
  const first = button('trajectory-first', 'First trajectory frame', '⏮', () => preview.seek(id, 0))
  const play = button('trajectory-play', 'Play trajectory', '▶', () => preview.toggle(id))
  const stop = button('trajectory-stop', 'Stop trajectory', '■', () => preview.stop(id))
  const last = button('trajectory-last', 'Last trajectory frame', '⏭', () => preview.seek(id, 1))
  const paint = state => {
    const active = state.id === id, playing = active && state.status === 'playing', loading = active && state.status === 'loading'
    for (const el of [play, headerButton]) {
      el.textContent = loading ? '…' : playing ? '⏸' : '▶'
      el.title = loading ? 'Cancel trajectory preparation' : playing ? 'Pause trajectory' : 'Play trajectory'
      el.setAttribute('aria-label', el.title)
      el.setAttribute('aria-pressed', String(playing))
      el.disabled = !keyframe.trajectory_job_id
    }
    first.disabled = last.disabled = loading || !keyframe.trajectory_job_id
    stop.disabled = !active
    if (active && state.range && getFrameCount()) {
      const { start, end } = bar.getRange(), { holdStart, end: finish } = state.range
      const progress = Math.max(0, Math.min(1, (state.time - holdStart) / (finish - holdStart || 1)))
      bar.setPlayhead(Math.round(start + (end - start) * progress))
    } else if (!active) bar.setPlayhead(null)
    refresh(state)
  }
  timeline.paint = () => paint(preview.getState())
  row.firstElementChild.after(element)
  return preview.subscribe(paint)
}

export function createTrajectoryTimeline({ keyframe, bar, rangeInputs, rangeLabel, downloadStatus, downloadBar, cancelPreparation, getFrameCount, refreshLabel }) {
  const element = bar.el.ownerDocument.createElement('div')
  element.dataset.role = 'trajectory-timeline'
  const transport = element.ownerDocument.createElement('div')
  transport.className = 'trajectory-transport'
  bar.el.dataset.role = 'trajectory-scrubber'
  element.append(bar.el, transport, rangeInputs, rangeLabel)
  let latestState = {}, emProgress = null
  function refresh(state = latestState) {
      latestState = state
      const active = state.id === keyframe.id, loading = active && state.status === 'loading'
      // EM follows frame preparation.  Give the two preparations equal portions of
      // the visible percentage, so the bar never claims the preview is complete
      // while its selected trajectory field is still being solved.
      const emVisible = active && !!emProgress && (emProgress.active || emProgress.complete)
      downloadBar.hidden = !(loading || emVisible)
      cancelPreparation.hidden = !loading
      const progress = state.progress
      if (emVisible) {
        const total = Number(emProgress.total)
        const done = Number(emProgress.done)
        const fraction = total > 0 && Number.isFinite(done) ? Math.max(0, Math.min(1, done / total)) : 0
        const percent = emProgress.complete ? 100 : Math.round((.5 + .5 * fraction) * 100)
        downloadBar.value = emProgress.complete ? 1 : .5 + .5 * fraction
        downloadStatus.textContent = emProgress.complete
          ? 'Preview preparation complete · EM analysis ready'
          : `EM analysis: ${Number.isFinite(done) ? done : 0}/${total || '…'} trajectory fields · ${percent}% preview preparation`
      } else if (loading && progress?.total > 0) {
        const fraction = Math.max(0, Math.min(1, progress.done / progress.total))
        downloadBar.value = keyframe.trajectory_include_em ? .5 * fraction : fraction
        const percent = Math.round((keyframe.trajectory_include_em ? .5 * fraction : fraction) * 100)
        downloadStatus.textContent = `${progress.label || 'Preparing trajectory frames…'}${keyframe.trajectory_include_em ? ` · ${percent}% preview preparation` : ''}`
      } else if (loading) {
        downloadBar.removeAttribute('value')
        downloadStatus.textContent = progress?.label || 'Preparing trajectory frames…'
      } else downloadStatus.textContent = active ? (state.status === 'playing' ? 'Playing selected frames' : 'Preview paused') : 'Choose frames, then play or scrub'
      refreshLabel()
  }
  return { element, transport, bar, getFrameCount, refresh,
    setEMProgress(progress) { emProgress = progress; refresh() },
  }
}
