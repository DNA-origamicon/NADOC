/** Read-only branch projections rendered entirely outside the active editor. */
import * as THREE from 'three'
import { comparisonGeometry } from './multi_view_differences.js'
import { buildAssemblyVisualization } from './assembly_visualization.js'

export function createMultiViewSource({ request, store, scene }) {
  const selection = panel => ({ assembly: !!store.getState().assemblyActive,
    instance_id: panel.instanceId || null, loadout_id: panel.loadoutId || null,
    position: panel.position ?? null })
  const read = async (path, body) => {
    let failure
    const result = await request('POST', path, body, { suppressBusy: true,
      onError: (_status, detail) => { failure = typeof detail === 'string' ? detail : detail?.message },
    })
    if (!result) throw new Error(failure || 'Could not load comparison state')
    return result
  }
  return {
    options: panel => read('/multi-view/options', selection(panel)),
    async build(panel) {
      const payload = await read('/multi-view/preview', {
        ...selection(panel), representation: panel.representation,
        ...(panel.includeComparison ? { include_comparison: true } : {}),
      })
      if (!payload) throw new Error('Could not load comparison state')
      // Validate before allocating GPU resources. Navigation alone needs only axes.
      const geometry = comparisonGeometry(payload, { coordinates: !!panel.includeComparison })
      // An identity instance is a rendering adapter, never an authored assembly.
      const assembly = payload.assembly ?? { instances: [{ id: 'part', visible: true,
        source: { type: 'inline', design: payload.part.design },
        transform: { values: new THREE.Matrix4().toArray() } }], groups: [] }
      const records = payload.instances ?? { part: payload.part }
      const api = {
        getAssemblyGeometry: async () => ({ instances: records }),
        getInstanceGeometry: async id => records[id],
        getInstanceAtomisticGeometry: async id => records[id].atoms,
        getInstanceProteinGeometry: async id => records[id].proteins,
        getInstanceSurfaceGeometry: async id => records[id].surface,
        getInstanceBendCenters: async () => ({ bend_centers: [] }),
        getLinkerGeometry: async () => payload.linkers ?? { nucleotides: [], helix_axes: {} },
      }
      const lighting = new THREE.Scene()
      lighting.background = scene.background
      for (const node of scene.children) if (node.isLight) lighting.add(node.clone())
      const result = await buildAssemblyVisualization({
        state: { ...store.getState(), currentAssembly: { ...assembly, view_volumes: [] } },
        api, sourceScene: lighting, representation: panel.representation, coloring: panel.coloring,
      })
      result.navigationSegments = geometry.navigationSegments
      if (panel.includeComparison) result.comparisonGeometry = geometry
      return result
    },
  }
}
