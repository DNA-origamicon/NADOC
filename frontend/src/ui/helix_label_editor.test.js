// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { bindHelixLabelEditor, helixLabelRowHtml } from './helix_label_editor.js'

function mount(helix, api) {
  const root = document.createElement('div')
  root.innerHTML = helixLabelRowHtml(helix, 4)
  return { root, owner: bindHelixLabelEditor(root, { helixId: helix.id, api, onError: vi.fn() }) }
}

describe('helix label editor', () => {
  it('shows the current label, or the index fallback as placeholder, escaped', () => {
    const { root } = mount({ id: 'h', label: 'A"<b>' }, {})
    const input = root.querySelector('#helix-label-input')
    expect(input.value).toBe('A"<b>')
    expect(input.placeholder).toBe('4')
    expect(root.querySelector('b')).toBeNull()
  })

  it('commits a trimmed label, and blank as null (index fallback)', async () => {
    const api = { setHelixLabel: vi.fn(async () => ({ ok: true })) }
    const { root, owner } = mount({ id: 'h', label: null }, api)
    const input = root.querySelector('#helix-label-input')
    input.value = '  Arm 2 '
    await owner.commit()
    input.value = '   '
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }))
    await Promise.resolve()
    expect(api.setHelixLabel.mock.calls).toEqual([['h', 'Arm 2'], ['h', null]])
  })

  it('reports a refused label', async () => {
    const onError = vi.fn()
    const root = document.createElement('div')
    root.innerHTML = helixLabelRowHtml({ id: 'h' }, 0)
    const owner = bindHelixLabelEditor(root, { helixId: 'h', api: { setHelixLabel: async () => null }, onError })
    expect(await owner.commit()).toBeNull()
    expect(onError).toHaveBeenCalledOnce()
  })
})
