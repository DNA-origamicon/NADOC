import {readFile} from 'node:fs/promises'
import {Input,BufferSource,ALL_FORMATS} from '../../frontend/node_modules/mediabunny/dist/modules/src/index.js'
const input=new Input({source:new BufferSource(await readFile(process.argv[2])),formats:ALL_FORMATS})
try{
  const track=await input.getPrimaryVideoTrack()
  if(!track)throw new Error('Missing video track')
  const stats=await track.computePacketStats()
  const result={width:await track.getCodedWidth(),height:await track.getCodedHeight(),duration:await input.computeDuration(),...stats}
  if(result.packetCount!==3||Math.abs(result.averagePacketRate-30)>0.1||Math.abs(result.duration-0.1)>0.002)throw new Error(`Invalid pilot video: ${JSON.stringify(result)}`)
  console.log(JSON.stringify(result,null,2))
}finally{input.dispose()}
