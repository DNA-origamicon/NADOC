import { expect, it, vi } from 'vitest'
import { createMockStore } from '../test-helpers/mock_store.js'
const layers=vi.hoisted(()=>({
  locations:{isVisible:()=>false,rebuild:vi.fn()},
  links:{rebuild:vi.fn()},
  flex:{rebuild:vi.fn()},markers:{rebuild:vi.fn()},
}))
vi.mock('./overhang_locations.js',()=>({initOverhangLocations:()=>layers.locations}))
vi.mock('./overhang_link_arcs.js',()=>({initOverhangLinkArcs:()=>layers.links}))
vi.mock('./flexible_arcs.js',()=>({initFlexibleArcs:()=>layers.flex}))
vi.mock('./unligated_crossover_markers.js',()=>({initUnligatedCrossoverMarkers:()=>layers.markers}))
vi.mock('./overhang_maps.js',()=>({buildSpecMap:()=>new Map(),buildDomainMapFromDesign:()=>new Map(),buildJunctionMapFromDomains:()=>new Map(),buildRootMap:()=>new Map()}))
import { initOverhangSceneSync } from './overhang_scene_sync.js'

it('annotation edits retain live connector buffers; geometry edits still rebuild them',()=>{
  const design={id:'d',annotations:[]}, geometry=[{id:'base'}]
  const store=createMockStore({currentDesign:design,currentGeometry:geometry})
  initOverhangSceneSync({scene:{},store,designRenderer:{getHelixCtrl:()=>null},assemblyRenderer:{onRebuildComplete:vi.fn()}})
  vi.clearAllMocks()
  store.setState({currentDesign:{...design,annotations:[{id:'note',highlight_type:'silhouette'}]}})
  store.setState({currentDesign:{...store.getState().currentDesign,annotations_enabled:false}})
  for(const layer of [layers.links,layers.flex,layers.markers]) expect(layer.rebuild).not.toHaveBeenCalled()
  store.setState({currentGeometry:[{id:'moved-base'}]})
  for(const layer of [layers.links,layers.flex,layers.markers]) expect(layer.rebuild).toHaveBeenCalledOnce()
})

it('rebuilds visible arrows with the canonical geometry and the current interpolation value', () => {
  const currentDesign = { helices: [] }, currentGeometry = [], straightGeometry = []
  const store = createMockStore({ currentDesign, currentGeometry, straightGeometry })
  const sync = initOverhangSceneSync({ scene: {}, store, designRenderer: { getHelixCtrl: () => null },
    assemblyRenderer: { onRebuildComplete: vi.fn() }, getDeformT: () => 0.35 })
  const visible = vi.spyOn(layers.locations, 'isVisible').mockReturnValue(true)
  try {
    sync.rebuildLocations()
    expect(layers.locations.rebuild).toHaveBeenCalledWith(currentDesign, currentGeometry, {
      candidateGeometry: straightGeometry, deformT: 0.35,
    })
  } finally { visible.mockRestore() }
})
