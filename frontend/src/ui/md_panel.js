import { setDisclosureIcon } from './primitives/disclosure.js'
/**
 * ui/md_panel.js — Molecular Dynamics panel.
 *
 * A server-side config picker loads a NADOC/NAMD MD manifest or .namd/.conf.
 * The backend resolves PSF/PDB/DCD paths and streams frames through /ws/md-run.
 * Trajectory streaming goes through /ws/md-run.
 *
 * Stream WIRE modes (`_repr`) — NOT a user-facing representation:
 *   "nadoc"     → designRenderer.applyFemPositions(updates)
 *   "ballstick" → atomisticRenderer.update({atoms, bonds})
 *
 * `_repr` is always `targetStreamMode(_sceneRepr)`; the user picks a SCENE
 * representation (F1–F7) and this derives the payload shape the socket must ask for.
 * It stays a stored field rather than a getter because `decideReload` compares the
 * mode the socket was OPENED with against the one the scene now wants.
 * (A third mode, "beads", drew an md_overlay bead cloud from a `#md-repr` dropdown.
 * That dropdown lived in the permanently-hidden `#md-panel`, so it was unreachable and
 * the branch was dead; removed 2026-08-01. The live CG path moves the design's OWN
 * beads via applyFemPositions, which is what "beads" duplicated.)
 *
 * The streamed frames carry coordinates only.  Everything STATIC across the trajectory
 * arrives once in the 'ready' message and is re-applied to every frame here: atom
 * IDENTITY (strand/helix/bp/direction — what the colour resolver keys on) as interned
 * parallel arrays, and BOND topology (`atom_bonds`) as flat serial pairs.  Both are
 * ball-and-stick only; bead modes get neither.
 */

import { getSectionCollapsed, setSectionCollapsed } from './section_collapse_state.js'
import { initFrameSteppers } from './frame_steppers.js'
import { scheduleMdRepresentationFrame } from './md_representation_frame.js'
import {
  isMdAtomFrameBin,
  makeMdAtomFrameTopology,
  parseMdAtomFrameBin,
} from '../scene/md_atom_frame_bin.js'
import {
  targetStreamMode,
  sceneUsesAtomistic,
  sceneUsesNativeCg,
  canReapplyFrame,
  decideReload,
  nextLivePollAction,
  restorePlan,
  zipAtomIdentity,
  toBondPairs,
} from './md_display_state.js'
import { webSocketUrl } from '../shared/websocket_url.js'
import { mdInsetAtoms } from '../scene/md_inset_atoms.js'
import { insetAtomSubset } from '../scene/md_inset_source.js'

const _WS_URL  = webSocketUrl('/ws/md-run')
const _BASE_FPS = 10   // target fps at 1× speed
const _MAX_LOG  = 200  // max output lines retained

// ── Colour palette (matches NADOC dark theme) ────────────────────────────────
const _C = {
  bg:     '#161b22', bg2:  '#0d1117',
  border: '#30363d', dim:  '#484f58',
  muted:  '#8b949e', text: '#c9d1d9',
  accent: '#58a6ff', ok:   '#3fb950',
  warn:   '#d29922', err:  '#f85149',
}

// ── Tiny helpers ─────────────────────────────────────────────────────────────
function _fmtSize(bytes) {
  if (bytes < 1024)       return bytes + ' B'
  if (bytes < 1048576)    return (bytes / 1024).toFixed(1) + ' KB'
  return (bytes / 1048576).toFixed(1) + ' MB'
}

function _basename(path) {
  return path ? path.replace(/\\/g, '/').split('/').pop() : ''
}

function _framePositionCount(msg) {
  return msg?.positions?.length ?? msg?.atoms?.count ?? msg?.atoms?.length ?? 0
}

function _emitMdDisplayEvent(detail, jobId = null) {
  window.dispatchEvent(new CustomEvent('nadoc:md-display-state', {
    detail: { ...detail, jobId },
  }))
}

function _emitMdProcess(phase, detail = {}, jobId = null) {
  window.dispatchEvent(new CustomEvent('nadoc:md-display-process', {
    detail: { phase, ...detail, jobId, at: performance.now() },
  }))
}

function _activeSceneRepresentation() {
  const map = {
    'menu-view-hull-prism': 'hull-prism',
    'menu-view-detail-cylinders': 'cylinders',
    'menu-view-detail-beads': 'beads',
    'menu-view-detail-full': 'full',
    'menu-view-surface': 'surface',
    'menu-view-surface-detail': 'surface',
    'menu-view-atomistic-vdw': 'vdw',
    'menu-view-atomistic-ballstick': 'ballstick',
    'menu-view-atomistic-stick': 'stick',
  }
  for (const [id, repr] of Object.entries(map)) {
    if (document.getElementById(id)?.classList.contains('is-checked')) return repr
  }
  return 'full'
}

