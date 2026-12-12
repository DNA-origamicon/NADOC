import { describe, expect, it, vi } from 'vitest'
import { observeAttachmentShaders } from '../../e2e/attachment_shader_observation.js'

function fixture() {
  let time = 0
  const raw = {}, program = { id: 1, cacheKey: 'phong,instanced,opaque', program: raw, usedTimes: 1 }
  const material = { id: 3, type: 'MeshPhongMaterial', userData: {} }
  const geometry = { id: 4, attributes: {} }, object = { id: 5, type: 'Mesh', material, geometry }
  const gl = { getProgramInfoLog: vi.fn(function (value) {
    expect(this).toBe(gl); expect(value).toBe(raw); time += 75; return 'native diagnostic'
  }), deleteProgram: vi.fn(function (value) { expect(this).toBe(gl); return value }) }
  const renderer = { info: { programs: [program] }, getContext: () => gl,
    properties: { has: () => true, get: () => ({ programs: new Map([[program.cacheKey, program]]) }) },
    renderBufferDirect: vi.fn(function (...args) {
      expect(this).toBe(renderer); expect(args[3]).toBe(material)
      expect(gl.getProgramInfoLog(raw)).toBe('native diagnostic'); return 'native draw result'
    }) }
  const scene = { traverse: fn => fn(object) }
  return { renderer, gl, raw, program, material, geometry, object, scene, now: () => time }
}

describe('test-only attachment shader observer', () => {
  it('preserves native calls and links a slow first use to its baseline program and material', () => {
    const f = fixture(), draw = f.renderer.renderBufferDirect, log = f.gl.getProgramInfoLog
    const observer = observeAttachmentShaders(f.renderer, f.scene, f.now)
    expect(observer.baseline().programs[0].examples[0].material.id).toBe(3)
    expect(f.renderer.renderBufferDirect({}, f.scene, f.geometry, f.material, f.object, null)).toBe('native draw result')
    const report = observer.finish()
    expect(report.events[0]).toMatchObject({ kind: 'getProgramInfoLog', durationMs: 75,
      presentAtBaseline: true, program: { id: 1 }, context: { material: { id: 3 }, object: { id: 5 } } })
    expect(report.events[0].closestBaselineKeys[0]).toMatchObject({ exactKey: true, changedCharacters: 0 })
    expect(draw).toHaveBeenCalledTimes(1); expect(log).toHaveBeenCalledTimes(1)
    expect(f.renderer.renderBufferDirect).toBe(draw); expect(f.gl.getProgramInfoLog).toBe(log)
  })

  it('distinguishes a changed key and records deletion without querying or retaining GPU programs', () => {
    const f = fixture(), observer = observeAttachmentShaders(f.renderer, f.scene, f.now)
    observer.baseline()
    const previous = f.program
    f.program = { ...previous, id: 2, cacheKey: 'phong,instanced,transparent' }
    f.renderer.info.programs = [f.program]
    f.renderer.renderBufferDirect({}, f.scene, f.geometry, f.material, f.object)
    expect(f.gl.deleteProgram(f.raw)).toBe(f.raw)
    const report = observer.finish()
    expect(report.events[0]).toMatchObject({ presentAtBaseline: false, program: { id: 2 } })
    expect(report.events[0].closestBaselineKeys[0]).toMatchObject({ exactKey: false,
      before: { excerpt: 'opaque' }, after: { excerpt: 'transparent' } })
    expect(report.events[1]).toMatchObject({ kind: 'deleteProgram', program: { id: 2 } })
    expect(f.program.usedTimes).toBe(1)
  })

  it('preserves native exceptions and restores wrappers after failure', () => {
    const f = fixture(), error = new Error('native GPU failure')
    f.gl.getProgramInfoLog = vi.fn(() => { throw error })
    const original = f.gl.getProgramInfoLog, draw = f.renderer.renderBufferDirect
    const observer = observeAttachmentShaders(f.renderer, f.scene, f.now)
    expect(() => f.renderer.renderBufferDirect({}, f.scene, f.geometry, f.material, f.object)).toThrow(error)
    observer.dispose(); observer.dispose()
    expect(original).toHaveBeenCalledTimes(1)
    expect(f.renderer.renderBufferDirect).toBe(draw); expect(f.gl.getProgramInfoLog).toBe(original)
  })
})
