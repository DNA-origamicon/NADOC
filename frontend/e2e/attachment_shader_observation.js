// Test-only shader attribution. Every native draw/GL call is forwarded unchanged;
// no shader is compiled, warmed, queried or retained by this observer.
export function observeAttachmentShaders(renderer, scene, now = () => performance.now()) {
  const gl = renderer.getContext(), originalDraw = renderer.renderBufferDirect
  const originalLog = gl.getProgramInfoLog, originalDelete = gl.deleteProgram
  const events = [], draws = [], known = new WeakMap(), baselinePrograms = new Map()
  let active = null, phase = 'setup', baselineAt = null, stopped = false, dropped = 0
  const fingerprint = value => {
    const text = String(value ?? '')
    let hash = 2166136261
    for (let i = 0; i < text.length; i++) hash = Math.imul(hash ^ text.charCodeAt(i), 16777619)
    return { hash: (hash >>> 0).toString(16).padStart(8, '0'), length: text.length }
  }
  const functionFingerprint = fn => fingerprint(typeof fn === 'function' ? Function.prototype.toString.call(fn) : '')
  const programRecord = program => {
    if (!program) return null
    const row = { id: program.id, name: program.name, type: program.type,
      key: fingerprint(program.cacheKey), usedTimes: program.usedTimes }
    if (program.program) known.set(program.program, { row, key: program.cacheKey })
    return row
  }
  const describe = context => {
    if (!context) return null
    const { material, object, geometry } = context
    const ancestors = []
    for (let node = object; node && ancestors.length < 5; node = node.parent)
      ancestors.push({ id: node.id, name: node.name, type: node.type })
    return {
      material: { id: material.id, name: material.name, type: material.type, version: material.version,
        transparent: material.transparent, opacity: material.opacity, side: material.side,
        depthWrite: material.depthWrite, vertexColors: material.vertexColors,
        alphaTest: material.alphaTest, alphaHash: material.alphaHash,
        blending: material.blending, forceSinglePass: material.forceSinglePass,
        onBeforeCompile: functionFingerprint(material.onBeforeCompile),
        customProgramCacheKey: functionFingerprint(material.customProgramCacheKey),
        defines: material.defines ? { ...material.defines } : null,
        instanceAlphaPatch: Boolean(material.userData?.instanceAlphaPatch),
        selectionTint: Boolean(material.userData?.selectionTint) },
      object: { id: object.id, name: object.name, type: object.type,
        instanced: Boolean(object.isInstancedMesh), count: object.count, ancestors },
      geometry: { id: geometry.id, type: geometry.type,
        attributes: Object.entries(geometry.attributes ?? {}).map(([name, value]) =>
          ({ name, itemSize: value.itemSize, count: value.count, normalized: value.normalized })) },
    }
  }
  const findProgram = raw => {
    const live = renderer.info.programs.find(program => program.program === raw)
    if (live) programRecord(live)
    return known.get(raw)
  }
  const differences = key => [...baselinePrograms.values()].map(({ key: previous, row }) => {
    let prefix = 0, suffix = 0
    while (prefix < Math.min(key.length, previous.length) && key[prefix] === previous[prefix]) prefix++
    while (suffix < Math.min(key.length, previous.length) - prefix &&
      key[key.length - suffix - 1] === previous[previous.length - suffix - 1]) suffix++
    const before = previous.slice(prefix, previous.length - suffix), after = key.slice(prefix, key.length - suffix)
    return { baselineProgramId: row.id, baselineKey: row.key, exactKey: previous === key,
      changedCharacters: before.length + after.length, commonPrefix: prefix, commonSuffix: suffix,
      before: { ...fingerprint(before), excerpt: before.slice(0, 160) },
      after: { ...fingerprint(after), excerpt: after.slice(0, 160) } }
  }).sort((a, b) => a.changedCharacters - b.changedCharacters).slice(0, 3)
  const observe = fn => { try { fn() } catch { /* diagnostics cannot alter native rendering */ } }

  function draw(camera, drawScene, geometry, material, object, group) {
    const previous = active, startedAt = now()
    active = { material, object, geometry }
    try { return originalDraw.call(this, camera, drawScene, geometry, material, object, group) }
    finally {
      const completedAt = now()
      observe(() => {
        if (completedAt - startedAt >= 2) {
          if (draws.length < 300) draws.push({ phase, startedAt, completedAt,
            durationMs: completedAt - startedAt, context: describe(active) })
          else dropped++
        }
      })
      active = previous
    }
  }
  function getProgramInfoLog(...args) {
    const startedAt = now()
    try { return originalLog.apply(this, args) }
    finally {
      const completedAt = now()
      observe(() => {
        if (events.length >= 300) { dropped++; return }
        const program = findProgram(args[0])
        events.push({ kind: 'getProgramInfoLog', phase, startedAt, completedAt,
          durationMs: completedAt - startedAt, program: program?.row ?? null,
          presentAtBaseline: program ? baselinePrograms.has(program.row.id) : null,
          closestBaselineKeys: program && baselineAt !== null ? differences(program.key) : [],
          context: describe(active) })
      })
    }
  }
  function deleteProgram(...args) {
    observe(() => {
      if (events.length >= 300) { dropped++; return }
      events.push({ kind: 'deleteProgram', phase, startedAt: now(), program: findProgram(args[0])?.row ?? null })
    })
    return originalDelete.apply(this, args)
  }
  renderer.renderBufferDirect = draw
  gl.getProgramInfoLog = getProgramInfoLog
  gl.deleteProgram = deleteProgram

  return {
    baseline() {
      const startedAt = now(), examples = new Map()
      for (const program of renderer.info.programs) {
        const row = programRecord(program)
        baselinePrograms.set(row.id, { row, key: program.cacheKey })
      }
      scene.traverse(object => {
        for (const material of Array.isArray(object.material) ? object.material : [object.material]) {
          if (!material || !object.geometry || !renderer.properties.has(material)) continue
          const programs = renderer.properties.get(material).programs
          for (const program of programs?.values() ?? []) {
            const rows = examples.get(program.id) ?? []
            if (rows.length < 3) rows.push(describe({ material, object, geometry: object.geometry }))
            examples.set(program.id, rows)
          }
        }
      })
      baselineAt = now(); phase = 'attachment'
      return { startedAt, completedAt: baselineAt, durationMs: baselineAt - startedAt,
        programs: [...baselinePrograms.values()].map(({ row }) => ({ ...row, examples: examples.get(row.id) ?? [] })) }
    },
    finish() {
      const finalPrograms = renderer.info.programs.map(programRecord)
      this.dispose()
      return { baselineAt, events, draws, dropped, finalPrograms }
    },
    dispose() {
      if (stopped) return
      stopped = true
      if (renderer.renderBufferDirect === draw) renderer.renderBufferDirect = originalDraw
      if (gl.getProgramInfoLog === getProgramInfoLog) gl.getProgramInfoLog = originalLog
      if (gl.deleteProgram === deleteProgram) gl.deleteProgram = originalDelete
    },
  }
}
