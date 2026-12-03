"""Run inside Blender: compare saved baseline against current graphics ingestion.

Arguments after --: baseline worker source, JSON report. No molecular documents.
"""
import ast
import base64
import hashlib
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend/rendering'))
import optix_worker as current


def main():
    baseline, report = sys.argv[sys.argv.index('--')+1:]
    tree=ast.parse(Path(baseline).read_text())
    function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='mesh_object')
    namespace=dict(vars(current))
    exec(compile(ast.Module(body=[function],type_ignores=[]),baseline,'exec'),namespace)
    n=300
    xyz=np.array([(x*.01,y*.01,np.sin(x*.1)*.05) for y in range(n) for x in range(n)],dtype='<f4')
    ids=np.arange(n*n).reshape(n,n)[1:,1:].ravel()
    faces=np.stack([ids,ids-1,ids-n,ids-1,ids-n-1,ids-n],axis=1).astype('<u4').reshape(-1,3)
    normal=np.tile([0,0,1],(len(xyz),1)).astype('<f4')
    color=np.tile([.4,.6,.7,1],(len(xyz),1)).astype('<f4')
    enc=lambda a:base64.b64encode(a.tobytes()).decode()
    spec={'position':enc(xyz),'index':enc(faces),'normal':enc(normal),'color':enc(color),
          'groups':[{'start':0,'count':faces.size,'materialIndex':0}],
          'materials':[{'color':[1,1,1],'metalness':1,'roughness':.25,'opacity':1,'emission':[0,0,0]}]}
    rows=[]
    for name,fn in [('before',namespace['mesh_object']),('after',current.mesh_object)]:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        retained={}; timings=[]; hashes=[]
        for frame in range(8):
            moved=xyz.copy();moved[:,2]+=frame*.01
            data={**spec,'position':enc(moved)}
            if frame>=4:
                data['materials']=[spec['materials'][0],{**spec['materials'][0],'roughness':.3 if frame==4 else .6}]
                data['groups']=[{'start':0,'count':faces.size,'materialIndex':1}]
            if frame>=6:
                changed=color.copy();changed[:,0]=.8;data['color']=enc(changed)
            if frame==7:
                changed=faces.copy();changed[0]=changed[0,::-1];data['index']=enc(changed)
            if name=='after':
                data={k:base64.b64decode(v) if k in ('position','index','normal','color') else v for k,v in data.items()}
            started=time.perf_counter();fn(data,0,retained);timings.append((time.perf_counter()-started)*1000)
            mesh=retained[0][0].data
            digest=hashlib.sha256()
            for collection,key,size,dtype in [(mesh.vertices,'co',len(xyz)*3,np.float32),(mesh.loops,'vertex_index',faces.size,np.int32),
                    (mesh.polygons,'material_index',len(faces),np.int32),(mesh.corner_normals,'vector',faces.size*3,np.float32),
                    (mesh.color_attributes['nadoc_color'].data,'color',faces.size*4,np.float32)]:
                array=np.empty(size,dtype);collection.foreach_get(key,array);digest.update(array.tobytes())
            hashes.append(digest.hexdigest())
        rows.append({'path':name,'milliseconds':timings,'hashes':hashes,'materials':len(bpy.data.materials)})
    assert rows[0]['hashes']==rows[1]['hashes'], rows
    Path(report).write_text(json.dumps({'vertices':len(xyz),'faces':len(faces),'rows':rows},indent=2)+'\n')
    print(json.dumps(rows))


if __name__=='__main__':main()
