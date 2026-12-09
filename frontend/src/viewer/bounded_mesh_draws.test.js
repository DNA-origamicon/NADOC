import { describe, it, expect, vi } from 'vitest'
import { BufferGeometry } from 'three'
import { installBoundedMeshDraws, MAX_MESH_DRAW_INDICES as LIMIT } from './bounded_mesh_draws.js'

function fixture(count, { indexed = true, object = { isMesh: true }, material = {} } = {}) {
  const geometry = new BufferGeometry(), calls = []
  // Counts alone exercise submission limits without allocating a giant fixture.
  if (indexed) geometry.index = { count }
  else geometry.attributes.position = { count }
  const renderer = { renderBufferDirect: vi.fn(function (...args) {
    expect(this).toBe(renderer)
    calls.push({ range: { ...geometry.drawRange }, args })
  }) }
  installBoundedMeshDraws(renderer)
  return { geometry, renderer, calls, render: group => renderer.renderBufferDirect(null, null, geometry, material, object, group) }
}

describe('bounded mesh submissions', () => {
  it.each([true, false])('preserves all 24HB indices in bounded draws (indexed=%s)', indexed => {
    const f = fixture(42_018_990, { indexed })
    f.render()
    expect(f.calls.map(c => c.range)).toEqual([
      { start: 0, count: LIMIT }, { start: LIMIT, count: 42_018_990 - LIMIT },
    ])
    expect(f.calls.every(c => c.range.count <= 30_000_000 && c.range.count % 3 === 0)).toBe(true)
    expect(f.geometry.drawRange).toEqual({ start: 0, count: Infinity })
  })
  it('intersects groups and draw ranges without drawing adjacent materials', () => {
    const f = fixture(LIMIT * 4)
    f.geometry.setDrawRange(6, LIMIT * 2)
    const group = { start: 9, count: LIMIT * 3, materialIndex: 1 }
    f.render(group)
    expect(f.calls.map(c => c.range)).toEqual([
      { start: 9, count: LIMIT }, { start: 9 + LIMIT, count: LIMIT - 3 },
    ])
    expect(f.calls.every(c => c.args[5] === group)).toBe(true)
    expect(f.geometry.drawRange).toEqual({ start: 6, count: LIMIT * 2 })
  })
  it('accounts for the doubled wireframe index count', () => {
    const f = fixture(LIMIT, { material: { wireframe: true } })
    f.render()
    expect(f.calls.map(c => c.range)).toEqual([
      { start: 0, count: LIMIT / 2 }, { start: LIMIT / 2, count: LIMIT / 2 },
    ])
  })
  it('restores ranges on renderer failure', () => {
    const f = fixture(LIMIT * 2)
    f.renderer = { renderBufferDirect() { throw Error('GPU failure') } }
    installBoundedMeshDraws(f.renderer)
    expect(() => f.renderer.renderBufferDirect(null, null, f.geometry, {}, { isMesh: true })).toThrow('GPU failure')
    expect(f.geometry.drawRange).toEqual({ start: 0, count: Infinity })
  })
  it('leaves small meshes and non-mesh or multi-draw objects alone; installation is idempotent', () => {
    for (const f of [fixture(3), fixture(LIMIT * 2, { object: { isLine: true } }),
      fixture(LIMIT * 2, { object: { isMesh: true, isBatchedMesh: true } })]) {
      const draw = f.renderer.renderBufferDirect
      installBoundedMeshDraws(f.renderer)
      expect(f.renderer.renderBufferDirect).toBe(draw)
      f.render()
      expect(f.calls).toHaveLength(1)
      expect(f.calls[0].range).toEqual({ start: 0, count: Infinity })
    }
  })
})
