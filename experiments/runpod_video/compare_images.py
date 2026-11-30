"""Read-only pixel comparison of matched composed pilot frames."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('local',type=Path)
parser.add_argument('remote',type=Path)
args=parser.parse_args()
rows=[]
for i in range(3):
    a=np.asarray(Image.open(args.local/f'frame-{i}.png').convert('RGBA'),dtype=np.float32)
    b=np.asarray(Image.open(args.remote/f'frame-{i}.png').convert('RGBA'),dtype=np.float32)
    if a.shape!=b.shape: raise ValueError('Different frame dimensions')
    d=np.abs(a-b)
    mask=np.any(a[:,:,:3]>10,axis=2)
    rows.append({'frame':i,'rgb_rmse_8bit':float(np.sqrt(np.mean(d[:,:,:3]**2))),
        'rgb_mae_8bit':float(np.mean(d[:,:,:3])), 'rgb_max_8bit':float(np.max(d[:,:,:3])),
        'foreground_rmse_8bit':float(np.sqrt(np.mean(d[:,:,:3][mask]**2))),
        'alpha_max_8bit':float(d[:,:,3].max())})
print(json.dumps(rows,indent=2))
