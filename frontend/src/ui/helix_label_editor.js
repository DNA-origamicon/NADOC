/**
 * Helix label row for the Properties panel: sets the visible helix label through
 * the recorded `helix-label` feature (blank → the viewer's index fallback).
 */
export const MAX_HELIX_LABEL = 32

function escapeAttr(text) {
  return String(text).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;')
}

export function helixLabelRowHtml(helix, index) {
  const value = helix?.label ?? ''
  return `<div class="prop-row helix-label-row">
        <span class="prop-label">label</span>
        <input id="helix-label-input" type="text" maxlength="${MAX_HELIX_LABEL}" value="${escapeAttr(value)}"
          placeholder="${index}" aria-label="Helix label (blank uses the helix index)" style="width:7em">
        <button id="helix-label-btn" type="button">Set label</button>
      </div>`
}

/** Wire the row; resolves the API result (null on refusal, reported via onError). */
export function bindHelixLabelEditor(root, { helixId, api, onError }) {
  const input = root.querySelector('#helix-label-input')
  const button = root.querySelector('#helix-label-btn')
  if (!input || !button) return null
  async function commit() {
    const label = input.value.trim()
    const result = await api.setHelixLabel(helixId, label === '' ? null : label)
    if (!result) onError?.()
    return result
  }
  button.addEventListener('click', () => { void commit() })
  input.addEventListener('keydown', event => { if (event.key === 'Enter') void commit() })
  return { commit }
}
