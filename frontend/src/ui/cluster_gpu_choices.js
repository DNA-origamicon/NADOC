/** Shared Alpine/Delta wizard GPU presentation. */
const escapeHtml = value => String(value).replace(/[&<>"']/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char])
export const gpuChoiceHeader = () => `<div style="display:grid;grid-template-columns:1.4fr .8fr .9fr .9fr 1fr;gap:10px;padding:2px 9px;font-size:9px;color:#6e7681;text-transform:uppercase"><span>Partition</span><span>GPUs</span><span>Est. wait</span><span>Time limit</span><span>Speed</span></div>`

export function gpuChoiceRow(c, sel = false) {
  c = { ...c, ...Object.fromEntries(['partition', 'gresType', 'gpuModel', 'free', 'waitBasis', 'wait', 'speed', 'note'].map(key => [key, escapeHtml(c[key] ?? '')])) }
  const dim = c.selectable ? '' : 'opacity:.5;'
  return (
    `<div class="wiz-part-row" data-partition="${c.partition}" ` +
    `data-gres-type="${c.gresType || ''}" ` +
    `role="button" tabindex="${c.selectable ? 0 : -1}" aria-disabled="${!c.selectable}" aria-pressed="${sel}" data-selectable="${c.selectable ? '1' : '0'}" ` +
    `style="display:grid;grid-template-columns:1.4fr .8fr .9fr .9fr 1fr;gap:10px;align-items:baseline;` +
    `padding:7px 9px;border-radius:4px;margin-bottom:3px;${dim}` +
    `cursor:${c.selectable ? 'pointer' : 'default'};` +
    `background:${sel ? 'rgba(31,111,235,.18)' : 'transparent'};` +
    `border:1px solid ${sel ? '#1f6feb' : '#21262d'}">` +
    `<span><span style="color:#c9d1d9;font-weight:${sel ? 600 : 400}">${c.partition}</span>` +
    `<br><span style="color:#6e7681;font-size:9px">${c.gpuModel}${c.isMig ? ' · MIG' : ''}</span></span>` +
    `<span style="color:#8b949e;font-size:11px">${c.free} free</span>` +
    `<span style="color:#c9d1d9;font-size:11px" title="${c.waitBasis}">${c.wait}</span>` +
    `<span style="color:#8b949e;font-size:11px" title="Maximum wall time">${escapeHtml(gpuTimeLimit(c))}</span>` +
    `<span style="color:#3fb950;font-size:11px">${c.speed || c.note}</span>` +
    `</div>`
  )
}


/** Preserve Slurm's explicit per-partition limit; Alpine supplies hours. */
export function gpuTimeLimit({ maxTime, maxWalltimeH } = {}) {
  if (maxTime) return String(maxTime)
  if (maxWalltimeH == null || !Number.isFinite(Number(maxWalltimeH))) return 'unknown'
  return `${Number(maxWalltimeH)} h`
}
