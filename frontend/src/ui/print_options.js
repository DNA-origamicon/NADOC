import './print_options.css'
import { mountPrintColors } from './print_colors.js'

/** Return null on dismissal, or print-only thickness and optional color assignments. */
export function choosePrintOptions(format, getColors, view = null) {
  return new Promise(resolve => {
    const dialog = document.createElement('dialog')
    dialog.id = 'print-options'
    dialog.className = 'modal modal--md'
    dialog.setAttribute('aria-labelledby', 'print-options-title')
    dialog.innerHTML = `<form>
      <header class="modal__header"><h3 class="modal__title" id="print-options-title">Export ${format} for 3D printing</h3></header>
      <div class="modal__body">
        ${format === '3MF' ? '<section class="print-colors" aria-label="Filament assignments"><p role="status">Identifying printable components…</p></section>' : ''}
        <label class="print-choice"><input type="checkbox" name="reinforce">
          Thicken ssDNA and other thin connections</label>
        <p>Reinforce thin regions and the bonds connecting DNA to nanoparticles. Linkers may be thicker than the target to keep them connected. Nearby features may fuse.</p>
        <label class="print-width">Target thickness (mm)
          <input class="input" name="width" type="number" min="0.01" step="any" value="1" required disabled>
        </label>
        <p>Measured at a 200 mm longest dimension. The result is approximate and depends on mesh resolution.</p>
        <p>Mesh repair runs either way. Your design stays unchanged.</p>
      </div>
      <footer class="modal__actions">
        <button type="button" class="btn" data-cancel>Cancel</button>
        <button type="submit" class="btn btn--primary">Export ${format}</button>
      </footer></form>`
    const form = dialog.querySelector('form')
    const { reinforce, width } = form.elements
    reinforce.onchange = () => { width.disabled = !reinforce.checked }
    const controller = new AbortController()
    const finish = value => { controller.abort(); dialog.remove(); resolve(value) }
    const submit = form.querySelector('[type=submit]')
    const host = form.querySelector('.print-colors')
    // Copy only the current display data. The controller may reuse buffers on the next tick.
    const snapshot = view?.positions?.length ? {
      design_id: view.design_id, design: view.design ? structuredClone(view.design) : undefined,
      positions: view.positions.map(p => ({
        helix_id: p.helix_id, bp_index: p.bp_index, direction: p.direction,
        ...(view.engine === 'oxdna' && [p.nx,p.ny,p.nz,p.tx,p.ty,p.tz].every(Number.isFinite)
          ? { a1: [p.nx,p.ny,p.nz], a3: [p.tx,p.ty,p.tz] } : {}),
        copy: p.copy ?? p.copy_k ?? 0, backbone_position: Array.from(p.backbone_position),
      })),
      particle_poses: structuredClone(view.particle_poses ?? {}),
      protein_transforms: structuredClone(view.protein_transforms ?? {}),
    } : null
    const map = host && snapshot && Number.isFinite(view.coloring?.lo) && Number.isFinite(view.coloring.hi)
      && view.coloring.values?.length && view.coloring.values.every(p => p.helix_id != null && Number.isFinite(p.value))
      ? structuredClone(view.coloring) : null
    let readColors, info
    const source = document.createElement('select')
    const showColors = () => {
      readColors = mountPrintColors(host, info, source.value === 'view' ? map : null)
    }
    if (snapshot) {
      const label = document.createElement('label')
      label.className = 'print-width'
      label.textContent = 'Print source'
      source.className = 'input'
      const frame = view.trajectory?.frame
      source.add(new Option(view.name + (frame ? ' · frame ' + frame : ''), 'view'))
      source.add(new Option(view.assembly ? 'Original assembly' : 'Original design', 'design'))
      label.append(source)
      const note = document.createElement('p')
      source.onchange = () => {
        note.hidden = source.value !== 'view'
        if (host && snapshot.design) loadColors()
        else if (info && map) showColors()
      }
      note.textContent = 'Uses the displayed nucleotide positions captured when this dialog opened. '
        + (host ? '' : 'STL saves shape only. Choose 3MF to print colors.')
      form.querySelector('.modal__body').prepend(label, note)
    }
    let request = 0
    function loadColors() {
      const token = ++request
      submit.disabled = true
      host.textContent = 'Identifying printable components…'
      getColors(controller.signal, source.value === 'view' ? snapshot.design : undefined).then(result => {
        if (controller.signal.aborted || token !== request) return
        info = result
        showColors()
        submit.disabled = false
      }).catch(error => {
        if (!controller.signal.aborted && token === request) host.textContent = error.message || 'Could not load printable components.'
      })
    }
    if (host) loadColors()
    dialog.oncancel = () => finish(null)
    dialog.querySelector('[data-cancel]').onclick = () => finish(null)
    width.oninput = () => width.setCustomValidity(width.valueAsNumber >= 200
      ? 'Choose a thickness smaller than the 200 mm print size.' : '')
    form.onsubmit = event => {
      event.preventDefault()
      if (submit.disabled || !form.reportValidity()) return
      const options = { minThicknessMm: reinforce.checked ? width.valueAsNumber : 0 }
      if (readColors) options.colorPlan = readColors()
      if (source.value === 'view') {
        options.visualization = snapshot
        if (options.colorPlan?.slots.band_1 != null) snapshot.coloring = map
      }
      finish(options)
    }
    document.body.appendChild(dialog)
    if (dialog.showModal) dialog.showModal()
    else dialog.open = true
    reinforce.focus()
  })
}
