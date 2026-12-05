import { createModal } from './primitives/modal.js'
import { createButton } from './primitives/button.js'
import { icon } from './primitives/icon.js'
import './efield_presentation_controls.css'

/** Display preferences only; never included in a simulation field payload. */
export function createEfieldPresentationControls(id, onChange) {
  const row = document.createElement('div')
  row.className = 'efield-presentation-toggle'
  row.innerHTML = `<label><input id="${id}-presentation" type="checkbox"> Show direction arrow</label>`
  const toggle = row.querySelector('input')
  const fields = document.createElement('div')
  fields.className = 'efield-presentation-settings__fields'
  fields.innerHTML = `
    <label class="panel-row"><span class="panel-row__label">Style</span>
      <select class="select select--sm" aria-label="Arrow style"><option value="flat">Flat</option><option value="thick">Thick</option></select>
    </label>
    <label class="panel-row"><span class="panel-row__label">Arrow color</span>
      <input class="input input--sm" aria-label="Arrow color" type="color" value="#ffdf00">
    </label>
    <label class="panel-row"><span class="panel-row__label">Outline color</span>
      <input class="input input--sm" aria-label="Outline color" type="color" value="#242424">
    </label>`
  const gear = createButton({ icon: true, iconEl: icon('settings', { size: 14 }), size: 'sm', title: 'Arrow settings', onClick: () => {
    modal.open()
    gear.setAttribute('aria-expanded', 'true')
    fields.querySelector('select').focus()
  } })
  gear.setAttribute('aria-label', 'E-field direction arrow settings')
  gear.setAttribute('aria-haspopup', 'dialog')
  gear.setAttribute('aria-expanded', 'false')
  const modal = createModal({
    title: 'E-field direction arrow', size: 'sm', body: fields,
    className: 'efield-presentation-settings',
    actions: [createButton({ label: 'Done', variant: 'primary', size: 'sm', onClick: () => modal.close() })],
    onClose: () => { gear.setAttribute('aria-expanded', 'false'); gear.focus() },
  })
  modal.root.setAttribute('aria-label', 'E-field direction arrow settings')
  modal.root.addEventListener('keydown', event => {
    if (event.key !== 'Tab') return
    const controls = [...modal.root.querySelectorAll('button, input, select')]
    const first = controls[0], last = controls.at(-1)
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
  })
  row.appendChild(gear)
  fields.addEventListener('input', onChange)
  toggle.addEventListener('change', onChange)
  return { row, getSettings: () => ({
    visible: toggle.checked,
    style: fields.querySelector('select').value,
    color: fields.querySelector('[aria-label="Arrow color"]').value,
    outline: fields.querySelector('[aria-label="Outline color"]').value,
  }) }
}
