/** Native Join controls use the shared non-modal CAD tool popup. */
import './cluster_join_panel.css'
import { phaseDepthLimit, updateJoinHelp } from './join_solve_display.js'
import { updateJoinCompatibility } from './join_compatibility_display.js'
import { createEndSideOptions } from './join_end_side_options.js'
import { createToolPopup } from './tool_popup.js'

export function createClusterJoinPanel({ onApply, onReset, onCancel, onParameters, onRefresh, onClearSelection, onFreeMovement, onMovementMode, onSelectField, onMethod, onFacePick, onFaceStage, helixLabel = () => '?' } = {}) {
  const panel = document.createElement('div')
  panel.id = 'cluster-join-panel'
  panel.className = 'panel-section'
  panel.style.display = 'none'
  panel.innerHTML = `<h2>Join clusters</h2>
    <div class="def-row"><label for="join-method">Method</label><select id="join-method" data-join-method><option value="phase_join">Phase-Aware Join</option><option value="standard">Attachment-Site Join</option></select></div>
    <div class="def-row" data-join-t-depth><label for="join-corner-depth">Corner depth</label><input id="join-corner-depth" name="corner_depth" type="number" min="0" max="32" step="1" value="1"><span class="unit">layers</span></div>
    <p class="tool-help" data-join-t-help hidden></p>
    <p class="tool-picking-hint" data-join-step>Choose a fixed attachment point.</p>
    <fieldset class="tool-section" data-join-standard><legend>Selection</legend>
      <div class="def-row join-selection-row"><label for="join-fixed-selection">Fixed</label><input id="join-fixed-selection" data-join-fixed aria-label="Fixed attachment" readonly value="Not selected"><button class="def-btn" type="button" data-join-clear="first" aria-label="Clear fixed attachment">Clear</button></div>
      <div class="def-row join-selection-row"><label for="join-moving-selection">Moving</label><input id="join-moving-selection" data-join-moving aria-label="Moving attachment" readonly value="Not selected"><button class="def-btn" type="button" data-join-clear="second" aria-label="Clear moving attachment">Clear</button></div>
      <button class="def-btn" type="button" data-join-free aria-pressed="false">Free movement</button>
      <div data-join-movement hidden>
        <div class="def-btn-row"><button class="def-btn" type="button" data-join-mode="translate" aria-pressed="true">Translate</button><button class="def-btn" type="button" data-join-mode="rotate" aria-pressed="false">Rotate</button></div>
        <div class="def-row"><label for="join-reach">Connection reach</label><input id="join-reach" name="reach_nm" type="number" min="0.3" max="10" step="0.1" value="3"><span class="unit">nm</span></div>
        <p class="tool-help">Select a moving cluster, then drag the gizmo. Tab switches translate/rotate. Dashed lines are proximity hints; colored bridges are checked connections. Your exact pose is preserved.</p>
      </div>
      <p class="tool-help" data-join-manual-hint>Hover near a cluster to reveal its scaffold side and end sites. The second cluster moves as a whole.</p>
    </fieldset>
    <fieldset class="tool-section" data-join-placement><legend>Placement</legend>
      <div class="def-row"><label for="cluster-join-gap">Gap</label><input id="cluster-join-gap" name="gap_nm" aria-label="Join gap (nm)" type="number" min="0.3" max="10" step="0.1" value="0.8"><span class="unit">nm</span></div>
      <div class="def-row"><label for="cluster-join-roll">Roll</label><input id="cluster-join-roll" name="roll_deg" aria-label="Join roll (degrees)" type="number" min="-180" max="180" step="1" value="0"><span class="unit">°</span></div>
      <div class="def-row"><label for="cluster-join-tilt">Tilt</label><input id="cluster-join-tilt" name="tilt_deg" aria-label="Join tilt (degrees)" type="number" min="-60" max="60" step="1" value="0"><span class="unit">°</span></div>
      <p class="tool-help">Roll and tilt adjust the moving cluster relative to the selected attachment normals.</p>
    </fieldset>
    <fieldset class="tool-section" data-join-standard-method><legend>Bridge settings</legend>
      <div class="def-row"><label for="join-bridge-method">Bridge type</label><select id="join-bridge-method" name="method"><option value="corner">End-to-end · Corner-style</option><option value="flexible">Flexible bridges</option><option value="end_to_end">Paired flexible ends</option></select></div>
      <div data-join-terminal-options hidden>
        <div class="def-row"><label for="join-max-trim">Maximum trim</label><input id="join-max-trim" name="max_trim_bp" type="number" min="0" max="32" step="1" value="8"><span class="unit">bp / end</span></div>
        <div class="def-row"><label for="join-max-extend">Maximum extension</label><input id="join-max-extend" name="max_extend_bp" type="number" min="0" max="32" step="1" value="8"><span class="unit">bp / end</span></div>
        <p class="tool-help">Adjust open duplex termini and reconnect scaffold and staple ends. Keeps your requested pose. Stops before internal junctions and available helix limits. Zero locks that adjustment direction.</p>
      </div>
    </fieldset>
    <fieldset class="tool-section" data-join-bridge-lengths><legend>Unpaired bases per seam</legend>
      <div class="def-row"><label for="join-min-bridge">Minimum length</label><input id="join-min-bridge" name="min_bridge_nt" type="number" min="0" max="64" step="1" value="0"><span class="unit">nt</span></div>
      <div class="def-row"><label for="join-max-bridge">Maximum length</label><input id="join-max-bridge" name="max_bridge_nt" type="number" min="0" max="64" step="1" value="8"><span class="unit">nt</span></div>
      <p class="tool-help">Corner-style minimizes inserts across the whole face; zero permits direct continuity. Flexible bridges retain their 3-nt minimum.</p>
    </fieldset>
    <p class="tool-help" data-join-status role="status" aria-live="polite"></p>
    <p class="tool-help" data-join-report></p>
    <details data-join-cut-details hidden><summary>Per-helix changes</summary><ul class="tool-scroll-list" data-join-adjustments hidden></ul></details>
    <details data-join-details hidden><summary>Cluster eligibility</summary><ul class="tool-scroll-list"></ul></details>
    <div class="def-btn-row"><button class="def-btn" data-join-refresh type="button">Refresh sites</button><button class="def-btn" data-join-reset type="button">Reset picks</button></div>
    <div class="def-btn-row"><button class="def-btn" data-join-cancel type="button">Cancel</button><button class="def-btn primary" data-join-apply type="button" disabled>Apply join</button></div>`
  const endSide = createEndSideOptions({ onPick: onFacePick, onStage: onFaceStage, onParameters })
  const depthRow = panel.querySelector('[data-join-t-depth]')
  const depthHelp = panel.querySelector('[data-join-t-help]')
  depthRow.before(endSide.root)
  endSide.root.querySelector('.join-angle').before(depthRow, depthHelp)
  const popup = createToolPopup({ panel, title: 'Join clusters', onClose: onCancel, panelDisplay: 'flex' })
  const footer = panel.lastElementChild
  footer.classList.add('join-panel-footer')
  const body = document.createElement('div'); body.className = 'join-panel-body'
  for (const child of [...panel.children]) if (child !== footer) body.append(child)
  panel.prepend(body)
  panel.querySelector('[data-join-method]').addEventListener('change', event => onMethod?.(event.target.value))
  panel.querySelector('[data-join-apply]').addEventListener('click', () => onApply?.())
  panel.querySelector('[data-join-reset]').addEventListener('click', () => onReset?.())
  panel.querySelector('[data-join-cancel]').addEventListener('click', () => onCancel?.())
  panel.querySelector('[data-join-refresh]').addEventListener('click', () => onRefresh?.())
  panel.querySelector('[data-join-free]').addEventListener('click', () => onFreeMovement?.())
  for (const button of panel.querySelectorAll('[data-join-mode]')) button.addEventListener('click', () => onMovementMode?.(button.dataset.joinMode))
  panel.querySelector('[data-join-fixed]').addEventListener('click', () => onSelectField?.('first'))
  panel.querySelector('[data-join-moving]').addEventListener('click', () => onSelectField?.('second'))
  for (const [selector, which] of [['[data-join-fixed]', 'first'], ['[data-join-moving]', 'second']]) panel.querySelector(selector).addEventListener('keydown', event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelectField?.(which) } })
  for (const button of panel.querySelectorAll('[data-join-clear]')) button.addEventListener('click', () => onClearSelection?.(button.dataset.joinClear))
  for (const input of panel.querySelectorAll('input[name], select[name]')) input.addEventListener(input.tagName === 'SELECT' ? 'change' : 'input', () => {
    onParameters?.({ [input.name]: input.tagName === 'SELECT' ? input.value : input.valueAsNumber })
  })
  panel.addEventListener('keydown', event => { if (event.key !== 'Escape') event.stopPropagation() })
  return {
    panel, root: popup.root,
    show: () => popup.show(), hide: () => popup.hide(),
    render({ phaseDrag = false, editing = false, phaseJoinAvailable = true, compatibility = null, faceCatalog = [], faceStage = 'side-cluster', method = 'phase_join', first, second, clusters = [], loading = false, applying = false, previewLoading = false, needsResync = false, status = '', canApply = false, preview = null, params = {}, freeMovement = false, movementMode = 'translate', selectionTarget = 'second', hintCount = 0 }) {
      const option = panel.querySelector('option[value="phase_join"]')
      option.disabled = !phaseJoinAvailable
      const phase = method === 'phase_join'
      popup.setTitle(editing ? 'Edit Join' : 'Join clusters')
      panel.classList.toggle('join-end-mode', phase)
      panel.classList.toggle('join-phase-mode', phase)
      endSide.render({ faceCatalog, faceStage, method, first, second, params, applying, loading, needsResync })
      const limit = phase ? phaseDepthLimit(faceCatalog, first, second, params) : null
      const depth = panel.querySelector('#join-corner-depth')
      const step = (faceCatalog.find(c => c.cluster_id === first?.cluster_id) ?? faceCatalog[0])?.depth_step ?? 1
      depth.step = String(step)
      depth.min = step === 1 ? '0' : depth.step
      depth.max = String(limit ?? 4)
      depthHelp.textContent = (step === .5 ? 'Each 0.5 layer adds a honeycomb plane. ' : 'Square-lattice depth uses whole layers. ') +
        'Depth applies to both flanks. Unpaired inner layers form the purple residual interface. Rotate the stem to change the available depth.'
      if (phase && faceCatalog.find(c => c.cluster_id === first?.cluster_id)?.phase_surface)
        depthHelp.textContent = 'Use half the rail thickness along the tangent. Each layer fits at its own bp station.'
      if (step === 1) depthHelp.textContent += ' Set 0 for residual staples and scaffold splices without corners.'
      panel.querySelector('[data-join-method]').value = method
      panel.querySelector('[data-join-method]').disabled = editing || applying || loading || needsResync
      panel.querySelector('[data-join-standard]').hidden = phase
      const label = site => {
        if (!site) return 'not selected'
        const name = clusters.find(cluster => cluster.cluster_id === site.cluster_id)?.name || site.cluster_id
        if (!site.kind) return name
        return `${name} · ${site.kind} · ${site.from?.helix_id ? `Helix ${helixLabel(site.from.helix_id)}` : ''}${site.from?.bp_index != null ? ` / bp ${site.from.bp_index}` : ''}`
      }
      panel.querySelector('[data-join-fixed]').value = freeMovement && !first ? 'Any nearby cluster' : label(first)
      panel.querySelector('[data-join-moving]').value = label(second)
      for (const input of panel.querySelectorAll('input[readonly]')) { input.title = input.value; input.disabled = applying }
      panel.querySelector('[data-join-clear=first]').disabled = applying || !first
      panel.querySelector('[data-join-clear=second]').disabled = applying || !second
      panel.querySelector('[data-join-step]').textContent = applying ? 'Joining the selected clusters…' : !first ? '1 · Choose the fixed attachment point.' : !second ? '2 · Choose a point on the moving cluster.' : '3 · Review the pose and scaffold bridges, then Apply join.'
      if (freeMovement) panel.querySelector('[data-join-step]').textContent = applying ? 'Joining the previewed connections…' : !second || selectionTarget === 'first' ? `Choose the ${selectionTarget === 'first' ? 'fixed' : 'moving'} cluster.` : 'Move or rotate the cyan cluster to find connections.'
      panel.querySelector('[data-join-free]').setAttribute('aria-pressed', String(freeMovement))
      panel.querySelector('[data-join-free]').disabled = applying || loading || needsResync
      panel.querySelector('[data-join-movement]').hidden = !freeMovement
      panel.querySelector('[data-join-placement]').hidden = freeMovement || phase
      panel.querySelector('[data-join-manual-hint]').hidden = freeMovement
      for (const button of panel.querySelectorAll('[data-join-mode]')) {
        button.setAttribute('aria-pressed', String(button.dataset.joinMode === movementMode)); button.disabled = applying || !second
      }
      panel.querySelector('[data-join-status]').textContent = status
      const joinMethod = panel.querySelector('[name=method]')
      joinMethod.value = params?.method ?? 'corner'
      joinMethod.disabled = applying || loading || needsResync
      panel.querySelector('[data-join-terminal-options]').hidden = joinMethod.value === 'flexible'
      panel.querySelector('[data-join-standard-method]').hidden = phase
      panel.querySelector('[data-join-bridge-lengths]').hidden = phase
      const adjustments = panel.querySelector('[data-join-adjustments]')
      adjustments.hidden = !preview?.valid || !preview?.terminal_adjustments?.length
      adjustments.replaceChildren(...(preview?.valid ? preview.terminal_adjustments ?? [] : []).map(change => {
        const item = document.createElement('li')
        item.textContent = `Helix ${helixLabel(change.helix_id)}: bp ${change.old_bp} → ${change.new_bp} · ${change.delta_bp > 0 ? 'extend' : change.delta_bp < 0 ? 'trim' : 'unchanged'} ${Math.abs(change.delta_bp)} bp`
        return item
      }))
      panel.querySelector('[data-join-apply]').disabled = !canApply || applying || previewLoading || loading
      panel.querySelector('[data-join-apply]').textContent = applying ? 'Joining…' : editing ? 'Update join' : 'Apply join'
      panel.querySelector('[data-join-reset]').disabled = applying || (!first && !second)
      panel.querySelector('[data-join-cancel]').disabled = applying
      panel.querySelector('[data-join-refresh]').disabled = applying || loading
      panel.querySelector('[data-join-refresh]').textContent = needsResync ? 'Refresh design' : 'Refresh sites'
      for (const input of panel.querySelectorAll('input[name]')) {
        input.disabled = applying || loading || needsResync
        if (params && document.activeElement !== input && Number.isFinite(params[input.name])) input.value = String(params[input.name])
      }
      panel.querySelector('[data-join-report]').textContent = preview?.valid
        ? `${freeMovement ? `${preview.connection_count ?? 1} connections · ` : ''}${preview.scaffold_count_before} → ${preview.scaffold_count_after} scaffold paths · ${preview.bridges?.length ?? 0} directed bridges${Number.isFinite(preview.added_connector_nt) ? ` · +${preview.added_connector_nt} connector nt` : ''}${preview.warnings?.length ? ` · ${preview.warnings.join(' · ')}` : ''}` : freeMovement && hintCount ? `${hintCount} proximity hints · ${previewLoading ? 'checking routing and clearance' : 'no checked connections'}` : ''
      if (phase && preview?.corner_depth === 0) {
        adjustments.hidden = false
        adjustments.replaceChildren(...preview.bridges.map(bridge => {
          const item = document.createElement('li')
          const site = end => `${helixLabel(end.helix_id)}[${end.bp_index}]`
          item.textContent = `${bridge.strand_kind} · ${site(bridge.from)} → ${site(bridge.to)} · ${bridge.extra_bases} nt`
          return item
        }))
      } else if (phase && preview?.cuts) {
        adjustments.hidden = false
        adjustments.replaceChildren(...preview.cuts.map(cut => {
          const item = document.createElement('li')
          item.textContent = `Corner: Helix ${helixLabel(cut.host_helix_id)} bp ${cut.host_bp} ↔ Helix ${helixLabel(cut.shaft_helix_id)} bp ${cut.shaft_bp}`
          if (Number.isFinite(cut.angle_deg)) item.textContent += ` · Layer ${cut.layer + 1} · ${(cut.departure_deg ?? Math.min(cut.angle_deg,180-cut.angle_deg)).toFixed(2)}° departure · ${cut.angle_deg.toFixed(2)}° turn · Δκ ${cut.relative_curvature_nm_inv.toFixed(4)} nm⁻¹`
          return item
        }))
      }
      if (phase) {
        panel.querySelector('[data-join-report]').textContent = preview?.corner_depth === 0
          ? `Surface join · ${preview.connection_count} bridges · ${preview.roll_deg}° stem roll`
          : preview?.valid
          ? `${(preview.cuts?.length ?? 0) / 2} lanes per side · ${preview.roll_deg}° stem roll · ${preview.residual_staples ?? 0} straight-interface staples · ${preview.stem_returns ?? 0} stem returns.`
          : 'Two unassigned square or honeycomb bundles, with adjacent ligation off. Rotate the stem in 90° steps or use Auto.'
      }
      panel.querySelector('[data-join-cut-details]').hidden = adjustments.hidden
      panel.querySelector('[data-join-step]').hidden = phase
      updateJoinHelp(panel, {loading, applying, previewLoading, preview, status})
      if (phase) {
        const help = panel.querySelector('[data-join-help]')
        panel.querySelector('[data-join-method]').after(help)
      } else panel.querySelector('[data-join-status]').before(panel.querySelector('[data-join-help]'))
      const message = panel.querySelector('[data-join-status]')
      message.hidden = !status || loading || applying || previewLoading || !!preview?.valid
      if (phase) {
        message.hidden = loading || applying || previewLoading || compatibility?.state === 'incompatible'
        if (!first && !editing) message.textContent = 'Choose two unassigned bundles on the same lattice with adjacent ligation off.'
        if (preview?.valid) {
          message.replaceChildren()
          if (preview.corner_depth === 0) {
            message.append(`${preview.residual_staples} residual staple bridges · ${preview.connection_count - preview.residual_staples} scaffold bridges · Finish with Seamed AutoScaffold. `)
          } else if (preview.stem_returns) {
            const key = document.createElement('span')
            key.className = 'join-residual-key'
            key.textContent = 'Residual interface'
            message.append(key, ` · ${preview.residual_staples} staples · ${preview.stem_returns} returns`, document.createElement('br'),
              'Finish with Seamed AutoScaffold. ')
          }
          message.append(`Stem roll ${preview.roll_deg}° · `)
          if (preview.curved_bonds) {
            const angles = preview.cuts.map(c => c.angle_deg)
            const departures = preview.cuts.map(c => c.departure_deg).filter(Number.isFinite)
            if (departures.length) message.append(`Departures ${Math.min(...departures).toFixed(2)}°–${Math.max(...departures).toFixed(2)}° · `)
            message.append(`Local turns ${Math.min(...angles).toFixed(2)}°–${Math.max(...angles).toFixed(2)}° · ${preview.curved_bonds.count} curved bonds · `)
          }
          if (preview.curved_contacts) message.append(`Review ${preview.curved_contacts} local contact or piercing findings · `)
          if (preview.station_offset_nm) {
            message.append(`Station shift ${preview.station_offset_nm.toFixed(3)} nm · `)
          }
          if (preview.lateral_offset_nm) {
            const offset = preview.lateral_offset_nm
            message.append(`Lateral shift ${offset > 0 ? '+' : ''}${offset.toFixed(3)} nm · `)
          }
          message.append('Check contacts after Apply.')
        }
        if (previewLoading) panel.querySelector('[data-join-progress] label').textContent = params.corner_depth === 0 ? 'Fitting surface bridges…' : phaseDrag ? 'Previewing both corners…' : 'Refining both corners…'
      }
      updateJoinCompatibility(panel, {method, faceStage, compatibility, helixLabel})
      const excluded = clusters.filter(cluster => !cluster.eligible)
      const details = panel.querySelector('[data-join-details]')
      details.hidden = phase || !excluded.length
      details.querySelector('ul').replaceChildren(...excluded.map(cluster => {
        const item = document.createElement('li'); item.textContent = `${cluster.name || cluster.cluster_id}: ${cluster.reason || 'No valid attachment sites.'}`; return item
      }))
    },
    dispose: () => popup.dispose(),
  }
}
