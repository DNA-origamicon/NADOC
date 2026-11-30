"""Execute or transfer through the exact pilot pod's pinned SSH host key."""
import argparse
import json
from pathlib import Path
import subprocess

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('state',type=Path)
parser.add_argument('action',choices=['run','put','get'])
parser.add_argument('values',nargs='+')
args=parser.parse_args()
x=json.loads(args.state.read_text())
common=['-o','BatchMode=yes','-o','ConnectTimeout=20','-o','StrictHostKeyChecking=yes',
        '-o',f'UserKnownHostsFile={args.state.parent.resolve() / "known_hosts"}',
        '-i',str(Path.home()/'.ssh/id_ed25519')]
host=f'root@{x["host"]}'
if args.action=='run':
    subprocess.run(['ssh',*common,'-p',str(x['port']),host,*args.values],check=True)
else:
    local,remote=args.values
    pair=[local,f'{host}:{remote}'] if args.action=='put' else [f'{host}:{remote}',local]
    subprocess.run(['scp',*common,'-P',str(x['port']),*pair],check=True)
