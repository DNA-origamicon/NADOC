import {it,expect,vi} from 'vitest'
import * as THREE from 'three'
vi.mock('./path_trace_snapshot.js',()=>({traceSnapshotAsync:vi.fn(async()=>({dispose:vi.fn()}))}))
vi.mock('./path_trace_environment.js',()=>({traceEnvironment:()=>({dispose:vi.fn()})}))
vi.mock('./path_trace_native_payload.js',()=>({
  nativeTracePayload:()=>({meshes:[],emitters:[],volumes:[],lights:[],rotation:[0,0,0]}),
  nativeTraceLighting:()=>({lights:[],rotation:[0,0,0]}),
}))
import {traceSnapshotAsync} from './path_trace_snapshot.js'
import {createDedicatedPackageEngine} from './dedicated_package_engine.js'

it('packages geometry once and sends moving camera requests without a native session',async()=>{
  traceSnapshotAsync.mockClear()
  const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(),packageRequest=vi.fn()
  const options={scene,camera,renderer:{},width:16,height:16,viewHeight:16,settings:{pathTraceAdaptive:false},packageRequest}
  const engine=await createDedicatedPackageEngine(options)
  await engine.advance(16)
  expect(packageRequest.mock.calls[0][0]).toHaveProperty('meshes')
  camera.position.x=4;camera.updateMatrixWorld(true)
  await engine.update(options);engine.reset(camera,16,16);await engine.advance(16)
  const request=packageRequest.mock.calls[1][0]
  expect(request.reuse_scene).toBe(true);expect(request.camera.matrix[12]).toBe(4)
  expect(request).not.toHaveProperty('meshes');expect(traceSnapshotAsync).toHaveBeenCalledTimes(1)
  expect(engine.diagnostics.packageOnly).toBe(true)
  expect(engine.diagnostics.samples).toBe(0)
  engine.dispose()
})
