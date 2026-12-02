"""OptiX pixel parity for base64 vs binary mesh input; graphics-only fixture."""
import asyncio
import base64
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from backend.rendering.optix_service import OptixSession


async def check():
    n=100
    xyz=np.array([(x*3/n-1.5,y*3/n-1.5,.05*np.sin(x*.1)) for y in range(n) for x in range(n)],dtype='<f4')
    ids=np.arange(n*n).reshape(n,n)[1:,1:].ravel()
    faces=np.stack([ids,ids-1,ids-n,ids-1,ids-n-1,ids-n],axis=1).astype('<u4').reshape(-1,3)
    spec={'position':xyz.tobytes(),'index':faces.tobytes(),
          'normal':np.tile([0,0,1],(len(xyz),1)).astype('<f4').tobytes(),
          'color':np.tile([.4,.6,.7,1],(len(xyz),1)).astype('<f4').tobytes(),
          'groups':[{'start':0,'count':faces.size,'materialIndex':0}],
          'materials':[{'color':[1,1,1],'metalness':1,'roughness':.25,'opacity':1,'emission':[0,0,0]}]}
    pose=np.eye(4);pose[2,3]=8
    projection=np.eye(4);projection[0,0]=projection[1,1]=.5
    scene={'width':64,'height':64,'samples':8,'meshes':[spec],
           'camera':{'matrix':pose.T.ravel().tolist(),'projection':projection.T.ravel().tolist(),'orthographic':True},
           'environment':{'width':4,'height':2,'data':base64.b64encode(np.ones(32,dtype='<f4')).decode()},
           'rotation':[0,0,0],'lights':[],'background':'#ffffff','transparent':True}
    session=await OptixSession().start()
    rows=[];pixels=[]
    try:
        for mode in ('legacy','legacy-repeat','binary','unchanged','moving'):
            if mode.startswith('legacy'):
                data={**scene,'meshes':[{k:base64.b64encode(v).decode() if isinstance(v,bytes) else v for k,v in spec.items()}]}
                source=session.root/'upload.json';source.write_text(json.dumps(data))
                raw=await session.render(data,source=source)
            else:
                if mode=='moving':
                    moved=xyz.copy();moved[:,0]+=.2
                    scene['meshes']=[{**spec,'position':moved.tobytes()}]
                raw=await session.render(scene)
            pixels.append(raw);rows.append({'mode':mode,'sha256':hashlib.sha256(raw).hexdigest(),**session.stats})
        arrays=[np.frombuffer(p,'<f4') for p in pixels]
        deltas=[float(np.max(np.abs(a-arrays[0]))) for a in arrays[1:]]
        # GPU summation can differ by one or two float32 ulps even on a repeat
        # of the identical legacy request; pin coverage and bound radiance error.
        for array in arrays[1:4]:
            assert np.array_equal(array.reshape(-1,4)[:,3],arrays[0].reshape(-1,4)[:,3])
            np.testing.assert_allclose(array,arrays[0],atol=2*np.finfo(np.float32).eps,rtol=0)
        assert pixels[4]!=pixels[3]
        assert rows[0]['alpha_max']>0
    finally:
        await session.close()
    assert not session.root.exists()
    report={'device':session.device,'max_abs_delta_from_first':deltas,'rows':rows}
    Path(sys.argv[1]).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report))


if __name__=='__main__':asyncio.run(check())
