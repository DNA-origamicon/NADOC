import {describe,it,expect} from 'vitest'
import {assertDedicatedCaptureSupported,dedicatedShaders} from './dedicated_capture.js'
describe('dedicated graphics capture',()=>{
  it('rejects effects the dedicated compositor cannot reproduce',()=>{
    expect(()=>assertDedicatedCaptureSupported({outline:false,depthCue:false},false)).not.toThrow()
    expect(()=>assertDedicatedCaptureSupported({outline:true},false)).toThrow(/outlines/)
    expect(()=>assertDedicatedCaptureSupported({},true)).toThrow(/outlines/)
  })
  it('ships the existing camera integration, denoise and tone shaders',()=>{
    const shaders=dedicatedShaders()
    expect(shaders.volumeFragment).toContain('weights[7]=.101228536')
    expect(shaders.denoise).toContain('lineEvidence')
    expect(shaders.tone).toContain('ACESFilmicToneMapping')
  })
})
