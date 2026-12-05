// @vitest-environment node
import {describe,it,expect} from 'vitest'
import {createServer} from 'node:net'
import {requireFreePorts,requireRunning,retainedFrameOffset} from '../../../backend/video/worker_startup.mjs'

describe('worker startup isolation',()=>{
  it('rejects exited, signalled and unspawnable application children',()=>{
    requireRunning([{exitCode:null,signalCode:null}])
    for(const child of [{exitCode:1,signalCode:null},{exitCode:0,signalCode:null},{exitCode:null,signalCode:'SIGTERM'}])
      expect(()=>requireRunning([child])).toThrow('exited during startup')
    expect(()=>requireRunning([{startupError:new Error('spawn failed')}])).toThrow('spawn failed')
  })
  it('rejects another server and releases previously reserved ports',async()=>{
    const occupied=createServer()
    await new Promise(resolve=>occupied.listen(0,'127.0.0.1',resolve))
    const port=occupied.address().port
    try {
      await expect(requireFreePorts([0,port])).rejects.toMatchObject({code:'EADDRINUSE'})
      expect(occupied.listening).toBe(true)
    } finally {await new Promise(resolve=>occupied.close(resolve))}
    await requireFreePorts([port])
  })
  it('accepts only an explicit offset matching the remaining package frames',()=>{
    expect(retainedFrameOffset({frameOffset:4},{frames:6},{frame_count:10})).toBe(4)
    expect(retainedFrameOffset({frameOffset:0},{frames:10},{frame_count:10})).toBe(0)
    for(const frameOffset of [undefined,null,-1,1.5,10,'4'])
      expect(()=>retainedFrameOffset({frameOffset},{frames:6},{frame_count:10})).toThrow('frame offset')
    expect(()=>retainedFrameOffset({frameOffset:4},{frames:10},{frame_count:10})).toThrow('frame offset')
  })
})
