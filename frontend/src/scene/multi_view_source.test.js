import { expect, it, vi } from 'vitest'
import * as THREE from 'three'
import { createMultiViewSource } from './multi_view_source.js'
import { buildAssemblyVisualization } from './assembly_visualization.js'
vi.mock('./assembly_visualization.js', () => ({ buildAssemblyVisualization: vi.fn(async args => args) }))

it('renders only the requested branch payload through a private renderer adapter', async () => {
  const part = { design: { id: 'alternate', feature_log: [{ label: 'Create' }] }, nucleotides: [], helix_axes: [], atoms: { atoms: ['alternate'] } }
  const request = vi.fn(async () => ({ part }))
  const current = { currentDesign: { id: 'live' }, assemblyActive: false }
  const source = createMultiViewSource({ request, store: { getState: () => current }, scene: new THREE.Scene() })
  const result = await source.build({ loadoutId: 'branch', position: 0, representation: 'stick', coloring: 'strand' })
  expect(request).toHaveBeenCalledWith('POST', '/multi-view/preview', {
    assembly: false, instance_id: null, loadout_id: 'branch', position: 0, representation: 'stick',
  }, expect.objectContaining({ suppressBusy: true }))
  expect(await result.api.getInstanceGeometry('part')).toBe(part)
  expect(await result.api.getInstanceAtomisticGeometry('part')).toBe(part.atoms)
  expect(current.currentDesign.id).toBe('live')
  expect(buildAssemblyVisualization).toHaveBeenCalledOnce()
})
