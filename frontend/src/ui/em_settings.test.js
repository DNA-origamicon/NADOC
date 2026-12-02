import {it,expect} from 'vitest'
import {sanitizeEMSettings,nativeVolumeSettings,EM_DEFAULTS} from './em_settings.js'
it('uses the voxel grid by default (old saved exact preference is not carried over) and keeps tetrahedra selectable',()=>{
 expect(EM_DEFAULTS['reflection-volume']).toBe('voxel')
 expect(nativeVolumeSettings(sanitizeEMSettings({'native-volume':'tetra'}))).toEqual({representation:'voxel',voxel_dim:256})
 expect(nativeVolumeSettings(sanitizeEMSettings({'reflection-volume':'tetra'}))).toEqual({representation:'tetra'})
 expect(nativeVolumeSettings(sanitizeEMSettings({'reflection-voxel-dim':'384'}))).toEqual({representation:'voxel',voxel_dim:384})
 expect(sanitizeEMSettings({'reflection-volume':'vdb','reflection-voxel-dim':999})).toMatchObject({'reflection-volume':'voxel','reflection-voxel-dim':256})
})
