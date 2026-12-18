import { expect, it, vi } from 'vitest'
import { BufferGeometry, Float32BufferAttribute, Vector3 } from 'three'
import { domainTube } from './domain_tube_cache.js'

it('reuses only exact capped paths and isolates live attributes and sweep flags', () => {
  const build = vi.fn(() => {
    const geo = new BufferGeometry()
    geo.setAttribute('position', new Float32BufferAttribute([1,2,3],3))
    geo.userData.sweepBodyIndexCount = 4
    return geo
  })
  const points = [new Vector3(1,2,3)]
  const first = domainTube(points, 1, build)
  first.attributes.position.setX(0, 17)
  first.userData.sweepBodyIndexCount = 0
  first.dispose()
  const second = domainTube(points, 1, build)
  expect(second.attributes.position.getX(0)).toBe(1)
  expect(second.userData.sweepBodyIndexCount).toBe(4)
  domainTube(points, 2, build)
  points[0].x += Number.EPSILON
  domainTube(points, 1, build)
  expect(build).toHaveBeenCalledTimes(3)
})
