import {expect,it,vi} from 'vitest'
import {createEMMapDisplay} from './em_map_display.js'
import * as fields from './em_field.js'
const summary={map_id:'one',tile_count:2,lower_nm:[0,0,0],upper_nm:[20,10,10],sampling:{sample_count:10}}
const tile=i=>({lower_nm:[i*10,0,0],upper_nm:[i*10+10,10,10],intensity:[2,3],outside:[true,true]})
it('loads sequential tiles, uses global slices and disposes all buffers',async()=>{
 const overlays=[],job={tile:vi.fn(async i=>tile(i))}
 const display=createEMMapDisplay({scene:{},overlayFactory:()=>{const o={show:vi.fn(),dispose:vi.fn()};overlays.push(o);return o}})
 await display.show(summary,job,{mode:'yz',slice:.75})
 expect(overlays).toHaveLength(1)
 expect(overlays[0].show.mock.lastCall[1].slice).toBe(.5)
 expect(overlays[0].show.mock.lastCall[0].intensity).toBeInstanceOf(Float64Array)
 display.dispose();expect(overlays[0].dispose).toHaveBeenCalled()
})
it('does not publish a tile that arrives after clear',async()=>{
 let resolve
 const factory=vi.fn(),display=createEMMapDisplay({scene:{},overlayFactory:factory})
 const pending=display.show(summary,{tile:()=>new Promise(r=>{resolve=r})},{mode:'volume'})
 display.clear();resolve(tile(0));await pending
 expect(factory).not.toHaveBeenCalled()
})

it('combines smooth tiles into one volume and announces visibility changes',async()=>{
 const prepare=vi.spyOn(fields,'prepareEMField')
 const THREE=await import('three')
 const scene=new THREE.Scene(),changed=vi.fn();scene.addEventListener('em-field-visibility',changed)
 const display=createEMMapDisplay({scene,overlayFactory:vi.fn()})
 const data=i=>({sampling:{layout:'octree'},shape:[4],origin_nm:[0,0,0],basis:[[1,0,0],[0,1,0],[0,0,1]],
   lower_nm:[i,0,0],upper_nm:[i+1,1,1],sample_positions_nm:[[i,0,0],[i+1,0,0],[i,1,0],[i,0,1]],cell_sizes_nm:Array(4).fill([.1,.1,.1]),
   display_tetrahedra:[[0,1,2,3]],intensity:[5,5,5,5],outside:[true,true,true,true]})
 await display.show({...summary,lower_nm:[0,0,0],upper_nm:[2,1,1]},{tile:async i=>data(i)},{mode:'smooth',minimum:3})
 const volumes=[];scene.traverse(o=>{if(o.userData.emVolume)volumes.push(o)})
 expect(volumes).toHaveLength(1)
 expect(volumes[0].userData.emCellCount).toBe(2)
 expect(prepare).not.toHaveBeenCalled()
 prepare.mockRestore()
 expect(changed).toHaveBeenCalled()
 display.dispose();expect(scene.children).toHaveLength(0)
})

it('reuses smooth geometry for palette and color bounds, including edits during loading',async()=>{
 const THREE=await import('three'),scene=new THREE.Scene()
 let release
 const data={shape:[2,2,2],origin_nm:[0,0,0],basis:[[1,0,0],[0,1,0],[0,0,1]],
  lower_nm:[0,0,0],upper_nm:[1,1,1],intensity:Array(8).fill(5),outside:Array(8).fill(true)}
 const job={tile:vi.fn(()=>new Promise(resolve=>{release=()=>resolve(data)}))}
 const display=createEMMapDisplay({scene,overlayFactory:vi.fn()})
 const result={...summary,tile_count:1},options={mode:'smooth',minimum:3,lighting:'glow',colormap:'jet',colorMinimum:.1,maximum:100}
 const pending=display.show(result,job,options)
 const changed={...options,colormap:'magma'}
 expect(display.show(result,job,changed)).toBe(pending)
 release();await pending
 const mesh=scene.children[0].children.find(o=>o.userData.emVolume)
 expect(JSON.parse(mesh.userData.emVolumeColors).colormap).toBe('magma')
 const geometry=mesh.geometry,cells=mesh.emVolumeCells,palette=mesh.material.uniforms.palette.value
 const oldColors=palette.image.data.slice(),version=palette.version
 const dispose=vi.spyOn(geometry,'dispose')
 await display.show(result,job,{...changed,colormap:'viridis',colorMinimum:1,maximum:20})
 expect(job.tile).toHaveBeenCalledTimes(1)
 expect(scene.children[0].children.find(o=>o.userData.emVolume)).toBe(mesh)
 expect(mesh.geometry).toBe(geometry);expect(mesh.emVolumeCells).toBe(cells)
 expect(dispose).not.toHaveBeenCalled()
 expect(palette.version).toBeGreaterThan(version)
 expect(palette.image.data).not.toEqual(oldColors)
 expect(mesh.material.uniforms.colorLow.value).toBe(1)
 expect(mesh.material.uniforms.colorHigh.value).toBe(20)
 const rebuilding=display.show(result,job,{...changed,minimum:4})
 expect(job.tile).toHaveBeenCalledTimes(2);expect(dispose).toHaveBeenCalledOnce()
 release();await rebuilding
 display.dispose()
})
