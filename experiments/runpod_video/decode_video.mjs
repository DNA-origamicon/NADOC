// Decode the three delivered frames without persisting browser captures.
import {readFile} from 'node:fs/promises'
import {chromium} from '../../frontend/node_modules/playwright/index.mjs'
const browser=await chromium.launch({headless:true})
try{
  const page=await browser.newPage()
  const source=`data:video/webm;base64,${(await readFile(process.argv[2])).toString('base64')}`
  const result=await page.evaluate(async source=>{
    const video=document.createElement('video');video.muted=true
    const ready=new Promise((resolve,reject)=>{video.onloadeddata=resolve;video.onerror=()=>reject(new Error('Video decode failed'))})
    video.src=source;await ready
    const canvas=document.createElement('canvas');canvas.width=video.videoWidth;canvas.height=video.videoHeight
    const ctx=canvas.getContext('2d'),frames=[]
    for(const time of [0.001,0.035,0.068]){
      await new Promise((resolve,reject)=>{video.onseeked=resolve;video.onerror=reject;video.currentTime=time})
      ctx.drawImage(video,0,0)
      const bytes=ctx.getImageData(0,0,canvas.width,canvas.height).data
      let checksum=2166136261
      for(const value of bytes)checksum=Math.imul(checksum^value,16777619)>>>0
      frames.push({time,checksum})
    }
    return {width:video.videoWidth,height:video.videoHeight,duration:video.duration,frames}
  },source)
  if(result.width!==1920||result.height!==1080||new Set(result.frames.map(x=>x.checksum)).size!==3)throw new Error('Unexpected decoded frames')
  console.log(JSON.stringify(result,null,2))
}finally{await browser.close()}
