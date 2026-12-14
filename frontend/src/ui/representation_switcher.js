import { editStrandRepresentation } from '../scene/strand_representation.js'
// Unified representation switcher — the core of the View → Representation menu.
//
// Owns the mutually-exclusive representation presets (hull-prism / cylinders /
// beads / full / surface / vdw / ballstick / stick / mrDNA coarse / mrDNA fine), the radio menu state, the View →
// Coloring submenu availability matrix, and the F1…F8 hotkey bindings. Exactly
// one representation is active at a time; switching deactivates the others.
//
// Extracted verbatim from main.js as the switcher-CORE lift of the
// representation-switcher campaign (frontier #2), after #82 (coloring_modes.js
// pure decisions) and #83 (ui/repr_option_sliders.js). The four tuning sliders
// live in repr_option_sliders.js and are driven from `setRepresentation`'s tail
// via the injected `reprOptionSliders` (its `updateForRepr`). The atomistic /
// surface controllers (`applyAtomisticMode` / `applySurfaceMode` / `setCGVisible`)
// and the coloring-mode setter (`setColoringMode`) remain in main.js and are
// injected.

import { supportedColoringSet, nextColoringMode, reprMenuState, coloringFallbackMode, COLORING_LABELS as _COLORING_LABELS } from '../scene/coloring_modes.js'
import { clustersToSegments, domainsToSegments, editOverridesForSegments, editOverridesForProteins } from '../scene/representation_overrides.js'
import { cancelSurfaceComputations } from '../api/surface_progress_request.js'
import { showToast } from './toast.js'
import { showConfirm } from './primitives/confirm.js'
import { simulationRepresentationAllowed } from '../scene/simulation_representations.js'
import { simulationViewActive } from '../scene/vr_simulations.js'
import { registerShortcut } from '../input/shortcuts.js'
import { createAssemblyRepresentationActions } from './assembly_representation_actions.js'
import { geometryLoads } from '../scene/geometry_loads.js'

// All representations are mutually exclusive. Exactly one is active at
// a time; switching to any one deactivates all others.
//
// Preserve the established F1…F8 bindings independently of the visual menu order.
// Surface presets appear together at the bottom of the desktop and VR lists.
//
//  'hull-prism' — per-part grey boxes, aggressive culling (F1, cheapest)
//  'cylinders'  — domain cylinders (LOD 2)            (F2)
//  'beads'      — CG beads only    (LOD 1)            (F3)
//  'full'       — CG beads + slabs (LOD 0)            (F4)
//  'surface'    — molecular surface mesh              (F5)
//  'vdw'        — atomistic VDW space-fill            (F6)
//  'ballstick'  — atomistic ball-and-stick            (F7, heaviest)
//  'stick'      — atomistic bonds without atom balls   (F8)
const _ALL_REPRS = [
  { id: 'menu-view-hull-prism',         repr: 'hull-prism' },
  { id: 'menu-view-detail-cylinders',   repr: 'cylinders' },
  { id: 'menu-view-detail-beads',       repr: 'beads'     },
  { id: 'menu-view-detail-full',        repr: 'full'      },
  { id: 'menu-view-surface',            repr: 'surface', detail: 'coarse' },
  { id: 'menu-view-atomistic-vdw',      repr: 'vdw'       },
  { id: 'menu-view-atomistic-ballstick',repr: 'ballstick' },
  { id: 'menu-view-atomistic-stick',    repr: 'stick'     },
  { id: 'menu-view-mrdna-coarse',       repr: 'mrdna-coarse', external: true },
  { id: 'menu-view-mrdna-fine',         repr: 'mrdna-fine', external: true },
  { id: 'menu-view-oxdna',              repr: 'oxdna', external: true },
  { id: 'menu-view-surface-detail', repr: 'surface', detail: 'chimerax' },
]

// Friendly labels for the F-key shortcut descriptions (command palette / help).
const _REPR_LABELS = {
  'hull-prism': 'Hull Prism',
  cylinders:    'Cylinders',
  beads:        'Beads',
  full:         'Full',
  surface:      'Quick Surface',
  vdw:          'VDW / Space-fill',
  ballstick:    'Ball & Stick',
  stick:        'Stick',
  'mrdna-coarse':'mrDNA Coarse',
  'mrdna-fine': 'mrDNA Fine',
  oxdna:         'oxDNA',
}