export function initMdPanel(store, { designRenderer, atomisticRenderer,
                                     onRestoreDesignHeavy, refreshAtomColors,
                                     setCGVisible = null,
                                     onSolventBlob = null }) {
  // Binary solvent frames go straight back out to whoever owns the overlay; this
  // panel only owns the socket.
  const _onSolventBlob = onSolventBlob
  // ── DOM refs ──────────────────────────────────────────────────────────────
  const panel          = document.getElementById('md-panel')
  const heading        = document.getElementById('md-panel-heading')
  const arrow          = document.getElementById('md-panel-arrow')
  const body           = document.getElementById('md-panel-body')

  const configNameEl   = document.getElementById('md-config-name')
  const configBrowseBtn = document.getElementById('md-config-browse')
  const loadBtn        = document.getElementById('md-load-btn')

  const outputHeading  = document.getElementById('md-output-heading')
  const outputArrow    = document.getElementById('md-output-arrow')
  const outputBody     = document.getElementById('md-output-body')
  const outputLog      = document.getElementById('md-output-log')

  const metricsBlock   = document.getElementById('md-metrics-block')
  const statFrames     = document.getElementById('md-stat-frames')
  const statNs         = document.getElementById('md-stat-ns')
  const statNsday      = document.getElementById('md-stat-nsday')
  const statTemp       = document.getElementById('md-stat-temp')
  const controls       = document.getElementById('md-controls')
  const scrubber       = document.getElementById('md-scrubber')
  const prevFrameBtn   = document.getElementById('md-prev-frame-btn')
  const nextFrameBtn   = document.getElementById('md-next-frame-btn')
  const timeCur        = document.getElementById('md-time-cur')
  const timeTot        = document.getElementById('md-time-tot')
  const playBtn        = document.getElementById('md-play-btn')
  const loopBtn        = document.getElementById('md-loop-btn')
  const liveBtn        = document.getElementById('md-live-btn')
  const speedSel       = document.getElementById('md-speed')
  const strideInput    = document.getElementById('md-stride')
  const ampSlider      = document.getElementById('md-amp')
  const ampVal         = document.getElementById('md-amp-val')
  const showNadocChk   = document.getElementById('md-show-nadoc')
  const liveBarWrap    = document.getElementById('md-live-bar-wrap')
  const liveBar        = document.getElementById('md-live-bar')
  const liveCountdown  = document.getElementById('md-live-countdown')
  const statusLine     = document.getElementById('md-status-line')

  if (!panel) return

  // ── State ──────────────────────────────────────────────────────────────────
  let _configPath = null  // abs path to NAMD manifest/config
  let _jobId      = null  // MD job id → backend maps the trajectory onto the RUN's
                          // own design, not whatever design is open in the editor
  let _browseDir = ''     // last directory visited in file browser

  let _ws        = null
  // Last set_solvent request, replayed on (re)connect — declared with the rest of
  // the socket state so `_ws.onopen` can never read it in its dead zone.
  let _solventReq = null
  let _reopenTimer = null   // debounce handle: coalesce bursty _openWebSocket calls
  let _wsSig     = null     // config|mode of the last opened socket (skip redundant reopen)
  let _loadInFlight   = false  // true between sending 'load' and receiving 'ready'/'error'
  let _loadConfigPath = null   // config path of the in-flight load (for decideReload)
  let _nFrames   = 0
  let _atomBinaryTopology = null
  let _curFrame  = 0
  let _dtPs      = null
  let _nstComp   = null
  let _totalNs   = null
  let _playing   = false
  let _loop      = false
  let _live      = false
  let _collapsed = getSectionCollapsed('dynamics', 'md-panel', true)
  let _outCollapsed = true

  // Apply persisted collapse state to DOM.
  body.style.display = _collapsed ? 'none' : ''
  if (arrow) arrow.classList.toggle('is-collapsed', _collapsed)
  let _playTimer = null
  let _liveTimer    = null
  let _liveRafId    = null    // requestAnimationFrame id for countdown bar
  let _livePollAt   = 0       // performance.now() when last get_latest was sent
  let _livePollSentAt = 0     // performance.now() of the outstanding get_latest (timeout tracking)
  const _LIVE_INTERVAL = 5000 // must match the setInterval below
  const _LIVE_POLL_TIMEOUT = 15000 // a get_latest is "stuck" after ~3 missed intervals
  // Wire mode the socket was last opened with — 'nadoc' | 'ballstick'. Derived from the
  // scene representation via targetStreamMode(); stored (not computed) so decideReload
  // can tell "the scene wants a different payload shape" from "same target, reuse".
  let _repr      = 'nadoc'
  let _stride    = 1
  let _speed     = 1.0
  let _amp       = 1.0   // displacement amplification factor (1 = no amp)
  let _showNadoc = true   // mirrors #md-show-nadoc checkbox
  // Static per-heavy-atom design identity for ball-and-stick, interned into parallel
  // arrays and sent ONCE in 'ready' (see ws.py) — zipped onto every frame's atoms so
  // MD atoms colour by strand/base/cluster instead of falling back to CPK.
  let _atomIdent = null
  // Static heavy-atom bond topology for ball-and-stick, likewise sent ONCE in 'ready'
  // — an MD frame carries coordinates only, so without this the sticks never appear.
  let _atomBonds = null
  // Exposed on frame-applied telemetry so full geometry rebuild regressions are visible.
  let _lastAtomisticGeometryPath = null
  let _atomColorsPrimed = false   // reset per load: pull the colouring mode onto MD atoms once
  let _latestOnReady = false
  let _latestOnceOnReady = false
  let _autoDisplayActive = false
  let _displayVisible = true
  let _insetFrameIdx = null   // Full frame whose inset atoms are published, if any
  let _lastFrameMsg = null
  let _sceneRepr = _activeSceneRepresentation()
  let _displayedSceneRepr = _sceneRepr
  // Atomistic -> CG is a two-payload handoff. Keep the already-correct atomistic
  // frame visible until an authoritative `nadoc` frame has been applied to the
  // hidden CG renderer; never manufacture a partial CG pose from atom coordinates.
  let _pendingCgSwap = false
  let _pendingAtomisticSwap = false

  // ── Panel collapse ────────────────────────────────────────────────────────
  heading.addEventListener('click', () => {
    _collapsed = !_collapsed
    body.style.display = _collapsed ? 'none' : ''
    arrow.classList.toggle('is-collapsed', _collapsed)
    setSectionCollapsed('dynamics', 'md-panel', _collapsed)
  })

  // ── Output section collapse ───────────────────────────────────────────────
  outputHeading?.addEventListener('click', () => {
    _outCollapsed = !_outCollapsed
    if (outputBody)  outputBody.style.display  = _outCollapsed ? 'none' : ''
    if (outputArrow) setDisclosureIcon(outputArrow, !(_outCollapsed))
  })

  // ── Output log ────────────────────────────────────────────────────────────
  function _log(msg, type = 'info') {
    if (!outputLog) return
    // Trim oldest entries to keep DOM lean.
    while (outputLog.childElementCount >= _MAX_LOG)
      outputLog.removeChild(outputLog.firstChild)

    const colors = { info: _C.muted, ok: _C.ok, warn: _C.warn, error: _C.err }
    const line = document.createElement('div')
    line.style.color = colors[type] ?? _C.muted
    const ts = new Date().toLocaleTimeString('en', { hour12: false })
    line.textContent = `[${ts}] ${msg}`
    outputLog.appendChild(line)
    outputLog.scrollTop = outputLog.scrollHeight
  }

  // ── File browser modal ────────────────────────────────────────────────────
  async function _openFileBrowser(extensions, title, onSelect) {
    // extensions: array like ['.gro', '.tpr'] or ['.xtc']
    let _dir    = _browseDir || ''
    let _closed = false

    const overlay = document.createElement('div')
    overlay.style.cssText = 'position:fixed;inset:0;z-index:400;background:rgba(0,0,0,0.75);display:flex;align-items:center;justify-content:center'

    const modal = document.createElement('div')
    modal.style.cssText = [
      `background:${_C.bg};border:1px solid ${_C.border};border-radius:8px`,
      'width:480px;max-height:65vh;display:flex;flex-direction:column',
      'font-family:var(--font-ui);font-size:11px;overflow:hidden',
    ].join(';')

    // Header
    const hdr = document.createElement('div')
    hdr.style.cssText = `display:flex;align-items:center;justify-content:space-between;padding:12px 14px 8px;border-bottom:1px solid ${_C.border}`
    const hdrTitle = document.createElement('span')
    hdrTitle.textContent = title
    hdrTitle.style.cssText = `color:${_C.text};font-size:12px;font-weight:500`
    const closeX = document.createElement('button')
    closeX.textContent = '×'
    closeX.style.cssText = `background:none;border:none;color:${_C.muted};font-size:18px;cursor:pointer;padding:0;line-height:1`
    closeX.addEventListener('click', _close)
    hdr.append(hdrTitle, closeX)

    // Path bar
    const pathBar = document.createElement('div')
    pathBar.style.cssText = [
      `padding:5px 14px;border-bottom:1px solid ${_C.border};`,
      `color:${_C.muted};font-size:var(--text-xs);white-space:nowrap;overflow:hidden;text-overflow:ellipsis`,
    ].join('')

    // Filter hint
    const filterHint = document.createElement('div')
    filterHint.style.cssText = `padding:2px 14px;font-size:var(--text-xs);color:${_C.dim};border-bottom:1px solid ${_C.border}`
    filterHint.textContent = `Showing: ${extensions.join(', ')} and folders`

    // File list
    const listEl = document.createElement('div')
    listEl.style.cssText = 'flex:1;overflow-y:auto;padding:3px 6px;min-height:80px'

    // Footer
    const footer = document.createElement('div')
    footer.style.cssText = `padding:8px 14px;border-top:1px solid ${_C.border};display:flex;justify-content:flex-end`
    const cancelBtn = document.createElement('button')
    cancelBtn.textContent = 'Cancel'
    cancelBtn.style.cssText = [
      `font-size:var(--text-xs);padding:3px 12px;background:${_C.bg};`,
      `border:1px solid ${_C.border};color:${_C.text};border-radius:3px;cursor:pointer`,
    ].join('')
    cancelBtn.addEventListener('click', _close)
    footer.appendChild(cancelBtn)

    modal.append(hdr, pathBar, filterHint, listEl, footer)
    overlay.appendChild(modal)
    overlay.addEventListener('click', e => { if (e.target === overlay) _close() })

    function _close() {
      if (_closed) return
      _closed = true
      document.body.removeChild(overlay)
    }

    async function _navigate(dir) {
      listEl.textContent = ''
      const loading = document.createElement('div')
      loading.style.cssText = `color:${_C.dim};padding:10px 8px`
      loading.textContent = 'Loading…'
      listEl.appendChild(loading)

      const extParam = extensions.join(',')
      try {
        const resp = await fetch(`/api/md/browse?dir=${encodeURIComponent(dir)}&ext=${encodeURIComponent(extParam)}`)
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`)
        const data = await resp.json()
        _dir = data.path
        _browseDir = _dir
        pathBar.textContent = _dir
        pathBar.title = _dir
        _renderEntries(data.entries)
      } catch (e) {
        listEl.textContent = ''
        const err = document.createElement('div')
        err.style.cssText = `color:${_C.err};padding:8px`
        err.textContent = 'Error: ' + e.message
        listEl.appendChild(err)
      }
    }

    function _renderEntries(entries) {
      listEl.textContent = ''
      if (!entries.length) {
        const empty = document.createElement('div')
        empty.style.cssText = `color:${_C.dim};padding:10px 8px;font-size:var(--text-xs)`
        empty.textContent = 'Empty directory'
        listEl.appendChild(empty)
        return
      }
      for (const entry of entries) {
        const row = document.createElement('div')
        row.style.cssText = [
          'display:flex;align-items:center;gap:7px;padding:5px 6px;border-radius:3px;cursor:pointer',
        ].join('')
        row.addEventListener('mouseenter', () => { row.style.background = _C.bg })
        row.addEventListener('mouseleave', () => { row.style.background = '' })

        const icon = document.createElement('span')
        icon.textContent = entry.type === 'dir' ? '📁' : '📄'
        icon.style.cssText = 'font-size:11px;flex-shrink:0;opacity:0.8'

        const name = document.createElement('span')
        name.textContent = entry.name
        name.title = entry.path
        name.style.cssText = [
          'flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap',
          `color:${entry.type === 'dir' ? _C.text : _C.accent}`,
        ].join(';')

        row.append(icon, name)

        if (entry.type === 'file' && entry.size != null) {
          const size = document.createElement('span')
          size.style.cssText = `color:${_C.dim};font-size:var(--text-xs);flex-shrink:0`
          size.textContent = _fmtSize(entry.size)
          row.appendChild(size)
        }

        if (entry.type === 'dir') {
          row.addEventListener('click', () => _navigate(entry.path))
        } else {
          row.addEventListener('click', () => {
            if (_closed) return
            _close()
            onSelect(entry.path, entry.name)
          })
        }
        listEl.appendChild(row)
      }
    }

    document.body.appendChild(overlay)
    await _navigate(_dir)
  }

  // ── localStorage persistence ──────────────────────────────────────────────
  const _LS_KEY = 'nadoc_md_paths'

  function _persistPaths() {
    try {
      localStorage.setItem(_LS_KEY, JSON.stringify({
        configPath: _configPath,
      }))
    } catch (_) {}
  }

  function _loadPersistedPaths() {
    try {
      const raw = localStorage.getItem(_LS_KEY)
      if (!raw) return
      const { configPath, topoPath } = JSON.parse(raw)
      const path = configPath || topoPath
      if (path) _setConfigPath(path, _basename(path))
    } catch (_) {}
  }

  // ── File picker wiring ────────────────────────────────────────────────────
  function _setConfigPath(path, name) {
    _configPath = path
    if (configNameEl) {
      configNameEl.textContent = name || _basename(path)
      configNameEl.title = path
      configNameEl.style.color = _C.text
    }
    _browseDir = path.replace(/[^/\\]+$/, '')
    _updateLoadBtn()
    _persistPaths()
  }

  function _updateLoadBtn() {
    const ready = !!_configPath
    if (!loadBtn) return
    loadBtn.disabled = !ready
    loadBtn.style.color  = ready ? _C.text  : _C.dim
    loadBtn.style.cursor = ready ? 'pointer' : 'not-allowed'
  }

  configBrowseBtn?.addEventListener('click', () => {
    if (_configPath) _browseDir = _configPath.replace(/[^/\\]+$/, '')
    _openFileBrowser(['.json', '.namd', '.conf'], 'Select MD Config / Manifest', _setConfigPath)
  })

  // ── Load ──────────────────────────────────────────────────────────────────
  loadBtn?.addEventListener('click', () => {
    if (!_configPath) return
    _displayVisible = true
    _autoDisplayActive = false
    _log(`Loading config: ${_basename(_configPath)}`, 'info')
    _openWebSocket()
  })

  // Debounced entry point.  Each open tears down any in-flight socket and fires a
  // fresh server-side `load`, which rebuilds the (large) atomistic model.  Bursts
  // of re-opens (rapid representation toggles, event-driven refreshes) used to
  // stack N concurrent server builds — coalesce them into a single open so only
  // the latest survives.  The backend cache (atomistic_cache.py) is the real
  // safety net; this just stops us asking for redundant work.
  /** Ask the open Display-MD socket for exact atoms of the zoom insets' residues. */
  function _sendInsetResidues(keys = mdInsetAtoms.residueKeys()) {
    if (_ws?.readyState !== WebSocket.OPEN) return
    _ws.send(JSON.stringify({ action: 'set_inset_residues', keys }))
  }
  mdInsetAtoms.onRequest(keys => _sendInsetResidues(keys))

  function _openWebSocket() {
    _emitMdProcess('socket-scheduled', { configPath: _configPath, mode: _repr }, _jobId)
    if (_reopenTimer) clearTimeout(_reopenTimer)
    _reopenTimer = setTimeout(() => { _reopenTimer = null; _openWebSocketNow() }, 120)
  }

  function _openWebSocketNow() {
    // Skip a redundant reopen: same config + mode and the socket is already
    // connecting/open — the existing load already covers this request.
    const sig = `${_configPath}|${_repr}|${_jobId ?? ''}`
    if (_wsSig === sig && _ws &&
        (_ws.readyState === WebSocket.CONNECTING || _ws.readyState === WebSocket.OPEN)) {
      return
    }
    _emitMdProcess('socket-opening', { configPath: _configPath, mode: _repr, signature: sig }, _jobId)
    _wsSig = sig
    if (_ws) {
      _ws.onclose = null
      // Replacing a healthy socket is an intentional representation transition.
      // Chromium may still emit an error while the closing handshake races an
      // outstanding frame; do not report that expected teardown as a display fault.
      _ws.onerror = null
      _ws.close()
      _ws = null
    }
    _setPlaying(false)
    _setLive(false)
    if (statusLine) statusLine.textContent = 'Connecting…'

    try {
      _ws = new WebSocket(_WS_URL)
      // The solvent/periodic-cell blob arrives as a binary side-channel next to the
      // JSON frames — a whole-cell frame is millions of coordinates.
      _ws.binaryType = 'arraybuffer'
    } catch (e) {
      _log('WebSocket failed: ' + e.message, 'error')
      return
    }
    const socket = _ws
    const socketJobId = _jobId

    _ws.onopen = () => {
      if (_ws !== socket) return
      _emitMdDisplayEvent({ state: 'loading', message: 'Loading MD trajectory...' }, socketJobId)
      _loadInFlight   = true
      _loadConfigPath = _configPath
      _ws.send(JSON.stringify({
        action:          'load',
        config_path:     _configPath,
        mode:            _repr,
        binary_atom_frames: _repr === 'ballstick',
        job_id:          socketJobId,
        // A job load resolves its frozen design server-side. Do not also serialize the
        // open document: large designs carry compressed loadout snapshots and can exceed
        // the WebSocket message limit before the backend ever receives this request.
        // Manual config loads have no job_id, so they retain the open-design fallback.
        design:          socketJobId ? null : (store?.getState?.().currentDesign ?? null),
      }))
      _emitMdProcess('load-sent', { configPath: _configPath, mode: _repr }, socketJobId)
      if (statusLine) statusLine.textContent = 'Loading…'
      if (_solventReq) _sendSolvent(_solventReq)
    }

    _ws.onmessage = ev => {
      if (_ws !== socket) return
      if (ev.data instanceof ArrayBuffer) {
        if (isMdAtomFrameBin(ev.data)) {
          const started = performance.now()
          try {
            const frame = parseMdAtomFrameBin(ev.data, _atomBinaryTopology)
            _emitMdProcess('binary-frame-decoded', {
              frameIdx: frame.frame_idx,
              atoms: frame.atoms.count,
              bytes: ev.data.byteLength,
              decodeMs: performance.now() - started,
            }, socketJobId)
            _handleMessage(frame, socketJobId)
          } catch (error) {
            _log(`Binary atom frame rejected: ${error.message}`, 'error')
            _emitMdDisplayEvent({
              state: 'error', message: `Binary atom frame rejected: ${error.message}`,
            }, socketJobId)
          }
          return
        }
        _onSolventBlob?.(ev.data)
        return
      }
      let msg
      try { msg = JSON.parse(ev.data) } catch { return }
      _handleMessage(msg, socketJobId)
    }

    _ws.onerror = () => _log('WebSocket error.', 'error')
    _ws.onclose = () => {
      if (_ws !== socket) return
      _loadInFlight = false
      _setPlaying(false)
      _setLive(false)
      _restoreDesign()
      // Unexpected drop (a deliberate close nulls onclose first) — tell the readiness
      // indicator so its dot doesn't stay green over a dead socket until the next
      // prewarm cycle re-warms and re-emits 'ready'.
      _emitMdDisplayEvent({ state: 'error', message: 'MD display disconnected' }, socketJobId)
    }
  }

  // ── NADOC model visibility ────────────────────────────────────────────────
  function _setShowNadoc(v) {
    _showNadoc = v
    if (showNadocChk) showNadocChk.checked = v
    if (typeof setCGVisible === 'function') setCGVisible(v)
    else designRenderer?.setDesignVisible(v)
  }

  // Stop an MD display and revert to the design's equilibrium pose — WITHOUT ever
  // changing the user's chosen representation.  A CG scene drops back to the native
  // bead-and-slab design; an atomistic/surface scene keeps that heavy representation,
  // rebuilt from the design (onRestoreDesignHeavy) so it persists across toggling
  // Display MD / flexibility map / trajectory (mirrors the mdViz flex/traj stop path).
  function _restoreDesign() {
    _stopLiveBar()
    _pendingCgSwap = false
    _pendingAtomisticSwap = false
    _displayedSceneRepr = _sceneRepr
    _setSwitchBusy(false, null)   // a stop mid-switch must not strand the toast
    designRenderer?.applyFemPositions(null)   // always drop MD-displaced CG positions
    _insetFrameIdx = null
    mdInsetAtoms.clear()
    const { showNativeCg, rebuildHeavy } = restorePlan(_sceneRepr)
    if (showNativeCg) {
      atomisticRenderer?.setMode?.('off')
      _setShowNadoc(true)
    } else {
      _setShowNadoc(false)               // hide the CG design under the heavy rep
      if (rebuildHeavy) onRestoreDesignHeavy?.()
    }
    _emitMdDisplayEvent({ state: 'off', message: 'MD display stopped' }, _jobId)
  }

  showNadocChk?.addEventListener('change', () => {
    _setShowNadoc(showNadocChk.checked)
  })

  // ── Message handler ───────────────────────────────────────────────────────
  function _handleMessage(msg, eventJobId = _jobId) {
    if (msg.type === 'log') {
      _log(msg.message, 'info')
      return
    }

    // Backend progress while a large solvated system is still parsing — keep the
    // spinner but replace its text with the size note, so a slow first-open reads
    // as "working (1.3M atoms)" rather than an indefinite hang.
    if (msg.type === 'loading') {
      _log(msg.message, 'info')
      _emitMdDisplayEvent({ state: 'loading', message: msg.message }, eventJobId)
      return
    }

    if (msg.type === 'ready') {
      _emitMdProcess('load-ready', { nFrames: msg.n_frames, nPositions: msg.n_p_atoms }, eventJobId)
      _sendInsetResidues()
      _loadInFlight = false
      _atomIdent = msg.atom_ident ?? null
      _atomBonds = toBondPairs(msg.atom_bonds)
      _atomBinaryTopology = msg.binary_atom_frames
        ? makeMdAtomFrameTopology(msg) : null
      if (msg.binary_atom_frames && !_atomBinaryTopology) {
        _log('Binary atom topology was incomplete; frames will be rejected.', 'error')
      }
      _atomColorsPrimed = false
      _nFrames = msg.n_frames
      _dtPs    = msg.dt_ps
      _nstComp = msg.nstxout_comp
      _totalNs = msg.total_ns

      if (scrubber) {
        scrubber.min   = 0
        scrubber.max   = Math.max(0, _nFrames - 1)
        scrubber.value = 0
      }

      const fps  = msg.ns_per_day   != null ? msg.ns_per_day.toFixed(2) + ' ns/day' : '—'
      const temp = msg.temperature_k != null ? msg.temperature_k.toFixed(1) + ' K'   : '—'
      const ns   = _totalNs          != null ? _totalNs.toFixed(3) + ' ns'           : '—'
      if (statFrames) statFrames.textContent = `Frames: ${_nFrames}  ·  P-atoms: ${msg.n_p_atoms}`
      if (statNs)     statNs.textContent     = `Total: ${ns}`
      if (statNsday)  statNsday.textContent  = `Speed: ${fps}`
      if (statTemp)   statTemp.textContent   = `Temperature: ${temp}`
      if (metricsBlock) metricsBlock.style.display = ''
      if (controls)     controls.style.display     = ''
      if (timeTot) timeTot.textContent = _totalNs != null ? _totalNs.toFixed(3) + ' ns' : (_nFrames - 1) + ' fr'
      if (statusLine) statusLine.textContent = `Ready — ${_nFrames} frames`

      _log(`Ready: ${_nFrames} frames, ${ns}, ${temp}`, 'ok')
      if (msg.trajectory_path) _log(`Trajectory: ${_basename(msg.trajectory_path)}`, 'info')
      _emitMdDisplayEvent({
        // Topology/model readiness is only an intermediate state. A usable cached
        // frame is announced separately as `prewarmed`; a visible one as `frame`.
        state: 'topology-ready',
        message: `Prepared topology for ${_nFrames} MD frames`,
        nFrames: _nFrames,
        totalNs: _totalNs,
      }, eventJobId)
      if (msg.warnings && msg.warnings.length > 0) {
        for (const w of msg.warnings) _log(`Warning: ${w}`, 'warn')
      }
      if (_latestOnReady) {
        _latestOnReady = false
        if (_latestOnceOnReady) {
          _latestOnceOnReady = false
          _sendPoll()
        } else {
          _setLive(true)
        }
      } else {
        _seekFrame(0)
      }
    }

    if (msg.type === 'frame') {
      _emitMdProcess('frame-received', {
        frameIdx: msg.frame_idx,
        nFrames: msg.n_frames ?? _nFrames,
        nPositions: _framePositionCount(msg),
      }, eventJobId)
      // Live polling (dcd_fast) discovers frames appended after load — grow the
      // scrubber range so the user can scrub into them (the backend lazily reloads
      // the Universe when a seek lands beyond its original length).
      if (msg.n_frames && msg.n_frames > _nFrames) {
        _nFrames = msg.n_frames
        if (scrubber) scrubber.max = Math.max(0, _nFrames - 1)
        if (statusLine && !_live) statusLine.textContent = `Ready — ${_nFrames} frames`
      }
      _lastFrameMsg = msg
      _updateTimeline(msg.frame_idx)
      if (!_displayVisible) {
        // A prewarm deliberately does not deform the scene, but receiving the requested
        // frame is the definitive point at which Display MD is ready in memory. `ready`
        // only means topology parsing finished and can precede this by several seconds.
        _emitMdProcess('frame-cached', {
          frameIdx: msg.frame_idx,
          nFrames: msg.n_frames ?? _nFrames,
          nPositions: _framePositionCount(msg),
        }, eventJobId)
        _emitMdDisplayEvent({
          state: 'prewarmed',
          message: `MD frame ${msg.frame_idx + 1}/${msg.n_frames ?? _nFrames} cached`,
          frameIdx: msg.frame_idx,
          nFrames: msg.n_frames ?? _nFrames,
          nPositions: _framePositionCount(msg),
        }, eventJobId)
      }
      if (_displayVisible) {
        const applyStarted = performance.now()
        _applyFrame(msg)
        if (_pendingCgSwap && _repr === 'nadoc' && Array.isArray(msg.positions)) {
          // The correct Full/beads/cylinders pose is now resident while hidden.
          // Swap renderers in this same task so no equilibrium or partially-mapped
          // CG geometry can reach either the desktop paint or the VR snapshot.
          atomisticRenderer?.setMode?.('off')
          _setShowNadoc(true)
          _pendingCgSwap = false
          _displayedSceneRepr = _sceneRepr
          window.dispatchEvent(new CustomEvent('nadoc:representation-settled', {
            detail: { representation: _sceneRepr, frameIdx: msg.frame_idx },
          }))
        } else if (
          _pendingAtomisticSwap && _repr === 'ballstick' &&
          (Array.isArray(msg.atoms) || msg.atoms?.columnar)
        ) {
          // _applyFrame has installed the authoritative atom coordinates and hidden
          // CG. Only now acknowledge the atomistic representation to native VR.
          _pendingAtomisticSwap = false
          _displayedSceneRepr = _sceneRepr
          window.dispatchEvent(new CustomEvent('nadoc:representation-settled', {
            detail: { representation: _sceneRepr, frameIdx: msg.frame_idx },
          }))
        }
        // The rep switch is over only after the new payload has been applied and
        // any held renderer handoff above is complete.
        _setSwitchBusy(false, null)
        _emitMdProcess('frame-applied', {
          frameIdx: msg.frame_idx,
          nPositions: _framePositionCount(msg),
          durationMs: performance.now() - applyStarted,
          source: 'socket',
          geometryPath: _lastAtomisticGeometryPath,
        }, eventJobId)
        _emitMdDisplayEvent({
          state: 'frame',
          message: `Displaying frame ${msg.frame_idx + 1}/${msg.n_frames ?? _nFrames}`,
          frameIdx: msg.frame_idx,
          nFrames: msg.n_frames ?? _nFrames,
          nPositions: _framePositionCount(msg),
          source: 'socket',
        }, eventJobId)
      }
      // Coordinate publication must observe the matrices installed by _applyFrame
      // and the settled representation above, never the preceding frame. A hidden
      // prewarm updates timeline state but has no rendered coordinates to publish.
      _emitTrajectoryState(_displayVisible)
      if (_live) {
        // Frame landed: clear the "fetching" state and restart the countdown.
        _livePendingPoll = false
        _livePollAt      = performance.now()
      }
    }

    if (msg.type === 'inset_atoms') {
      // Reply to set_inset_residues for the frame already on screen.
      if (_lastFrameMsg?.frame_idx === msg.frame_idx) _lastFrameMsg.inset_atoms = msg.atoms
      if (_repr === 'nadoc' && _insetFrameIdx != null && _insetFrameIdx === msg.frame_idx) mdInsetAtoms.publish(msg.atoms)
      return
    }

    if (msg.type === 'error') {
      _loadInFlight = false
      _setSwitchBusy(false, null)   // never leave the switch toast up on a dead load
      _log('Error: ' + msg.message, 'error')
      if (statusLine) statusLine.textContent = 'Error — see Output'
      _emitMdDisplayEvent({ state: 'error', message: msg.message }, eventJobId)
    }
  }

  // ── Apply frame to scene ──────────────────────────────────────────────────
  function _applyFrame(msg) {
    _lastAtomisticGeometryPath = null
    if (_repr === 'nadoc') {
      if (!msg.positions) return
      // Exact atoms for atomistic zoom insets ride with the Full frame they belong to.
      _insetFrameIdx = msg.frame_idx
      mdInsetAtoms.publish(msg.inset_atoms)
      designRenderer?.applyFemPositions(
        msg.positions.map(p => ({
          helix_id:          p.helix_id,
          bp_index:          p.bp_index,
          direction:         p.direction,
          copy:              p.copy ?? 0,   // loop-insertion copy → right bead
          backbone_position: [p.x, p.y, p.z],
          base_position: p.bx === undefined ? undefined : [p.bx, p.by, p.bz],
          measured_base: p.measured_base === true,
          nx: p.nx, ny: p.ny, nz: p.nz,
          tx: p.tx, ty: p.ty, tz: p.tz,
        })),
        _amp
      )
    } else if (_repr === 'ballstick') {
      if (!msg.atoms) return
      // The main atomistic renderer already carries every exact atom.
      _insetFrameIdx = null
      mdInsetAtoms.clear()
      atomisticRenderer?.setMode(_sceneRepr === 'vdw' ? 'vdw' : (_sceneRepr === 'stick' ? 'stick' : 'ballstick'))
      const frameData = msg.atoms?.columnar ? {
        ...msg.atoms,
        bonds: msg.bonds ?? _atomBonds ?? [],
      } : {
        // Bonds come from 'ready', not the frame: connectivity is static, coordinates
        // are not. `msg.bonds` first only so a future frame-level list would win.
        atoms: zipAtomIdentity(msg.atoms, _atomIdent),
        bonds: msg.bonds ?? _atomBonds ?? [],
      }
      if (mdInsetAtoms.residueKeys().length) {
        const subset = insetAtomSubset(frameData, null, mdInsetAtoms.residueKeys())
        mdInsetAtoms.publish(subset.atoms.map(a => [a.base_key, a.name, a.x, a.y, a.z]), { exact: true, model: subset })
      }
      _lastAtomisticGeometryPath = atomisticRenderer?.updateFrame
        ? atomisticRenderer.updateFrame(frameData)
        : (atomisticRenderer?.update(frameData), 'rebuild')
      // The renderer resolves colours against whatever mode was last set on it, and MD
      // drives setMode() directly (bypassing the representation switcher that normally
      // primes it) — so pull the live coloringMode + strand palette across, or the MD
      // atoms render CPK.  Once only: update() recolours every later frame from the
      // now-correct mode, and a mid-playback palette/mode change is already picked up
      // by atom_surface_display's own store subscription.
      if (!_atomColorsPrimed) { _atomColorsPrimed = true; refreshAtomColors?.() }
      // The MD atoms are now on screen, so the CG design underneath them must go. On the
      // displayLatest path that already happened up front, but a CG→atomistic REP CHANGE
      // only reopens the socket — and when atom_surface_display defers its design build to
      // this controller (drivesHeavy below) it deliberately leaves the CG up until the
      // simulated atoms land. This is where they land. Idempotent.
      _setShowNadoc(false)
    }
  }

  // ── Timeline ──────────────────────────────────────────────────────────────
  // ◂ / ▸ — step exactly one frame. `_updateTimeline` moves the readout immediately so
  // repeated clicks step from where the user last clicked, not from the last frame the
  // socket happened to deliver; the incoming 'frame' message then confirms it.
  const _steppers = initFrameSteppers({
    prevBtn: prevFrameBtn, nextBtn: nextFrameBtn,
    count: () => _nFrames, current: () => _curFrame,
    onStep: (i) => { _setPlaying(false); _updateTimeline(i); _seekFrame(i) },
  })

  function _frameTons(idx) {
    if (_dtPs == null || _nstComp == null) return null
    return idx * _nstComp * _dtPs / 1000
  }

  function _updateTimeline(idx) {
    _curFrame = idx
    if (scrubber) scrubber.value = idx
    const ns = _frameTons(idx)
    if (timeCur) timeCur.textContent = ns != null ? ns.toFixed(3) + ' ns' : idx + ' fr'
    _steppers.refresh()
  }

  function _trajectorySnapshot() {
    return {
      active: _displayVisible && !!_lastFrameMsg,
      frame_idx: _curFrame,
      rendered_frame_idx: _lastFrameMsg?.frame_idx ?? _curFrame,
      n_frames: _lastFrameMsg?.n_frames ?? _nFrames,
      playing: _playing,
      loop: _loop,
      live: _live,
      speed: _speed,
      stride: _stride,
    }
  }

  function _emitTrajectoryState(coordinatesReady = false) {
    window.dispatchEvent(new CustomEvent('nadoc:md-trajectory-state', {
      detail: { ..._trajectorySnapshot(), coordinatesReady },
    }))
  }

  function _seekFrame(idx) {
    if (!_ws || _ws.readyState !== WebSocket.OPEN) return
    _ws.send(JSON.stringify({ action: 'seek', frame_idx: idx }))
  }

  // The socket is torn down and rebuilt whenever the representation changes stream
  // mode, so the overlay must not silently go dark just because the user switched
  // to ball-and-stick — hence the replay in `onopen`.
  function _sendSolvent(req) {
    _solventReq = req
    if (_ws?.readyState !== WebSocket.OPEN) return false
    _ws.send(JSON.stringify({ action: 'set_solvent', ...(req || {
      water: false, ions: false, box: false,
    }) }))
    return true
  }

  scrubber?.addEventListener('input', () => {
    _setPlaying(false)
    _seekFrame(parseInt(scrubber.value))
  })

  // ── Playback ──────────────────────────────────────────────────────────────
  function _tick() {
    if (!_playing || _live) return
    let next = _curFrame + _stride
    if (next >= _nFrames) {
      if (_loop) { next = 0 } else { _setPlaying(false); return }
    }
    _seekFrame(next)
  }

  function _setPlaying(v) {
    _playing = v
    clearInterval(_playTimer)
    if (_playing && !_live) {
      const fps = Math.max(1, _BASE_FPS * _speed)
      _playTimer = setInterval(_tick, 1000 / fps)
    }
    if (playBtn) playBtn.innerHTML = _playing ? '&#9646;&#9646; Pause' : '&#9654; Play'
    _emitTrajectoryState(false)
  }

  playBtn?.addEventListener('click', () => { if (!_live) _setPlaying(!_playing) })

  function _setLoop(v) {
    _loop = v
    if (loopBtn) loopBtn.style.color = _loop ? _C.accent : _C.muted
    _emitTrajectoryState(false)
  }
  loopBtn?.addEventListener('click', () => _setLoop(!_loop))

  // _livePendingPoll: true while we've sent get_latest and haven't received a frame yet.
  // The bar shows a "fetching" pulse in this state so the user can distinguish
  // "waiting for data" from "counting down to next poll".
  let _livePendingPoll = false

  function _sendPoll() {
    if (_ws?.readyState === WebSocket.OPEN) {
      _ws.send(JSON.stringify({ action: 'get_latest' }))
      _livePendingPoll = true   // enter waiting state; bar switches to pulse
      _livePollSentAt  = performance.now()
    }
  }

  // Per-interval pacing for live polling: never stack get_latest on top of an
  // outstanding one (a slow GROMACS load_new poll would back up), and if a poll
  // never returns, surface it and re-poll instead of pulsing "Fetching…" forever.
  function _livePollTick() {
    if (!_live) return
    const action = nextLivePollAction({
      pending:  _livePendingPoll,
      waitedMs: performance.now() - _livePollSentAt,
      timeoutMs: _LIVE_POLL_TIMEOUT,
    })
    if (action === 'send') {
      _sendPoll()
    } else if (action === 'timeout') {
      _log('Live poll timed out — no frame returned; retrying.', 'warn')
      if (statusLine) statusLine.textContent = 'Live poll stalled — retrying…'
      _livePendingPoll = false   // clear the stuck state so the bar leaves "Fetching…"
      _sendPoll()
    }
    // 'skip' → an outstanding poll is still within the timeout; wait.
  }

  function _tickLiveBar() {
    if (!_live) return
    if (_livePendingPoll) {
      // Pulse the bar while waiting for the frame to arrive.
      const pulse = 0.5 + 0.5 * Math.sin(performance.now() / 250)
      if (liveBar)       liveBar.style.width       = `${pulse * 100}%`
      if (liveCountdown) liveCountdown.textContent = 'Fetching…'
    } else {
      // Count down from LIVE_INTERVAL to 0 since the last frame landed.
      const elapsed   = performance.now() - _livePollAt
      const frac      = Math.min(1, elapsed / _LIVE_INTERVAL)
      const remaining = Math.max(0, (_LIVE_INTERVAL - elapsed) / 1000)
      if (liveBar)       liveBar.style.width       = `${(1 - frac) * 100}%`
      if (liveCountdown) liveCountdown.textContent = remaining.toFixed(1) + ' s'
    }
    _liveRafId = requestAnimationFrame(_tickLiveBar)
  }

  function _startLiveBar() {
    cancelAnimationFrame(_liveRafId)
    if (liveBarWrap) liveBarWrap.style.display = ''
    _livePollAt      = performance.now()
    _livePendingPoll = false
    _tickLiveBar()
  }

  function _stopLiveBar() {
    cancelAnimationFrame(_liveRafId)
    _liveRafId       = null
    _livePendingPoll = false
    if (liveBarWrap)   liveBarWrap.style.display   = 'none'
    if (liveBar)       liveBar.style.width          = '100%'
    if (liveCountdown) liveCountdown.textContent    = _LIVE_INTERVAL / 1000 + '.0 s'
  }

  function _setLive(v) {
    _live = v
    clearInterval(_liveTimer)
    if (_live) {
      _setPlaying(false)
      _startLiveBar()
      _sendPoll()          // immediately request the latest frame
      _liveTimer = setInterval(_livePollTick, _LIVE_INTERVAL)
    } else {
      _stopLiveBar()
    }
    if (liveBtn)  liveBtn.style.color  = _live ? _C.accent : _C.muted
    if (scrubber) scrubber.disabled    = _live
    if (playBtn)  playBtn.disabled     = _live
    _emitTrajectoryState(false)
  }
  liveBtn?.addEventListener('click', () => _setLive(!_live))

  // ── Rep-switch progress ───────────────────────────────────────────────────
  // Changing representation while a live display is up means a NEW WIRE FORMAT, so the
  // socket is torn down and reloaded — and the reload re-parses the PSF, which is seconds
  // on a big system.  Two things make that window invisible without this:
  //   • atom_surface_display now DEFERS its design build to this controller (drivesHeavy),
  //     so it shows none of its own "Loading atomistic model…" toast; and
  //   • the CG model is deliberately left on screen until the simulated atoms land.
  // So the user clicks F7 and, for several seconds, nothing whatsoever changes.  Announce
  // it on the SAME channel the oxDNA/mdViz controllers use, so there is one toast owner
  // (atom_surface_display) and the three paths can't fight over the persistent toast.
  //
  // Scoped to the rep-switch reload ONLY — _openWebSocket runs for many other reasons and
  // toasting all of them would flash on every 5 s live poll.  The MD jobs panel's own
  // status-line spinner ('loading' on nadoc:md-display-state) is unchanged; it stays the
  // detailed readout, this is the one you can't miss while looking at the 3D view.
  // Tracks the KIND as well as the flag: switching again mid-wait (F7 then F4 before the
  // first reload lands) changes which text is correct, and a plain `building === _busy`
  // guard would swallow that and leave "Loading atomistic model…" up over a CG reload.
  let _switchBusy = null   // null = idle, else the kind currently announced
  function _setSwitchBusy(building, kind) {
    const next = building ? kind : null
    if (next === _switchBusy) return
    _switchBusy = next
    window.dispatchEvent(new CustomEvent('nadoc:md-heavy-status', {
      detail: { kind: kind ?? 'atomistic', building, mode: 'live' },
    }))
  }

  // Thin closures over the live _sceneRepr around the shared pure helpers
  // (md_display_state.js) so the decision logic is unit-tested in one place.
  function _sceneUsesNativeCg() { return sceneUsesNativeCg(_sceneRepr) }
  function _sceneUsesAtomistic() { return sceneUsesAtomistic(_sceneRepr) }
  function _targetStreamMode() { return targetStreamMode(_sceneRepr) }

  function _reapplyCachedFrame() {
    if (!_autoDisplayActive || !_lastFrameMsg) return
    if (!canReapplyFrame(_repr, _sceneRepr)) return
    if (_sceneUsesNativeCg()) designRenderer?.setDesignVisible(true)
    const applyStarted = performance.now()
    _applyFrame(_lastFrameMsg)
    _emitMdProcess('frame-applied', {
      frameIdx: _lastFrameMsg.frame_idx,
      nPositions: _lastFrameMsg.positions?.length ?? _lastFrameMsg.atoms?.length ?? 0,
      durationMs: performance.now() - applyStarted,
      source: 'memory-cache',
      geometryPath: _lastAtomisticGeometryPath,
    }, _jobId)
    _emitMdDisplayEvent({
      state: 'frame',
      message: `Displaying frame ${(_lastFrameMsg.frame_idx ?? 0) + 1}/${_lastFrameMsg.n_frames ?? _nFrames}`,
      frameIdx: _lastFrameMsg.frame_idx,
      nFrames: _lastFrameMsg.n_frames ?? _nFrames,
      nPositions: _lastFrameMsg.positions?.length ?? _lastFrameMsg.atoms?.length ?? 0,
      source: 'memory-cache',
    }, _jobId)
  }

  window.addEventListener('nadoc:representation-change', evt => {
    const previousMode = _repr
    const previousSceneRepr = _sceneRepr
    _sceneRepr = evt.detail?.representation ?? _activeSceneRepresentation()
    if (!_autoDisplayActive) {
      _pendingCgSwap = false
      _pendingAtomisticSwap = false
      _displayedSceneRepr = _sceneRepr
      return
    }
    const nextMode = _targetStreamMode()
    const modeChanged = _repr !== nextMode
    _repr = nextMode
    if (_sceneUsesNativeCg() || _sceneUsesAtomistic() || ['surface', 'oxdna', 'mrdna-coarse', 'mrdna-fine'].includes(_sceneRepr)) {
      // The representation switcher has already enabled CG and disabled atoms in
      // this task. Undo that provisional swap until the authoritative coarse frame
      // arrives. A phosphorus-only atom->CG conversion omits base centers, slab
      // frames and terminal residues, which was the incorrect one-paint pose that
      // native VR could capture permanently.
      if (modeChanged && previousMode === 'ballstick' && nextMode === 'nadoc') {
        _pendingCgSwap = true
        _pendingAtomisticSwap = false
        atomisticRenderer?.setMode?.(
          previousSceneRepr === 'vdw' ? 'vdw'
            : (previousSceneRepr === 'stick' ? 'stick' : 'ballstick'),
        )
        _setShowNadoc(false)
        _emitMdProcess('representation-held', {
          from: previousMode, to: nextMode, reason: 'awaiting-authoritative-frame',
        }, _jobId)
      } else if (modeChanged && previousMode === 'nadoc' && nextMode === 'ballstick') {
        if (_pendingCgSwap) {
          // Quick switch-back: the authoritative atom frame never left the screen.
          _pendingCgSwap = false
          _pendingAtomisticSwap = false
          _displayedSceneRepr = _sceneRepr
          _setShowNadoc(false)
        } else {
          // Ordinary CG->atomistic: keep the authoritative CG representation as
          // the acknowledged desktop/VR mode until the atom payload lands.
          _pendingAtomisticSwap = true
        }
      } else if (!modeChanged) {
        _displayedSceneRepr = _sceneRepr
      }
      const apply = () => {
        if (modeChanged && _configPath) {
          // While atomistic remains the rendered fallback, keep its frame marked
          // active so the VR bridge continues publishing the exact visible atoms
          // during a slow PSF/coarse reload. The incoming nadoc frame replaces it.
          if (!_pendingCgSwap && !_pendingAtomisticSwap) _lastFrameMsg = null
          _latestOnReady = true
          // Both directions reload the authoritative wire payload. Each keeps the
          // currently displayed representation until the target payload lands.
          _setSwitchBusy(true, _sceneUsesAtomistic() ? 'atomistic' : 'cg')
          _openWebSocket()
          return
        }
        _reapplyCachedFrame()
        if (_ws?.readyState === WebSocket.OPEN) _sendPoll()
      }
      if (evt.detail?.waits && (_configPath || _lastFrameMsg)) evt.detail.waits.push(scheduleMdRepresentationFrame(apply, _jobId))
      else requestAnimationFrame(apply)
    }
  })

  // ── Speed / stride / repr / sliders ──────────────────────────────────────
  speedSel?.addEventListener('change', () => {
    _speed = parseFloat(speedSel.value) || 1
    if (_playing) { _setPlaying(false); _setPlaying(true) }
    else _emitTrajectoryState(false)
  })

  strideInput?.addEventListener('change', () => {
    _stride = Math.max(1, parseInt(strideInput.value) || 1)
    _emitTrajectoryState(false)
  })

  ampSlider?.addEventListener('input', () => {
    _amp = parseFloat(ampSlider.value)
    if (ampVal) ampVal.textContent = _amp.toFixed(0) + '×'
  })

  // Restore paths from previous session.
  _loadPersistedPaths()

  return {
    /**
     * Turn the explicit-solvent / periodic-cell overlay on or off for the live
     * stream. `req` is null (or all-false) to switch it off. Remembered across
     * reconnects, since a representation change rebuilds the socket.
     * Returns true when the request went out on an open socket.
     */
    setSolvent(req) { return _sendSolvent(req) },

    displayLatest(configPath, { forceReload = false, live = true, jobId = null } = {}) {
      if (!configPath) return
      _jobId = jobId
      const nextMode = _targetStreamMode()
      const action = decideReload({
        wsState: _ws?.readyState ?? null,
        loadInFlight: _loadInFlight,
        loadConfigPath: _loadConfigPath,
        currentConfig: _configPath,
        requestedConfig: configPath,
        modeChanged: _repr !== nextMode,
        forceReload,
      })
      _emitMdProcess('display-requested', { configPath, forceReload, live, action }, jobId)
      _autoDisplayActive = true
      _displayVisible = true
      _repr = nextMode
      _latestOnReady = true
      _latestOnceOnReady = !live
      if (_sceneUsesNativeCg()) {
        atomisticRenderer?.setMode?.('off')
        _setShowNadoc(true)
      } else if (_sceneUsesAtomistic()) {
        designRenderer?.applyFemPositions(null)
        designRenderer?.setDesignVisible(false)
        atomisticRenderer?.setMode?.(_sceneRepr)
      }
      _setConfigPath(configPath, _basename(configPath))
      // A load for this exact target is already in flight — let the pending
      // 'ready' apply the (now updated) latest/live flags; do NOT tear down the
      // mid-handshake socket (that caused NS_BINDING_ABORTED).
      if (action === 'wait-in-flight') return
      if (action === 'reuse-open') {
        _setLive(live)
        if (_lastFrameMsg) _reapplyCachedFrame()
        else _sendPoll()
        return
      }
      // `decideReload` treats forceReload as authoritative, so the lower socket
      // signature guard must not veto it merely because a refreshed remote frame
      // was written over the same stable DCD/config paths.  Without clearing the
      // signature, Display-MD visibly kept/reapplied the old cached frame and the
      // refresh workflow waited forever at 99% for a frame event that could never
      // be emitted.
      if (forceReload) _wsSig = null
      _openWebSocket()
    },

    prewarmLatest(configPath, { forceReload = false, jobId = null } = {}) {
      if (!configPath) return
      _jobId = jobId
      const nextMode = _targetStreamMode()
      const action = decideReload({
        wsState: _ws?.readyState ?? null,
        loadInFlight: _loadInFlight,
        loadConfigPath: _loadConfigPath,
        currentConfig: _configPath,
        requestedConfig: configPath,
        modeChanged: _repr !== nextMode,
        forceReload,
      })
      _displayVisible = false
      _autoDisplayActive = false
      _repr = nextMode
      _latestOnReady = true
      _latestOnceOnReady = true
      _setConfigPath(configPath, _basename(configPath))
      if (action === 'wait-in-flight') return
      if (action === 'reuse-open') {
        // Socket already warm — no load event will fire, so signal readiness
        // explicitly for the toggle's indicator dot.
        _emitMdDisplayEvent({
          state: 'topology-ready', message: 'MD topology is prepared; loading latest frame',
        }, _jobId)
        _setLive(false)
        _sendPoll()
        return
      }
      _openWebSocket()
    },

    requestLatest() {
      if (_ws?.readyState === WebSocket.OPEN) _sendPoll()
    },

    stopPrewarm() {
      if (_displayVisible || _autoDisplayActive) return
      _latestOnReady = false
      _latestOnceOnReady = false
      _setLive(false)
      if (_reopenTimer) { clearTimeout(_reopenTimer); _reopenTimer = null }
      _wsSig = null
      if (_ws) {
        try {
          _ws.onclose = null
          _ws.close()
        } catch { /* ok */ }
        _ws = null
      }
    },

    /**
     * Will this controller rebuild the heavy rep from the SIMULATION rather than let the
     * design's own heavy build stand?  Only ever atomistic: the live stream carries beads
     * ('nadoc') or all-atom coordinates ('ballstick'), never a surface — so the surface
     * path must keep building the design mesh, not wait for a frame that never comes.
     *
     * Deliberately NOT gated on `_sceneRepr`: this is asked from inside
     * applyAtomisticMode(), which runs BEFORE the representation-change event updates
     * `_sceneRepr` here.  The question is "is a live display up and will it push atoms
     * once the scene is atomistic", and an active, visible display always will.
     */
    drivesHeavy(kind = null) {
      if (kind && kind !== 'atomistic') return false
      return _autoDisplayActive && _displayVisible
    },

    stopAndRestore() {
      _lastFrameMsg = null
      _pendingCgSwap = false
      _pendingAtomisticSwap = false
      _latestOnReady = false
      _latestOnceOnReady = false
      _setPlaying(false)
      _setLive(false)
      _displayVisible = true
      if (_reopenTimer) { clearTimeout(_reopenTimer); _reopenTimer = null }
      _wsSig = null
      if (_ws) {
        try {
          _ws.onclose = null
          _ws.close()
        } catch { /* ok */ }
        _ws = null
      }
      _restoreDesign()
      _autoDisplayActive = false
    },

    // Toggle-off variant of stopAndRestore. Close the socket so the backend closes its
    // trajectory reader: otherwise an unlinked 100+ GB DCD remains allocated until the
    // server exits. The backend retains only the parsed topology, so reopening avoids
    // the expensive PSF parse without pinning trajectory storage.
    stopDisplayKeepWarm() {
      _setPlaying(false)
      _setLive(false)
      _displayVisible = false
      _autoDisplayActive = false
      _latestOnReady = false
      _latestOnceOnReady = false
      if (_reopenTimer) { clearTimeout(_reopenTimer); _reopenTimer = null }
      _wsSig = null
      if (_ws) {
        try {
          _ws.onclose = null
          _ws.close()
        } catch { /* ok */ }
        _ws = null
      }
      _restoreDesign()
      return false
    },

    /** True only while a received NAMD frame is actually driving the scene. */
    isActive() { return _displayVisible && !!_lastFrameMsg },
    mode() { return this.isActive() ? 'trajectory' : null },
    trajectoryInfo() {
      return this.isActive()
        ? { frame: (_lastFrameMsg.frame_idx ?? 0) + 1, total: _lastFrameMsg.n_frames ?? _nFrames }
        : null
    },
    trajectoryState() { return _trajectorySnapshot() },
    applyTrajectoryCommand({ action, frameIdx } = {}) {
      if (!this.isActive()) return false
      if (action === 'play') {
        if (!_live) _setPlaying(true)
      } else if (action === 'pause') {
        _setPlaying(false)
      } else if (action === 'toggle') {
        if (!_live) _setPlaying(!_playing)
      } else if (action === 'seek' || action === 'step') {
        const target = Math.max(0, Math.min(
          _nFrames - 1,
          Number.isFinite(Number(frameIdx)) ? Math.round(Number(frameIdx)) : _curFrame,
        ))
        _setPlaying(false)
        _updateTimeline(target)
        _seekFrame(target)
        _emitTrajectoryState(false)
      } else {
        return false
      }
      return true
    },

    /** Representation whose authoritative live payload is actually visible. */
    renderedRepresentation() {
      return _autoDisplayActive && _displayVisible ? _displayedSceneRepr : null
    },
  }
}
