/** Freeze known-frame display depth and shared shaders for native movie rendering.
 * This is a derived graphics package, never an authored molecular document. */
import * as THREE from 'three'
import {FullScreenQuad} from 'three/addons/postprocessing/Pass.js'
import {acquireVolumeDepth} from '../em_volume_depth.js'
import {volumeVertex,volumeFragment} from '../em_volume_shader.js'
import {TRACE_DENOISE_FRAGMENT} from './trace_denoise.js'

export function assertDedicatedCaptureSupported(settings,figureEnabled){
  if(figureEnabled||settings.outline||settings.depthCue)throw new Error('Dedicated capture does not yet support figure outlines/depth cueing.')
}

export function dedicatedShaders(){
  return {volumeVertex,volumeFragment,denoise:TRACE_DENOISE_FRAGMENT,
    tone:THREE.ShaderChunk.tonemapping_pars_fragment,colorspace:THREE.ShaderChunk.colorspace_pars_fragment}
}

export function createDedicatedCapture(write){
  let index=0,nextCell=0
  const cellIds=new WeakMap()
  return async({renderer,scene,camera,tileView,settings,figureEnabled})=>{
    assertDedicatedCaptureSupported(settings,figureEnabled)
    const previous=renderer.getRenderTarget(),size=new THREE.Vector2(tileView.width,tileView.height)
    const depth=acquireVolumeDepth(scene,renderer),target=new THREE.WebGLRenderTarget(size.x,size.y,{type:THREE.FloatType,depthBuffer:false})
    const material=new THREE.ShaderMaterial({depthTest:false,depthWrite:false,toneMapped:false,
      uniforms:{source:{value:null}},vertexShader:'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}',
      fragmentShader:'uniform sampler2D source;varying vec2 vUv;void main(){gl_FragColor=vec4(texture2D(source,vUv).r,0.,0.,1.);}'})
    const quad=new FullScreenQuad(material)
    try{
      material.uniforms.source.value=depth.get(camera,size).depthTexture
      renderer.setRenderTarget(target);quad.render(renderer)
      const rgba=new Float32Array(size.x*size.y*4),packed=new Float32Array(size.x*size.y)
      renderer.readRenderTargetPixels(target,0,0,size.x,size.y,rgba)
      for(let i=0;i<packed.length;i++)packed[i]=rgba[4*i]
      const cells=[]
      scene.traverseVisible(mesh=>{
        if(mesh.userData.emVolume&&mesh.material.visible&&mesh.material.opacity>0){
          const arrays=mesh.emVolumeCells
          if(cellIds.has(arrays))cells.push({id:cellIds.get(arrays)})
          else{
            const id=nextCell++;cellIds.set(arrays,id)
            cells.push({id,arrays:Object.fromEntries(Object.entries(arrays).map(([key,a])=>[key,new Uint8Array(a.buffer,a.byteOffset,a.byteLength)]))})
          }
        }
      })
      await write({index:index++,tileView,settings:{...settings},depth:new Uint8Array(packed.buffer),cells,
        shaders:dedicatedShaders()})
    }finally{renderer.setRenderTarget(previous);quad.dispose();material.dispose();target.dispose();depth.release()}
  }
}
