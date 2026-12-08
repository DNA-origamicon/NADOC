/**
 * Right-click context menu for assembly PartInstances.
 *
 * Usage:
 *   const ctx = initAssemblyContextMenu({
 *     api,
 *     onMoveRotate,
 *     onDefineConnector,
 *     onToggleVisible,    // (inst) => void
 *     onEditPart,         // (inst) => void  (opens part in new tab)
 *     onDuplicate,        // (inst) => Promise<void>
 *     onPolymerize,       // (inst) => void  (opens polymerize panel)
 *     onDelete,           // (inst) => Promise<void>
 *   })
 *   ctx.show(inst, clientX, clientY)
 *   ctx.hide()
 *
 * Standard CAD convention: object verbs (Duplicate, Delete, Show/Hide, Edit,
 * Polymerize) colocate with the object on right-click. The sidebar keeps the
 * same actions — this just gives users a second discoverable surface.
 */

import { showConfirm } from './primitives/confirm.js'

const _REPR_OPTIONS = [
  { value: 'full',       label: 'Full (CG)' },
  { value: 'beads',      label: 'Beads' },
  { value: 'cylinders',  label: 'Cylinders' },
  { value: 'hull-prism', label: 'Hull Prism' },
  { value: 'vdw',        label: 'VDW (atomistic)' },
  { value: 'ballstick',  label: 'Ball+Stick (atomistic)' },
  { value: 'stick',      label: 'Stick (atomistic)' },
]
const _ATOMISTIC = new Set(['vdw', 'ballstick', 'stick'])

function _divider() {
  const hr = document.createElement('hr')
  hr.style.cssText = 'border:none;border-top:1px solid #21262d;margin:3px 0'
  return hr
}

function _item(label, onClick, opts = {}) {
  const el = document.createElement('div')
  el.textContent = label
  const baseColor = opts.danger ? '#f85149' : '#c9d1d9'
  el.style.cssText = `padding:5px 12px;cursor:pointer;user-select:none;white-space:nowrap;color:${baseColor}`
  el.addEventListener('mouseenter', () => { el.style.background = '#21262d' })
  el.addEventListener('mouseleave', () => { el.style.background = '' })
  el.addEventListener('click', onClick)
  return el
}

