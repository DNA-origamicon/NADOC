/** Native Join controls use the shared non-modal CAD tool popup. */
import './cluster_join_panel.css'
import { joinDepthLimit, phaseDepthLimit, updateJoinHelp } from './join_solve_display.js'
import { updateJoinCompatibility } from './join_compatibility_display.js'
import { createEndSideOptions } from './join_end_side_options.js'
import { createToolPopup } from './tool_popup.js'

export function createClusterJoinPanel({ onApply, onReset, onCancel, onParameters, onRefresh, onClearSelection, onFreeMovement, onMovementMode, onSelectField, onMethod, onCornerSelection, onFacePick, onFaceStage, helixLabel = () => '?' } = {}) {
  const panel = document.createElement('div')
  panel.id = 'cluster-join-panel'
  panel.className = 'panel-section'
  panel.style.display = 'none'
  panel.innerHTML = `<h2>Join clusters</h2>
    <div class="def-row"><label for="join-method">Method</label><select id="join-method" data-join-method><option value="standard">Standard</option><option value="end_to_side">End to side</option><option value="phase_join">Phase-Aware Join</option><option value="corner">Experimental Corner Join (existing seams)</option></select></div>
    <fieldset class="tool-section" data-join-corner hidden><legend>Corner interface</legend>
      <div class="def-row"><label for="join-corner-fixed">Fixed cluster</label><select id="join-corner-fixed" data-join-corner-select="first"></select></div>
      <div class="def-row"><label for="join-corner-moving">Moving cluster</label><select id="join-corner-moving" data-join-corner-select="second"></select></div>
      <div class="def-row" data-join-t-depth hidden><label for="join-corner-depth">Corner depth</label><input id="join-corner-depth" name="corner_depth" type="number" min="1" max="32" step="1" value="1"><span class="unit">layers</span></div>
      <p class="tool-help" data-join-t-help hidden>Square-lattice rectangular beams with matching face rows. Fixed is the crossbar; Moving is the stem. End to side uses the selected beam angle. Depth pairs bottom crossbar layers with outer stem layers, moving inward. The stem slides along its axis. Local nicks and rerouting connect the remaining layers; routing elsewhere is preserved. Preview checks final atoms.</p>
      <div class="def-row" data-join-legacy><label for="join-corner-outward">Outward shift</label><input id="join-corner-outward" name="outward_nm" type="number" min="0" max="1" step="0.05" value="0.2"><span class="unit">nm</span></div>
      <div class="def-row" data-join-legacy><label><input id="join-corner-caps" name="preserve_scaffold_caps" type="checkbox"> Preserve scaffold caps at staple-only attachments</label></div>
      <p class="tool-help" data-join-legacy>Refine an existing routed 90° interface. Retains staple attachment choices and crossovers, trims duplex tips, minimizes inserts, and restores one scaffold. Supports either terminal end. Reassigns M13mp18 scaffold and complementary staples. Preview checks final atoms; this can take a minute.</p>
    </fieldset>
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
    <fieldset class="tool-section" data-join-standard-method><legend>Joining method</legend>
      <div class="def-row"><label for="join-bridge-method">Method</label><select id="join-bridge-method" name="method"><option value="corner">End-to-end · Corner-style</option><option value="flexible">Flexible bridges</option><option value="end_to_end">Paired flexible ends</option></select></div>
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
  const cornerGroup = panel.querySelector('[data-join-corner]')
  const depthRow = panel.querySelector('[data-join-t-depth]')
  cornerGroup.before(endSide.root)
  const depthHelp = panel.querySelector('[data-join-t-help]')
  const popup = createToolPopup({ panel, title: 'Join clusters', onClose: onCancel, panelDisplay: 'flex' })
  const footer = panel.lastElementChild
  footer.classList.add('join-panel-footer')
  const body = document.createElement('div'); body.className = 'join-panel-body'
  for (const child of [...panel.children]) if (child !== footer) body.append(child)
  panel.prepend(body)
  panel.querySelector('[data-join-method]').addEventListener('change', event => onMethod?.(event.target.value))
  for (const select of panel.querySelectorAll('[data-join-corner-select]')) select.addEventListener('change', () => onCornerSelection?.(select.dataset.joinCornerSelect, select.value))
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
    const params = Object.fromEntries([...panel.querySelectorAll('input[name], select[name]')].map(field => [field.name, field.name === 'method' ? field.value : field.type === 'checkbox' ? field.checked : field.value === '' ? NaN : Number(field.value)]))
    onParameters?.(params)
  })
  panel.addEventListener('keydown', event => { if (event.key !== 'Escape') event.stopPropagation() })
  return {
    panel, root: popup.root,
    show: () => popup.show(), hide: () => popup.hide(),
    render({ phaseDrag = false, phaseJoinAvailable = false, compatibility = null, arrangementSearch = {}, arrangements = [], faceCatalog = [], faceStage = 'side-cluster', method = 'standard', cornerClusters = [], first, second, clusters = [], loading = false, applying = false, previewLoading = false, needsResync = false, status = '', canApply = false, preview = null, params, freeMovement = false, movementMode = 'translate', selectionTarget = 'second', hintCount = 0 }) {
      const option = panel.querySelector('option[value="phase_join"]')
      option.hidden = option.disabled = !phaseJoinAvailable
      const endToSide = method === 'end_to_side'
      const phase = endToSide && params?.phaseAware
      panel.classList.toggle('join-end-mode', endToSide)
      panel.classList.toggle('join-phase-mode', !!phase)
      // Keep a single depth input and its event handlers across methods.
      const depthParent = endToSide ? endSide.root.querySelector('.join-interface-options') : cornerGroup
      if (depthRow.parentElement !== depthParent) {
        const next = depthParent.querySelector(endToSide ? '.join-angle' : '[data-join-legacy]')
        next.before(depthRow, depthHelp)
      }
      endSide.render({ arrangementSearch, arrangements, faceCatalog, faceStage, method, first, second, params, applying, loading, needsResync })
      const limit = phase ? phaseDepthLimit(faceCatalog, first, second, params) : joinDepthLimit(faceCatalog, first, second, params?.quarter_turns, params?.rotation_deg)
      const depth = panel.querySelector('#join-corner-depth')
      const step = method === 'end_to_side' ? (faceCatalog.find(c=>c.cluster_id===first?.cluster_id) ?? faceCatalog[0])?.depth_step ?? 1 : 1
      depth.min = depth.step = String(step)
      depth.max = String(limit ?? (phase ? 4 : 32))
      depthHelp.textContent = phase ? 'Depth applies to both flanks. Unpaired inner layers form the purple residual interface. Rotate the stem to change the available depth.' : step === .5 ? 'Each 0.5 layer adds one helix-center plane on each side of the end beam. Depth 1 combines two staggered planes. The bound is recalculated for the selected faces and rotation; width and routing checks can reject smaller depths. Unjoined helices receive short routed connections.' : 'Square-lattice rectangular beams with matching face rows. Depth pairs bottom crossbar layers with outer stem layers, moving inward. The maximum is determined by the selected faces and rotation. Local nicks and short connections route the remaining layers; preview checks final atoms.'
      const corner = ['corner', 'corner_t', 'end_to_side'].includes(method)
      const t = ['corner_t', 'end_to_side'].includes(method)
      panel.querySelector('[data-join-t-depth]').hidden = !t
      panel.querySelector('[data-join-t-help]').hidden = method !== 'corner_t'
      for (const select of panel.querySelectorAll('[data-join-corner-select]')) select.closest('.def-row').hidden = method === 'end_to_side'
      panel.querySelector('[data-join-corner] legend').textContent = t ? 'Corner routing' : 'Corner interface'
      for (const row of panel.querySelectorAll('[data-join-legacy]')) row.hidden = t
      panel.querySelector('#join-corner-caps').checked = Boolean(params?.preserve_scaffold_caps)
      panel.querySelector('[data-join-method]').value = phase ? 'phase_join' : method
      panel.querySelector('[data-join-method]').disabled = applying || loading || needsResync
      cornerGroup.hidden = !corner || endToSide
      panel.querySelector('[data-join-standard]').hidden = corner
      for (const select of panel.querySelectorAll('[data-join-corner-select]')) {
        const which = select.dataset.joinCornerSelect
        const current = which === 'first' ? first : second
        const other = which === 'first' ? second : first
        select.replaceChildren(new Option('Choose cluster…', ''), ...cornerClusters.map(c => {
          const option = new Option(c.name || c.id, c.id); option.disabled = c.id === other?.cluster_id; return option
        }))
        select.value = current?.cluster_id ?? ''; select.disabled = applying || loading || needsResync
      }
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
      panel.querySelector('[data-join-placement]').hidden = freeMovement || corner
      panel.querySelector('[data-join-manual-hint]').hidden = freeMovement
      for (const button of panel.querySelectorAll('[data-join-mode]')) {
        button.setAttribute('aria-pressed', String(button.dataset.joinMode === movementMode)); button.disabled = applying || !second
      }
      panel.querySelector('[data-join-status]').textContent = status
      const joinMethod = panel.querySelector('[name=method]')
      joinMethod.value = params?.method ?? 'corner'
      joinMethod.disabled = applying
      panel.querySelector('[data-join-terminal-options]').hidden = joinMethod.value === 'flexible'
      panel.querySelector('[data-join-standard-method]').hidden = corner
      panel.querySelector('[data-join-bridge-lengths]').hidden = phase || (corner && !t)
      panel.querySelector('#join-min-bridge').closest('.def-row').hidden = t
      panel.querySelector('#join-max-bridge').max = t ? '16' : '64'
      panel.querySelector('[data-join-bridge-lengths] .tool-help').hidden = t
      const adjustments = panel.querySelector('[data-join-adjustments]')
      adjustments.hidden = !preview?.valid || !preview?.terminal_adjustments?.length
      adjustments.replaceChildren(...(preview?.valid ? preview.terminal_adjustments ?? [] : []).map(change => {
        const item = document.createElement('li')
        item.textContent = `Helix ${helixLabel(change.helix_id)}: bp ${change.old_bp} → ${change.new_bp} · ${change.delta_bp > 0 ? 'extend' : change.delta_bp < 0 ? 'trim' : 'unchanged'} ${Math.abs(change.delta_bp)} bp`
        return item
      }))
      panel.querySelector('[data-join-apply]').disabled = !canApply || applying || previewLoading || loading
      panel.querySelector('[data-join-apply]').textContent = applying ? 'Joining…' : 'Apply join'
      panel.querySelector('[data-join-reset]').disabled = applying || (!first && !second)
      panel.querySelector('[data-join-cancel]').disabled = applying
      panel.querySelector('[data-join-refresh]').disabled = applying || loading
      panel.querySelector('[data-join-refresh]').textContent = needsResync ? 'Refresh design' : 'Refresh sites'
      for (const input of panel.querySelectorAll('input[name]')) {
        input.disabled = applying
        if (params && document.activeElement !== input && Number.isFinite(params[input.name])) input.value = String(params[input.name])
      }
      panel.querySelector('[data-join-report]').textContent = preview?.valid
        ? `${freeMovement ? `${preview.connection_count ?? 1} connections · ` : ''}${preview.scaffold_count_before} → ${preview.scaffold_count_after} scaffold paths · ${preview.bridges?.length ?? 0} directed bridges${Number.isFinite(preview.added_connector_nt) ? ` · +${preview.added_connector_nt} connector nt` : ''}${preview.warnings?.length ? ` · ${preview.warnings.join(' · ')}` : ''}` : freeMovement && hintCount ? `${hintCount} proximity hints · ${previewLoading ? 'checking routing and clearance' : 'no checked connections'}` : ''
      if (t && preview?.cuts) {
        adjustments.hidden = false
        adjustments.replaceChildren(...preview.cuts.map(cut => {
          const item = document.createElement('li')
          item.textContent = `Corner: Helix ${helixLabel(cut.host_helix_id)} bp ${cut.host_bp} ↔ Helix ${helixLabel(cut.shaft_helix_id)} bp ${cut.shaft_bp}`
          return item
        }))
      }
      if (t && preview?.valid) panel.querySelector('[data-join-report]').textContent += ` · ${preview.reinforcement_crossovers ?? 0} local lattice crossovers · ${preview.routing_edits?.removed_nucleotides ?? 0} trimmed nt.${method === 'end_to_side' ? '' : ' Pink overlays mark removed material.'}`
      if (corner) {
        panel.querySelector('[data-join-step]').textContent = 'Select the crossbar as Fixed and shaft as Moving; review the checked Corner preview.'
        if (preview?.geometry) panel.querySelector('[data-join-report]').textContent += ` · ${preview.geometry.join_clashes} join clashes · ${preview.geometry.ring_piercings} ring piercings · max seam bond ${preview.geometry.max_seam_bond_nm.toFixed(3)} nm`
      }
      if (phase) {
        panel.querySelector('[data-join-report]').textContent = preview?.valid
          ? `${(preview.cuts?.length ?? 0) / 2} lanes per side · ${preview.roll_deg}° stem roll · ${preview.residual_staples ?? 0} straight-interface staples · ${preview.stem_returns ?? 0} stem returns.`
          : 'Two unassigned square bundles, with adjacent ligation off. Rotate the stem in 90° steps or use Auto.'
      }
      panel.querySelector('[data-join-cut-details]').hidden = adjustments.hidden
      if (method === 'end_to_side') panel.querySelector('[data-join-step]').hidden = true
      else panel.querySelector('[data-join-step]').hidden = false
      updateJoinHelp(panel, {loading, applying, previewLoading, arrangementSearch, preview, status})
      if (endToSide) {
        const help = panel.querySelector('[data-join-help]')
        panel.querySelector('[data-join-method]').after(help)
      } else panel.querySelector('[data-join-status]').before(panel.querySelector('[data-join-help]'))
      if (phase) {
        const message = panel.querySelector('[data-join-status]')
        message.hidden = loading || applying || previewLoading || compatibility?.state === 'incompatible'
        if (!first) message.textContent = 'Choose two unassigned bundles on the same lattice with adjacent ligation off.'
        if (preview?.valid) {
          message.replaceChildren()
          if (preview.stem_returns) {
            const key = document.createElement('span')
            key.className = 'join-residual-key'
            key.textContent = 'Residual interface'
            message.append(key, ` · ${preview.residual_staples} staples · ${preview.stem_returns} returns`, document.createElement('br'),
              'Finish with Seamed AutoScaffold. ')
          }
          message.append(`Stem roll ${preview.roll_deg}° · Check contacts after Apply.`)
        }
        if (previewLoading) panel.querySelector('[data-join-progress] label').textContent = phaseDrag ? 'Previewing both corners…' : 'Refining both corners…'
      }
      updateJoinCompatibility(panel, {method, faceStage, compatibility, helixLabel})
      const excluded = clusters.filter(cluster => !cluster.eligible)
      const details = panel.querySelector('[data-join-details]')
      details.hidden = corner || !excluded.length
      details.querySelector('ul').replaceChildren(...excluded.map(cluster => {
        const item = document.createElement('li'); item.textContent = `${cluster.name || cluster.cluster_id}: ${cluster.reason || 'No valid attachment sites.'}`; return item
      }))
    },
    dispose: () => popup.dispose(),
  }
}