// Coloring-mode labels (e.g. for the toast shown when an F-key cycles coloring
// while the menu is closed) come from the single source in coloring_modes.js,
// imported above as _COLORING_LABELS.

/**
 * Initialise the representation switcher: wires the menu click handlers, the
 * F1…F7 hotkeys, and the initial Coloring-menu availability; returns the small
 * API the rest of main.js calls into.
 *
 * @param {object} deps
 * @returns {{setRepresentation, updateReprRadio, syncAssemblyReprMenu}}
 */
export function initRepresentationSwitcher({
  store,
  api,
  atomisticRenderer,
  designRenderer,
  flexibleArcs,
  overhangLinkArcs,
  unfoldView,
  getJointRenderer,
  getSurfaceMode,
  applySurfaceMode,
  getSurfaceDetail = () => 'coarse',
  selectSurfaceDetail = () => {},
  refreshSurfaceRegions = () => {},
  applyAtomisticMode,
  setCGVisible,
  setColoringMode,
  reprOptionSliders,
  updateColoringOptions = () => {},
  getLastDetailLevel,
  setLastDetailLevel,
  setLodMode,
  setCurrentRepr,
  beforeRepresentationChange = () => {},
  simulationDisplay = null,
  applyExternalRepresentation = async () => false,
}) {
  function _updateReprRadio(activeRepr) {
    const activeDetail = activeRepr === 'surface-detail' ? 'chimerax' : getSurfaceDetail()
    if (activeRepr === 'surface-detail') activeRepr = 'surface'
    for (const { id, repr, detail } of _ALL_REPRS) {
      document.getElementById(id)?.classList.toggle('is-checked', repr === activeRepr && (!detail || detail === activeDetail))
    }
    _updateColoringMenuAvailability(activeRepr)
  }

  // Sync the View → Representation menu state with the current assembly's
  // per-part representations.  Three states:
  //   • All parts agree on a single representation → normal radio check
  //     on that representation, no mixed-state dot.
  //   • Parts disagree → no representation is checked AND the green dot
  //     next to "Representation" lights up so the user knows the menu
  //     selection is ambiguous.
  //   • No assembly / no instances → hide the dot and leave the menu
  //     state to design-mode handling.
  function _syncAssemblyReprMenu(assembly) {
    const dotEl = document.getElementById('menu-view-repr-mixed-dot')
    const st = reprMenuState(assembly?.instances ?? [])
    if (st.kind === 'none') {
      if (dotEl) dotEl.style.display = 'none'
      return
    }
    if (st.kind === 'single') {
      if (st.repr === 'surface' || st.repr === 'surface-detail') selectSurfaceDetail(st.repr === 'surface' ? 'coarse' : 'chimerax')
      _updateReprRadio(st.repr)
      if (dotEl) dotEl.style.display = 'none'
    } else {
      // Mixed: clear every is-checked so no representation looks selected.
      for (const { id } of _ALL_REPRS) {
        document.getElementById(id)?.classList.remove('is-checked')
      }
      if (dotEl) dotEl.style.display = ''
    }
  }

  const assemblyRepresentations = createAssemblyRepresentationActions({
    store, api, onDisplay: _syncAssemblyReprMenu,
    onError: () => showToast('Could not save a representation change.', { severity: 'error' }),
  })

  // Cycle to the next coloring mode supported by `repr` (supportedColoringSet +
  // nextColoringMode live in scene/coloring_modes.js). Invoked when an F-key is
  // pressed again while its representation is already active. No-op for reprs
  // with <2 options (Hull Prism has none).
  function _cycleColoringForRepr(repr) {
    const modes = [...supportedColoringSet(repr, store.getState().assemblyActive)]
    const next = nextColoringMode(modes, store.getState().coloringMode || 'strand')
    if (!next) return
    setColoringMode(next)
    showToast(`Coloring: ${_COLORING_LABELS[next] ?? next}`)
  }

  function _updateColoringMenuAvailability(activeRepr) {
    const assemblyActive = store.getState().assemblyActive
    const supported = supportedColoringSet(activeRepr, assemblyActive)
    const map = {
      strand:         'menu-view-coloring-strand',
      base:           'menu-view-coloring-base',
      cluster:        'menu-view-coloring-cluster',
      'overhang-only':'menu-view-coloring-overhang-only',
      cpk:            'menu-view-coloring-cpk',
      source:         'menu-view-coloring-source',
    }
    for (const [mode, id] of Object.entries(map)) {
      const el = document.getElementById(id)
      if (!el) continue
      el.disabled = !supported.has(mode)
    }
    // If the active mode is no longer supported, fall back to an enabled one so
    // the menu's checkmark always reflects an available item.
    const fallback = coloringFallbackMode(
      activeRepr, store.getState().coloringMode || 'strand', assemblyActive)
    if (fallback) setColoringMode(fallback)
    // Mirror the same availability matrix onto the sidebar coloring array (runs
    // after any fallback so its active highlight reflects the final mode).
    updateColoringOptions(activeRepr)
  }

  // The representation _setRepresentation last actually applied. Used by the click
  // handler to skip a no-op re-pick: dispatching 'nadoc:representation-change' is not
  // free — six listeners fan out of it and several do real network work (oxDNA/NAMD
  // heavy-frame reconstruction, the solvent refetch, the NAMD trajectory prebuild).
  // Null until the first apply, so the very first click always goes through.
  let _appliedRepr = null, settledRepr = null, generation = 0, pendingRepr = null
  const geometryOwner={}
  const detailedBlocked = (repr, detail) => store.getState().presentationActive && (repr === 'surface-detail' || repr === 'surface' && detail && detail !== 'coarse')
  const simulationActive = () => simulationDisplay?.active() || simulationViewActive(document)
  function syncSimulation() {
    const active = simulationActive()
    for (const { id, repr, detail } of _ALL_REPRS) {
      const button = document.getElementById(id)
      if (button) button.disabled = (active && !simulationRepresentationAllowed(repr)) || detailedBlocked(repr, detail)
    }
    if (active && _appliedRepr && !simulationRepresentationAllowed(_appliedRepr) && pendingRepr !== "full") void _setRepresentation("full")
  }
  window.addEventListener("nadoc:simulation-display", syncSimulation)
  document.addEventListener("change", syncSimulation)
  const simulationObserver = new MutationObserver(syncSimulation)
  simulationObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-vr-simulation-trajectory"] })
  function syncPresentation() {
    const active = !!store.getState().presentationActive
    const button = document.getElementById('menu-view-surface-detail')
    if (button) { button.disabled = active; button.title = active ? 'Detail Surface is unavailable during presentations. Use Quick Surface.' : '' }
    if (active) {
      cancelSurfaceComputations()
      if (getSurfaceMode() !== 'off' && getSurfaceDetail() !== 'coarse') void _setRepresentation('surface', 'coarse')
    }
  }
  store.subscribe((next, previous) => { if (next.presentationActive !== previous.presentationActive) syncPresentation() })
  syncPresentation(); syncSimulation()

  // Corner draws its own Full scene. Switching the live part to cylinders
  // first also stops independent surface, atomistic and external renderers.
  let previewActive = false
  function beginCylinderPreview(current) {
    const prior = pendingRepr ?? current ?? _appliedRepr ?? 'full'
    const restore = prior === 'surface-detail' || (prior === 'surface' && getSurfaceDetail() === 'chimerax')
      ? 'full' : prior
    const { coloringMode, currentDesign } = store.getState()
    const ready = _setRepresentation('cylinders')
    previewActive = true
    return { ready, async release() {
      previewActive = false
      const state = store.getState()
      if (state.assemblyActive || state.currentDesign?.id !== currentDesign?.id) return
      if (await _setRepresentation(restore) === false) return
      if (coloringMode && store.getState().coloringMode !== coloringMode &&
          supportedColoringSet(restore, false).has(coloringMode)) setColoringMode(coloringMode)
    } }
  }

  async function _setRepresentation(repr, detail) {
    if (previewActive) return false
    if (simulationActive() && !simulationRepresentationAllowed(repr)) return false
    if (detailedBlocked(repr, detail)) { showToast('Detail Surface is unavailable during presentations. Use Quick Surface.', { severity: 'warn' }); return false }
    const ticket = ++generation
    const done=geometryLoads.begin(geometryOwner)
    try {
      settledRepr = null
      pendingRepr = repr
      cancelSurfaceComputations()
      if (repr === 'surface-detail') { repr = 'surface'; detail = 'chimerax' }
      if (repr === 'surface') selectSurfaceDetail(detail ?? 'coarse')
      simulationDisplay?.beforeChange()
      await beforeRepresentationChange(repr)
      if (ticket !== generation) return false
      // ── Deactivate any currently active exclusive mode ────────────────────────
      if (!['vdw', 'ballstick', 'stick'].includes(repr) && atomisticRenderer.getMode() !== 'off') {
        applyAtomisticMode('off')
        store.setState({ atomisticMode: 'off' })
      }
      if (repr !== 'surface' && getSurfaceMode() !== 'off') {
        applySurfaceMode('off')
        store.setState({ surfaceMode: 'off' })
      }
      if (repr !== 'hull-prism') {
        getJointRenderer()?.setHullRepr(false)
      }

      // ── Activate the new representation ──────────────────────────────────────
      if (repr === 'full' || repr === 'beads' || repr === 'cylinders') {
        setCGVisible(true)
        const lvl = { full: 0, beads: 1, cylinders: 2 }[repr]
        overhangLinkArcs?.setRepresentation?.(repr)
        if (lvl !== getLastDetailLevel()) {
          setLastDetailLevel(lvl)
          setLodMode(repr)
          designRenderer.setDetailLevel(lvl)
          unfoldView?.refreshArcVisibility()
        }
      } else if (repr === 'vdw' || repr === 'ballstick' || repr === 'stick') {
        await applyAtomisticMode(repr)
        if (ticket !== generation) return false
        store.setState({ atomisticMode: repr })
      } else if (repr === 'surface') {
        const applied = await applySurfaceMode('on')
        if (ticket !== generation) return false
        if (applied === false) { await _setRepresentation('full'); return false }
        store.setState({ surfaceMode: 'on' })
      } else if (repr === 'hull-prism') {
        setCGVisible(false)
        // Per-lattice default scan margin: 7 bp square / 8 bp honeycomb. Set
        // before activating the hull so the first build uses it (no rebuild yet —
        // hull repr isn't active until setHullRepr below).
        const lat = store.getState().currentDesign?.lattice_type
        getJointRenderer()?.setHullScanTick(lat === 'HONEYCOMB' ? 8 : 7)
        getJointRenderer()?.setHullRepr(true)
      } else if (repr === 'mrdna-coarse' || repr === 'mrdna-fine' || repr === 'oxdna') {
        if (repr === 'oxdna' && _appliedRepr !== 'oxdna') setColoringMode('base')
        const available = simulationDisplay?.apply(repr) || await applyExternalRepresentation(repr)
        if (ticket !== generation || available === false) return false
      }

      setCurrentRepr(repr)
      flexibleArcs?.setRepresentation?.(repr)
      _appliedRepr = repr
      pendingRepr = null
      _updateReprRadio(repr)
      reprOptionSliders(repr)
      await simulationDisplay?.refresh?.(repr)
      if (ticket !== generation) return false
      const waits = []
      window.dispatchEvent(new CustomEvent('nadoc:representation-change', {
        detail: { representation: repr, waits },
      }))
      // Scene snapshots must include the job-owned coordinates, not the provisional
      // native mesh (or the previous representation held while a frame loads).
      await Promise.all(waits)
      if (ticket !== generation) return false
      await simulationDisplay?.refresh?.(repr)
      if (ticket !== generation) return false
      settledRepr = repr
    } finally { done(); if(ticket===generation)pendingRepr=null }
  }

  for (const { id, repr, external, detail } of _ALL_REPRS) {
    document.getElementById(id)?.addEventListener('click', async () => {
      if (previewActive) return
      if (detailedBlocked(repr, detail) || (simulationActive() && !simulationRepresentationAllowed(repr))) return
      cancelSurfaceComputations()
      const { currentDesign, assemblyActive, currentAssembly } = store.getState()

      // ── Assembly mode: apply repr to all instances ───────────────────────────
      if (assemblyActive) {
        if (external) {
          showToast('mrDNA input representations are available for individual designs only.', { severity: 'warn' })
          return
        }
        const instances = currentAssembly?.instances ?? []
        if (!instances.length) return
        const assemblyContext = assemblyRepresentations.capture()

        // Every instance is already on this representation → the PATCH would rewrite
        // each one to the value it already holds and the renderer would rebuild for
        // nothing. (Mixed state still goes through: there the click means "make them
        // all agree", which is real work.)
        const assemblyRepr = detail === 'chimerax' ? 'surface-detail' : repr
        const st = reprMenuState(instances)
        if (st.kind === 'single' && st.repr === assemblyRepr) { _updateReprRadio(assemblyRepr); return }

        if (repr === 'vdw' || repr === 'ballstick' || repr === 'stick' || repr === 'surface') {
          const ok = await showConfirm({
            vr: true,
            title: repr === 'surface' ? 'Apply surface to assembly' : 'Apply atomistic to assembly',
            message: (repr === 'surface'
              ? `A molecular surface will be computed for all ${instances.length} parts`
              : `Atomistic rendering will be computed for all ${instances.length} parts`)
              + ' in the assembly and can be slow for large designs.\n\nApply anyway?',
            confirmLabel: 'Apply',
          })
          if (!ok) return
        }

        if (detail) selectSurfaceDetail(detail)
        _updateReprRadio(assemblyRepr)
        _updateColoringMenuAvailability(repr)   // atomistic-in-assembly → cpk/strand/cluster/source
        // Prepared CG tiers can change immediately. Saving stays ordered with
        // heavy choices, which retain their normal acknowledged display path.
        await geometryLoads.track(geometryOwner, () => assemblyRepresentations.choose(assemblyRepr, assemblyContext))
        return
      }

      // ── Design mode: existing single-design behaviour ────────────────────────
      if (!currentDesign) { showToast('No design loaded.', { severity: 'error' }); return }
      // When concrete renderable elements are selected, the menu/sidebar acts on
      // those elements instead of replacing the whole-part representation.
      const refs = store.getState().selection?.items ?? []
      const proteinIds = refs.filter(r => r.kind === 'protein').map(r => r.id)
      const strandIds = refs.filter(r => r.kind === 'strand').map(r => r.id)
      const clusterIds = refs.filter(r => r.kind === 'cluster').map(r => r.id)
      const domainRefs = refs.filter(r => r.kind === 'domain')
      const segs = [
        ...clustersToSegments(currentDesign, clusterIds),
        ...domainsToSegments(currentDesign, domainRefs),
      ]
      if (!simulationActive() && !external && (strandIds.length || proteinIds.length || segs.length)) {
        if (detail) selectSurfaceDetail(detail)
        let next = strandIds.length ? editStrandRepresentation(currentDesign, strandIds, repr, { globalColoring: store.getState().coloringMode }) : currentDesign.representation_overrides ?? []
        if (segs.length) next = editOverridesForSegments(next, segs, repr)
        if (proteinIds.length) next = editOverridesForProteins(next, proteinIds, repr)
        await geometryLoads.track(geometryOwner, () => api.saveRepresentationOverrides(next))
        if (detail) refreshSurfaceRegions()
        return
      }
      // Choosing a global representation (View → Representation menu or an F-key) is
      // a master reset: it clears any per-region representation overrides so the new
      // global wins everywhere. Internal _setRepresentation calls (reset-to-full,
      // hull-prism auto-switch on edit) bypass this handler and leave overrides intact.
      const hadOverrides = (currentDesign.representation_overrides?.length ?? 0) > 0
      if (hadOverrides) {
        await api.clearRepresentationOverrides()
      }
      // Re-picking the representation already on screen is a no-op — skip the whole
      // apply + the 'nadoc:representation-change' fan-out. EXCEPT when this click just
      // cleared per-region overrides: the displayed structure genuinely diverged from
      // the nominal global rep, so it has to be re-applied even though the name matches.
      if (!pendingRepr && !hadOverrides && repr === _appliedRepr && (!detail || detail === getSurfaceDetail())) return
      await _setRepresentation(repr, detail)
    })
  }

  let strandHotkeyWrite = Promise.resolve()

  // ── Function-key bindings: F1…F8 → representations ────────────────────────────
  // Bound in the established order in _ALL_REPRS.  First press switches to the representation;
  // pressing the SAME key again (while that representation is already active)
  // cycles through its available coloring modes (_COLORING_SUPPORT[repr]).
  // The switch delegates to the menu button's click handler so the
  // assembly-mode, confirm-dialog and disabled logic above is shared (same
  // delegate-to-.click() pattern as the 1–6 routing hotkeys).
  // preventDefault() suppresses the browser's default F-key actions (e.g. F1 help).
  _ALL_REPRS.slice(0, 8).forEach(({ id, repr }, i) => {
    registerShortcut({
      key: `F${i + 1}`, ctrl: false, shift: false, alt: false,
      description: `Representation: ${_REPR_LABELS[repr] ?? repr} (repeat-press cycles coloring)`,
      blockedInInput: true, noRepeat: true,
      handler(e) {
        e.preventDefault()
        if (previewActive) return
        const btn = document.getElementById(id)
        if (!btn || btn.disabled) return
        const state = store.getState()
        const strandIds = (state.selection?.items ?? []).filter(ref => ref.kind === 'strand').map(ref => ref.id)
        if (!state.assemblyActive && !simulationActive() && state.currentDesign && strandIds.length) {
          strandHotkeyWrite = strandHotkeyWrite.then(async () => {
            const latest = store.getState()
            if (latest.assemblyActive || latest.currentDesign?.id !== state.currentDesign.id) return
            const next = editStrandRepresentation(latest.currentDesign, strandIds, repr, {
              cycle: true, globalRepresentation: _appliedRepr ?? 'full', globalColoring: latest.coloringMode ?? 'strand',
            })
            await api.saveRepresentationOverrides(next)
          }).catch(() => showToast('Could not save the strand representation.', { severity: 'error' }))
          return
        }
        // is-checked means this representation is already the active GLOBAL one →
        // repeat press cycles its coloring. EXCEPT when per-region representation
        // overrides are active: the displayed structure then diverges from the
        // nominal global rep, so the press should reset to the clean global rep
        // (btn.click() clears overrides) rather than cycle coloring.
        const _hasRepOverrides =
          (store.getState().currentDesign?.representation_overrides?.length ?? 0) > 0
        if (!pendingRepr && btn.classList.contains('is-checked') && !_hasRepOverrides) _cycleColoringForRepr(repr)
        else                                                           btn.click()
      },
    })
  })

  // Initial availability (default repr = 'full' per HTML is-checked).
  _updateColoringMenuAvailability('full')

  return {
    beginCylinderPreview,
    setRepresentation:    _setRepresentation,
    // Native lazy-loading may acknowledge a style the desktop already finished.
    // Reapplying would rebuild the model and pause a running trajectory.
    ensureRepresentation: (repr, detail) => !pendingRepr && settledRepr === repr && (!detail || detail === getSurfaceDetail())
      ? Promise.resolve(true) : _setRepresentation(repr, detail),
    ensureSimulationRepresentation: () => simulationRepresentationAllowed(_appliedRepr) ? undefined : _setRepresentation("full"),
    updateReprRadio:      _updateReprRadio,
    syncAssemblyReprMenu: _syncAssemblyReprMenu,
    dispose() { geometryLoads.cancel(geometryOwner); assemblyRepresentations.dispose(); simulationObserver.disconnect(); window.removeEventListener("nadoc:simulation-display", syncSimulation); document.removeEventListener("change", syncSimulation) },
  }
}
