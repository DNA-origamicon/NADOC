import {volumeGrid, prepareVolumeCells} from './em_volume_data.js'
import {createEMVolumeFromCells, updateVolumeColors} from './em_volume.js'
import {prepareEMField} from './em_field.js'
import {mergeEMTileCells} from './em_tile_cells.js'
import * as THREE from 'three'
import {emLightAccumulator, updateEMLights} from './em_lighting.js'
import {compactEMVolume} from '../ui/em_frame_cache.js'

/** Decode one scientific tile at a time; retain only visible display buffers. */
export function createEMMapDisplay({scene, overlayFactory, onProgress = () => {}}) {
  const root=new THREE.Group();root.name='experimental-em-map';root.userData.emField=true;scene.add?.(root)
  const notify=()=>scene.dispatchEvent?.({type:'em-field-visibility'})
  let overlays=[], controller=null, pending=Promise.resolve(), key=null, shownOptions=null, displayedId=null
  function clear(){controller?.abort();controller=null;key=null;for(const overlay of overlays)overlay.dispose();overlays=[];for(const mesh of root.children){mesh.geometry?.dispose();mesh.material?.dispose()}root.clear();shownOptions=null;displayedId=null;notify()}
  return {
    clear,
    show(result, job, options) {
      const next=JSON.stringify([result.map_id, options])
      if(next===key)return pending
      // Smooth glow retains the scalar tetrahedra on the GPU. Transfer-function
      // edits only replace its small palette texture and color-bound uniforms.
      const geometryOptions=value=>JSON.stringify({...value,colormap:null,colorMinimum:null,maximum:null,dotSize:null})
      if(options.mode==='smooth'&&options.lighting!=='illuminate'&&displayedId===result.map_id&&key&&shownOptions&&geometryOptions(options)===geometryOptions(shownOptions)){
        shownOptions={...options};key=next
        for(const mesh of root.children)if(mesh.userData.emVolume)updateVolumeColors(mesh,options)
        return pending
      }
      if(displayedId===result.map_id&&key&&shownOptions&&JSON.stringify({...options,dotSize:null})===JSON.stringify({...shownOptions,dotSize:null})){
        for(const overlay of overlays)overlay.setDotSize?.(options.dotSize)
        shownOptions.dotSize=options.dotSize;key=next;return pending
      }
      clear();key=next;shownOptions={...options};displayedId=result.map_id
      const middle=result.lower_nm.map((v,i)=>(v+result.upper_nm[i])/2)
      const center=result.origin_nm?.map((v,a)=>v+middle.reduce((sum,x,b)=>sum+x*result.basis[b][a],0)) ?? middle
      const radius=Math.max(...result.upper_nm.map((v,i)=>v-result.lower_nm[i]))/2
      const lightAccumulator=emLightAccumulator(center,radius)
      const current=controller=new AbortController()
      const cellChunks=[]
      pending=(async()=>{
        for(let i=0;i<result.tile_count;i++){
          if(current.signal.aborted)return
          onProgress({stage:`Preparing display · tile ${i+1} of ${result.tile_count}`,completed:i,total:result.tile_count})
          const axis={yz:0,xz:1,xy:2}[options.mode]
          const plane=axis===undefined?null:result.lower_nm[axis]+options.slice*(result.upper_nm[axis]-result.lower_nm[axis])
          const bounds=result.tiles?.[i]
          if(bounds&&axis!==undefined&&(plane<bounds.lower_nm[axis]||(plane>=bounds.upper_nm[axis]&&bounds.upper_nm[axis]!==result.upper_nm[axis])))continue
          const tile=compactEMVolume(await job.tile(i,options.mode==='smooth',current.signal,options.minimum??3))
          if(current.signal.aborted)return
          const tileOptions={...options,dotSize:shownOptions.dotSize,lightAccumulator,lighting:options.lighting==='illuminate'?'glow':options.lighting}
          if(axis!==undefined){
            if(plane<tile.lower_nm[axis]||(plane>=tile.upper_nm[axis]&&tile.upper_nm[axis]!==result.upper_nm[axis]))continue
            tileOptions.slice=(plane-tile.lower_nm[axis])/(tile.upper_nm[axis]-tile.lower_nm[axis])
          }
          if(options.mode==='smooth'){
            // Smooth glow uses tetrahedra directly; point colors/powers are only
            // needed for optional scene illumination.
            if(options.lighting==='illuminate')prepareEMField(tile,tileOptions)
            const cells=prepareVolumeCells(tile,volumeGrid(tile),options.minimum??3)
            if(cells.count)cellChunks.push(cells)
          }else{
            const overlay=overlayFactory(root);overlays.push(overlay);overlay.show(tile,tileOptions);if(overlays.length===1)notify()
          }
          // Return control between tiles so input/cancellation can be handled.
          await new Promise(resolve=>setTimeout(resolve,0))
        }
        if(!current.signal.aborted){
          if(cellChunks.length)for(const mesh of createEMVolumeFromCells(mergeEMTileCells(cellChunks),shownOptions))root.add(mesh)
          updateEMLights(root,lightAccumulator.finish(),options.lighting==='illuminate')
          notify()
          onProgress({stage:`Map ready · ${result.sampling.sample_count.toLocaleString()} samples`,completed:1,total:1})
        }
      })().catch(error=>{if(!current.signal.aborted){clear();throw error}})
      return pending
    },
    dispose(){clear();scene.remove?.(root)},
  }
}
