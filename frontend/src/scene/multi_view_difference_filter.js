/** Cooperative comparison preparation; slider updates reuse geometry and GPU buffers. */
import * as THREE from 'three'
import { DIFFERENCE_TOLERANCE_NM } from './multi_view_differences.js'

export async function differenceYield(signal) {
  signal?.throwIfAborted()
  if (globalThis.scheduler?.yield) await globalThis.scheduler.yield()
  else await new Promise(resolve => setTimeout(resolve, 0))
  signal?.throwIfAborted()
}

// Check cancellation and give input/paint a turn every bounded batch.
const BATCH = 8192
// Atomic and nucleotide landmarks describe the same residue. Keep every measured
// distance for exact counts, but draw its largest displacement only once.
export function differenceSiteKey(key) {
  if (key.includes('/a/') || key.includes('/n/')) return key.slice(0, key.lastIndexOf('/')).replace('/a/', '/site/').replace('/n/', '/site/')
  return key
}
export async function prepareDifferenceFilter(scenes, signal, { referenceLabel = 'Pane' } = {}) {
  const groups = scenes.map(() => {
    const group = new THREE.Group(); group.name = 'multi-view-differences'; group.userData.overlay = true
    return group
  })
  const pairs = [], threshold = { value: DIFFERENCE_TOLERANCE_NM }
  let maxDistance = 0
  const dispose = () => {
    for (const group of groups) {
      group.removeFromParent()
      group.traverse(node => { node.geometry?.dispose(); node.material?.dispose() })
    }
  }
  const add = (group, positions, distances, color, lines = false) => {
    if (!positions.length) return
    const geometry = new THREE.BufferGeometry()
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
    if (distances) geometry.setAttribute('differenceDistance', new THREE.Float32BufferAttribute(distances, 1))
    const material = lines
      ? new THREE.LineBasicMaterial({ color, depthTest: false, depthWrite: false, transparent: true, opacity: .65 })
      : new THREE.PointsMaterial({ color, size: 5, sizeAttenuation: false, depthTest: false, depthWrite: false })
    if (distances) {
      // One uniform changes filtering; positions are uploaded only once per state pair.
      material.onBeforeCompile = shader => {
        shader.uniforms.differenceLimit = threshold
        shader.vertexShader = `uniform float differenceLimit; attribute float differenceDistance; varying float vDifferenceDistance;\n${shader.vertexShader}`
          .replace('#include <begin_vertex>', '#include <begin_vertex>\nvDifferenceDistance = differenceDistance;')
          .replace('#include <project_vertex>', '#include <project_vertex>\nif (differenceDistance <= differenceLimit) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);')
        shader.fragmentShader = `uniform float differenceLimit; varying float vDifferenceDistance;\n${shader.fragmentShader}`
          .replace('void main() {', 'void main() {\nif (vDifferenceDistance <= differenceLimit) discard;')
      }
      material.customProgramCacheKey = () => 'multi-view-distance-filter-v1'
    }
    const object = lines ? new THREE.LineSegments(geometry, material) : new THREE.Points(geometry, material)
    object.renderOrder = lines ? 999 : 1000
    group.add(object)
  }
  try {
    await differenceYield(signal)
    for (let i = 1; i < scenes.length; i++) {
      const reference = scenes[0].comparisonGeometry, candidate = scenes[i].comparisonGeometry
      const aPositions = [], bPositions = [], vectors = [], distances = [], markerDistances = [], vectorDistances = [], markers = new Map()
      const onlyA = [], onlyB = [], edges = []
      let batch = 0
      for (const [key, a] of reference.points) {
        const b = candidate.points.get(key)
        if (!b) onlyA.push(...a)
        else {
          const dx = a[0] - b[0], dy = a[1] - b[1], dz = a[2] - b[2]
          const distance = Math.sqrt(dx * dx + dy * dy + dz * dz)
          if (distance > DIFFERENCE_TOLERANCE_NM) {
            distances.push(distance)
            const site = differenceSiteKey(key), previous = markers.get(site)
            if (!previous || distance > previous.distance) markers.set(site, { a, b, distance })
            maxDistance = Math.max(maxDistance, distance)
          }
        }
        if (++batch % BATCH === 0) await differenceYield(signal)
      }
      for (const [key, b] of candidate.points) {
        if (!reference.points.has(key)) onlyB.push(...b)
        if (++batch % BATCH === 0) await differenceYield(signal)
      }
      for (const [source, other] of [[reference, candidate], [candidate, reference]]) {
        for (const [key, pair] of source.edges) {
          if (!other.edges.has(key)) edges.push(...source.points.get(pair[0]), ...source.points.get(pair[1]))
          if (++batch % BATCH === 0) await differenceYield(signal)
        }
      }
      for (const { a, b, distance } of markers.values()) {
        aPositions.push(...a); bPositions.push(...b); vectors.push(...a, ...b)
        markerDistances.push(distance); vectorDistances.push(distance, distance)
        if (++batch % BATCH === 0) await differenceYield(signal)
      }
      markers.clear()
      // Sort small bounded blocks once. Slider counts then need only a binary
      // search per block, rather than visiting every atom and yielding each frame.
      const sorted = new Float32Array(distances), blocks = []
      for (let start = 0; start < sorted.length; start += BATCH) {
        const block = sorted.subarray(start, start + BATCH); block.sort(); blocks.push(block)
        await differenceYield(signal)
      }
      pairs.push({ blocks, oneSided: (onlyA.length + onlyB.length) / 3, bonds: edges.length / 6 })
      for (const [index, positions, own, other] of [[0, aPositions, onlyA, onlyB], [i, bPositions, onlyB, onlyA]]) {
        add(groups[index], positions, markerDistances, 0xff4fce)
        await differenceYield(signal)
        add(groups[index], vectors, vectorDistances, 0xff4fce, true)
        await differenceYield(signal)
        add(groups[index], own, null, 0x39e6ee)
        add(groups[index], other, null, 0xffac45)
        add(groups[index], edges, null, 0xffac45, true)
      }
    }
    await differenceYield(signal)
    return {
      maxDistance,
      async apply(limit, updateSignal) {
        const value = Math.fround(Math.max(DIFFERENCE_TOLERANCE_NM, Number(limit) || 0))
        const summaries = []
        await differenceYield(updateSignal)
        for (let i = 0; i < pairs.length; i++) {
          const pair = pairs[i]
          let count = 0
          for (const block of pair.blocks) {
            let lo = 0, hi = block.length
            while (lo < hi) {
              const mid = (lo + hi) >>> 1
              if (block[mid] <= value) lo = mid + 1
              else hi = mid
            }
            count += block.length - lo
          }
          summaries.push(`1 ↔ ${i + 2}: ${count} moved, ${pair.oneSided} one-sided sites, ${pair.bonds} changed bonds`)
        }
        updateSignal?.throwIfAborted()
        threshold.value = value
        groups.forEach((group, i) => { if (!group.parent) scenes[i].add(group); group.visible = true })
        return `${summaries.join('; ')}. Showing displacement > ${value.toFixed(3)} nm. Magenta: moved; cyan: only in this state; amber: other state / changed bonds. Markers show the largest displacement per nucleotide/residue. Additions, removals and changed bonds are always shown. ${referenceLabel} 1 is the reference.`
      },
      hide() { for (const group of groups) group.visible = false },
      dispose,
    }
  } catch (error) { dispose(); throw error }
}
