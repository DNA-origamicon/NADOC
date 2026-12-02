import { describe, expect, it, vi } from 'vitest'
import { bindHelixTrackEditor, helixTrackRowHtml, occupiedRange } from './helix_track_editor.js'

const design = {
  helices: [{ id: 'h1', bp_start: 0, length_bp: 64, loop_skips: [{ bp_index: 40, delta: -1 }] }],
  strands: [{ domains: [{ helix_id: 'h1', start_bp: 31, end_bp: 8 }, { helix_id: 'h2', start_bp: 0, end_bp: 50 }] }],
  crossovers: [{ half_a: { helix_id: 'h1', index: 5 }, half_b: { helix_id: 'h2', index: 5 } }],
  forced_ligations: [],
}

function mount(api, onError = vi.fn()) {
  const root = document.createElement('div')
  root.innerHTML = helixTrackRowHtml(design.helices[0])
  const editor = bindHelixTrackEditor(root, { helixId: 'h1', design, api, onError })
  return { root, editor, onError }
}

describe('helix track editor', () => {
  it('finds the occupied range from domains, loops/skips and junction sites', () => {
    expect(occupiedRange(design, 'h1')).toEqual([5, 40])
    expect(occupiedRange(design, 'missing')).toBeNull()
  })

  it('prefills the current track and fills the occupied range on request', () => {
    const { root } = mount({ trimHelix: vi.fn() })
    expect(root.querySelector('#helix-trim-lo').value).toBe('0')
    expect(root.querySelector('#helix-trim-hi').value).toBe('63')
    root.querySelector('#helix-trim-fit-btn').click()
    expect([root.querySelector('#helix-trim-lo').value, root.querySelector('#helix-trim-hi').value]).toEqual(['5', '40'])
  })

  it('commits the entered range and reports refusals', async () => {
    const api = { trimHelix: vi.fn().mockResolvedValueOnce({ ok: true }).mockResolvedValueOnce(null) }
    const { root, editor, onError } = mount(api)
    root.querySelector('#helix-trim-lo').value = '4'
    root.querySelector('#helix-trim-hi').value = '41'
    expect(await editor.commit()).toEqual({ ok: true })
    expect(api.trimHelix).toHaveBeenCalledWith('h1', 4, 41)
    expect(await editor.commit()).toBeNull()
    expect(onError).toHaveBeenCalledTimes(1)
    root.querySelector('#helix-trim-lo').value = ''
    expect(await editor.commit()).toBeNull()
    expect(onError).toHaveBeenLastCalledWith('Enter whole bp numbers for both ends of the track.')
    expect(api.trimHelix).toHaveBeenCalledTimes(2)
  })
})
