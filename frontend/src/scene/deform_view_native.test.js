import { expect, it, vi, afterEach } from 'vitest'
import { initDeformView } from './deform_view.js'
import { getStraightGeometry } from '../api/client.js'
import { store } from '../state/store.js'
import {geometryLoads} from './geometry_loads.js'
vi.mock('../api/client.js',()=>({getStraightGeometry:vi.fn(async()=>{})}))
vi.mock('../state/store.js',()=>({store:{subscribe:vi.fn(),setState:vi.fn()}}))
afterEach(()=>{vi.clearAllMocks();vi.unstubAllGlobals()})
it('keeps exports waiting until the display transition restores axis visibility',async()=>{
 let frame
 vi.stubGlobal('requestAnimationFrame',fn=>{frame=fn;return 1})
 vi.stubGlobal('cancelAnimationFrame',vi.fn())
 const renderer={setAxisShaftMode:vi.fn(),applyDeformLerp:vi.fn()},view=initDeformView(renderer)
 try{
  await view.activate()
  expect(geometryLoads.getState().busy).toBe(true)
  expect(renderer.setAxisShaftMode).toHaveBeenLastCalledWith('hidden')
  frame(performance.now()+501)
  expect(renderer.setAxisShaftMode).toHaveBeenLastCalledWith('deformed')
  expect(geometryLoads.getState().busy).toBe(false)
  view.deactivate();expect(geometryLoads.getState().busy).toBe(true)
  view.setT(.5);expect(geometryLoads.getState().busy).toBe(false)
 }finally{view.dispose()}
})
it('applies the final native pose only after straight geometry is ready without animation frames',async()=>{
 let ready
 getStraightGeometry.mockImplementationOnce(()=>new Promise(resolve=>{ready=resolve}))
 vi.stubGlobal('requestAnimationFrame',()=>{throw Error('Native pose must not await browser frames')})
 const renderer={setAxisShaftMode:vi.fn(),applyDeformLerp:vi.fn()}
 const view=initDeformView(renderer)
 view.deactivate({animate:false})
 expect(view.getT()).toBe(0)
 expect(store.setState).toHaveBeenLastCalledWith({deformVisuActive:false})
 const pending=view.activate({animate:false})
 expect(view.getT()).toBe(0)
 ready();await pending
 expect(view.getT()).toBe(1)
 expect(renderer.setAxisShaftMode).toHaveBeenLastCalledWith('deformed')
 expect(store.setState).toHaveBeenLastCalledWith({deformVisuActive:true})
})

it('keeps authoritative identity geometry without rewriting every rendered nucleotide', async () => {
  const renderer = { setAxisShaftMode: vi.fn(), applyDeformLerp: vi.fn() }
  initDeformView(renderer)
  const subscriptions = store.subscribe.mock.calls.map(([fn]) => fn)
  const design = { helices: [], strands: [], deformations: [], cluster_transforms: [] }
  const old = { currentDesign: design, currentGeometry: [], straightGeometry: [], currentHelixAxes: {}, straightHelixAxes: {} }
  const next = { ...old, currentGeometry: [], straightGeometry: [] }
  await subscriptions[0](next, old)
  await subscriptions[1](next, old)
  expect(renderer.applyDeformLerp).not.toHaveBeenCalled()
  expect(renderer.setAxisShaftMode).toHaveBeenCalled()
})

it('applies a posed geometry batch once, and still applies standalone straight updates', async () => {
  const renderer = { setAxisShaftMode: vi.fn(), applyDeformLerp: vi.fn() }
  initDeformView(renderer)
  const subscriptions = store.subscribe.mock.calls.map(([fn]) => fn)
  const design = { helices: [], strands: [], deformations: [{}], cluster_transforms: [] }
  const old = { currentDesign: design, currentGeometry: [], straightGeometry: [], currentHelixAxes: {}, straightHelixAxes: {} }
  const next = { ...old, currentGeometry: [], straightGeometry: [] }
  await subscriptions[0](next, old)
  expect(renderer.applyDeformLerp).not.toHaveBeenCalled()
  await subscriptions[1](next, old)
  expect(renderer.applyDeformLerp).toHaveBeenCalledTimes(1)
  await subscriptions[0]({ ...next, straightGeometry: [] }, next)
  expect(renderer.applyDeformLerp).toHaveBeenCalledTimes(2)
})

it('retains freshly built native matrices while updating dependent overlays', async () => {
  const renderer = { setAxisShaftMode: vi.fn(), applyDeformLerp: vi.fn(), consumeNativePoseBatch: vi.fn(() => true) }
  const blunt = { applyDeformLerp: vi.fn() }
  const view = initDeformView(renderer, () => blunt)
  try {
    const subscriptions = store.subscribe.mock.calls.map(([fn]) => fn)
    const design = { helices: [], strands: [], deformations: [{}], cluster_transforms: [] }
    const old = { currentDesign: design, currentGeometry: [], straightGeometry: [], currentHelixAxes: {}, straightHelixAxes: {} }
    const next = { ...old, currentGeometry: [], straightGeometry: [] }
    await subscriptions[0](next, old)
    await subscriptions[1](next, old)
    expect(renderer.consumeNativePoseBatch).toHaveBeenCalledWith(next.currentGeometry, next.currentDesign)
    expect(renderer.applyDeformLerp).not.toHaveBeenCalled()
    expect(blunt.applyDeformLerp).toHaveBeenCalledTimes(1)
    // Unfolding still requires restoring positions, even with a fresh mesh.
    await subscriptions[1]({ ...next, unfoldActive: true }, old)
    expect(renderer.applyDeformLerp).toHaveBeenCalledTimes(1)
    view.setT(0)
    renderer.applyDeformLerp.mockClear()
    await subscriptions[1](next, old)
    expect(renderer.applyDeformLerp).toHaveBeenCalledTimes(1)
  } finally { view.dispose() }
})
