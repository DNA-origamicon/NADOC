import { expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { createLinearPatternPreview } from './linear_pattern_preview.js'

it('draws sized cylinders and posed spheroids, replaces buffers and disposes resources', () => {
  const scene = new THREE.Scene(), preview = createLinearPatternPreview(scene)
  const packet = { cylinders: [{ start: [1, 2, 3], end: [5, 2, 3], radius: 1 }], ellipsoids: [
    { center: [1, 0, 0], radii: [2, 3, 4], transform: [[0, -1, 0, 10], [1, 0, 0, 20], [0, 0, 1, 30], [0, 0, 0, 1]] },
  ] }
  preview.update(packet)
  const [cylinder, sphere] = scene.children[0].children
  expect(cylinder.geometry.type).toBe('CylinderGeometry')
  expect(sphere.geometry.type).toBe('SphereGeometry')
  expect(sphere.material.type).toBe('MeshPhongMaterial')
  const solidMaterial = vi.spyOn(sphere.material, 'dispose')
  const matrix = new THREE.Matrix4(), point = new THREE.Vector3()
  cylinder.getMatrixAt(0, matrix)
  expect(point.set(0, -.5, 0).applyMatrix4(matrix).distanceTo(new THREE.Vector3(1, 2, 3))).toBeLessThan(1e-6)
  expect(point.set(0, .5, 0).applyMatrix4(matrix).distanceTo(new THREE.Vector3(5, 2, 3))).toBeLessThan(1e-6)
  sphere.getMatrixAt(0, matrix)
  expect(point.set(0, 0, 0).applyMatrix4(matrix).toArray()).toEqual([10, 21, 30])
  expect(point.set(1, 0, 0).applyMatrix4(matrix).toArray()).toEqual([10, 23, 30])
  const buffers = vi.spyOn(cylinder, 'dispose'), geometry = vi.spyOn(cylinder.geometry, 'dispose'), material = vi.spyOn(cylinder.material, 'dispose')
  preview.update({ ...packet, cylinders: [...packet.cylinders, ...packet.cylinders] })
  expect(scene.children[0].children[0]).toBe(cylinder)
  expect(cylinder.count).toBe(2)
  expect(buffers).not.toHaveBeenCalled()
  preview.clear(); expect(buffers).toHaveBeenCalledOnce(); expect(geometry).not.toHaveBeenCalled()
  preview.update(packet); preview.dispose()
  expect(geometry).toHaveBeenCalledOnce(); expect(material).toHaveBeenCalledOnce(); expect(solidMaterial).toHaveBeenCalledOnce()
  expect(scene.children).toHaveLength(0)
})
