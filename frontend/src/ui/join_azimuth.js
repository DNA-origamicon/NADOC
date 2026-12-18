// Shared signed turn about the host axis for standard Join and both Brace ends.
export function azimuthRow(id, label, name = label) {
  return `<div class="def-row" title="Rotate about the increasing bp axis. The selected face is 0°.">
    <label for="${id}">${label}</label>
    <input type="range" id="${id}-slider" aria-label="${label} slider" min="-180" max="180" step="0.1" value="0">
    <input type="number" id="${id}" aria-label="${name}" min="-180" max="180" step="any" value="0">
    <span class="unit">°</span>
  </div>`
}

export function bindAzimuth(root, id, onParameters) {
  const azimuth = root.querySelector('#' + id)
  const slider = root.querySelector('#' + id + '-slider')
  function syncAzimuth(value) {
    const valid = Number.isFinite(value) && Math.abs(value) <= 180
    azimuth.setAttribute('aria-invalid', String(!valid))
    if (valid) slider.value = String(value)
  }
  azimuth.oninput = () => {
    syncAzimuth(azimuth.valueAsNumber)
    onParameters({azimuth_deg: azimuth.valueAsNumber})
  }
  slider.oninput = () => {
    azimuth.value = slider.value
    syncAzimuth(slider.valueAsNumber)
    onParameters({azimuth_deg: slider.valueAsNumber}, 'drag')
  }
  slider.onchange = () => onParameters({azimuth_deg: slider.valueAsNumber}, 'release')
  return (degrees, blocked) => {
    azimuth.disabled = slider.disabled = blocked
    if (document.activeElement !== azimuth) azimuth.value = Number.isFinite(degrees) ? String(degrees) : ''
    syncAzimuth(degrees)
  }
}
