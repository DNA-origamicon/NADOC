import { describe, it, expect } from 'vitest'
import { initForcesCard, FORCES_FIELD_IDS } from '../ui/forces_card.js'
import * as THREE from 'three'
import { arrowFaces, initEfieldPresentation } from './efield_presentation.js'

// Exercise the real shared card -> scene contract for every supported field card.
describe('presentation field arrow', () => {
  it('projects world direction into the current camera frame', () => {
    const camera = new THREE.PerspectiveCamera()
    const tip = () => arrowFaces([0, 1, 0], camera, false)[0].vertices[4]
    expect(tip().y).toBeCloseTo(52)
    camera.rotation.z = Math.PI / 2
    expect(tip().x).toBeCloseTo(52)
    expect(tip().y).toBeCloseTo(0)
  })
  it('omits hidden faces and agrees with solid-mesh depth at oblique and edge-on views', () => {
    const outline = new THREE.Shape()
    outline.moveTo(-12, -48)
    for (const [x, y] of [[12, -48], [12, 12], [30, 12], [0, 52], [-30, 12], [-12, 12]]) outline.lineTo(x, y)
    outline.closePath()
    // Independent triangulated solid is the visibility oracle, not SVG face order.
    const geometry = new THREE.ExtrudeGeometry(outline, { depth: 12, bevelEnabled: false, steps: 1 })
    geometry.translate(0, 0, -6)
    const material = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide })
    const solid = new THREE.Mesh(geometry, material)
    const raycaster = new THREE.Raycaster()
    let covered = 0
    const failures = []
    try {
      for (let az = 0; az < 360; az += 45) for (const el of [-90, -45, 0, 45, 90]) {
        const a = az * Math.PI / 180, e = el * Math.PI / 180
        const dir = new THREE.Vector3(Math.cos(e) * Math.cos(a), Math.sin(e), Math.cos(e) * Math.sin(a))
        solid.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir)
        solid.updateMatrixWorld(true)
        const faces = arrowFaces(dir.toArray(), null, true)
        const projected = faces.map(({ vertices: v }) => {
          expect(new THREE.Vector3().subVectors(v[1], v[0]).cross(new THREE.Vector3().subVectors(v[2], v[0])).z).toBeGreaterThan(0)
          return THREE.ShapeUtils.triangulateShape(v.map(p => new THREE.Vector2(p.x, p.y)), [])
            .map(indices => indices.map(i => v[i]))
        })
        for (let x = -50; x < 50; x += 5) for (let y = -55; y < 55; y += 5) {
          raycaster.set(new THREE.Vector3(x + 0.13, y + 0.17, 1000), new THREE.Vector3(0, 0, -1))
          const nearest = raycaster.intersectObject(solid)[0]?.point
          let painted = null
          for (const triangles of projected) for (const triangle of triangles) {
            const hit = raycaster.ray.intersectTriangle(...triangle, false, new THREE.Vector3())
            if (hit) { painted = hit; break }
          }
          if (nearest) covered++
          if (!!nearest !== !!painted || (nearest && Math.abs(nearest.z - painted.z) > 1e-4)) failures.push({ az, el, x, y })
        }
      }
      expect(covered).toBeGreaterThan(1000)
      expect(failures).toEqual([])
      expect(arrowFaces([0, 1, 0], null, true)).toHaveLength(1)
    } finally { geometry.dispose(); material.dispose() }
  })
  it.each(Object.keys(FORCES_FIELD_IDS))('%s toggles presentation without changing simulation parameters', engine => {
    const ids = FORCES_FIELD_IDS[engine]
    document.body.innerHTML = `<button id="${ids.toggle}"></button><div id="${ids.body}"><input id="${ids.enable}" type="checkbox"><input id="${ids.mag}"><div><input id="${ids.dirX}"><input id="${ids.dirY}"><input id="${ids.dirZ}"></div></div>`
    const canvas = document.createElement('canvas')
    document.body.appendChild(canvas)
    const renderer = initEfieldPresentation({ canvas })
    const send = (type, detail) => window.dispatchEvent(new CustomEvent(type, { detail }))
    try {
      const card = initForcesCard({ engine })
      send('nadoc:simulation-engine', { engine })
      const arrow = document.querySelector('.efield-presentation-overlay')
      const toggle = document.querySelector('.efield-presentation-toggle input')
      expect(document.getElementById(ids.dirX).parentElement.nextElementSibling).toBe(toggle.parentElement.parentElement)
      expect(toggle.checked).toBe(false)
      const before = card.getFieldSpec()
      toggle.click()
      expect(!arrow.hidden).toBe(true)
      expect(card.getFieldSpec()).toEqual(before)
      card.applyConfig({ field_pN: 2, dir: [1, 1, 1] })
      expect(arrow.querySelector('polygon').getAttribute('fill')).toBe('#ffdf00')
      document.querySelector('.efield-presentation-toggle button').click()
      const style = document.querySelector('[aria-label="Arrow style"]')
      style.value = 'thick'
      style.dispatchEvent(new Event('input', { bubbles: true }))
      expect(arrow.querySelectorAll('polygon').length).toBeGreaterThan(1)
      expect(arrow.querySelectorAll('polygon').length).toBeLessThan(9)
      const color = document.querySelector('[aria-label="Arrow color"]')
      color.value = '#00ff00'
      color.dispatchEvent(new Event('input', { bubbles: true }))
      expect([...arrow.querySelectorAll('polygon')].some(p => p.getAttribute('fill') === '#00ff00')).toBe(true)
      document.querySelector('.modal__close')?.click()
      document.getElementById(ids.toggle).click()
      document.getElementById(ids.toggle).click()
      expect(!arrow.hidden).toBe(true)
      send('nadoc:left-tab-change', { activeTab: 'photo' })
      expect(!arrow.hidden).toBe(true)
      send('nadoc:simulation-engine', { engine: 'blade' })
      expect(!arrow.hidden).toBe(false)
      send('nadoc:simulation-engine', { engine })
      expect(!arrow.hidden).toBe(true)
      send('nadoc:left-tab-change', { activeTab: 'design' })
      expect(!arrow.hidden).toBe(false)
      send('nadoc:left-tab-change', { activeTab: 'dynamics' })
      expect(!arrow.hidden).toBe(true)
      const spec = card.getFieldSpec()
      toggle.click()
      expect(!arrow.hidden).toBe(false)
      expect(card.getFieldSpec()).toEqual(spec)
    } finally {
      renderer.dispose()
      document.body.innerHTML = ''
    }
  })
})