export function initAssemblyContextMenu({
  api,
  onMoveRotate,
  onDefineConnector,
  onToggleVisible,
  onEditPart,
  onEditInContext,
  onDuplicate,
  onPolymerize,
  onDelete,
  onGroup,
  onUngroup,
  getMultiSelectedInstanceIds,
  getOwningGroupId,
}) {
  let _el   = null

  function hide() {
    if (_el) { _el.remove(); _el = null }
    document.removeEventListener('pointerdown', _onOutside, true)
    document.removeEventListener('keydown',     _onKey,     true)
  }

  function _onOutside(e) {
    if (_el && !_el.contains(e.target)) hide()
  }

  function _onKey(e) {
    if (e.key === 'Escape') { e.stopPropagation(); hide() }
  }

  function show(inst, clientX, clientY) {
    hide()

    const el = document.createElement('div')
    el.style.cssText = [
      'position:fixed;z-index:9998',
      `left:${clientX}px;top:${clientY}px`,
      'background:#0d1117;border:1px solid #30363d;border-radius:6px',
      'padding:4px 0;min-width:200px',
      'box-shadow:0 4px 20px rgba(0,0,0,0.7)',
      'font-size:11px;color:#c9d1d9',
    ].join(';')

    // ── Header ──────────────────────────────────────────────────────────────
    const hdr = document.createElement('div')
    hdr.textContent = inst.name || 'Part'
    hdr.style.cssText = 'padding:5px 12px 4px;font-weight:600;font-size:var(--text-xs);color:#8b949e;user-select:none'
    el.appendChild(hdr)

    el.appendChild(_divider())

    // ── Representation ───────────────────────────────────────────────────────
    const reprRow = document.createElement('div')
    reprRow.style.cssText = 'display:flex;align-items:center;gap:6px;padding:3px 12px'
    const reprLbl = document.createElement('span')
    reprLbl.textContent = 'Repr'
    reprLbl.style.cssText = 'color:#8b949e;flex-shrink:0;font-size:var(--text-xs)'
    const reprSel = document.createElement('select')
    reprSel.style.cssText = [
      'flex:1;background:#161b22;color:#c9d1d9',
      'border:1px solid #30363d;border-radius:3px',
      'font-size:var(--text-xs);padding:2px 4px;cursor:pointer',
    ].join(';')
    for (const { value, label } of _REPR_OPTIONS) {
      const opt = document.createElement('option')
      opt.value = value; opt.text = label
      opt.selected = (inst.representation ?? 'full') === value
      reprSel.appendChild(opt)
    }
    reprSel.addEventListener('change', async () => {
      const repr = reprSel.value
      if (_ATOMISTIC.has(repr)) {
        const ok = await showConfirm({
          title: 'Apply atomistic representation',
          message: 'Atomistic rendering computes all-atom geometry and can be slow for large designs.\n\nApply anyway?',
          confirmLabel: 'Apply',
        })
        if (!ok) { reprSel.value = inst.representation ?? 'full'; return }
      }
      hide()
      await api.patchInstance(inst.id, { representation: repr })
    })
    reprRow.append(reprLbl, reprSel)
    el.appendChild(reprRow)

    el.appendChild(_divider())

    // ── Move / Rotate ────────────────────────────────────────────────────────
    el.appendChild(_item('Move / Rotate', () => { hide(); onMoveRotate() }))

    // ── Define Connector ────────────────────────────────────────────────────
    el.appendChild(_item('Define Connector', () => { hide(); onDefineConnector(inst.id) }))

    el.appendChild(_divider())

    // ── Fixed toggle ─────────────────────────────────────────────────────────
    const fixedEl = document.createElement('div')
    fixedEl.style.cssText = 'display:flex;align-items:center;gap:8px;padding:5px 12px;cursor:pointer;user-select:none'
    fixedEl.addEventListener('mouseenter', () => { fixedEl.style.background = '#21262d' })
    fixedEl.addEventListener('mouseleave', () => { fixedEl.style.background = '' })

    const chk = document.createElement('input')
    chk.type = 'checkbox'
    chk.checked = !!inst.fixed
    chk.style.cssText = 'accent-color:#3fb950;cursor:pointer;flex-shrink:0'

    const fixedLbl = document.createElement('span')
    fixedLbl.textContent = 'Fixed (anchored)'

    fixedEl.append(chk, fixedLbl)
    fixedEl.addEventListener('click', async (e) => {
      e.stopPropagation()
      const newVal = !chk.checked
      chk.checked = newVal
      await api.patchInstance(inst.id, { fixed: newVal })
    })
    el.appendChild(fixedEl)

    const jointsEl = document.createElement('div')
    jointsEl.style.cssText = 'display:flex;align-items:center;gap:8px;padding:5px 12px;cursor:pointer;user-select:none'
    jointsEl.addEventListener('mouseenter', () => { jointsEl.style.background = '#21262d' })
    jointsEl.addEventListener('mouseleave', () => { jointsEl.style.background = '' })

    const jointsChk = document.createElement('input')
    jointsChk.type = 'checkbox'
    jointsChk.checked = !!inst.allow_part_joints
    jointsChk.style.cssText = 'accent-color:#3fb950;cursor:pointer;flex-shrink:0'

    const jointsLbl = document.createElement('span')
    jointsLbl.textContent = 'Allow Part Joints'

    jointsEl.append(jointsChk, jointsLbl)
    jointsEl.addEventListener('click', async (e) => {
      e.stopPropagation()
      const newVal = !jointsChk.checked
      jointsChk.checked = newVal
      await api.patchInstance(inst.id, { allow_part_joints: newVal })
    })
    el.appendChild(jointsEl)

    // ── Object verbs (only render the ones whose callback was provided) ──────
    const hasObjectVerbs = !!(onToggleVisible || onEditInContext || onEditPart || onDuplicate || onPolymerize || onDelete)
    if (hasObjectVerbs) el.appendChild(_divider())

    if (onToggleVisible) {
      el.appendChild(_item(inst.visible === false ? 'Show' : 'Hide', () => {
        hide(); onToggleVisible(inst)
      }))
    }
    if (onEditInContext) {
      el.appendChild(_item('Edit in assembly context…', () => { hide(); onEditInContext(inst) }))
    }
    if (onEditPart) {
      el.appendChild(_item('Edit in separate tab', () => { hide(); onEditPart(inst) }))
    }
    if (onDuplicate) {
      el.appendChild(_item('Duplicate', () => { hide(); onDuplicate(inst) }))
    }
    if (onPolymerize) {
      el.appendChild(_item('Polymerize…', () => { hide(); onPolymerize(inst) }))
    }

    // ── Group / Ungroup (only when callbacks are provided) ──────────────────
    const multi = getMultiSelectedInstanceIds?.() ?? []
    const owningGid = getOwningGroupId?.(inst.id) ?? null
    const grupableIds = multi.length >= 1
      ? Array.from(new Set([inst.id, ...multi]))
      : [inst.id]
    if (onGroup && multi.length >= 1) {
      el.appendChild(_divider())
      el.appendChild(_item(`Group (${grupableIds.length} parts)`, () => {
        hide(); onGroup(grupableIds)
      }))
    }
    if (onUngroup && owningGid) {
      if (!onGroup || multi.length < 1) el.appendChild(_divider())
      el.appendChild(_item('Ungroup', () => { hide(); onUngroup(owningGid) }))
    }

    if (onDelete) {
      if (onToggleVisible || onEditInContext || onEditPart || onDuplicate || onPolymerize) {
        el.appendChild(_divider())
      }
      el.appendChild(_item('Delete', () => { hide(); onDelete(inst) }, { danger: true }))
    }

    document.body.appendChild(el)
    _el = el

    // Clamp to viewport so menu never clips off-screen
    const rect = el.getBoundingClientRect()
    if (clientX + rect.width  > window.innerWidth)  el.style.left = `${clientX - rect.width}px`
    if (clientY + rect.height > window.innerHeight) el.style.top  = `${clientY - rect.height}px`

    // Dismiss on outside click or Escape (use capture so menu-internal clicks aren't swallowed)
    setTimeout(() => {
      document.addEventListener('pointerdown', _onOutside, true)
      document.addEventListener('keydown',     _onKey,     true)
    }, 0)
  }

  return { show, hide }
}
