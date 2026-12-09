import { initOxdnaVramPreview } from './oxdna_vram.js'
import { gpuChoiceHeader, gpuChoiceRow } from './cluster_gpu_choices.js'
/**
 * Job Wizard step 1 — "Where it runs".
 *
 * Compute target is now the FIRST thing the wizard asks, because it changes the
 * answers to everything after it: a local RTX, an Alpine H200 behind a queue, and a
 * rented cloud GPU differ enough in throughput and latency that the sensible run
 * length and protocol depend on which one you picked.
 *
 * Per target:
 *   local  — probes this machine's hardware and shows it, plus the run directory
 *            (a NAMD run writes multi-GB trajectories, so where they land matters).
 *   alpine — mounts the existing cluster login chip, then live availability: free
 *            GPUs, expected wait, and speed relative to THIS computer. A partition
 *            must be selected before Next.
 *   runpod — deliberately inert; wiring it is its own session.
 *
 * Pure shaping lives in `md_job_wizard_target_model.js` (separately tested); this
 * factory owns DOM, fetch, and the cluster-session subscription.
 */

import { el } from './primitives/dom.js'
import { initRuntimeComparison } from './md_runtime_comparison.js'
import { renderDeltaSetup } from './delta_setup.js'
import { initClusterConnection } from './cluster_connection.js'
import { getRunDir, mountDirectoryButton, runDirLabel } from './run_location.js'
import { initWizardResources } from './md_job_wizard_resources.js'
import { initWizardRunpod } from './md_job_wizard_runpod.js'
import { renderSchedulerWarning } from './cluster_availability_rows.js'
import {
  TARGETS, UNWIRED_TARGETS,
  atomCapLabel, defaultGpuChoice, localGpuSpeedFactor, localHardwareSummary,
  partitionChoices, targetPayloadFields, targetReadiness,
} from './md_job_wizard_target_model.js'

/**
 * @param {object}   deps
 * @param {Element}  deps.mount              the wizard panel to render into
 * @param {Function} deps.fetchHardware      () => Promise<hw>  (local probe)
 * @param {Function} deps.fetchAvailability  (opts) => Promise<resp>  (Alpine)
 * @param {Function} deps.getSlurmPreview    (body) => Promise<preview> — sizes the request
 * @param {Function} deps.getTotalNs         () => number — the plan's total simulated ns
 * @param {Function} deps.onChange           called whenever target/partition changes
 * @param {string}   deps.initialTarget
 * @param {Function} [deps.readOnly]         () => boolean — showing a job that already
 *   exists. Every probe here reads the CURRENT world (this machine's GPU, who is queued on
 *   Alpine right now, what a run of this length would be sized at), none of which describes
 *   a run that has already been set up — so read-only renders the recorded answer instead
 *   of asking the world again. It also stops the step mounting the cluster login and the
 *   shared run-directory picker, neither of which belongs behind a "view settings" click.
 */
