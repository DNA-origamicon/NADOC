/** Scene preparation only. Produces native requests; never claims to trace rays. */
import * as THREE from 'three'
import {traceSnapshotAsync} from './path_trace_snapshot.js'
import {traceEnvironment} from './path_trace_environment.js'
import {nativeTracePayload,nativeTraceLighting} from './path_trace_native_payload.js'
import {nativeTraceVolumes,nativeVolumeKey} from './path_trace_volumes.js'
import {traceOutputKey} from './path_trace_output.js'

export async function createDedicatedPackageEngine(options){
  let camera,settings,width,height,payload,pending={},uploaded=false,key=null,volumeKey=null,samples=0
  const renderer=options.renderer,identity=new THREE.Camera()
  async function update(next){
    const wanted=traceOutputKey({scene:next.scene,camera:identity,settings:next.settings,
      width:next.width,height:next.height,viewHeight:next.viewHeight,ignoreTraceLighting:true,ignoreEM:true})
    if(key!==wanted){
      const snapshot=await traceSnapshotAsync(next.scene,next.camera,next.viewHeight,{compactEM:true,signal:next.signal})
      let env
      try{env=traceEnvironment(renderer,next.scene,next.settings);payload=nativeTracePayload(snapshot,env,next.scene,next.settings)}
      finally{snapshot.dispose();env?.dispose()}
      if(payload.emitters.length)throw new Error('Dedicated preparation currently supports Smooth EM, not point-cloud emitters.')
      key=wanted;volumeKey=nativeVolumeKey(payload.volumes);uploaded=false;pending={}
    }else{
      const volumes=nativeTraceVolumes(next.scene),nextKey=nativeVolumeKey(volumes)
      pending={...nativeTraceLighting(next.scene),...(nextKey===volumeKey?{}:{volumes,smoothEM:volumes.length>0})}
      volumeKey=nextKey
    }
    camera=next.camera;settings=next.settings;width=next.width;height=next.height;samples=0
  }
  const api={update,reset(c,w,h){camera=c;width=w;height=h;samples=0},get samples(){return samples},ready:()=>true,
    get diagnostics(){return {backend:'dedicated-package',packageOnly:true,samples:0}},
    async advance(count){
      options.signal?.throwIfAborted()
      await options.packageRequest({...(uploaded?{reuse_scene:true,...pending}:payload),width,height,samples:count,
        sample_offset:0,sample_total:count,adaptive_sampling:!!settings.pathTraceAdaptive,
        camera:{matrix:camera.matrixWorld.toArray(),projection:camera.projectionMatrix.toArray(),orthographic:!!camera.isOrthographicCamera}})
      uploaded=true;payload=null;pending={};samples=count
    },
    draw(target){
      const previous=renderer.getRenderTarget(),color=renderer.getClearColor(new THREE.Color()),alpha=renderer.getClearAlpha()
      try{renderer.setRenderTarget(target);renderer.setClearColor(0,0);renderer.clear()}
      finally{renderer.setRenderTarget(previous);renderer.setClearColor(color,alpha)}
    },dispose(){payload=null;pending={}},
  }
  await update(options);return api
}
