import { createPartDisplayControls, polishPartHeader } from './assembly_part_display.js'

function eyeSVG(on) {
  return on
    ? `<svg width="14" height="14" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
         <path d="M8 3C4.5 3 1.5 8 1.5 8s3 5 6.5 5 6.5-5 6.5-5S11.5 3 8 3z" stroke="#58a6ff" stroke-width="1.3" fill="none"/>
         <circle cx="8" cy="8" r="2" fill="#58a6ff"/>
       </svg>`
    : `<svg width="14" height="14" viewBox="0 0 16 16" fill="none" xmlns="http://www.w3.org/2000/svg">
         <path d="M8 3C4.5 3 1.5 8 1.5 8s3 5 6.5 5 6.5-5 6.5-5S11.5 3 8 3z" stroke="#484f58" stroke-width="1.3" fill="none"/>
         <circle cx="8" cy="8" r="2" fill="#484f58"/>
         <line x1="3" y1="3" x2="13" y2="13" stroke="#484f58" stroke-width="1.3"/>
       </svg>`
}

export function createAssemblyPartRow(inst, activeId, joints, { store, api, onEditPart, onContextMenu, onInstanceSelect, computeDuplicateOffset, rows }) {
  const row = document.createElement('div')
  row.dataset.instanceId = inst.id
  const isActive = inst.id === activeId
  const multiIds = store.getState().multiSelectedInstanceIds ?? []
  const isMultiSel = multiIds.includes(inst.id)
  row.style.cssText = [
    'display:flex;align-items:center;gap:6px;padding:5px 6px',
    'border-radius:4px;cursor:pointer',
    `background:${isActive ? '#1e3a5f' : (isMultiSel ? '#192c45' : 'transparent')}`,
    'transition:background 0.1s',
  ].join(';')

  function _rowBgFromState() {
    const s = store.getState()
    if (inst.id === s.activeInstanceId) return '#1e3a5f'
    if ((s.multiSelectedInstanceIds ?? []).includes(inst.id)) return '#192c45'
    return 'transparent'
  }

  row.addEventListener('mouseenter', () => {
    if (inst.id !== store.getState().activeInstanceId) row.style.background = '#161b22'
  })
  row.addEventListener('mouseleave', () => {
    row.style.background = _rowBgFromState()
  })
  row.addEventListener('click', (e) => {
    // Ctrl/Meta-click: toggle membership in the multi-select set without
    // changing the single-select activeInstanceId. Lets users build up a
    // selection for the Group action.
    if (e.ctrlKey || e.metaKey) {
      e.stopPropagation()
      const cur = store.getState().multiSelectedInstanceIds ?? []
      const next = cur.includes(inst.id)
        ? cur.filter(id => id !== inst.id)
        : [...cur, inst.id]
      store.setState({ multiSelectedInstanceIds: next })
      return
    }
    const currentActive = store.getState().activeInstanceId
    store.setState({ multiSelectedInstanceIds: [], activeGroupId: null })
    onInstanceSelect(currentActive === inst.id ? null : inst.id)
  })

  row.addEventListener('contextmenu', event => {
    if (onContextMenu) { event.preventDefault(); event.stopPropagation(); onContextMenu(inst, event.clientX, event.clientY) }
  })

  const eyeBtn = document.createElement('button')
  eyeBtn.innerHTML = eyeSVG(inst.visible)
  eyeBtn.title     = inst.visible ? 'Hide' : 'Show'
  eyeBtn.addEventListener('click', async (e) => {
    e.stopPropagation()
    await api.patchInstance(inst.id, { visible: !inst.visible })
  })

  const editBtn = document.createElement('button')
  editBtn.title       = 'Edit in separate tab'
  editBtn.addEventListener('click', (e) => {
    e.stopPropagation()
    onEditPart?.(inst)
  })

  const dupBtn = document.createElement('button')
  dupBtn.title       = 'Duplicate this part (same source + connectors, offset placement)'
  dupBtn.addEventListener('click', async (e) => {
    e.stopPropagation()
    const offset = computeDuplicateOffset?.(inst.id)
    const result = await api.duplicateInstance(inst.id, offset ? { offset } : {})
    if (!result) {
      const err = store.getState().lastError
      window.alert(`Duplicate failed: ${err?.message || 'unknown error'}`)
    }
  })

  const nameSpan = document.createElement('span')
  nameSpan.textContent = inst.name
  nameSpan.style.cssText = [
    'flex:1;font-size:11px;color:#c9d1d9',
    'overflow:hidden;text-overflow:ellipsis;white-space:nowrap',
  ].join(';')

  const delBtn = document.createElement('button')
  delBtn.title       = 'Remove part'
  delBtn.addEventListener('click', async (e) => {
    e.stopPropagation()
    if (inst.id === store.getState().activeInstanceId) onInstanceSelect(null)
    await api.deleteInstance(inst.id)
  })

  const { details: reprRow, disclosure } = createPartDisplayControls(inst, joints, { store, api, rows })
  polishPartHeader(row, nameSpan, { eyeBtn, editBtn, dupBtn, delBtn })
  row.append(disclosure, nameSpan, eyeBtn, editBtn, dupBtn, delBtn)
  return { row, reprRow }
}