export function initWizardTargetStep({
  mount,
  fetchHardware,
  getVramPreview = undefined,
  fetchAvailability,
  getSlurmPreview = undefined,
  getTotalNs = () => 0,
  getJobPreview = undefined,
  getRuntimePreview = undefined,
  getPreparation = () => ({}),
  getVolumes = undefined,
  setVolume = undefined,
  getPlanShape = () => null,
  fsApi = undefined,
  connect = initClusterConnection,
  onChange = () => {},
  initialTarget = 'local',
  initialGresType = null,
  readOnly = () => false,
} = {}) {
  let _target = initialTarget
  let _partition = null
  let _gresType = initialGresType
  let _localVram = null
  let _hw = null
  let _hwBusy = false
  let _avail = null
  let _availBusy = false
  let _availError = ''
  let _clusterState = 'disconnected'
  let _deltaPanel = null
  let _deltaSelection = null
  let _conn = null
  let _chipMount = null
  let _transferRates = { upload_mbps: 11, download_mbps: 50 }
  const _getQuoteShape = () => ({ ...getPlanShape(), ..._transferRates })
  let _comparison = null
  let _resources = null
  let _runpod = null
  let _runpodActivated = false
  let _recordedRunpod = null
  // What an EXISTING job recorded, in read-only mode: where it ran and the SLURM request
  // it was submitted with. Null in the ordinary live wizard.
  let _recorded = null
  const _bodies = {}

  const _ro = () => !!readOnly()

  const _localFactor = () => localGpuSpeedFactor(_hw?.gpu_name)

  /** The one-line "why you cannot go on yet" under the cards.
   *
   *  Painted from `_emit` as well as `_paintCards`, because Alpine readiness changes when
   *  its session or partition changes without necessarily repainting the whole wizard. */
  function _paintHint() {
    const hint = mount?.querySelector('#wiz-target-hint')
    if (!hint) return
    const { ready, reason } = readiness()
    hint.textContent = reason
    hint.style.color = ready ? '#3fb950' : '#d29922'
  }

  function _emit() {
    _paintHint()
    if (!_ro()) void _comparison?.refresh()
    onChange({
      target: _target, partition: _partition, gresType: _gresType,
      ready: readiness().ready,
      gpu: _target === 'delta' ? _deltaPanel?.getSelection() :
        _target === 'alpine' ? partitionChoices(_avail, _localFactor(), getPlanShape()?.engine).find(c => c.partition === _partition && c.gresType === _gresType) : null,
    })
  }

  // Nothing to be ready FOR in a locked view: the question was answered when the job was
  // created. The hint line stays empty because the card below already says where it ran —
  // printing it twice was just noise.
  const readiness = () => (_ro()
    ? { ready: true, reason: '' }
    : targetReadiness(_target, {
      clusterState: _target === 'delta' ? _deltaPanel?.getState() : _clusterState,
      partition: _partition,
      account: _deltaPanel?.getSelection()?.account,
      walltime: _deltaPanel?.getSelection()?.walltime,
      maxTime: _deltaPanel?.getSelection()?.maxTime,
    }))

  // ── local ────────────────────────────────────────────────────────────────
  async function _loadHardware() {
    // The probe reports what this machine has TODAY, which is not what the job ran on.
    if (_ro()) return
    if (_hw || _hwBusy || !fetchHardware) return
    _hwBusy = true
    _paintLocal()
    try {
      _hw = await fetchHardware()
    } catch {
      _hw = null
    } finally {
      _hwBusy = false
      _paintLocal()
    }
  }

  function _paintLocal() {
    _localVram?.dispose()
    _localVram = null
    const box = _bodies.local
    if (!box) return
    if (_ro()) {
      // No hardware summary and no run-directory picker: the first would describe today's
      // machine as though it were the one that ran, and the second is a shared app-wide
      // preference that a "view settings" click must not be able to change.
      box.innerHTML =
        '<div style="font-size:12px;color:#c9d1d9">This job was set up to run on this '
        + 'computer.</div><div style="font-size:10px;color:#6e7681;margin-top:6px;'
        + 'line-height:1.5">CPU threads and CUDA devices for the run are on the next '
        + 'step.</div>'
      return
    }
    const summary = localHardwareSummary(_hw)
    const cap = getPlanShape()?.engine === 'oxdna' ? '' : atomCapLabel(_hw)
    box.innerHTML = `
      <div style="font-size:12px;color:#c9d1d9;margin-bottom:6px">
        ${_hwBusy ? 'Detecting hardware…' : (summary || 'Could not detect this machine’s hardware.')}
      </div>
      ${cap ? `<div style="font-size:11px;color:#8b949e;margin-bottom:8px">${cap}</div>` : ''}
      <div style="font-size:11px;color:#8b949e;margin-bottom:4px">Write this run to</div>
      <div id="wiz-target-rundir"></div>
      <div style="font-size:10px;color:#6e7681;margin-top:6px;line-height:1.5">
        Trajectories can be large. Choose a folder with enough free space.
      </div>
    `
    if (getVramPreview) {
      const vram = el('div', { className: 'wizard-note', attrs: { 'data-oxdna-vram': '', style: 'white-space:pre-line' } })
      box.appendChild(vram)
      _localVram = initOxdnaVramPreview({ mount: vram, fetchPreview: getVramPreview, getShape: getPlanShape })
      void _localVram.refresh()
    }
    const dirMount = box.querySelector('#wiz-target-rundir')
    if (dirMount) {
      // Shared app-wide run location — the same preference the jobs list shows, so
      // changing it here changes it everywhere rather than forking a second setting.
      const btn = mountDirectoryButton(dirMount, { api: fsApi })
      if (!btn) dirMount.textContent = runDirLabel(getRunDir())
    }
  }

  // ── alpine ───────────────────────────────────────────────────────────────
  async function _loadAvailability({ force = false } = {}) {
    // Who is queued on Alpine right now says nothing about a job already set up, and the
    // preselect below would silently move a recorded partition to today's fastest node.
    if (_ro()) return
    if (_availBusy || _clusterState !== 'connected' || !fetchAvailability) return
    _availBusy = true
    _availError = ''
    _paintAlpine()
    try {
      _avail = await fetchAvailability({ force })
      // Preselect the backend's top row (it sorts by time-to-result), but never
      // overwrite a choice the user already made.
      const choices = partitionChoices(_avail, _localFactor(), getPlanShape()?.engine)
      const currentIsValid = choices.some(c => c.partition === _partition
        && c.gresType === _gresType && c.selectable)
      if (!currentIsValid) {
        const choice = defaultGpuChoice(choices)
        _partition = choice?.partition || null
        _gresType = choice?.gresType || null
      }
    } catch (err) {
      _avail = null
      _availError = `Could not read cluster availability: ${err?.message || err}`
    } finally {
      _availBusy = false
      _paintAlpine()
      // The preselected row is a node choice like any other, so its request gets sized
      // too — the recommended cores and wall time are on screen before the user asks.
      void _resources?.refresh()
      _emit()
    }
  }

  function _paintAlpine() {
    const box = _bodies.alpine
    if (!box) return
    const refreshButton = box.querySelector('#wiz-target-alpine-refresh')
    if (refreshButton) {
      refreshButton.hidden = _ro()
      refreshButton.disabled = _availBusy || _clusterState !== 'connected'
      refreshButton.textContent = _availBusy ? 'Checking Alpine…' : 'Re-check GPU availability'
    }
    const context = box.querySelector('#wiz-target-alpine-context')
    if (context) {
      context.hidden = _ro()
      context.textContent = 'General availability, not a wait estimate for this job’s CPU, memory and wall time. '
        + 'Whole GPUs and MIG slices are separate choices.'
        + (_avail?.checked_at ? ` Checked ${_avail.checked_at.replace('T', ' ')}${_avail.cached ? ' (cached)' : ''}.` : '')
    }
    const warningEl = box.querySelector('#wiz-target-alpine-scheduler-warning')
    if (warningEl) {
      const warning = !_ro() && _clusterState === 'connected' && _avail
        ? renderSchedulerWarning(_avail, { partition: _partition, gresType: _gresType })
        : ''
      warningEl.innerHTML = warning
      warningEl.hidden = !warning
    }
    if (_ro()) {
      // The recorded node, on its own. A live availability table here would show today's
      // queue beside a choice made against a queue picture that is long gone.
      box.querySelector('#wiz-target-alpine-rows').innerHTML = _partition
        ? `<div class="wiz-part-row" data-partition="${_partition}" data-selectable="0"`
          + ' style="display:grid;grid-template-columns:1.4fr .8fr .9fr 1fr;gap:10px;'
          + 'align-items:baseline;padding:7px 9px;border-radius:4px;margin-bottom:3px;'
          + 'background:rgba(31,111,235,.18);border:1px solid #1f6feb">'
          + `<span style="color:#c9d1d9;font-weight:600">${_partition}`
          + `${_gresType ? `<br><span style="font-size:9px;color:#6e7681">${_gresType}</span>` : ''}`
          + '</span>'
          + '<span style="color:#6e7681;font-size:11px">—</span>'
          + '<span style="color:#6e7681;font-size:11px">—</span>'
          + '<span style="color:#6e7681;font-size:11px">chosen for this job</span></div>'
        : '<div style="font-size:11px;color:#8b949e;padding:8px 0">'
          + 'No partition was recorded for this job.</div>'
      _resources?.render()
      return
    }
    const rows = partitionChoices(_avail, _localFactor(), getPlanShape()?.engine)
    const connected = _clusterState === 'connected'
    box.querySelector('#wiz-target-alpine-rows').innerHTML = !connected
      ? `<div style="font-size:11px;color:#8b949e;padding:8px 0">
           Sign in above to see which nodes are free and how long you would wait.
         </div>`
      : _availBusy
        ? '<div style="font-size:11px;color:#8b949e;padding:8px 0">Reading cluster availability…</div>'
        : _availError
          ? `<div style="font-size:11px;color:#f85149;padding:8px 0">${_availError}</div>`
          : rows.length
            ? rows.map(_rowHtml).join('')
            : '<div style="font-size:11px;color:#8b949e;padding:8px 0">No GPU partitions reported.</div>'

    box.querySelectorAll('.wiz-part-row').forEach(node => {
      if (node.dataset.selectable !== '1') return
      node.addEventListener('keydown', event => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); node.click() }
      })
      node.addEventListener('click', () => {
        _partition = node.dataset.partition
        _gresType = node.dataset.gresType || null
        _paintAlpine()
        // A different node is a different request — re-size against it straight away, so
        // the cores/wall time under the table always describe the row that is selected.
        void _resources?.refresh()
        _emit()
      })
    })
    _resources?.render()
  }

  function _rowHtml(c) {
    return gpuChoiceRow(c, c.partition === _partition && c.gresType === _gresType)
  }

  /** Mount the existing cluster login chip on first use — one auth path, not two. */
  function _ensureConnectionChip() {
    // Signing in to a cluster is not part of reading a finished job's settings.
    if (_ro()) return
    if (_conn || !_chipMount) return
    _conn = connect({ mount: _chipMount })
    _clusterState = _conn?.getState?.() || _clusterState
  }

  // ── shell ────────────────────────────────────────────────────────────────
  function _paintCards() {
    mount.querySelectorAll('.wiz-target-card').forEach(card => {
      const on = card.dataset.target === _target
      card.style.borderColor = on ? '#1f6feb' : '#30363d'
      card.style.background = on ? 'rgba(31,111,235,.12)' : '#0d1117'
      const body = _bodies[card.dataset.target]
      if (body) body.hidden = !on
    })
    if (_deltaPanel) _deltaPanel.style.borderColor = _target === 'delta' ? '#1f6feb' : '#30363d'
    _paintHint()
  }

  function _select(target) {
    if (_ro()) return
    if (_target === target) return
    _target = target
    if (target !== 'alpine') { _partition = null; _gresType = null }
    _paintCards()
    if (target === 'local') _loadHardware()
    if (target === 'alpine') {
      _ensureConnectionChip()
      _loadHardware()          // still needed: the speed column is relative to local
      _loadAvailability()
    }
    if (target === 'runpod') _activateRunpod()
    _emit()
  }

  /**
   * Opening the RunPod card.
   *
   * The one-time part (loading the volume list) is deferred to the FIRST selection for the
   * same reason the Alpine login chip is: otherwise every user pays a stock + balance +
   * live-pod round trip for a target they may never choose.
   *
   * The re-price, though, runs on EVERY selection. `refreshSizing` only touches the currently
   * selected target, so a user who picks RunPod, switches to Local, changes the run length and
   * comes back would otherwise be looking at a price for the old run. Force the request even
   * when the plan did not move: provider rates and stock can change while another target is
   * selected.
   */
  function _activateRunpod() {
    if (_ro() || !_runpod) return
    if (!_runpodActivated) {
      _runpodActivated = true
      _runpod.activate()
      return
    }
    void _runpod.refresh({ force: true })
  }

  function render() {
    if (!mount) return
    mount.innerHTML = ''
    mount.appendChild(el('p', {
      text: _ro()
        ? 'Where this job was set up to run. This decided how fast it went and what it '
          + 'cost, and the rest of these settings were sized around it.'
        : 'Where should this job run? This decides how fast it goes and what it costs, '
          + 'so the rest of the wizard is sized around it.',
      attrs: { style: 'font-size:12px;color:#8b949e;margin:0 0 10px' },
    }))

    _comparison?.dispose()
    _comparison = null
    if (!_ro() && getRuntimePreview) {
      const comparisonMount = el('div', { attrs: { style: 'border:1px solid #30363d;border-radius:6px;padding:10px;margin-bottom:12px' } })
      mount.appendChild(comparisonMount)
      _comparison = initRuntimeComparison({ mount: comparisonMount, fetchPreview: getRuntimePreview,
        getShape: _getQuoteShape, getPartition: () => _partition, getGresType: () => _gresType,
        getGpuKey: () => _runpod?.gpuKey?.(),
        onAssumptionsChange: values => {
          _transferRates = values
          if (_target === 'runpod') void _runpod?.refresh()
          if (_target === 'alpine') void _resources?.refresh()
        } })
      void _comparison.refresh()
    }
    for (const t of TARGETS) {
      // A locked view shows the one target this job used — the other two cards would offer
      // a choice about a job that already exists.
      if (_ro() && t.id !== _target) continue
      const card = el('div', {
        className: 'wiz-target-card',
        dataset: { target: t.id },
        attrs: { style: 'border:1px solid #30363d;border-radius:6px;padding:10px;margin-bottom:8px;background:#0d1117' },
      })
      const head = el('div', {
        attrs: { style: 'display:flex;align-items:baseline;gap:8px;cursor:'
          + (_ro() ? 'default' : 'pointer') },
      })
      head.appendChild(el('span', {
        text: t.label,
        attrs: { style: 'font-size:13px;font-weight:600;color:#c9d1d9' },
      }))
      head.appendChild(el('span', {
        text: UNWIRED_TARGETS[t.id] ? 'not wired up yet' : t.blurb,
        attrs: { style: 'font-size:10px;color:#6e7681' },
      }))
      head.addEventListener('click', () => _select(t.id))
      card.appendChild(head)

      const body = el('div', { attrs: { style: 'margin-top:9px' } })
      body.hidden = true
      _bodies[t.id] = body

      if (t.id === 'alpine') {
        const chip = el('div', { attrs: { style: 'margin-bottom:8px' } })
        body.appendChild(chip)
        const refreshButton = el('button', {
          id: 'wiz-target-alpine-refresh', text: 'Re-check GPU availability',
          attrs: { type: 'button' },
        })
        refreshButton.addEventListener('click', () => _loadAvailability({ force: true }))
        body.appendChild(refreshButton)
        body.appendChild(el('div', {
          id: 'wiz-target-alpine-context',
          attrs: { style: 'font-size:10px;color:#8b949e;margin:6px 0;line-height:1.5' },
        }))
        body.appendChild(el('div', {
          id: 'wiz-target-alpine-scheduler-warning',
          attrs: { style: 'margin-bottom:8px', hidden: true },
        }))
        body.appendChild(el('div', {
          html: gpuChoiceHeader()
              + '<div id="wiz-target-alpine-rows"></div>',
        }))
        // Cores, wall time, memory, GPUs and QoS for the selected node — sized from this
        // design. They used to be asked for by a popup after the job was already built.
        const resMount = el('div', { id: 'wiz-target-resources' })
        body.appendChild(resMount)
        _resources = initWizardResources({
          mount: resMount,
          getSlurmPreview,
          getPartition: () => _partition,
          getGresType: () => _gresType,
          getTotalNs,
          getPreparation,
          getPlanShape: _getQuoteShape,
          onChange: _emit,
          readOnly,
          // What the job actually asked for and got, so the locked block shows the run's
          // own numbers instead of re-sizing today's design.
          getRecorded: () => _recorded,
        })
        // The chip is mounted LAZILY on first Alpine selection (see _select).  Mounting
        // it here would give every user a second /api/cluster/status poller alongside
        // the Clusters card's, for a target they may never choose.
        _chipMount = chip
      } else if (t.id === 'runpod') {
        // Everything about renting a GPU: setup + pre-flight, the live card table with what
        // this whole plan costs on each, storage against the network volume, and the spend
        // cap. Nothing fetches until the card is actually selected (see _select).
        const rpMount = el('div', { id: 'wiz-target-runpod' })
        body.appendChild(rpMount)
        _runpod = initWizardRunpod({
          mount: rpMount,
          getJobPreview,
          getVolumes,
          setVolume,
          getPlanShape: _getQuoteShape,
          onChange: _emit,
          readOnly,
          getRecorded: () => _recordedRunpod,
        })
        if (!_ro()) {
          body.appendChild(el('div', {
            html: '<div style="font-size:11px;color:#8b949e;margin:12px 0 4px">'
              + 'Final download location</div><div id="wiz-runpod-rundir"></div>'
              + '<div style="font-size:10px;color:#6e7681;margin-top:6px;line-height:1.5">'
              + 'Finished trajectories and checkpoints download here. If unchanged, RunPod '
              + 'jobs use NADOC’s <code>workspace/md_jobs</code> folder.</div>',
          }))
          const dirMount = body.querySelector('#wiz-runpod-rundir')
          const btn = mountDirectoryButton(dirMount, { api: fsApi })
          if (!btn && dirMount) dirMount.textContent = runDirLabel(getRunDir())
        }
      }
      card.appendChild(body)
      mount.appendChild(card)
    }

    _deltaSelection = _deltaPanel?.getSelection() || _deltaSelection
    _deltaPanel?.dispose()
    _deltaPanel = null
    if (_ro() && _target === 'delta') {
      const r = _recorded?.resources || _recorded?.requested || {}
      mount.appendChild(el('div', { text: `Delta · ${_partition || 'GPU not recorded'} · ${r.account || ''} · ${r.walltime || 'Wall time not recorded'}` }))
    }
    if (!_ro()) {
      _deltaPanel = renderDeltaSetup({ connect, initialSelection: _target === 'delta' ? _deltaSelection : null, onChange: selection => {
        _deltaSelection = selection
        if (!selection && _target !== 'delta') return
        _target = 'delta'
        _partition = selection?.partition || null
        _gresType = null
        _paintCards()
        _emit()
      } })
      mount.appendChild(_deltaPanel)
    }
    mount.appendChild(el('div', {
      id: 'wiz-target-hint',
      attrs: { style: 'font-size:11px;margin-top:4px;min-height:16px' },
    }))

    _paintCards()
    _paintLocal()
    _paintAlpine()
    _runpod?.render()
    // Every one of these reads the live world; each no-ops in read-only.
    if (_target === 'local' || _target === 'alpine') _loadHardware()
    if (_target === 'alpine') { _ensureConnectionChip(); _loadAvailability() }
    if (_target === 'runpod') _activateRunpod()
  }

  // The login chip broadcasts this; availability becomes readable the moment a
  // session exists, so refresh rather than making the user click again.
  const _onClusterState = e => {
    if (_ro()) return
    const next = e?.detail?.state || 'disconnected'
    const became = next === 'connected' && _clusterState !== 'connected'
    _clusterState = next
    if (became && _target === 'alpine') _loadAvailability()
    _paintCards()
    _paintAlpine()
    _emit()
  }
  window.addEventListener('nadoc:cluster-state-change', _onClusterState)

  /** Set the answer directly, without the live probes `_select` fires. Used to load a
   *  recorded job into the read-only view, and to put the live answer back afterwards —
   *  the step and the wizard hold this choice separately, so leaving it out of step would
   *  show one target while the payload carried another. */
  function setChoice({ target = 'local', partition = null, gresType = null, resources = null } = {}) {
    _target = target
    _partition = partition
    _gresType = gresType
    if (target === 'delta' && resources) {
      _deltaPanel?.dispose(); _deltaPanel = null
      _deltaSelection = { ...resources, partition }
    }
  }

  return {
    render,
    setChoice,
    /** Load an existing job's recorded answer for the read-only view. */
    showRecorded({
      target = 'local', partition = null, gresType = null, resources = null,
      requested = null, runpod = null,
    } = {}) {
      _deltaPanel?.dispose()
      _deltaPanel = null
      const recordedGres = gresType || resources?.gres_type || requested?.gres_type || null
      setChoice({ target, partition, gresType: recordedGres })
      _recorded = { resources, requested }
      _deltaSelection = target === 'delta' ? { partition, ...(resources || {}), ...(requested || {}) } : null
      // What this job was set up to rent — never re-priced. See _paintRecorded there.
      _recordedRunpod = runpod
      _resources?.reset?.()
    },
    get target() { return _target },
    get partition() { return _partition },
    get gresType() { return _gresType },
    get hardware() { return _hw },
    isReady: () => readiness().ready,
    readiness,
    payloadFields: () => targetPayloadFields(_target, {
      partition: _partition,
      gresType: _gresType,
      resources: _target === 'delta' ? (() => { const selection = _deltaPanel?.getSelection(); return selection ? { account: selection.account, walltime: selection.walltime, gpus: 1 } : null })() : _resources?.overrides?.() || null,
      runpodGpuKey: _runpod?.gpuKey?.() || null,
      runpodEstimatedCostUsd: _runpod?.estimatedCostUsd?.() ?? null,
      runpodQuotedRateUsdPerHour: _runpod?.quotedRateUsdPerHour?.() ?? null,
      runpodBudgetUsd: _runpod?.budgetUsd?.() ?? null,
      runpodVolumeId: _runpod?.volumeId?.() || null,
    }),
    refreshAvailability: () => _loadAvailability({ force: true }),
    /** Re-size the request for the CURRENT target — the wizard calls this whenever the plan
     *  changes, which is what makes the estimates follow the later tabs. Each block's own
     *  cache key makes this a no-op unless something that moves a number actually moved. */
    refreshSizing: () => {
      if (!_ro() && _target === 'local') void _localVram?.refresh()
      if (!_ro()) void _comparison?.refresh()
      if (_target === 'alpine') void _resources?.refresh()
      if (_target === 'runpod') void _runpod?.refresh()
    },
    dispose() {
      _localVram?.dispose()
      window.removeEventListener('nadoc:cluster-state-change', _onClusterState)
      _comparison?.dispose()
      _conn?.dispose?.()
      _deltaPanel?.dispose()
    },
  }
}
